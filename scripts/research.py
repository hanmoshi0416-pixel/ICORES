#!/usr/bin/env python3
"""Reproducible experiment entrypoint. See docs/operation_guide.md."""
from __future__ import annotations
import argparse,copy,csv,gc,hashlib,itertools,json,os,platform,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'.mplconfig'))
import numpy as np
from mf_hflp.io import load_simulation_data,load_hammerfest_instance,load_solution,centers_to_allocation,allocation_to_centers
from mf_hflp.flow_data import FlowMatrices
from mf_hflp.multinetwork import build_multinetwork,NetworkArtifacts
from mf_hflp.research_protocol import internal_load_matrices,common_network,graph_signature
from mf_hflp.solver import SolverOptions,MultiFlowOptions,solve_m2
from mf_hflp.evaluator import evaluate_layout,solution_from_centers
from mf_hflp.allocation_polisher import audit_polished_allocation,polish_fixed_center_allocation
from mf_hflp.sim.network import HospitalNetwork
from mf_hflp.sim.scenarios import ScenarioGenerator
from mf_hflp.sim.event_simulation import EventSimulationEngine
from mf_hflp.sim.simulation import SimulationEngine
from mf_hflp.simulation_adapter import edge_utilization_metrics
R=ROOT/'results';T=ROOT/'tables';LOG=ROOT/'logs'
for p in (R,T,LOG):p.mkdir(exist_ok=True)

def save(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8');tmp.replace(path)
def read(path):return json.loads(Path(path).read_text())
def csvout(name,rows):
    rows=list(rows)
    if not rows:return
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with (T/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fields);w.writeheader();w.writerows(rows)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def announce(s):print(time.strftime('%H:%M:%S'),s,flush=True)
def network(alloc):
    d=load_simulation_data()
    return HospitalNetwork(d['layout'],d['distance'],alloc,d['dataset_info'].get('functions',{}),
        float(d['dataset_info'].get('footprint',{}).get('elevator_wait_units',2)),
        float(d['dataset_info'].get('footprint',{}).get('elevator_per_floor_units',1)),external_port_reference_allocation=d['alloc_1'])
def instance():return load_hammerfest_instance(apply_locks=True,neighbor_mode='paper_manual',area_increase_pct=8.,layout_neighbor_hops=1)
def prepared():return instance(),FlowMatrices.load(R/'frozen/flows.npz'),NetworkArtifacts.load(R/'frozen/network')
def prepare():
    import psutil,importlib.metadata
    env=dict(python=sys.version,platform=platform.platform(),machine=platform.machine(),cpu_logical=psutil.cpu_count(),ram_gb=psutil.virtual_memory().total/2**30,
        packages={p:importlib.metadata.version(p) for p in ('gurobipy','highspy','numpy','pandas','matplotlib','pulp','scipy')},gurobi_license='user-key activation rejected ERROR 203; bundled restricted license tested only for small models')
    save(ROOT/'manifests/environment.json',env)
    d=load_simulation_data();inst=instance()
    art=build_multinetwork(exposure_window_min=1440.);n=network(d['alloc_1'])
    art.metadata.update(graph_sha256=graph_signature(n),capacity_semantics='daily throughput proxy; occupancy duration and temporal peaks not represented',external_ports=n.external_port_signature())
    art.save(R/'frozen/network')
    fm=internal_load_matrices(d['scenarios'],'baseline',range(1,11));fm.save(R/'frozen/flows.npz')
    rows=[]
    for q in (10,25,50,100):
        f=fm.filtered_top_q(q)
        for k,v in f.audit['top_q_filter']['by_flow'].items():rows.append(dict(q=q,flow_class=k,total_daily_load=fm.totals()[k],**v))
    csvout('od_coverage.csv',rows)
    save(R/'frozen/config.json',dict(train_seeds=list(range(1,11)),test_seeds=list(range(101,121)),scenarios=[s['id'] for s in d['scenarios']['scenarios']],q=10,rho=10,beta=0,window_min=1440,threads=2,mip_gap=.01,neighbor=inst.neighborhood_metadata,objective='internal load-unit distance plus total-load hinge; not infection risk',engine='chronological_edge_arrival_v1',proxy_note='Four-class routing aggregates heterogeneous task policies. External legs excluded; fixed-port task simulation includes them.'))
    snap={str(p.relative_to(ROOT)):sha(p) for folder in ('src','data','config','scripts') for p in sorted((ROOT/folder).rglob('*')) if p.is_file() and '__pycache__' not in str(p) and p.suffix!='.pyc'}
    save(ROOT/'manifests/frozen_inputs_and_code.json',snap)
    rows=[]
    for name in ('M0_historical_warm_start','M2_historical_reference'):
        sol=load_solution(ROOT/f'data/imported/{name}.json');audit=audit_polished_allocation(sol,inst);ev=evaluate_layout(sol,flow_matrices=fm,artifacts=art,inst=inst,exposure_window_min=1440)
        save(R/f'imports/{name}_audit.json',audit)
        rows.append(dict(layout=name,valid=audit['valid'],violations=audit['violation_count'],efficiency=ev['weighted_efficiency'],hinge=ev['exposure_hinge'],source_status=sol.status,source_gap=sol.mip_gap))
    csvout('import_audit.csv',rows)
    csvout('network_edges.csv',[dict(id=k,**{a:b for a,b in v.items() if a!='id'}) for k,v in art.edges.items()])
    save(R/'frozen/network_checks.json',dict(nodes=len(n.nodes),edges=len(n.edges),graph_sha256=graph_signature(n),artifact_edge_set_equal={tuple(sorted((v['a'],v['b']))) for v in art.edges.values()}==set(n.edges),policy_distance_difference={k:int(np.count_nonzero(abs(art.distances[k]-art.distances['P'])>1e-8)) for k in art.distances}))
    announce('Prepared frozen protocol and imported-layout audits')

def solve_record(name,inst,fm,art,*,rho=10,backend='highs',budget=60,warm=None,strengthen=True,locks=True):
    path=R/f'solutions/{name}.json'
    if path.exists():
        old=load_solution(path)
        if old.metadata.get('requested_budget') != budget or old.metadata.get('rho') != rho:
            raise RuntimeError(f'{name}: existing result has different configuration; archive results before rerunning')
        return old
    announce(f'Solving {name} backend={backend} budget={budget}s')
    opts=SolverOptions(backend=backend,time_limit_s=budget,threads=2,mip_gap=.01,apply_locks=locks,log_path=str(LOG/f'{name}.log'),seed=7,strengthen=strengthen,
        warm_start_centers=warm.centers if warm else {},warm_start_placements=warm.placements if warm else {},warm_start_fractions=warm.fractions if warm else {})
    start=time.time()
    try:
        sol=solve_m2(inst,functions=inst.functions,locations=inst.locations,flow_matrices=fm,artifacts=art,options=opts,
            multiflow=MultiFlowOptions(rho=rho,exposure_window_min=1440),model_name=name,use_exposure=rho>0)
        sol.metadata.update(total_wall_seconds=time.time()-start,experiment_protocol='2026-09-25-v1',strengthen=strengthen,requested_budget=budget,seed=7)
        save(path,sol.to_dict());announce(f'{name}: {sol.status}; incumbent={sol.has_solution}; gap={sol.mip_gap}')
        return sol
    except Exception as e:
        save(R/f'errors/{name}.json',dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc(),wall_seconds=time.time()-start))
        announce(f'{name}: ERROR {type(e).__name__}: {e}')
        return None
    finally:gc.collect()

