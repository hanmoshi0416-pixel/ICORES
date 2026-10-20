"""Read-only E10 failure diagnosis: reconstruct fixed paths, no event simulation."""
from pathlib import Path
import sys,json,csv,collections
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT.parent/'spatial_experiment_redesign_20260929/all_supplementary_experiments'
sys.path.insert(0,str(ROOT/'operations'))
import run as op
from engine import Engine
p=op.read(ROOT/'completion_suite/protocol.json');rows=[]
for job in p['jobs']:
 if job['experiment']!='E10':continue
 folder=ROOT/'completion_results'/job['id'];alloc=op.read(op.OUT/'allocations'/f"{job['layout']}.json");prior=op.read(op.OUT/'priors'/f"{job['layout']}.json")['prior'];setting=job['setting']
 for rule in ['distance','linear']:
  for seed in range(73001,73011):
   failfile=folder/f'{rule}_{seed}_failures.json';saved=op.read(folder/f'{rule}_{seed}.json')
   failed=op.read(failfile) if failfile.exists() else [];assert len(failed)==saved['failed_tasks']
   if not failed:continue
   fs=op.ScenarioGenerator(op.DATA['scenarios']).generate('baseline',seed,setting['demand'])
   for f in fs:f.speed_units_per_min*=setting['speed']
   assert op.taskhash(fs)==saved['task_sha256'];byid={f.id:f for f in fs};net=op.network(alloc)
   for edge in net.edges.values():edge.capacity_per_min*=setting['capacity']
   e=Engine(net,rule,prior,seed);e.cache={}
   for z in failed:
    flow=byid[z['id']];too_small=[];free=flow.start_time;no_route=False
    for k,(a,b) in enumerate(zip(flow.stops,flow.stops[1:])):
     route=e.route(flow,net.resolve_stop(a),net.resolve_stop(b))
     if route is None:no_route=True;break
     for u,v in zip(route.nodes,route.nodes[1:]):
      edge=net.edge_between(u,v);free+=e._travel_duration(edge.category,edge.distance,flow.speed_units_per_min)
      if flow.load_units>edge.capacity_per_min+1e-9:too_small.append(dict(edge=edge.key,capacity=edge.capacity_per_min,load=flow.load_units))
     free+=flow.dwell_after_stop[k+1]
    kind='unroutable' if no_route else 'planned_path_individual_capacity_infeasible' if too_small else 'no_queue_finish_exceeds_horizon' if free>e.max_time else 'queue_or_service_delayed_past_horizon'
    rows.append(dict(layout=job['layout'],setting=job['setting_id'],rule=rule,seed=seed,id=flow.id,type=flow.flow_type,logged_reason=z['reason'],diagnostic=kind,
                     planned_oversized_edges=len(too_small),no_queue_finish_min=free,example_oversized_edge=json.dumps(too_small[:1])))
assert len(rows)==14025
with (OUT/'E10_failed_task_diagnostics.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)
c=collections.Counter((r['setting'],r['rule'],r['diagnostic']) for r in rows);summary=[dict(setting=sc,rule=rule,diagnostic=d,count=n) for (sc,rule,d),n in sorted(c.items())]
with (OUT/'E10_failure_reason_classes.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,summary[0]);w.writeheader();w.writerows(summary)
op.save(OUT/'E10_failure_diagnostic_review.json',dict(failed_tasks=len(rows),counts=dict(collections.Counter(r['diagnostic'] for r in rows)),all_failure_files_count_matched=True,task_generation_hashes_matched=True,
 note='Reconstructs fixed planned routes without event replay. Oversized-edge flag proves planned path cannot carry that task, not the exact chronological edge of failure. No claim that all policy-permitted alternate paths are infeasible.',source_sha256=op.sha(__file__)))
print(json.dumps(collections.Counter(r['diagnostic'] for r in rows)))
