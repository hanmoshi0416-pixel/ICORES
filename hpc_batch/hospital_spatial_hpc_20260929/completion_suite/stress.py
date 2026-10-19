"""E10 frozen layouts under new stress mechanisms; no reselection/retraining."""
from pathlib import Path
import sys,time,platform
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'operations'))
import run as op
from engine import Engine


def run(job,out):
    out.mkdir(parents=True,exist_ok=True);parent=op.check_protocol();selection=op.read(op.OUT/'selection.json')
    assert job['layout'] in selection['test_layouts']
    alloc=op.read(op.OUT/'allocations'/f"{job['layout']}.json");prior=op.read(op.OUT/'priors'/f"{job['layout']}.json")['prior']
    setting=job['setting'];records=[]
    for rule in ['distance','linear']:
        for seed in range(73001,73011):
            fs=op.ScenarioGenerator(op.DATA['scenarios']).generate('baseline',seed,setting['demand'])
            for f in fs:f.speed_units_per_min*=setting['speed']
            task_sha=op.taskhash(fs);net=op.network(alloc)
            for edge in net.edges.values():edge.capacity_per_min*=setting['capacity']
            e=Engine(net,rule,prior,seed,alpha=1);begun=time.monotonic();o=e.run(fs);wall=time.monotonic()-begun
            done=[z for z in o['flows'] if z['status']=='completed'];failed=[z for z in o['flows'] if z['status']!='completed']
            waits=[z['waiting_time'] for z in done];em=[z['completion_time']-z['requested_start'] for z in done if z['flow_type']=='emergency_patient']
            movement=[sum(t['t1']-t['t0'] for t in z['segments']) for z in done]
            for z,travel in zip(done,movement):assert abs(z['completion_time']-z['requested_start']-z['service_time']-z['waiting_time']-travel)<1e-5
            metrics=o['metrics'].copy()
            metrics.update(average_wait_min=float(np.mean(waits)) if waits else None,p95_wait_min=float(np.quantile(waits,.95)) if waits else None,
               emergency_average_total_min=float(np.mean(em)) if em else None,emergency_p95_total_min=float(np.quantile(em,.95)) if em else None,
               average_travel_time_min=float(np.mean(movement)) if movement else None)
            r=dict(layout=job['layout'],setting=job['setting_id'],rule=rule,seed=seed,task_sha256=task_sha,selection_sha256=op.sha(op.OUT/'selection.json'),
               generated_tasks=len(fs),completed_tasks=len(done),failed_tasks=len(failed),wall_s=wall,hostname=platform.node(),
               capacity_audit=all(z['max_load']<=z['capacity']+1e-6 for z in o['edge_stats']),external_ports=net.external_port_signature(),**metrics)
            assert r['capacity_audit'] and r['route_rule_violations']==0
            op.save(out/f'{rule}_{seed}.json',r);records.append(r)
            if failed:op.save(out/f'{rule}_{seed}_failures.json',[dict(id=z['id'],type=z['flow_type'],reason=z['failure_reason']) for z in failed])
    result=dict(job=job,runs=len(records),failed_tasks=sum(r['failed_tasks'] for r in records),all_capacity_valid=all(r['capacity_audit'] for r in records))
    op.save(out/'result.json',result);return result
