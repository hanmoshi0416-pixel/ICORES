"""Verify complete operational evidence and analyze frozen held-out selections."""
from pathlib import Path
import argparse,csv,hashlib,json,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'operation_results'
LABELS={'average_wait_min':'平均等待 / 分钟','emergency_average_total_min':'急诊平均总时间 / 分钟',
        'delivery_on_time_all_generated_pct':'全部配送任务准时率 / 百分点','average_travel_time_min':'平均移动时间 / 分钟'}
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False))
def csvout(p,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,keys);w.writeheader();w.writerows(rows)
def table(rows,fields):
    def f(v):return f'{v:.4f}' if isinstance(v,float) else str(v)
    return '\n'.join(['| '+' | '.join(fields)+' |','| '+' | '.join(['---']*len(fields))+' |']+
                     ['| '+' | '.join(f(r[k]) for k in fields)+' |' for r in rows])
def rank(values):
    a=np.asarray(values);return np.array([sum(a<v)+(sum(a==v)+1)/2 for v in a])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--figures',action='store_true');args=ap.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    p=read(DATA/'protocol.json');selection=read(DATA/'selection.json')
    for rel,h in p['dependencies'].items():assert sha(ROOT/rel)==h,rel
    assert selection['protocol_sha256']==sha(DATA/'protocol.json')
    for rel,h in selection['validation_result_hashes'].items():assert sha(DATA/rel)==h,rel
    rows=[];expected_counts={};checks={}
    for phase,seedkey,names in [('validation','validation_seeds',[c['id'] for c in p['candidates']]),('test','test_seeds',selection['test_layouts'])]:
        rr=[read(f) for f in (DATA/phase).glob('*/*.json')]
        expected={(n,r,s,z) for n in names for r in p['rules'] for s in p['scenarios'] for z in p[seedkey]}
        assert len(rr)==len(expected) and {(r['layout'],r['rule'],r['scenario'],r['seed']) for r in rr}==expected
        assert all(r['protocol_sha256']==sha(DATA/'protocol.json') for r in rr)
        if phase=='test':assert all(r['selection_sha256']==sha(DATA/'selection.json') for r in rr)
        for sc in p['scenarios']:
            for seed in p[seedkey]:
                block=[r for r in rr if r['scenario']==sc and r['seed']==seed]
                assert len({r['task_sha256'] for r in block})==1
                assert len({r['generated_tasks'] for r in block})==1
                assert len({json.dumps(r['external_ports'],sort_keys=True) for r in block})==1
        expected_counts[phase]=len(expected)
        checks[phase]=dict(runs=len(rr),incomplete_runs=sum(r['completion_rate_pct']!=100 for r in rr),
                          failed_tasks=sum(r['failed_tasks'] for r in rr),permission_violations=sum(r['route_rule_violations'] for r in rr),
                          capacity_failures=sum(not r['capacity_audit'] for r in rr))
        rows.extend(rr)
    # Training task identities and disjoint seed sets are checked separately.
    assert not (set(p['training_seeds'])&set(p['validation_seeds']) or set(p['training_seeds'])&set(p['test_seeds']) or set(p['validation_seeds'])&set(p['test_seeds']))
    priors=[read(DATA/'priors'/f"{c['id']}.json") for c in p['candidates']]
    assert all(len(x['records'])==25 for x in priors)
    for sc in p['scenarios']:
        for seed in p['training_seeds']:
            assert len({next(r['task_sha256'] for r in x['records'] if r['scenario']==sc and r['seed']==seed) for x in priors})==1
    csvout(out/'全部运行结果.csv',rows)
    evidence=dict(complete=True,counts=expected_counts,training_runs=25*len(priors),checks=checks,
                  all_task_hash_pairs_match=True,external_ports_fixed=True,selection_frozen=True,
                  raw_files_sha256={str(f.relative_to(DATA)):sha(f) for f in DATA.rglob('*.json')})
    save(out/'运行证据复核.json',evidence)
    summaries=[]
    byid={c['id']:c for c in p['candidates']}
    for phase in ['validation','test']:
        names=sorted({r['layout'] for r in rows if r['phase']==phase})
        for name in names:
            for rule in p['rules']:
                rr=[r for r in rows if r['phase']==phase and r['layout']==name and r['rule']==rule]
                summaries.append(dict(phase=phase,layout=name,rule=rule,n=len(rr),spatial_objective=byid[name]['objective'],
                    moved_centers=byid[name]['changed_centers'],**{k:float(np.mean([r[k] for r in rr])) for k in p['endpoints']},
                    completion_rate_pct=float(np.mean([r['completion_rate_pct'] for r in rr])),failed_tasks=sum(r['failed_tasks'] for r in rr)))
    csvout(out/'布局运行表现汇总.csv',summaries)
    results=[];scenario_deltas=[];rng=np.random.default_rng(9292026)
    testrows=[r for r in rows if r['phase']=='test'];lookup={(r['layout'],r['rule'],r['scenario'],r['seed']):r for r in testrows}
    for name in selection['test_layouts']:
        if name=='M0':continue
        for rule in p['rules']:
            for metric in p['endpoints']:
                matrix=np.array([[lookup[name,rule,sc,z][metric]-lookup['M0',rule,sc,z][metric] for sc in p['scenarios']] for z in p['test_seeds']],dtype=float)
                block=matrix.mean(axis=1);mean=float(block.mean())
                boots=block[rng.integers(0,len(block),(10000,len(block)))].mean(axis=1)
                low,high=np.quantile(boots,[.025,.975])
                flips=(block*rng.choice([-1,1],(19999,len(block)))).mean(axis=1)
                pv=(1+int(np.count_nonzero(abs(flips)>=abs(mean)-1e-12)))/20000
                results.append(dict(layout=name,rule=rule,metric=metric,paired_seed_blocks=20,scenarios=5,
                    difference=mean,ci95_low=float(low),ci95_high=float(high),p_signflip=pv,
                    favorable_mean=mean>0 if metric=='delivery_on_time_all_generated_pct' else mean<0,
                    inference_scope='paired synthetic task seeds in this fixed hospital; pointwise CI'))
                for j,sc in enumerate(p['scenarios']):
                    scenario_deltas.append(dict(layout=name,rule=rule,metric=metric,scenario=sc,paired_n=20,difference=float(matrix[:,j].mean())))
    ordered=sorted(range(len(results)),key=lambda i:results[i]['p_signflip']);running=0.
    for k,i in enumerate(ordered):
        running=max(running,min(1.,results[i]['p_signflip']*(len(ordered)-k)));results[i]['p_holm']=running
    csvout(out/'留出测试_配对差与区间.csv',results);csvout(out/'留出测试_分情景差值.csv',scenario_deltas)
    extras=[]
    for name in selection['test_layouts']:
        if name=='M0':continue
        for rule in p['rules']:
            for metric in ['p95_wait_min','clean_dirty_edge_minute_conflicts','public_dirty_edge_minute_conflicts','average_distance','waste_average_total_min']:
                ds=[lookup[name,rule,sc,z][metric]-lookup['M0',rule,sc,z][metric] for sc in p['scenarios'] for z in p['test_seeds']]
                extras.append(dict(layout=name,rule=rule,metric=metric,difference=float(np.mean(ds)),
                    interpretation='Additional descriptive endpoint; no prespecified significance claim'))
    csvout(out/'其他运行指标_补充描述.csv',extras)
    correlations=[]
    for rule in p['rules']:
        rr=[r for r in summaries if r['phase']=='validation' and r['rule']==rule]
        for metric in p['endpoints']:
            a=rank([r['spatial_objective'] for r in rr]);b=rank([r[metric] for r in rr])
            corr=float(np.corrcoef(a,b)[0,1]) if np.std(a)>0 and np.std(b)>0 else None
            correlations.append(dict(rule=rule,metric=metric,candidates=len(rr),spearman_descriptive=corr))
    csvout(out/'空间目标与运行指标_描述性秩相关.csv',correlations)
    selrows=[dict(规则=k,选中布局=v) for k,v in selection['rules'].items()]
    primary=[dict(布局=r['layout'],路径规则=r['rule'],等待变化分钟=r['difference'],下限=r['ci95_low'],上限=r['ci95_high'],Holm校正P=r['p_holm']) for r in results if r['metric']=='average_wait_min']
    service_name=selection['rules']['S3_service']
    service_rows=[dict(路径规则=r['rule'],指标=r['metric'],相对M0变化=r['difference']) for r in extras if r['layout']==service_name]
    report=f'''# 候选空间方案的运行筛选与独立测试

已完成 {len(p['candidates'])} 个去重候选的训练与验证，以及 {len(selection['test_layouts'])} 个冻结布局的独立测试：训练 {25*len(priors)} 次、验证 {expected_counts['validation']} 次、测试 {expected_counts['test']} 次。全部任务哈希配对一致；固定外部出入口没有随布局移动。

## 如何选择方案

每种空间方法从历史起点与其他起点各提供一个 600 秒代表，再加入历史 M0 和原论文 L2。重复的实际运行输入合并，来源映射保留。候选不是依据运行结果挑出来的。

每候选用五情景各五个训练种子估计自己的负载先验。验证集每情景十个新种子，分别评价距离与线性负载路径；布局选择只读取线性负载规则的验证结果。测试集每情景二十个独立新种子，方案冻结后分别检查两种路径规则。

{table(selrows,['规则','选中布局'])}

S1 按空间目标最低选；S2 在全部任务完成、权限有效的候选中按平均等待最低选；S3 再要求验证集急诊平均总时间不超过 M0、全部生成配送任务的准时率不低于 M0，然后按等待、中心调整数、编号排序。M0 也可被选中，规则可以选中同一方案。这里的服务门槛是案例中的相对筛选规则，不是临床安全标准，也不是统计非劣性证明。

## 未参与选择的任务是否仍支持收益

{table(primary,['布局','路径规则','等待变化分钟','下限','上限','Holm校正P'])}

以上均为“候选减 M0”，等待差为负才表示改善。区间跨过零时，当前数据不足以排除无差异；不能只因均值稍低就宣称稳定收益。全部四项指标及分情景数据见 CSV，配送差用百分点，其他时间差用分钟。

区间对 20 个仿真种子块进行 10000 次配对 bootstrap，同一块保留五种情景并等权汇总；不是把数千任务当作独立样本。P 值使用 19999 次配对符号翻转，Holm 同时校正所有 {len(results)} 个布局、规则和终点对比；95% 区间是逐项区间，不是同时置信区间。推断仅限本案例合成任务机制。

验证中未完成运行数为 {checks['validation']['incomplete_runs']}，测试中为 {checks['test']['incomplete_runs']}。权限违规分别为 {checks['validation']['permission_violations']}、{checks['test']['permission_violations']}；通道容量检查失败分别为 {checks['validation']['capacity_failures']}、{checks['test']['capacity_failures']}。完成、失败及准时率分母保留在逐次结果中。

时间均值针对已完成任务；若后续场景出现完成率下降，不能单独将较低时间均值解读为改善。本批所有测试任务完成，未发生该分母变化。

## 不能隐藏的其他指标与调整代价

{table(service_rows,['路径规则','指标','相对M0变化'])}

这组额外指标作补充描述，不新增事后显著性结论。P95 等待差、废物流总时间差单位为分钟，距离沿用模型距离单位，共同通道占用代理量单位为边·分钟，不能直接解释为感染风险。服务规则选中的 {service_name} 相对历史布局调整了 {byid[service_name]['changed_centers']} 个科室中心，工程改造代价并未进入本轮主优化目标。

必须区分四项预定主指标的均值改善与“全部指标全面改善”。例如较低的平均等待可以同时伴随更高的尾部等待，某路径规则下的通道共占用也可能增加。这些指标全部保留在结果表中，不能通过事后改选布局把它们隐藏起来。

## 论文如何使用

这批证据能够把“给出一个空间方案”推进到“按统一计算预算产生候选—用验证任务选择—用新任务检验”的完整案例链条。它不保证所有指标同向改善，也不将不利指标删除。空间目标与运行目标的排序差异应作为结果讨论，而不是通过改权重消除。

`布局运行表现汇总.csv`、`空间目标与运行指标_描述性秩相关.csv` 给出候选库表现。相关性基于有限的、经过空间筛选的候选，仅作描述，不证明因果关系或一般规律。最后是否采用某一布局，必须同时查看急诊、配送、等待、移动、空间约束和调整程度，不能只凭等待一项。

尚未补齐的主要证据是：释放楼层归属的从头生成、面积放宽下的完整可行性边界、更多独立案例和新压力情景。既有 8% 面积情景、单栋医院及基于科室中心停靠的运行表达仍是适用范围限制。
'''
    (out/'运行筛选与留出测试说明.md').write_text(report)
    if args.figures:plot(summaries,results,selection,out)
    print(json.dumps(dict(counts=expected_counts,checks=checks,selection=selection['rules'],primary=primary),ensure_ascii=False,indent=2))

