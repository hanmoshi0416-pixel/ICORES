#!/usr/bin/env python3
from research import *
import gzip
import pandas as pd
checks=[]
def check(name,ok,detail):
 checks.append(dict(check=name,passed=bool(ok),detail=detail))
 if not ok:print('FAIL',name,detail)
inst,fm,art=prepared()
check('finite_nonnegative_OD',all(np.isfinite(v).all() and (v>=0).all() for v in fm.matrices.values()),fm.totals())
maxerr=0.;violations=0
for k in 'PSMW':
 for i in range(1,89):
  for j in range(1,89):
   edges=art.path_edges(k,i,j)
   maxerr=max(maxerr,abs(sum(art.edges[e]['distance'] for e in edges)-art.distance(k,i,j)))
   violations+=sum(art.metadata['flow_policy'][k] not in art.edges[e]['allowed_policies'] for e in edges)
check('all_30976_distance_path_pairs',maxerr<1e-7,dict(max_error=maxerr,policy_violations=violations))
check('all_paths_obey_permissions',violations==0,violations)
correct=pd.read_csv(T/'small_correctness.csv');check('12_enumeration_matches',len(correct)==12 and correct.passed.all(),dict(n=len(correct),max_error=float(correct.absolute_error.max())))
errs=[]
for prefix in ['full','local']:
 for k in 'ABCD':
  p=R/f'solutions/{prefix}_{k}.json'
  if not p.exists():errs.append(str(p)+' missing');continue
  s=load_solution(p)
  if not s.has_solution:errs.append(p.stem+' no incumbent');continue
  au=audit_polished_allocation(s,inst)
  if not au['valid']:errs+=au['violations']
  if any(sum(i==j for i in s.centers.values())>inst.max_centers[j] for j in inst.locations):errs.append(p.stem+' center count')
  a=common_network(art) if k in 'AC' else art;flow=fm.filtered_top_q(10) if prefix=='full' else fm
  ev=evaluate_layout(s,flow_matrices=flow,artifacts=a,inst=inst,exposure_window_min=1440)
  rho=0 if k in 'AB' else 10
  if abs(ev['weighted_efficiency']+rho*ev['exposure_hinge']-s.objective)>1e-4:errs.append(p.stem+' objective mismatch')
check('eight_full_layouts_feasible_objectives_recomputed',not errs,errs)
rows=[read(p) for p in (R/'runs').glob('*.json')];df=pd.DataFrame(rows)
check('run_table_matches_json_count',len(pd.read_csv(T/'simulation_runs.csv'))==len(rows),len(rows))
check('paired_tasks_identical',df.groupby(['scenario','seed','demand_scale']).task_sha256.nunique().max()==1,'same scenario/seed/demand across layouts and engines')
check('no_route_permission_violation',(df.route_rule_violations==0).all(),int(df.route_rule_violations.max()))
trace_errors=[];trace_count=0;maxcapacity=0.;maxidentity=0.
for p in (R/'runs').glob('*__event_trace.json.gz'):
 with gzip.open(p,'rt') as f:tr=json.load(f)
 trace_count+=1
 for flow in tr['flows']:
  if flow['status']=='completed':
   travel=sum(s['t1']-s['t0'] for s in flow['segments'])
   error=abs(flow['completion_time']-flow['requested_start']-flow['waiting_time']-flow['service_time']-travel);maxidentity=max(maxidentity,error)
 capacities={tuple(sorted((e['a'],e['b']))):e['capacity'] for e in tr['edge_stats']}
 for v in tr['edge_minute_loads']:maxcapacity=max(maxcapacity,v['load']-capacities[tuple(sorted((v['a'],v['b'])))])
check('saved_event_traces_time_decomposition',trace_count>=4 and maxidentity<1e-5,dict(traces=trace_count,max_error=maxidentity))
check('saved_event_traces_capacity',maxcapacity<1e-8,dict(max_excess=maxcapacity))
# Check that cached scenarios are exact aliases, never invented observations.
bys={r['run_id']:r for r in rows};keys=['average_distance','average_wait_min','completion_rate_pct','task_sha256','simulation_state_sha256']
cacheok=all(all(r[k]==bys[r['source_run_id']][k] for k in keys) for r in rows if r.get('execution')=='reused_identical_state')
check('cached_aliases_match_executed_source',cacheok,dict(executed=sum(r.get('execution')=='executed' for r in rows),aliases=sum(r.get('execution')=='reused_identical_state' for r in rows)))
# Paired dynamic invariance after fixed-center polishing, actually rerun same tasks.
gen=ScenarioGenerator(load_simulation_data()['scenarios']);flows=gen.generate('baseline',101,1.);pr=[]
for p in (R/'polished').glob('*.json'):
 if p.stem.endswith('_audit'):continue
 source=ROOT/f'data/imported/{p.stem}.json' if (ROOT/f'data/imported/{p.stem}.json').exists() else R/f'solutions/{p.stem}.json'
 if not source.exists():continue
 before,after=load_solution(source),load_solution(p)
 allocs=[centers_to_allocation(s,location_to_floor=inst.floor_of) for s in [before,after]]
 reports=[EventSimulationEngine(network(a)).run(flows)['metrics'] for a in allocs]
 pr.append(dict(name=p.stem,centers_equal=before.centers==after.centers,metrics_equal=reports[0]==reports[1],run_count=2))
csvout('polishing_dynamic_invariance.csv',pr)
check('polishing_dynamic_invariance',len(pr)>=6 and all(r['centers_equal'] and r['metrics_equal'] for r in pr),dict(pairs=len(pr)))
area=pd.read_csv(T/'area_fixed_centers.csv');area_ok=True
for row in area.itertuples():
 if row.valid:
  ai=load_hammerfest_instance(apply_locks=True,neighbor_mode='paper_manual',area_increase_pct=row.area_increase_pct,layout_neighbor_hops=1)
  sol=load_solution(R/f'area/{row.layout}_area{row.area_increase_pct:g}.json')
  area_ok=area_ok and audit_polished_allocation(sol,ai)['valid']
check('area_sensitivity_feasible_incumbents',area_ok and len(area)==12,dict(cases=len(area),feasible=int(area.valid.sum()),scope='fixed centers only'))
index=pd.read_csv(T/'figure_index.csv');check('figures_have_files_and_sources',all((ROOT/r.file).exists() and bool(r.source) for _,r in index.iterrows()),dict(figures=len(index)))
# Audit current reproducible source and all deliverable content (no private material).
manifest={str(p.relative_to(ROOT)):sha(p) for folder in ['src','data','scripts','tests','docs','results','tables','figures'] for p in sorted((ROOT/folder).rglob('*')) if p.is_file() and '__pycache__' not in str(p) and p.suffix!='.pyc' and p.name!='verification.json'}
save(ROOT/'manifests/delivery_sha256.json',manifest)
code={str(p.relative_to(ROOT)):sha(p) for folder in ['src','scripts','data','config','tests'] for p in sorted((ROOT/folder).rglob('*')) if p.is_file() and '__pycache__' not in str(p) and p.suffix!='.pyc'}
for name in ['requirements-lock.txt','requirements.txt','pyproject.toml','run.command']:
 code[name]=sha(ROOT/name)
save(ROOT/'manifests/delivery_code_sha256.json',code)
save(R/'verification.json',dict(passed=all(c['passed'] for c in checks),checks=checks,checked_at=time.strftime('%Y-%m-%dT%H:%M:%S%z')))
print(json.dumps(dict(passed=all(c['passed'] for c in checks),checks=len(checks)),indent=2))
if not all(c['passed'] for c in checks):raise SystemExit(1)
