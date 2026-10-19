"""Frozen candidate validation and held-out operational comparison, no tuning."""
from pathlib import Path
import argparse,csv,hashlib,json,platform,sys,time
from collections import defaultdict
import numpy as np
from engine import Engine
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmark'))
from solver_benchmark import instance,audit
from mf_hflp.io import load_solution,load_simulation_data,centers_to_allocation,allocation_to_centers
from mf_hflp.sim.network import HospitalNetwork
from mf_hflp.sim.scenarios import ScenarioGenerator
OUT=ROOT/'operation_results'
DATA=load_simulation_data()
SC=[s['id'] for s in DATA['scenarios']['scenarios']]

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_text())
def save(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    temp=p.with_suffix('.tmp');temp.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False));temp.replace(p)
def network(allocation):
    info=DATA['dataset_info'].get('footprint',{})
    return HospitalNetwork(DATA['layout'],DATA['distance'],allocation,DATA['dataset_info'].get('functions',{}),
        float(info.get('elevator_wait_units',2)),float(info.get('elevator_per_floor_units',1)),
        external_port_reference_allocation=DATA['alloc_1'])
def flows(sc,seed):return ScenarioGenerator(DATA['scenarios']).generate(sc,seed,1.)
def taskhash(fs):return hashlib.sha256(json.dumps([f.to_dict() for f in fs],sort_keys=True).encode()).hexdigest()

def prepare():
    if (OUT/'protocol.json').exists():raise FileExistsError('Existing operational protocol; refuse to replace')
    jobs=list(csv.DictReader((ROOT/'benchmark/formal_jobs.csv').open()))
    assert len(jobs)==96
    items=[]
    for job in jobs:
        p=ROOT/'results/formal_v2'/job['id']
        r=read(p/'result.json');assert r['valid'];r['run_id']=job['id'];r['start']=Path(job['start']).stem
        items.append(r)
    sources=[('M0','common_starts/start0.json'),('L2','common_starts/previous_L2.json')]
    for method in ['B1','B2','B3','P1']:
        for scope in ['start0','other']:
            eligible=[r for r in items if r['method']==method and r['budget_s']==600 and
                      ((r['start']=='start0') if scope=='start0' else (r['start']!='start0'))]
            pick=min(eligible,key=lambda r:(r['final_objective'],r['run_id']))
            sources.append((method+'_'+scope,f"results/formal_v2/{pick['run_id']}/solution.json"))
    inst=instance();base=load_solution(ROOT/'common_starts/start0.json')
    candidates=[];aliases=[]
    for name,rel in sources:
        s=load_solution(ROOT/rel);checked=audit(inst,s);assert checked['valid']
        allocation=centers_to_allocation(s,base_allocation=DATA['alloc_1'],location_to_floor=inst.floor_of)
        assert allocation_to_centers(allocation)==s.centers
        ah=hashlib.sha256(json.dumps(allocation,sort_keys=True).encode()).hexdigest()
        existing=next((x for x in candidates if x['allocation_sha256']==ah),None)
        if existing:
            aliases.append(dict(alias=name,canonical=existing['id'],source=rel,allocation_sha256=ah));continue
        item=dict(id=name,source=rel,solution_sha256=sha(ROOT/rel),objective=checked['objective'],
                  changed_centers=sum(s.centers[f]!=base.centers[f] for f in inst.functions),allocation_sha256=ah)
        candidates.append(item);save(OUT/'allocations'/f'{name}.json',allocation)
    dependencies=[Path(__file__),ROOT/'operations/engine.py']
    dependencies += [p for d in ['vendor/src/mf_hflp/sim','vendor/data/simulation'] for p in (ROOT/d).rglob('*') if p.is_file() and p.suffix in ['.py','.json','.csv']]
    dependencies += [ROOT/'vendor/src/mf_hflp/io.py',ROOT/'vendor/src/mf_hflp/types.py',ROOT/'vendor/src/mf_hflp/paths.py']
    protocol=dict(version='layout_selection_v2_emergency_metric',spatial_parent_job=63076345,candidates=candidates,aliases=aliases,
        training_seeds=list(range(70001,70006)),validation_seeds=list(range(71001,71011)),test_seeds=list(range(72001,72021)),
        scenarios=SC,rules=['distance','linear'],dt=.25,alpha=1,scenario_weights='equal, fixed before validation',
        prior='Per-layout distance routes; 25 training runs; sum(slot occupancy * .25)/(1440 * concurrent capacity), averaged across runs',
        selection_rule='Select with linear validation only; S1 spatial minimum; S2 mean wait minimum among all-complete permission-valid layouts; S3 same plus mean emergency time <= M0 and mean all-generated delivery on-time >= M0. Minimize wait then moved centers then ID. M0 remains eligible. Point-estimate rule, not noninferiority proof.',
        test='Freeze union of S1/S2/S3 and M0/L2, deduplicated. Evaluate both routing rules on 20 untouched seeds per scenario; do not reselect on test.',
        endpoints=['average_wait_min','emergency_average_total_min','delivery_on_time_all_generated_pct','average_travel_time_min'],
        statistics='Paired seed blocks across five scenarios; 95% pointwise bootstrap 10000 draws; two-sided sign-flip 19999 draws; Holm correction across tested layout/rule/endpoint contrasts. Single synthetic hospital, not clinical population inference.',
        dependencies={str(p.relative_to(ROOT)):sha(p) for p in dependencies})
    save(OUT/'protocol.json',protocol)
    print(json.dumps({'candidate_count':len(candidates),'aliases':aliases,'candidates':candidates},ensure_ascii=False))

