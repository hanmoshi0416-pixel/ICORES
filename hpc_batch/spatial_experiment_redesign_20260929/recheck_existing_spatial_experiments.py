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
settings = [('L1 historical start point',None,None)]
for order in ['5-4-3-2-1','1-2-3-4-5','3-1-5-2-4']:
    settings.append((order+' (10 s per floor)','博士标准审阅与重构/实验/空间顺序/'+order,10))
settings.append(('L2 main scheme (30 s per floor)','论文重构与三维展示/实验/空间可行方案',30))
rows=[]
for name,folder,limit in settings:
    s=base if folder is None else read(folder+'/solution.json')
    c=centers(s); obj=objective(c)
    assert abs(obj-s['objective'])<1e-7
    stages=[] if folder is None else read(folder+'/stages.json')
    rows.append(dict(layout=name,per_floor_time_limit_s=limit,full_spatial_objective=obj,improvement_over_L1_pct=(bobj-obj)/bobj*100,
                     changed_centres=sum(c[f]!=bc[f] for f in bc),changed_floor_assignments=sum(inst.floor_of[c[f]]!=inst.floor_of[bc[f]] for f in bc),
                     subproblem_wallclock_total_s=sum(x['runtime_s'] for x in stages) if stages else None,
                     centre_map_hash=hashlib.sha256(json.dumps(c,sort_keys=True).encode()).hexdigest(),
                     space_allocation_hash=hashlib.sha256(json.dumps({k:s[k] for k in ['centers','placements','fractions']},sort_keys=True).encode()).hexdigest(),
                     source_file='论文可复现实验/data/imported/M0_historical_warm_start.json' if folder is None else folder+'/solution.json'))
savecsv('existing_layout_comparison.csv', rows)

pairs=frame('硕士论文按修改建议修订_20260928/图表/空间目标_全部科室对.csv')
assert len(pairs)==1596 and abs(pairs.before.sum()-13670)<1e-7 and abs(pairs.after.sum()-13107)<1e-7
pair_summary=dict(department_pairs=len(pairs),improved_pairs=int((pairs.change<0).sum()),worsened_pairs=int((pairs.change>0).sum()),
                  unchanged_pairs=int((pairs.change==0).sum()),improved_contribution=float(pairs.loc[pairs.change<0,'change'].sum()),
                  worsened_contribution=float(pairs.loc[pairs.change>0,'change'].sum()),net_change=float(pairs.change.sum()))
savecsv('existing_objective_decomposition.csv',[pair_summary])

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
savecsv('existing_layout_performance_equal_scenarios.csv',out)
savecsv('existing_layout_performance_by_scenario.csv',scrows)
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
(OUT/'existing_data_recheck.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'spatial':rows,'pair_summary':pair_summary,'bridge':out},ensure_ascii=False,indent=2))