def small_instance(n,locs):
    inst=instance();inst.functions=list(range(1,n+1));inst.locations=locs;inst.floors=[1];inst.n_functions=n;inst.n_locations=len(locs)
    inst.area_function={f:1 for f in inst.functions};inst.area_location={i:1 for i in locs};inst.floor_of={i:1 for i in locs}
    inst.max_centers={i:1 for i in locs};inst.max_funcs_per_node={i:1 for i in locs};inst.max_spread={f:1 for f in inst.functions};inst.neighbors={i:[] for i in locs};inst.locks={};inst.delta=1.;inst.gamma=.1
    return inst

def synthetic_flows(n,seed):
    rng=np.random.default_rng(seed);m={}
    for k in ('P','S','M','W'):
        x=np.zeros((57,57));a=rng.integers(0,100,(n,n)).astype(float);a=np.triu(a,1);x[:n,:n]=a+a.T;m[k]=x
    return FlowMatrices(m,{},dict(kind='synthetic technical benchmark',seed=seed,unit='load-unit trips/day'))

def small():
    _,_,art=prepared();common=common_network(art);rows=[];enumrows=[]
    for n,locs in [(2,[1,20,29,40]),(3,[1,20,29,40,59]),(4,[1,20,29,40,59,83])]:
        inst=small_instance(n,locs);fm=synthetic_flows(n,100+n)
        for label,net,rho in [('A',common,0),('B',art,0),('C',common,10),('D',art,10)]:
            name=f'small_n{n}_{label}'
            sol=solve_record(name,inst,fm,net,rho=rho,backend='gurobi',budget=30,locks=False)
            vals=[]
            for centers in itertools.permutations(locs,n):
                ss=solution_from_centers(dict(zip(inst.functions,centers)),inst=inst)
                ev=evaluate_layout(ss,flow_matrices=fm,artifacts=net,inst=inst,exposure_window_min=1440)
                val=ev['weighted_efficiency']+rho*ev['exposure_hinge'];vals.append(val)
                enumrows.append(dict(instance=n,config=label,centers=json.dumps(centers),objective=val))
            best=min(vals);error=abs(sol.objective-best) if sol and sol.has_solution else None
            rows.append(dict(name=name,n_functions=n,n_locations=len(locs),enumerated=len(vals),enumerated_best=best,mip_objective=sol.objective if sol else None,absolute_error=error,passed=error is not None and error<1e-5,status=sol.status if sol else 'ERROR'))
    csvout('enumeration_all_assignments.csv',enumrows);csvout('small_correctness.csv',rows)
    if not all(r['passed'] for r in rows):raise RuntimeError('Enumeration verification failed; see tables/small_correctness.csv')
    # Three distinct technical scales. Feasible domain and seeds identical within each block.
    bench=[]
    for n,m,budget in [(4,6,20),(6,9,30),(8,12,45)]:
        locs=[1,8,20,29,35,40,49,59,66,72,83,88][:m];inst=small_instance(n,locs);fm=synthetic_flows(n,200+n)
        for label,net,rho in [('A',common,0),('B',art,0),('C',common,10),('D',art,10)]:
            sol=solve_record(f'bench_n{n}_{label}',inst,fm,net,rho=rho,budget=budget,locks=False)
            if sol and sol.has_solution:
                ev=evaluate_layout(sol,flow_matrices=fm,artifacts=art,inst=inst,exposure_window_min=1440)
                bench.append(dict(name=sol.model_name,n=n,config=label,runtime=sol.runtime_s,status=sol.status,gap=sol.mip_gap,objective=sol.objective,efficiency=ev['weighted_efficiency'],hinge=ev['exposure_hinge'],bound=sol.metadata['backend_details']['best_bound']))
    csvout('mechanism_ablation.csv',bench)
    inst=small_instance(6,[1,8,20,29,35,40,49,59,66]);fm=synthetic_flows(6,206)
    for q in (10,25,50,100):solve_record(f'q{q}',inst,fm.filtered_top_q(q),art,rho=10,budget=30,locks=False)
    for rho in (0,1,10,100):solve_record(f'rho{rho}',inst,fm,art,rho=rho,budget=30,locks=False)
    for strong in (False,True):solve_record(f'strength_{int(strong)}',inst,fm,art,rho=0,budget=30,locks=False,strengthen=strong)
    # Synthetic stressed daily-throughput proxy, disclosed separately from calibrated hospital data.
    stress=copy.deepcopy(art)
    for edge in stress.edges.values():edge['capacity']*=.02
    stress.save(R/'frozen/stress_network')
    for rho in (0,1,10,100):solve_record(f'stress_rho{rho}',inst,fm,stress,rho=rho,budget=30,locks=False)
    announce('Small verification and technical sensitivity benchmarks complete')