def check_protocol():
    p=read(OUT/'protocol.json')
    for rel,digest in p['dependencies'].items():assert sha(ROOT/rel)==digest,rel
    return p

def evaluate(name,rule,sc,seed,prior,phase):
    target=OUT/phase/name/f'{rule}_{sc}_{seed}.json'
    if target.exists():raise FileExistsError(target)
    alloc=read(OUT/'allocations'/f'{name}.json');fs=flows(sc,seed);th=taskhash(fs)
    e=Engine(network(alloc),rule,prior,seed,alpha=1);begun=time.monotonic();o=e.run(fs)
    elapsed=time.monotonic()-begun
    full=[];failed=[]
    for z in o['flows']:
        if z['status']!='completed':failed.append(dict(id=z['id'],status=z['status'],reason=z.get('failure_reason')));continue
        movement=sum(s['t1']-s['t0'] for s in z['segments']);total=z['completion_time']-z['requested_start']
        assert abs(total-z['service_time']-z['waiting_time']-movement)<1e-5
        full.append(dict(id=z['id'],type=z['flow_type'],movement=movement,wait=z['waiting_time'],distance=z['distance'],total=total))
    metrics=o['metrics'].copy()
    for field,key in [('wait','average_wait_min'),('movement','average_travel_time_min'),('distance','average_distance'),('total','average_total_time_min')]:
        metrics[key]=float(np.mean([z[field] for z in full])) if full else None
    em=[z['total'] for z in full if z['type']=='emergency_patient']
    metrics['emergency_average_total_min']=float(np.mean(em)) if em else None
    if em:
        assert abs(metrics['emergency_average_total_min']-o['metrics']['emergency_average_total_min'])<=.00501
    row=dict(phase=phase,layout=name,rule=rule,scenario=sc,seed=seed,dt=.25,task_sha256=th,
        wall_s=elapsed,hostname=platform.node(),generated_tasks=len(fs),failed_tasks=len(failed),emergency_completed_tasks=len(em),
        capacity_audit=all(z['max_load']<=z['capacity']+1e-6 for z in o['edge_stats']),
        external_ports=e.network.external_port_signature(),protocol_sha256=sha(OUT/'protocol.json'),**metrics)
    if phase=='test':row['selection_sha256']=sha(OUT/'selection.json')
    save(target,row)
    if failed:save(OUT/'failures'/f'{phase}_{name}_{rule}_{sc}_{seed}.json',failed)
    if sc=='baseline' and seed in [71001,72001]:save(OUT/'task_records'/f'{phase}_{name}_{rule}_{sc}_{seed}.json',full)
    assert row['capacity_audit'] and row['route_rule_violations']==0
    return row