def plot(summaries,results,selection,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    fp=Path('/Applications/Microsoft Word.app/Contents/Resources/DFonts/msyh.ttc');assert fp.exists()
    font_manager.fontManager.addfont(str(fp));bold=fp.with_name('msyhbd.ttc')
    if bold.exists():font_manager.fontManager.addfont(str(bold))
    plt.rcParams.update({'font.family':font_manager.FontProperties(fname=str(fp)).get_name(),'font.size':10,
                        'svg.fonttype':'path','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False})
    def finish(fig,name):
        for ext in ['svg','pdf','png']:fig.savefig(out/f'{name}.{ext}',dpi=190)
        plt.close(fig)
    # Ordered rows avoid obscured scatter labels among nearly tied candidates.
    names=[r['layout'] for r in sorted([r for r in summaries if r['phase']=='validation' and r['rule']=='linear'],key=lambda r:(r['spatial_objective'],r['layout']))]
    fig,axes=plt.subplots(1,3,figsize=(12,6.4),sharey=True);fig.subplots_adjust(left=.16,right=.98,bottom=.18,top=.82,wspace=.25)
    for j,(metric,title) in enumerate([('spatial_objective','空间目标'),('average_wait_min','验证集等待 / 分钟'),('delivery_on_time_all_generated_pct','验证集配送准时率 / %')]):
        look={r['layout']:r for r in summaries if r['phase']=='validation' and r['rule']=='linear'}
        vals=[look[n][metric] for n in names]
        for k,n in enumerate(names):
            axes[j].scatter(vals[k],k,s=48,marker='s' if n in selection['rules'].values() else 'o',color='#326f90' if n not in ['M0','L2'] else '#87939b')
        axes[j].set_title(title,loc='left');axes[j].grid(axis='x',alpha=.18)
    axes[0].set_yticks(range(len(names)),names);axes[0].invert_yaxis()
    fig.suptitle('同一候选库的空间目标与运行表现',x=.16,ha='left',fontsize=15,y=.96)
    fig.text(.16,.89,'线性负载路径；五情景等权，每情景 10 个验证种子',fontsize=10,color='#52616a')
    fig.text(.16,.07,'按空间目标从低到高排列；方形标记为至少一种规则选中的布局。验证数据用于选择，不能替代独立测试。',fontsize=8.5)
    finish(fig,'F05_候选布局比较')
    for rule in ['distance','linear']:
        fig,axes=plt.subplots(2,2,figsize=(12,8));fig.subplots_adjust(left=.17,right=.98,bottom=.17,top=.86,hspace=.55,wspace=.4)
        names=sorted({r['layout'] for r in results if r['rule']==rule})
        for ax,(metric,label) in zip(axes.flat,LABELS.items()):
            rr={r['layout']:r for r in results if r['rule']==rule and r['metric']==metric}
            for k,n in enumerate(names):
                r=rr[n];ax.errorbar(r['difference'],k,xerr=[[max(0,r['difference']-r['ci95_low'])],[max(0,r['ci95_high']-r['difference'])]],
                    fmt='o',color='#326f90' if n!='L2' else '#87939b',capsize=3,markersize=5,elinewidth=1.2)
            ax.axvline(0,color='#77838c',lw=.9,ls='--');ax.set_yticks(range(len(names)),names);ax.invert_yaxis()
            ax.set_title(label,loc='left');ax.grid(axis='x',alpha=.15);ax.set_xlabel('候选 − 历史布局 M0')
        fig.suptitle('独立测试中的配对差异：'+('距离路径' if rule=='distance' else '线性负载路径'),x=.17,ha='left',fontsize=15,y=.96)
        fig.text(.17,.065,'点为五情景等权均值差，线为按 20 个种子块重抽的 95% 逐项区间；时间为负更好，配送百分点为正更好。',fontsize=8.5)
        fig.text(.17,.028,'所有冻结布局均保留；区间不是跨医院推断，也不是同时置信区间。校正 P 值及各情景数据见配套 CSV。',fontsize=8.5)
        finish(fig,'F06_独立测试_'+rule)

if __name__=='__main__':main()
