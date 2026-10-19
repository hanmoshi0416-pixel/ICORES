"""Frozen protocol helpers, separate from historical E1--E8 scripts."""
import copy, hashlib, json
import numpy as np
from .constants import FLOW_CLASSES,FLOW_TYPE_TO_CLASS
from .flow_data import FlowMatrices
from .sim.scenarios import ScenarioGenerator

def graph_signature(network, *, physical_only=False):
    from .sim.network import EXTERNAL_PORT_NAMES
    rows=[(*sorted((e.a,e.b)),e.distance,e.capacity_per_min,e.category,sorted(e.allowed_policies)) for _,e in sorted(network.edges.items())
          if not physical_only or e.category!='port' or e.a.rsplit(':',1)[-1] in EXTERNAL_PORT_NAMES or e.b.rsplit(':',1)[-1] in EXTERNAL_PORT_NAMES]
    return hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()

def common_network(artifacts):
    out=copy.deepcopy(artifacts)
    out.distances={k:artifacts.distances['P'].copy() for k in FLOW_CLASSES}
    out.paths={f'{k}:{i}:{j}':artifacts.path_edges('P',i,j)[:] for k in FLOW_CLASSES for i in range(1,89) for j in range(1,89)}
    out.subnet_edges={k:artifacts.subnet_edges['P'][:] for k in FLOW_CLASSES}
    out.metadata['policy_ablation']='all classes use public paths and public distances'
    return out

def internal_load_matrices(config,scenario_id,seeds):
    """Mean daily internal, adjacent-leg load units. Never bridge external stops.
    Non-D stops include external ports and internal service ports; their legs are
    evaluated in simulation, outside this deliberately restricted objective.
    """
    generator=ScenarioGenerator(config)
    matrices={k:np.zeros((57,57)) for k in FLOW_CLASSES}
    rows=[]
    for seed in seeds:
        flows=generator.generate(scenario_id,seed,1.)
        counts=dict(included_legs=0,external_legs=0,self_legs=0,load_units=0.)
        for flow in flows:
            key=FLOW_TYPE_TO_CLASS[flow.flow_type]
            for a,b in zip(flow.stops,flow.stops[1:]):
                if not (a.startswith('D') and a[1:].isdigit() and b.startswith('D') and b[1:].isdigit()):
                    counts['external_legs']+=1;continue
                i,j=int(a[1:])-1,int(b[1:])-1
                if i==j: counts['self_legs']+=1;continue
                matrices[key][i,j]+=flow.load_units
                matrices[key][j,i]+=flow.load_units
                counts['included_legs']+=1;counts['load_units']+=flow.load_units
        rows.append(dict(seed=seed,generated_flows=len(flows),**counts))
    matrices={k:v/len(seeds) for k,v in matrices.items()}
    return FlowMatrices(matrices,{'per_seed':rows},{'scenario':scenario_id,'seeds':list(seeds),'unit':'load-unit trips/day','non_D_legs':'excluded from layout objective, including internal service ports; all retained in simulation','time_window_min':1440})