def full(budget):
    inst,fm,art=prepared();warm=load_solution(ROOT/'data/imported/M0_historical_warm_start.json')
    if not audit_polished_allocation(warm,inst)['valid']:raise RuntimeError('Imported warm start fails full constraint audit')
    common=common_network(art);f=fm.filtered_top_q(10)
    for label,net,rho in [('A',common,0),('B',art,0),('C',common,10),('D',art,10)]:
        sol=solve_record(f'full_{label}',inst,f,net,rho=rho,budget=budget,warm=warm)
        if sol and sol.has_solution:
            audit=audit_polished_allocation(sol,inst);save(R/f'audits/full_{label}.json',audit)
            if not audit['valid']:raise RuntimeError(f'full_{label}: exported feasibility check failed')
    announce('Full-size equal-budget experiments complete (status and gaps retained)')

def polish():
    inst,_,_=prepared();sources=[ROOT/'data/imported/M0_historical_warm_start.json',ROOT/'data/imported/M2_historical_reference.json']+list((R/'solutions').glob('full_*.json'))+list((R/'solutions').glob('local_*.json'))
    rows=[]
    for p in sources:
        sol=load_solution(p)
        if not sol.has_solution:continue
        target=R/f'polished/{p.stem}.json'
        if target.exists():pol=load_solution(target);audit=read(R/f'polished/{p.stem}_audit.json')
        else:
            result=polish_fixed_center_allocation(sol,inst,time_limit=40,threads=2);pol=result.solution;audit=result.audit
            save(target,pol.to_dict());save(R/f'polished/{p.stem}_audit.json',audit)
        rows.append(dict(name=p.stem,before=sum(map(len,sol.placements.values())),after=sum(map(len,pol.placements.values())),center_changes=sum(sol.centers[f]!=pol.centers[f] for f in sol.centers),valid=audit['valid']))
    csvout('polishing.csv',rows)

