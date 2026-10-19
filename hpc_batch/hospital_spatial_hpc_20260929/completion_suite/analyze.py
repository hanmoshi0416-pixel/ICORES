"""Recompute completion checks, comparisons and figures without solving."""
from pathlib import Path
import sys,json,csv,hashlib,collections,argparse,math,itertools
import numpy as np
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(HERE))
import spatial as s

def read(p):return json.loads(Path(p).read_text())
def mean(v):return float(np.mean(v)) if v else None

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--figures',action='store_true');a=ap.parse_args();out=a.output;out.mkdir(parents=True,exist_ok=True)
    p=read(HERE/'protocol.json')
    for rel,h in p['dependencies'].items():assert s.b.sha(ROOT/rel)==h,rel
    records=[];sourcehash={};checks=[];inst=s.b.instance();historical=s.b.load_solution(ROOT/'common_starts/start0.json')
    def csvout(name,rs):
        if not rs:return
        keys=list(dict.fromkeys(k for r in rs for k in r))
        with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,keys);w.writeheader();w.writerows(rs)
    for job in p['jobs']:
        folder=ROOT/'completion_results'/job['id'];r=read(folder/'result.json');assert r['job']==job
        assert read(folder/'job.json')['protocol_sha256']==s.b.sha(HERE/'protocol.json')
        for fn in ['result.json','job.json','solution.json','audit.json','attempts.json','instance.json','start.json']:
            if (folder/fn).exists():sourcehash[str((folder/fn).relative_to(ROOT))]=s.b.sha(folder/fn)
        if job['experiment']!='E10':
            checkinst=inst
            if job['experiment']=='E07':checkinst=s.b.load_hammerfest_instance(apply_locks=True,neighbor_mode='paper_manual',area_increase_pct=job['area'],layout_neighbor_hops=1)
            if job['experiment']=='E09':checkinst,_=s.synthetic(job['size'],job['instance_seed'])
            if r['valid']:
                sol=s.b.load_solution(folder/'solution.json');audit=s.b.audit(checkinst,sol);assert audit['valid'],(job,audit)
                assert abs(audit['objective']-r['final_objective'])<1e-5
                if job['experiment']=='E11' and job['limit'] is not None:assert sum(sol.centers[f]!=historical.centers[f] for f in inst.functions)<=job['limit']
                if job['experiment']=='E07':
                    assert all(checkinst.floor_of[sol.centers[f]]==inst.floor_of[historical.centers[f]] for f in inst.functions)
                    if job['method']=='fixed':assert sol.centers==historical.centers
                if job['experiment']=='E08':assert not s.assign_errors(inst,sol.assignment)
                checks.append(dict(id=job['id'],valid=True,objective=audit['objective']))
            if job['experiment']=='E03':
                events=[json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
                start=s.b.load_solution(ROOT/job['start'])
                assert all(len(e['group'])==6 and len({inst.floor_of[start.centers[f]] for f in e['group']})==1 for e in events)
            if job['experiment']=='E08':
                for attempt in r['attempts']:
                    if attempt.get('added_proven_floor_cut'):assert attempt['floors'][-1]['status'] in ['Infeasible','proven_infeasible_area']
            if job['experiment']=='E07' and r['state']=='proven_infeasible':assert r['floors'][-1]['status'] in ['Infeasible','proven_infeasible_area']
        flat={**job,**{k:v for k,v in r.items() if k not in ['job','floors','attempts']}}
        if 'setting' in flat:flat['setting']=json.dumps(flat['setting'],sort_keys=True)
        records.append(flat)
    assert len(records)==272
    csvout('全部补充作业.csv',records)
    # E03 paired against already frozen formal P1 and B3, same start/seed/600s.
    abl=[]
    for r in records:
        if r['experiment']!='E03':continue
        start=Path(r['start']).stem
        for base in ['P1','B3']:
            old=read(ROOT/f"results/formal_v2/{base}_{start}_s{r['seed']}_t600/result.json")
            abl.append(dict(start=start,seed=r['seed'],baseline=base,same_floor=r['final_objective'],baseline_objective=old['final_objective'],difference=r['final_objective']-old['final_objective'],same_floor_unique_groups=r['unique_groups'],same_floor_accepted=r['accepted']))
    csvout('E03_同层消融配对.csv',abl)
    areas=[dict(area=r['area'],scope=r['method'],seed=r['seed'],state=r['state'],objective=r['final_objective'],wall_s=r['wall_s']) for r in records if r['experiment']=='E07'];csvout('E07_面积可行性.csv',areas)
    fresh=[];failure=[]
    for job in p['jobs']:
        if job['experiment']!='E08':continue
        r=read(ROOT/'completion_results'/job['id']/'result.json');causes=collections.Counter()
        for item in r['attempts']:
            status='complete_feasible' if item.get('valid') else 'upper_'+item['upper']['status'] if not item.get('assignment') else 'floor_'+item['floors'][-1]['status']
            causes[status]+=1;failure.append(dict(method=job['method'],seed=job['seed'],candidate=item['index'],failure_floor=item['floors'][-1]['floor'] if not item.get('valid') and item.get('floors') else None,status=status,proven_cut=item.get('added_proven_floor_cut',False)))
        fresh.append(dict(method=job['method'],seed=job['seed'],valid=r['valid'],objective=r['final_objective'],first_feasible_s=r['first_feasible_s'],wall_s=r['wall_s'],candidates=len(r['attempts']),cuts=r['proven_floor_cuts'],failure_counts=json.dumps(causes),
           assignment_hash=hashlib.sha256(json.dumps(read(ROOT/'completion_results'/job['id']/'solution.json')['assignment'],sort_keys=True).encode()).hexdigest() if r['valid'] else None))
    csvout('E08_从零生成.csv',fresh);csvout('E08_逐候选失败原因.csv',failure)
    scale=[]
    exact={r['instance_seed']:r for r in records if r['experiment']=='E09' and r['method']=='exact'}
    for r in records:
        if r['experiment']!='E09':continue
        ref=exact[r['instance_seed']];opt=ref['status']=='Optimal' and ref['gap'] is not None and abs(ref['gap'])<1e-8
        if opt:assert r['final_objective']>=ref['final_objective']-1e-5
        scale.append(dict(size=r['size'],instance_seed=r['instance_seed'],method=r['method'],objective=r['final_objective'],reference_objective=ref['final_objective'],reference_bound=ref['bound'],reference_proved=opt,
           difference_pct=(r['final_objective']-ref['final_objective'])/ref['final_objective']*100,optimality_gap_pct=(r['final_objective']-ref['final_objective'])/ref['final_objective']*100 if opt else None,
           wall_s=r['wall_s'],valid=r['valid']))
    csvout('E09_规模与参考界限.csv',scale)
    oracle=[]
    for ref in exact.values():
        if ref['size']!=6:continue
        toy,warm=s.synthetic(6,ref['instance_seed']);best=float('inf');count=0
        # Every injective center map admits single-node area allocation here.
        for left in itertools.permutations(toy.locations_on_floor(1),3):
            if left[0]!=warm.centers[1]:continue
            for right in itertools.permutations(toy.locations_on_floor(2),3):
                cc=dict(zip(toy.functions,left+right));value=sum(float(toy.proximity_matrix[f-1,g-1])*float(toy.distance[cc[f]-1,cc[g]-1]) for f in toy.functions for g in toy.functions if f<g)
                best=min(best,value);count+=1
        assert ref['final_objective']>=best-1e-6
        if ref['status']=='Optimal' and ref['gap']==0:assert abs(ref['final_objective']-best)<1e-6
        oracle.append(dict(instance_seed=ref['instance_seed'],enumerated_maps=count,enumerated_optimum=best,milp_objective=ref['final_objective'],milp_status=ref['status']))
    csvout('E09_六科室穷举独立核对.csv',oracle)
    # Stress: strict paired universe, retained failed tasks, fixed selection and priors.
    stress=[]
    for job in p['jobs']:
        if job['experiment']!='E10':continue
        folder=ROOT/'completion_results'/job['id']
        for rule in ['distance','linear']:
            for seed in range(73001,73011):
                f=folder/f'{rule}_{seed}.json';r=read(f);sourcehash[str(f.relative_to(ROOT))]=s.b.sha(f)
                assert r['selection_sha256']==p['selection_sha256'] and r['layout']==job['layout'] and r['setting']==job['setting_id']
                assert r['capacity_audit'] and r['route_rule_violations']==0
                assert r['completed_tasks']+r['failed_tasks']==r['generated_tasks']
                stress.append(r)
    assert len(stress)==400
    layouts=read(ROOT/'operation_results/selection.json')['test_layouts'];settings=sorted({r['setting'] for r in stress});rules=['distance','linear'];eps=['completion_rate_pct','average_wait_min','emergency_p95_total_min','delivery_on_time_all_generated_pct','average_travel_time_min','p95_wait_min']
    for setting in settings:
        for seed in range(73001,73011):
            rr=[r for r in stress if r['setting']==setting and r['seed']==seed]
            assert len(rr)==len(layouts)*2 and len({r['task_sha256'] for r in rr})==1
    assert len({json.dumps(r['external_ports'],sort_keys=True) for r in stress})==1
    csvout('E10_全部400次仿真.csv',stress)
    summary=[];paired=[];rng=np.random.default_rng(83029)
    for setting in settings:
        for rule in rules:
            for name in layouts:
                rr=sorted([r for r in stress if r['setting']==setting and r['rule']==rule and r['layout']==name],key=lambda r:r['seed'])
                base=sorted([r for r in stress if r['setting']==setting and r['rule']==rule and r['layout']=='M0'],key=lambda r:r['seed'])
                control=sorted([r for r in stress if r['setting']=='control' and r['rule']==rule and r['layout']==name],key=lambda r:r['seed'])
                summary.append(dict(setting=setting,rule=rule,layout=name,runs=10,failed_tasks=sum(r['failed_tasks'] for r in rr),**{ep:mean([r[ep] for r in rr if r[ep] is not None]) for ep in eps}))
                for contrast,reference in [('vs_M0_same_stress',base),('vs_own_control',control)]:
                    for ep in eps:
                        deltas=np.array([x[ep]-y[ep] for x,y in zip(rr,reference) if x[ep] is not None and y[ep] is not None])
                        if len(deltas):
                            boot=deltas[rng.integers(0,len(deltas),(10000,len(deltas)))].mean(axis=1);lo,hi=np.quantile(boot,[.025,.975])
                            paired.append(dict(setting=setting,rule=rule,layout=name,contrast=contrast,metric=ep,n_pairs=len(deltas),mean_difference=float(deltas.mean()),ci_low=float(lo),ci_high=float(hi)))
    csvout('E10_压力汇总.csv',summary);csvout('E10_压力配对差.csv',paired)
    moves=[dict(cap='unlimited' if r['limit'] is None else r['limit'],seed=r['seed'],objective=r['final_objective'],changed_centers=r['changed_centers'],wall_s=r['wall_s'],valid=r['valid']) for r in records if r['experiment']=='E11'];csvout('E11_调整数量约束.csv',moves)
    report=dict(complete=True,counts=p['counts'],audited_spatial_solutions=len(checks),stress_runs=400,stress_failed_tasks=sum(r['failed_tasks'] for r in stress),all_capacity_and_permissions_valid=True,
       E03_mean_difference={base:mean([r['difference'] for r in abl if r['baseline']==base]) for base in ['P1','B3']},
       E07_states={f'{method}_{area}':dict(collections.Counter(r['state'] for r in areas if r['scope']==method and r['area']==area)) for method in ['fixed','free'] for area in [0,4,6,7,8,10,12]},
       E08={method:dict(runs=10,feasible=sum(r['valid'] for r in fresh if r['method']==method),mean_candidates=mean([r['candidates'] for r in fresh if r['method']==method]),cuts=sum(r['cuts'] for r in fresh if r['method']==method)) for method in ['single','multiple','diagnostic']},
       E09_proved=sum(r['status']=='Optimal' and r['gap'] is not None and abs(r['gap'])<1e-8 for r in exact.values()),
       E11={str(cap):dict(mean_objective=mean([r['objective'] for r in moves if str(r['cap'])==str(cap)]),actual_moves=[r['changed_centers'] for r in moves if str(r['cap'])==str(cap)]) for cap in [0,4,8,12,16,'unlimited']},
       protocol_sha256=s.b.sha(HERE/'protocol.json'),result_hashes=sourcehash,analysis_source_sha256=s.b.sha(__file__))
    s.b.save(out/'补充实验完整性核验.json',report)
    print(json.dumps({k:v for k,v in report.items() if k!='result_hashes'},ensure_ascii=False,indent=2))
    if a.figures:figures(out,abl,areas,fresh,scale,summary,moves)

def figures(out,abl,areas,fresh,scale,stress,moves):
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import fontManager,FontProperties
    fp=Path('/Applications/Microsoft Word.app/Contents/Resources/DFonts/msyh.ttc');assert fp.exists();fontManager.addfont(str(fp));fontManager.addfont(str(fp.with_name('msyhbd.ttc')))
    plt.rcParams.update({'font.family':FontProperties(fname=str(fp)).get_name(),'font.size':10,'svg.fonttype':'path','pdf.fonttype':42,'axes.unicode_minus':False,'axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'})
    colors={'B1':'#315b79','B2':'#b0894d','B3':'#548d91','P1':'#a26784','exact':'#45515a'}
    def save(fig,name,note):
        fig.text(.09,.035,note,fontsize=8,color='#53636c');fig.subplots_adjust(bottom=.18,top=.86,left=.23 if name=='F08_面积可行性' else .1,right=.96,wspace=.35)
        for ext in ['svg','pdf','png']:fig.savefig(out/f'{name}.{ext}',dpi=220)
        plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(10.6,4.6))
    for ax,base in zip(axes,['P1','B3']):
        rr=sorted([r for r in abl if r['baseline']==base],key=lambda r:(r['start'],r['seed']))
        ax.axhline(0,color='#87949b',lw=1);ax.scatter(range(12),[r['difference'] for r in rr],color='#315b79');ax.set_xticks([1,4,7,10],['起点0','起点1','起点2','起点3']);ax.set_title('同层选组 − '+base);ax.set_ylabel('空间目标差（负值较好）')
    fig.suptitle('E03：同规模选组的同层消融');save(fig,'F07_同层消融','每起点3个搜索种子、600秒；同层组固定6个可移动科室。比较包括选组可选范围的改变。')
    fig,ax=plt.subplots(figsize=(9.5,5.8));states={'feasible':('#548d91','可行'),'proven_infeasible':('#b0894d','不可行'),'unknown_time_limit':('#ccd3d7','未知')};grid=[0,4,6,7,8,10,12]
    for y,(scope,seed) in enumerate([(m,z) for m in ['fixed','free'] for z in [301,302,303]]):
        for x,area in enumerate(grid):
            r=next(r for r in areas if r['scope']==scope and r['seed']==seed and r['area']==area);color,label=states[r['state']]
            ax.add_patch(plt.Rectangle((x-.48,y-.48),.96,.96,facecolor=color,edgecolor='white'));ax.text(x,y,label,ha='center',va='center',color='white' if r['state']=='feasible' else '#273746',fontsize=10)
    ax.set_xlim(-.5,6.5);ax.set_ylim(5.5,-.5);ax.set_xticks(range(7),[str(x)+'%' for x in grid]);ax.set_yticks(range(6),[('固定中心' if m=='fixed' else '释放中心')+f' · {z}' for m in ['fixed','free'] for z in [301,302,303]]);ax.set_xlabel('容量面积放宽');fig.suptitle('E07：固定楼层条件下的面积可行性')
    fig.subplots_adjust(left=.22);save(fig,'F08_面积可行性','每格一次600秒限时尝试；0/4%可由楼层面积必要条件排除。“未知”不是不可行证明。')
    fig,axes=plt.subplots(1,2,figsize=(10.6,4.8));methods=['single','multiple','diagnostic'];labels=['单次分配','多候选','诊断反馈']
    axes[0].bar(range(3),[sum(r['valid'] for r in fresh if r['method']==m) for m in methods],color=['#315b79','#548d91','#b0894d']);axes[0].set_ylim(0,10.7);
    for x,m in enumerate(methods):axes[0].text(x,sum(r['valid'] for r in fresh if r['method']==m)+.22,str(sum(r['valid'] for r in fresh if r['method']==m))+'/10',ha='center')
    axes[0].set_ylabel('获得完整可行布局的运行数 / 10');axes[0].set_xticks(range(3),labels)
    for x,m in enumerate(methods):
        vals=[r['wall_s'] for r in fresh if r['method']==m];axes[1].scatter(np.linspace(x-.12,x+.12,len(vals)),vals,color='#315b79',alpha=.7)
    axes[1].set_xticks(range(3),labels);axes[1].set_ylabel('实际总时间（秒）');axes[1].set_ylim(bottom=0);fig.suptitle('E08：不导入历史楼层分配的布局生成')
    save(fig,'F09_从零生成','三组各10次、总预算600秒；多候选最多5个。仅经独立楼层不可行证明时加入诊断排除约束。')
    fig,axes=plt.subplots(1,3,figsize=(12,4.9),sharey=True)
    for ax,size in zip(axes,[6,10,14]):
        for x,m in enumerate(['B1','B2','B3','P1']):
            vals=[r['difference_pct'] for r in scale if r['size']==size and r['method']==m];ax.scatter(np.linspace(x-.17,x+.17,len(vals)),vals,color=colors[m],s=22)
        ax.set_xticks(range(4),['B1','B2','B3','P1']);ax.set_title(f'{size}科室 / 10实例');ax.axhline(0,color='#89959b',lw=.7)
    axes[0].set_ylabel('相对参考可行解的目标差（%）');fig.suptitle('E09：合成小实例的求解质量')
    save(fig,'F10_小实例参考比较','四方法60秒，完整固定楼层MILP参考120秒；是否已证明最优见配套表，未证优不得称最优差距。')
    fig,axes=plt.subplots(1,2,figsize=(11.4,5),sharey=True);settings=['control','demand_150','capacity_70','speed_80','combined'];labs=['对照','需求×1.5','容量×0.7','速度×0.8','组合压力']
    raw_stress=list(csv.DictReader((out/'E10_全部400次仿真.csv').open(encoding='utf-8-sig')));plot_ci=[];rng=np.random.default_rng(90129)
    lcol={'M0':'#737f87','L2':'#b0894d','B1_other':'#315b79','B2_start0':'#548d91'}
    for ax,rule in zip(axes,['distance','linear']):
        for name in ['M0','L2','B1_other','B2_start0']:
            vals=[next(r['delivery_on_time_all_generated_pct'] for r in stress if r['layout']==name and r['rule']==rule and r['setting']==sc) for sc in settings]
            low=[];high=[]
            for sc,value in zip(settings,vals):
                sample=np.array([float(r['delivery_on_time_all_generated_pct']) for r in raw_stress if r['layout']==name and r['rule']==rule and r['setting']==sc]);boot=sample[rng.integers(0,10,(10000,10))].mean(axis=1);lo,hi=np.quantile(boot,[.025,.975]);low.append(value-lo);high.append(hi-value);plot_ci.append(dict(layout=name,rule=rule,setting=sc,mean=value,ci_low=float(lo),ci_high=float(hi)))
            offset={'M0':-.21,'L2':-.07,'B1_other':.07,'B2_start0':.21}[name];ax.errorbar(np.arange(5)+offset,vals,yerr=[low,high],fmt={'M0':'o','L2':'s','B1_other':'D','B2_start0':'^'}[name],markersize=5,elinewidth=1,capsize=2,color=lcol[name],label=name)
        ax.set_xticks(range(5),labs,rotation=20);ax.set_ylabel('全生成配送任务准时率（%）');ax.set_title('距离路径' if rule=='distance' else '线性负载路径');ax.grid(axis='y',alpha=.18)
    axes[0].set_ylim(30,100)
    with (out/'E10_配送均值区间_绘图.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,plot_ci[0]);writer.writeheader();writer.writerows(plot_ci)
    axes[0].legend(frameon=False,fontsize=9);fig.suptitle('E10：固定布局在新压力下的服务表现')
    save(fig,'F11_新压力配送表现','每条件10个新种子；线为均值的逐项95%重抽区间。训练先验与布局冻结；失败与完成率见配套表。')
    fig,axes=plt.subplots(1,2,figsize=(10.6,4.8));caps=[0,4,8,12,16,'unlimited']
    for x,cap in enumerate(caps):
        rr=[r for r in moves if str(r['cap'])==str(cap)];ys=[r['objective'] for r in rr]
        axes[0].scatter([x-.09,x,x+.09],ys,color='#315b79',s=26);axes[0].plot([x-.2,x+.2],[np.median(ys)]*2,color='#b0894d',lw=2)
        axes[1].scatter([x-.09,x,x+.09],[r['changed_centers'] for r in rr],color='#548d91',s=26)
    for ax in axes:ax.set_xticks(range(6),['0','4','8','12','16','不限制']);ax.set_xlabel('允许改变的科室中心数上限')
    axes[0].set_ylabel('空间目标（越低越好）');axes[1].set_ylabel('实际改变的中心数');axes[1].set_ylim(bottom=0);fig.suptitle('E11：空间收益与调整数量的取舍')
    save(fig,'F12_调整数量约束','每档3个搜索种子、B3统一600秒；横线为中位数。限时启发式结果不保证单调，中心数不是改造费用。')

if __name__=='__main__':main()
