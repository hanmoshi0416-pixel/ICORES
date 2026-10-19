from types import SimpleNamespace
import numpy as np
from mf_hflp.io import centers_to_allocation,allocation_to_centers
from mf_hflp.types import LayoutSolution
from mf_hflp.sim.models import Flow,Node,Edge,RoutePlan
from mf_hflp.sim.event_simulation import EventSimulationEngine
from mf_hflp.sim.simulation import SimulationEngine

class TinyNetwork:
    def __init__(self):
        self.nodes={x:Node(x,1,'LOC',x,i,0) for i,x in enumerate('ABCD')}
        self.edges={}
        for a,b,d in [('A','B',10),('B','C',5),('D','B',1)]:
            e=Edge(a,b,d,1.,'corridor',frozenset({'public'}));self.edges[e.key]=e
    def resolve_stop(self,x):return x if x in self.nodes else None
    def edge_between(self,a,b):return self.edges[tuple(sorted((a,b)))]
    def shortest_path(self,a,b,policy):
        nodes={('A','C'):['A','B','C'],('B','C'):['B','C'],('D','C'):['D','B','C']}.get((a,b))
        return RoutePlan(nodes,sum(self.edge_between(x,y).distance for x,y in zip(nodes,nodes[1:]))) if nodes else None

def flow(i,start,stops,dwell=None):
    return Flow(i,'outpatient','test','public','normal',start,stops,dwell or [0]*len(stops),1.,1.)

def test_chronological_dispatch_prevents_future_booking():
    flows=[flow('early_task_late_edge',0,['A','C']),flow('later_task_early_edge',8,['B','C'])]
    old=SimulationEngine(TinyNetwork()).run(flows)
    engine=EventSimulationEngine(TinyNetwork());new=engine.run(flows)
    assert {r['id']:r['waiting_time'] for r in old['flows']}['later_task_early_edge']==7
    assert {r['id']:r['waiting_time'] for r in new['flows']}=={'early_task_late_edge':3.,'later_task_early_edge':0.}
    for r in new['flows']:
        travel=sum(s['t1']-s['t0'] for s in r['segments'])
        assert abs(r['completion_time']-r['requested_start']-r['waiting_time']-r['service_time']-travel)<1e-9
    assert all(v<=1 for usage in engine.edge_usage.values() for v in usage.values())
    assert new['metrics']['route_rule_violations']==0

def test_failed_runs_remain_in_denominator():
    f=flow('failure',0,['A','C']);f.flow_type='medicine';f.deadline_min=5
    result=EventSimulationEngine(TinyNetwork(),max_time=5).run([f])
    assert result['metrics']['completion_rate_pct']==0
    assert result['metrics']['delivery_on_time_all_generated_pct']==0
    assert len(result['failures'])==1

def test_explicit_center_is_preserved_after_export():
    s=LayoutSolution('test','test',None,0,None,{1:1},{1:[1,2]},{(1,1):.2,(1,2):.8},{1:1})
    alloc=centers_to_allocation(s,location_to_floor={1:1,2:1})
    assert allocation_to_centers(alloc)=={1:1}
    assert alloc['floors']['1']['locations']['L2']['D1']==.8

def test_invalid_explicit_center_rejected():
    import pytest
    with pytest.raises(ValueError):
        allocation_to_centers({'floors':{'1':{'locations':{'L1':{'D1':1}}}},'centers':{'D1':'L2'}})

def test_network_is_hash_seed_independent():
    import subprocess,sys,os
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    code="from mf_hflp.io import load_simulation_data;from mf_hflp.sim.network import HospitalNetwork;from mf_hflp.research_protocol import graph_signature;d=load_simulation_data();n=HospitalNetwork(d['layout'],d['distance'],d['alloc_1'],d['dataset_info']['functions'],external_port_reference_allocation=d['alloc_1']);print(graph_signature(n))"
    outputs=[]
    for seed in ('1','17','999'):
        env={**os.environ,'PYTHONPATH':str(root/'src'),'PYTHONHASHSEED':seed}
        outputs.append(subprocess.check_output([sys.executable,'-c',code],env=env,text=True).strip())
    assert len(set(outputs))==1

def test_building_and_external_ports_fixed_internal_services_move():
    from mf_hflp.io import load_simulation_data
    from mf_hflp.sim.network import HospitalNetwork
    from mf_hflp.research_protocol import graph_signature
    import copy
    d=load_simulation_data();a=d['alloc_1'];b=copy.deepcopy(a)
    centers=allocation_to_centers(b);f=8;old=centers[f]
    # Move a function without changing the building/port reference; this is a mapping test only.
    for floor in b['floors'].values():
        for deps in floor['locations'].values():deps.pop(f'D{f}',None)
    b['floors']['1']['locations'].setdefault('L1',{})[f'D{f}']=1
    b['centers']={f'D{f}':'L1'}
    nets=[HospitalNetwork(d['layout'],d['distance'],alloc,d['dataset_info']['functions'],external_port_reference_allocation=a) for alloc in (a,b)]
    assert graph_signature(nets[0],physical_only=True)==graph_signature(nets[1],physical_only=True)
    assert nets[0].external_port_signature()==nets[1].external_port_signature()

def test_od_extraction_does_not_bridge_external_stops(monkeypatch):
    from mf_hflp import research_protocol as rp
    f=flow('test',0,['D1','EXIT','D2','D3']);f.load_units=2
    monkeypatch.setattr(rp,'ScenarioGenerator',lambda config:SimpleNamespace(generate=lambda *args:[f]))
    out=rp.internal_load_matrices({},'baseline',[1])
    assert out.matrices['P'][0,1]==0
    assert out.matrices['P'][1,2]==2
    assert out.totals()['P']==2

def test_unavailable_incumbent_not_extracted():
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
    from research import small_instance,synthetic_flows
    from mf_hflp.solver import solve_m1,SolverOptions
    inst=small_instance(2,[1])
    sol=solve_m1(inst,functions=inst.functions,locations=inst.locations,flow_matrices=synthetic_flows(2,100),options=SolverOptions(backend='highs',threads=2,time_limit_s=5))
    assert not sol.has_solution
    assert sol.objective is None
    assert sol.status=='Infeasible'