def simulation_layouts():
    d=load_simulation_data();inst=instance();layouts={'as_built':d['alloc_1']}
    for name,path in [('historical_M0',ROOT/'data/imported/M0_historical_warm_start.json'),('historical_M2',ROOT/'data/imported/M2_historical_reference.json')]+[(f'{prefix}_{k}',R/f'solutions/{prefix}_{k}.json') for prefix in ('full','local') for k in 'ABCD']:
        if not path.exists():continue
        sol=load_solution(path)
        if not sol.has_solution:continue
        if not audit_polished_allocation(sol,inst)['valid']:raise RuntimeError(f'{name} not feasible')
        alloc=centers_to_allocation(sol,base_allocation=d['alloc_1'],location_to_floor=inst.floor_of)
        assert allocation_to_centers(alloc)==sol.centers
        layouts[name]=alloc
    for name,alloc in layouts.items():save(R/f'layouts/{name}.json',alloc)
    return layouts

def simulations():
    d=load_simulation_data();layouts=simulation_layouts();gen=ScenarioGenerator(d['scenarios']);base_sig=graph_signature(network(d['alloc_1']),physical_only=True);rows=[]; cache={}
    configs=[(s['id'],seed,1.,1.,False,'event') for s in d['scenarios']['scenarios'] for seed in range(101,121)]
    configs += [('baseline',seed,ds,cap,False,'event') for ds,cap in [(.8,1.),(1.2,1.),(1.,.8),(1.,1.2)] for seed in range(101,111)]
    configs += [('baseline',seed,1.,1.,True,'event') for seed in range(101,111)]
    configs += [('baseline',seed,1.,1.,False,'legacy') for seed in range(101,111)]
    for name,alloc in layouts.items():
        announce(f'Simulation {name}: {len(configs)} runs')
        for sid,seed,ds,cap,closed,engine in configs:
            runid=f'{name}__{sid}__s{seed}__d{ds}__c{cap}__closed{int(closed)}__{engine}'
            path=R/f'runs/{runid}.json'
            if path.exists():row=read(path);rows.append(row);continue
            n=network(alloc);assert graph_signature(n,physical_only=True)==base_sig
            assert n.external_port_signature()==network(d["alloc_1"]).external_port_signature()
            for edge in n.edges.values():
                edge.capacity_per_min*=cap
                if closed and edge.elevator=='E1' and edge.category=='elevator':edge.allowed_policies=frozenset()
            flows=gen.generate(sid,seed,ds)
            tasksha=hashlib.sha256(json.dumps([f.to_dict() for f in flows],sort_keys=True).encode()).hexdigest()
            cache_key=hashlib.sha256(json.dumps(dict(departments=n.department_nodes,graph=graph_signature(n),tasks=tasksha,engine=engine),sort_keys=True).encode()).hexdigest()
            if cache_key in cache:
                original=cache[cache_key];row={**original,'run_id':runid,'layout':name,'execution':'reused_identical_state','source_run_id':original['run_id'],'elapsed_s':0.}
                save(path,row);rows.append(row)
                trace_source=R/f"runs/{original['run_id']}_trace.json.gz"
                if trace_source.exists():
                    import shutil
                    shutil.copy2(trace_source,R/f'runs/{runid}_trace.json.gz')
                continue
            started=time.time();sim=(EventSimulationEngine if engine=='event' else SimulationEngine)(n);report=sim.run(flows)
            row=dict(run_id=runid,layout=name,scenario=sid,seed=seed,demand_scale=ds,capacity_scale=cap,elevator_E1_closed=closed,engine=engine,task_sha256=tasksha,network_sha256=graph_signature(n),elapsed_s=time.time()-started,execution='executed',simulation_state_sha256=cache_key,**report['metrics'],**edge_utilization_metrics(report))
            save(path,row);rows.append(row);cache[cache_key]=row
            if sid=='baseline' and seed==101 and ds==cap==1 and not closed:
                import gzip
                with gzip.open(R/f'runs/{runid}_trace.json.gz','wt',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False)
        csvout('simulation_runs.csv',rows)
    csvout('simulation_runs.csv',rows);announce(f'Saved {len(rows)} logical configuration records (execution/alias explicitly recorded)')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('stage',choices=['prepare','small','full','polish','simulate','all']);ap.add_argument('--budget',type=int,default=120);args=ap.parse_args()
    if args.stage in ('prepare','all'):prepare()
    if args.stage in ('small','all'):small()
    if args.stage in ('full','all'):full(args.budget)
    if args.stage in ('polish','all'):polish()
    if args.stage in ('simulate','all'):simulations()
if __name__=='__main__':main()
