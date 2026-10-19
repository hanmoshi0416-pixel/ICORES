"""Read saved results and recompute descriptive comparisons; never call a solver."""
from pathlib import Path
import json, csv, hashlib, sys
import pandas as pd

OUT = Path(__file__).resolve().parent
P = OUT.parent
sys.path.insert(0, str(P/'论文可复现实验/src'))
from mf_hflp.io import load_hammerfest_instance

sources = {}
def read(rel):
    p = P/rel
    sources[str(rel)] = hashlib.sha256(p.read_bytes()).hexdigest()
    return json.loads(p.read_text())
def frame(rel):
    p = P/rel
    sources[str(rel)] = hashlib.sha256(p.read_bytes()).hexdigest()
    return pd.read_csv(p)
def savecsv(name, rows):
    pd.DataFrame(rows).to_csv(OUT/name, index=False, encoding='utf-8-sig')

inst = load_hammerfest_instance(apply_locks=True, neighbor_mode='paper_manual', area_increase_pct=8., layout_neighbor_hops=1)
base = read('论文可复现实验/data/imported/M0_historical_warm_start.json')
def centers(s): return {int(k):int(v) for k,v in s['centers'].items()}
def objective(c):
    return sum(inst.prox(f,g)*inst.dist(c[f],c[g]) for f in sorted(c) for g in sorted(c) if f<g)
bc = centers(base); bobj = objective(bc)
assert bobj == 13670
settings = [('L1历史起点',None,None)]
for order in ['5-4-3-2-1','1-2-3-4-5','3-1-5-2-4']:
    settings.append((order+'（每层10秒）','博士标准审阅与重构/实验/空间顺序/'+order,10))
settings.append(('L2主方案（每层30秒）','论文重构与三维展示/实验/空间可行方案',30))
rows=[]
for name,folder,limit in settings:
    s=base if folder is None else read(folder+'/solution.json')
    c=centers(s); obj=objective(c)
    assert abs(obj-s['objective'])<1e-7
    stages=[] if folder is None else read(folder+'/stages.json')
    rows.append(dict(方案=name,单层时限秒=limit,完整空间目标=obj,较L1改善百分比=(bobj-obj)/bobj*100,
                     中心变化数=sum(c[f]!=bc[f] for f in bc),楼层归属变化数=sum(inst.floor_of[c[f]]!=inst.floor_of[bc[f]] for f in bc),
                     本轮子问题运行时间合计秒=sum(x['runtime_s'] for x in stages) if stages else None,
                     中心映射哈希=hashlib.sha256(json.dumps(c,sort_keys=True).encode()).hexdigest(),
                     空间分配哈希=hashlib.sha256(json.dumps({k:s[k] for k in ['centers','placements','fractions']},sort_keys=True).encode()).hexdigest(),
                     原始文件='论文可复现实验/data/imported/M0_historical_warm_start.json' if folder is None else folder+'/solution.json'))
savecsv('已有空间方案比较.csv', rows)

pairs=frame('硕士论文按修改建议修订_20260928/图表/空间目标_全部科室对.csv')
assert len(pairs)==1596 and abs(pairs.before.sum()-13670)<1e-7 and abs(pairs.after.sum()-13107)<1e-7
pair_summary=dict(科室对数=len(pairs),改善科室对数=int((pairs.change<0).sum()),变差科室对数=int((pairs.change>0).sum()),
                  未变科室对数=int((pairs.change==0).sum()),改善贡献=float(pairs.loc[pairs.change<0,'change'].sum()),
                  变差贡献=float(pairs.loc[pairs.change>0,'change'].sum()),净变化=float(pairs.change.sum()))
savecsv('已有空间目标分解.csv',[pair_summary])

d=frame('博士标准审阅与重构/实验/all_runs.csv')
b=d[d.phase=='bridge'].copy()
assert len(b)==200 and not b.duplicated(['layout','rule','scenario','seed']).any()
assert set(b.dt)=={.25} and set(b.completion_rate_pct)=={100.}
key=['rule','scenario','seed']
m=b[b.layout=='M0'].merge(b[b.layout=='refined'],on=key,suffixes=('_L1','_L2'),validate='one_to_one')
assert len(m)==100 and (m.task_sha256_L1==m.task_sha256_L2).all()
metrics=['average_distance','average_travel_time_min','average_wait_min','emergency_average_total_min','delivery_on_time_all_generated_pct','clean_dirty_edge_minute_conflicts']
out=[];scrows=[]
for rule,grp in m.groupby('rule'):
    assert len(grp)==50
    for metric in metrics:
        a=grp[metric+'_L1'];c=grp[metric+'_L2'];delta=c-a
        out.append(dict(rule=rule,metric=metric,scenario_count=5,paired_seeds_per_scenario=10,
                        L1_mean=a.mean(),L2_mean=c.mean(),difference_L2_minus_L1=delta.mean(),
                        aggregation='five fixed scenarios equally weighted; descriptive, no new significance claim'))
        for scenario,sg in grp.groupby('scenario'):
            scrows.append(dict(rule=rule,scenario=scenario,metric=metric,n=10,
                               L1_mean=sg[metric+'_L1'].mean(),L2_mean=sg[metric+'_L2'].mean(),
                               difference=(sg[metric+'_L2']-sg[metric+'_L1']).mean()))
savecsv('已有布局运行表现_五情景等权.csv',out)
savecsv('已有布局运行表现_分情景.csv',scrows)
area=frame('硕士论文按修改建议修订_20260928/图表/面积敏感性.csv')
assert len(area)==14
summary={'scope':'saved-result reanalysis only; no optimization or simulation started',
         'sources_sha256':sources,'spatial_comparisons':rows,'pair_decomposition':pair_summary,
         'bridge_rows':200,'matched_pairs':100,'task_hash_match':True,'area_settings':area[['layout','pct','valid']].to_dict('records'),
         'limitations':['same building and historical floor assignment','single run per existing order setting',
                       'different time limits prevent method comparison between 10-second and 30-second solutions',
                       'historical solver runtime is excluded from refinement timing; not from-scratch runtime',
                       'means across five fixed scenarios are descriptive; not clinical or population estimates',
                       'feasibility uses saved audits; not rerun in this script']}
(OUT/'已有数据复核.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'spatial':rows,'pair_summary':pair_summary,'bridge':out},ensure_ascii=False,indent=2))
