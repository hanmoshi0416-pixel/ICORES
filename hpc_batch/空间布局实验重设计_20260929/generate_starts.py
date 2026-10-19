"""Common start generator: random objective, fixed floors, mandatory center change.
Separate from all benchmark methods and independent of operational evaluation.
"""
import copy,json,random,time
from pathlib import Path
import pulp,highspy
import solver_benchmark as b

inst=b.instance();source=b.PROJECT/'论文可复现实验/data/imported/M0_historical_warm_start.json'
base=b.load_solution(source);out=b.ROOT/'common_starts';out.mkdir(exist_ok=True)
def signature(s):return tuple(sorted(s.centers.items()))
seen={signature(base)};b.save(out/'start0.json',base.to_dict());records=[]
for index,seed in enumerate([7101,7102,7103],1):
    rng=random.Random(seed);success=False;attempts=[]
    for attempt in range(6):
        floor=[1,2,3][(index+attempt-1)%3]
        group=[f for f in inst.functions if inst.floor_of[base.centers[f]]==floor]
        begun=time.monotonic();m,x,w,t,initial,fixed=b.build(inst,base,group)
        m+=pulp.lpSum(x[f,base.centers[f]] for f in group)<=len(group)-1
        m.setObjective(pulp.lpSum(rng.uniform(-1,1)*v for v in x.values()))
        highspy.Highs.resetGlobalScheduler(True)
        m.solve(pulp.HiGHS(msg=False,timeLimit=20,threads=2,random_seed=seed+attempt,gapRel=.01,log_file=str(out/f'start{index}_attempt{attempt}.log')))
        event=dict(attempt=attempt,floor=floor,status=m.solverModel.modelStatusToString(m.solverModel.getModelStatus()),wall_s=time.monotonic()-begun)
        attempts.append(event)
        if not m.solverModel.getSolution().value_valid or not m.valid(1e-4):continue
        s=copy.deepcopy(base)
        for f in group:
            centers=[i for (ff,i),v in x.items() if ff==f and v.value()>.5]
            if len(centers)!=1:raise AssertionError('fractional or missing center')
            s.centers[f]=centers[0];s.placements[f]=[i for (ff,i),v in w.items() if ff==f and v.value()>.5]
        s.fractions={k:v for k,v in s.fractions.items() if k[0] not in group}
        s.fractions.update({k:float(v.value()) for k,v in t.items() if k[1] in s.placements[k[0]]})
        a=b.audit(inst,s);event['audit']=a
        if a['valid'] and signature(s) not in seen:
            seen.add(signature(s));s.model_name='common_random_cost_start';s.objective=a['objective'];s.status='Feasible';s.mip_gap=None
            s.metadata=dict(source_sha256=b.sha(source),seed=seed,attempt=attempt,method='random center-cost MILP with mandatory change; no operational data',fixed_floor=True)
            b.save(out/f'start{index}.json',s.to_dict());records.append(dict(start=index,seed=seed,objective=s.objective,attempts=attempts))
            b.save(out/'generation.json',records);print(json.dumps(records[-1],ensure_ascii=False),flush=True);success=True;break
    if not success:raise RuntimeError(f'No distinct valid start {index}; do not fabricate four starts')
assert len(seen)==4