def train_validate(index):
    p=check_protocol();name=p['candidates'][index]['id'];alloc=read(OUT/'allocations'/f'{name}.json')
    total=defaultdict(float);records=[]
    for sc in p['scenarios']:
        for seed in p['training_seeds']:
            fs=flows(sc,seed);e=Engine(network(alloc),'distance',{},seed);o=e.run(fs)
            records.append(dict(scenario=sc,seed=seed,task_sha256=taskhash(fs),completion_rate_pct=o['metrics']['completion_rate_pct']))
            for key,use in e.edge_usage.items():
                total['|'.join(key)]+=sum(v*.25 for slot,v in use.items() if 0<=slot*.25<1440)/(1440*e.network.edges[key].capacity_per_min)
    prior={k:dict(utilization=v/len(records)) for k,v in total.items()}
    save(OUT/'priors'/f'{name}.json',dict(prior=prior,records=records,protocol_sha256=sha(OUT/'protocol.json')))
    for rule in p['rules']:
        for sc in p['scenarios']:
            for seed in p['validation_seeds']:evaluate(name,rule,sc,seed,prior,'validation')
    print('Completed training and validation',name,flush=True)

def select():
    p=check_protocol();expected=len(p['candidates'])*len(p['rules'])*len(p['scenarios'])*len(p['validation_seeds'])
    allrows=[read(f) for f in (OUT/'validation').glob('*/*.json')];assert len(allrows)==expected
    assert len({(r['layout'],r['rule'],r['scenario'],r['seed']) for r in allrows})==expected
    for sc in p['scenarios']:
        for seed in p['validation_seeds']:
            paired=[r for r in allrows if r['scenario']==sc and r['seed']==seed]
            assert len(paired)==len(p['candidates'])*2
            assert len({r['task_sha256'] for r in paired})==1
            assert len({json.dumps(r['external_ports'],sort_keys=True) for r in paired})==1
    assert all(r['protocol_sha256']==sha(OUT/'protocol.json') for r in allrows)
    means={};eligible=[]
    for c in p['candidates']:
        rr=[r for r in allrows if r['layout']==c['id'] and r['rule']=='linear'];assert len(rr)==50
        means[c['id']]={key:float(np.mean([r[key] for r in rr])) for key in p['endpoints']}
        if all(r['completion_rate_pct']==100 and r['route_rule_violations']==0 and r['capacity_audit'] for r in rr):eligible.append(c['id'])
    byid={c['id']:c for c in p['candidates']};base=means['M0']
    s1=min(byid,key=lambda k:(byid[k]['objective'],k))
    key=lambda k:(means[k]['average_wait_min'],byid[k]['changed_centers'],k)
    s2=min(eligible,key=key) if eligible else None
    service=[k for k in eligible if means[k]['emergency_average_total_min']<=base['emergency_average_total_min'] and means[k]['delivery_on_time_all_generated_pct']>=base['delivery_on_time_all_generated_pct']]
    s3=min(service,key=key) if service else None
    chosen=sorted(set(k for k in [s1,s2,s3,'M0','L2'] if k is not None))
    aliases={r['alias']:r['canonical'] for r in p['aliases']};chosen=sorted(set(aliases.get(k,k) for k in chosen))
    result=dict(rules={'S1_spatial':s1,'S2_wait':s2,'S3_service':s3},test_layouts=chosen,validation_means=means,
        all_complete_eligible=eligible,service_eligible=service,protocol_sha256=sha(OUT/'protocol.json'),
        frozen_before_test=True,validation_result_hashes={str(f.relative_to(OUT)):sha(f) for f in (OUT/'validation').glob('*/*.json')})
    if (OUT/'selection.json').exists():raise FileExistsError('Selection is already frozen')
    save(OUT/'selection.json',result);print(json.dumps({k:result[k] for k in ['rules','test_layouts','service_eligible']},ensure_ascii=False))

def test(index):
    p=check_protocol();selection=read(OUT/'selection.json');name=selection['test_layouts'][index]
    prior=read(OUT/'priors'/f'{name}.json')['prior']
    for rule in p['rules']:
        for sc in p['scenarios']:
            for seed in p['test_seeds']:evaluate(name,rule,sc,seed,prior,'test')
    print('Completed held-out test',name,flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('phase',choices=['prepare','train_validate','select','test']);ap.add_argument('--index',type=int)
    a=ap.parse_args()
    if a.phase in ['prepare','select']:globals()[a.phase]()
    else:globals()[a.phase](a.index)
