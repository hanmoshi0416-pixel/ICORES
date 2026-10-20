"""Small enumeration oracle and hospital warm-start algebra checks."""
from pathlib import Path
import copy,itertools,json,time
import numpy as np
import solver_benchmark as b
from mf_hflp.types import LayoutSolution

out=b.ROOT/'validation';out.mkdir(exist_ok=True)
inst=b.instance();s=b.load_solution(b.PROJECT/'论文可复现实验/data/imported/M0_historical_warm_start.json')
assert b.audit(inst,s)['valid']
for group in [[f for f in inst.functions if inst.floor_of[s.centers[f]]==e] for e in range(1,6)]+[[1,4,11,28,48,57]]:
    b.build(inst,s,group)
tiny=copy.deepcopy(inst);tiny.functions=[1,2,3];tiny.locations=[1,2,3];tiny.floors=[1]
tiny.floor_of={1:1,2:1,3:1};tiny.locks={};tiny.neighbors={i:[] for i in tiny.locations}
tiny.area_function={f:6 for f in tiny.functions};tiny.area_location={i:10 for i in tiny.locations}
tiny.max_centers={i:1 for i in tiny.locations};tiny.max_funcs_per_node={i:1 for i in tiny.locations};tiny.max_spread={f:1 for f in tiny.functions}
tiny.distance=np.array([[0,2,9],[2,0,6],[9,6,0]])
tiny.proximity_matrix=np.array([[0,7,1],[7,0,3],[1,3,0]])
def candidate(perm):
    c=dict(zip(tiny.functions,perm))
    return LayoutSolution('tiny','Feasible',None,0,None,c,{f:[i] for f,i in c.items()},{(f,i):.6 for f,i in c.items()},{f:1 for f in c})
warm=candidate([3,1,2]);checks=[]
for group in [[1,2,3],[1,2],[1,3]]:
    feasible=[candidate(p) for p in itertools.permutations(tiny.locations) if all(p[f-1]==warm.centers[f] for f in tiny.functions if f not in group)]
    exact=min(b.objective(tiny,z) for z in feasible)
    got,event=b.solve_group(tiny,warm,group,time.monotonic()+10,7,2,out/('tiny_'+'_'.join(map(str,group))+'.log'))
    assert b.objective(tiny,got)==exact,(event,exact)
    checks.append({'group':group,'enumerated_optimum':exact,'solver_result':b.objective(tiny,got),'status':event['status']})
broken=copy.deepcopy(warm);broken.centers[2]=broken.centers[1]
assert not b.audit(tiny,broken)['valid']
unchanged,event=b.solve_group(tiny,warm,[1,2,3],time.monotonic()-1,7,2,out/'expired.log')
assert unchanged is warm and event['status']=='budget_before_solver'
b.save(out/'checks.json',{'hospital_warm_start_models':6,'small_enumeration_cases':checks,'invalid_layout_rejected':True,'expired_budget_preserves_incumbent':True,'source_sha256':b.sha(b.__file__)})
print(json.dumps(checks,ensure_ascii=False))
