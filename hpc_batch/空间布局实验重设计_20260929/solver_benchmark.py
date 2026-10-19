"""Budgeted fixed-floor spatial benchmark. Development implementation, not SOTA.

Shared restricted MILP for all methods, with exact residual capacities and
fixed-outside pair costs. No calls to the operational simulation or test set.
"""
from pathlib import Path
import argparse, copy, hashlib, json, math, os, platform, random, sys, time
import resource
import numpy as np
import pulp
import highspy

ROOT=Path(__file__).resolve().parent
PROJECT=Path(os.environ.get('HOSPITAL_PROJECT_ROOT',ROOT.parent))
sys.path.insert(0,str(PROJECT/'论文可复现实验/src'))
from mf_hflp.io import load_hammerfest_instance, load_solution
from mf_hflp.allocation_polisher import audit_polished_allocation

def save(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False));tmp.replace(p)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def instance():return load_hammerfest_instance(apply_locks=True,neighbor_mode='paper_manual',area_increase_pct=8.,layout_neighbor_hops=1)
def objective(inst,s):
    return sum(inst.prox(f,g)*inst.dist(s.centers[f],s.centers[g]) for f in inst.functions for g in inst.functions if f<g)
def audit(inst,s):
    a=audit_polished_allocation(s,inst);errors=list(a['violations'])
    counts={i:0 for i in inst.locations}
    for f in inst.functions:
        i=s.centers[f];counts[i]+=1;e=inst.floor_of[i]
        if inst.locked_to_floor(f) not in (None,e):errors.append(f'floor lock {f}')
        if e in inst.forbidden_floors(f):errors.append(f'forbidden floor {f}')
        if inst.center_locked_to(f) not in (None,i):errors.append(f'center lock {f}')
        if len(s.placements[f])!=len(set(s.placements[f])):errors.append(f'duplicate placement {f}')
    for i,v in counts.items():
        if v>inst.max_centers[i]:errors.append(f'center capacity {i}')
    for f,g in inst.same_floor_pairs():
        if inst.floor_of[s.centers[f]]!=inst.floor_of[s.centers[g]]:errors.append(f'same floor {f} {g}')
    for (f,i),v in s.fractions.items():
        if i not in s.placements[f] and abs(v)>1e-8:errors.append(f'stale fraction {f} {i}')
    return dict(valid=not errors,violations=errors,objective=objective(inst,s))

def build(inst,warm,group):
    group=sorted(set(group));outside=sorted(set(inst.functions)-set(group))
    allowed={f:inst.locations_on_floor(inst.floor_of[warm.centers[f]]) for f in group}
    locations=sorted(set(i for a in allowed.values() for i in a))
    m=pulp.LpProblem('fixed_floor_group',pulp.LpMinimize)
    keys=[(f,i) for f in group for i in allowed[f]]
    x={k:pulp.LpVariable('x_%s_%s'%k,cat='Binary') for k in keys}
    w={k:pulp.LpVariable('w_%s_%s'%k,cat='Binary') for k in keys}
    t={k:pulp.LpVariable('t_%s_%s'%k,0,1) for k in keys}
    pairs=[(f,g) for f in group for g in group if f<g and inst.prox(f,g)!=0]
    y={(f,i,g,j):pulp.LpVariable(f'y_{f}_{i}_{g}_{j}',0,1) for f,g in pairs for i in allowed[f] for j in allowed[g]}
    fixed=sum(inst.prox(f,g)*inst.dist(warm.centers[f],warm.centers[g]) for f in outside for g in outside if f<g)
    m+=pulp.lpSum(inst.prox(f,g)*inst.dist(i,j)*v for (f,i,g,j),v in y.items())+pulp.lpSum(sum(inst.prox(f,g)*inst.dist(i,warm.centers[g]) for g in outside)*x[f,i] for f,i in keys)
    for f in group:
        a=allowed[f]
        m+=pulp.lpSum(x[f,i] for i in a)==1
        m+=pulp.lpSum(inst.area_location[i]*t[f,i] for i in a)>=inst.area_function[f]
        m+=pulp.lpSum(w[f,i] for i in a)<=inst.max_spread[f]
        for i in a:
            m+=x[f,i]<=w[f,i]
            # Reverse adjacency matches audit: location i must neighbor selected center j.
            m+=w[f,i]<=pulp.lpSum(x[f,j] for j in a if i==j or i in inst.neighbors.get(j,[]))
            m+=t[f,i]<=w[f,i]
            m+=t[f,i]>=inst.delta*w[f,i]
            m+=t[f,i]>=min(1.,inst.gamma*inst.area_function[f]/inst.area_location[i])*x[f,i]
        if inst.window_required(f):m+=pulp.lpSum(w[f,i] for i in a if inst.is_window_location(i))>=1
        locked=inst.center_locked_to(f)
        if locked is not None:m+=x[f,locked]==1
        for i in inst.covers_required(f):m+=w[f,i]==1
    for i in locations:
        fs=[f for f in group if i in allowed[f]]
        m+=pulp.lpSum(t[f,i] for f in fs)<=1-sum(warm.fractions.get((f,i),0.) for f in outside)
        m+=pulp.lpSum(w[f,i] for f in fs)<=inst.max_funcs_per_node[i]-sum(i in warm.placements[f] for f in outside)
        m+=pulp.lpSum(x[f,i] for f in fs)<=inst.max_centers[i]-sum(warm.centers[f]==i for f in outside)
    for f,g in pairs:
        for i in allowed[f]:m+=pulp.lpSum(y[f,i,g,j] for j in allowed[g])==x[f,i]
        for j in allowed[g]:m+=pulp.lpSum(y[f,i,g,j] for i in allowed[f])==x[g,j]
    initial={}
    for (f,i),v in x.items():initial[v.name]=float(warm.centers[f]==i)
    for (f,i),v in w.items():initial[v.name]=float(i in warm.placements[f])
    for (f,i),v in t.items():initial[v.name]=float(warm.fractions.get((f,i),0.))
    for (f,i,g,j),v in y.items():initial[v.name]=float(warm.centers[f]==i and warm.centers[g]==j)
    for v in m.variables():v.varValue=initial[v.name]
    # Check the entire warm start algebraically before any optimizer is called.
    assert m.valid(1e-3), 'restricted MILP excludes verified warm start'
    assert abs(pulp.value(m.objective)+fixed-objective(inst,warm))<1e-5
    return m,x,w,t,initial,fixed

def solve_group(inst,warm,group,deadline,seed,threads,log):
    begun=time.monotonic();m,x,w,t,initial,fixed=build(inst,warm,group)
    rec=dict(group=sorted(group),variables=len(m.variables()),constraints=len(m.constraints),build_s=time.monotonic()-begun,
             accepted=False,objective_before=objective(inst,warm),status='budget_before_solver')
    remaining=deadline-time.monotonic()
    if remaining<=.02:return warm,rec
    class WarmSolver(pulp.HiGHS):
        def callSolver(self,lp):
            available=deadline-time.monotonic()
            lp.solverModel.setOptionValue('time_limit',max(.001,available))
            lp.solverModel.setSolution(len(lp.variables()),np.array([v.index for v in lp.variables()],dtype=np.int32),np.array([initial[v.name] for v in lp.variables()],dtype=np.float64))
            super().callSolver(lp)
    highspy.Highs.resetGlobalScheduler(True)
    with Path(log).open('a') as stream:stream.write('\nGROUP '+json.dumps(sorted(group))+'\n')
    solver=WarmSolver(msg=False,timeLimit=remaining,threads=threads,gapRel=.01,random_seed=seed,log_file=str(log),output_flag=True,log_to_console=False)
    m.solve(solver)
    h=m.solverModel;info=h.getInfo();rec.update(status=h.modelStatusToString(h.getModelStatus()),solve_s=h.getRunTime(),
       bound=float(info.mip_dual_bound)+fixed if math.isfinite(info.mip_dual_bound) else None,
       subproblem_gap=float(info.mip_gap) if math.isfinite(info.mip_gap) else None)
    if not h.getSolution().value_valid or not m.valid(1e-4):
        rec['incumbent_valid']=False;return warm,rec
    candidate=copy.deepcopy(warm)
    for f in group:
        chosen=[i for (ff,i),v in x.items() if ff==f and v.value()>.5]
        if len(chosen)!=1:rec['incumbent_valid']=False;return warm,rec
        candidate.centers[f]=chosen[0]
        candidate.placements[f]=[i for (ff,i),v in w.items() if ff==f and v.value()>.5]
    candidate.fractions={k:v for k,v in candidate.fractions.items() if k[0] not in group}
    candidate.fractions.update({k:float(v.value()) for k,v in t.items() if k[1] in candidate.placements[k[0]]})
    checked=audit(inst,candidate);rec['audit']=checked;rec['incumbent_valid']=checked['valid']
    if checked['valid']:
        assert abs(pulp.value(m.objective)+fixed-checked['objective'])<1e-3
        rec['objective_after']=checked['objective']
        if checked['objective']<rec['objective_before']-1e-7:
            rec['accepted']=True;candidate.objective=checked['objective'];return candidate,rec
    return warm,rec

def choose_group(inst,s,method,rng,iteration,size):
    if method in ('B1','B2'):
        floor=[5,4,3,2,1][iteration%5]
        return [f for f in inst.functions if inst.floor_of[s.centers[f]]==floor]
    available=[f for f in inst.functions if inst.center_locked_to(f) is None]
    if method=='B3':return sorted(rng.sample(available,min(size,len(available))))
    scored=[(inst.prox(f,g)*inst.dist(s.centers[f],s.centers[g]),f,g) for f in available for g in available if f<g and inst.prox(f,g)>0]
    scored.sort(reverse=True)
    # Cycle through high-contribution anchors; seeded sampling inside top 20.
    _,f,g=scored[rng.randrange(min(20,len(scored)))];group=[f,g]
    while len(group)<size:
        scores=[]
        for h in available:
            if h in group:continue
            contribution=sum(inst.prox(h,k)*inst.dist(s.centers[h],s.centers[k]) for k in group)
            scores.append((contribution,rng.random(),h))
        group.append(max(scores)[2])
    return sorted(group)

def run(args):
    out=Path(args.output)
    if (out/'result.json').exists():raise FileExistsError('Refuse to overwrite completed result')
    out.mkdir(parents=True,exist_ok=True)
    inst=instance();source=Path(args.start);s=load_solution(source);initial=audit(inst,s)
    assert initial['valid'],initial
    start_centers=dict(s.centers);started=time.monotonic();deadline=started+args.budget;events=[]
    rng=random.Random(args.seed);iteration=0
    save(out/'protocol.json',dict(method=args.method,seed=args.seed,budget_s=args.budget,threads=args.threads,group_size=args.group_size,
       start=str(source),start_sha256=sha(source),code_sha256=sha(__file__),solver=highspy.Highs().version(),python=sys.version,
       platform=platform.platform(),hostname=platform.node(),purpose=args.phase,area_increase_pct=8,
       timing='after common input load and initial audit; includes per-method model build, solve and candidate audit',
       fixed_floor_assignment=True,subproblem_gap_is_not_global=True,iteration_cap=None,version='development_v2_time_budget'))
    last_snapshot=started
    while time.monotonic()<deadline-.05:
        if args.method=='B1' and iteration>=5:break
        group=choose_group(inst,s,args.method,rng,iteration,args.group_size)
        remaining=deadline-time.monotonic()
        call_budget=remaining/(5-iteration) if args.method=='B1' else min(30.,remaining)
        before=objective(inst,s)
        s,event=solve_group(inst,s,group,min(deadline,time.monotonic()+call_budget),args.seed,args.threads,out/'solver.log')
        event.update(iteration=iteration,elapsed_s=time.monotonic()-started,incumbent=objective(inst,s));events.append(event)
        assert event['incumbent']<=before+1e-7
        with (out/'events.jsonl').open('a') as stream:stream.write(json.dumps(event,ensure_ascii=False)+'\n')
        if time.monotonic()-last_snapshot>5:
            save(out/'events.json',events);last_snapshot=time.monotonic()
        iteration+=1
        if event['accepted']:save(out/'checkpoint.json',s.to_dict())
    wall=time.monotonic()-started;s.objective=objective(inst,s);s.runtime_s=wall;s.model_name=args.method;s.status='Feasible';s.mip_gap=None
    s.metadata=dict(benchmark='spatial_v2_development',start_sha256=sha(source),method=args.method,seed=args.seed)
    final=audit(inst,s);assert final['valid'],final
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=='darwin' else 1024)
    result=dict(method=args.method,seed=args.seed,budget_s=args.budget,wall_s=wall,initial_objective=initial['objective'],final_objective=s.objective,
        improvement_pct=(initial['objective']-s.objective)/initial['objective']*100,changed_centers=sum(s.centers[f]!=i for f,i in start_centers.items()),
        iterations=iteration,accepted=sum(e['accepted'] for e in events),peak_rss_mb=rss,valid=final['valid'],phase=args.phase)
    save(out/'events.json',events);save(out/'solution.json',s.to_dict());save(out/'audit.json',final);save(out/'result.json',result)
    print(json.dumps(result,ensure_ascii=False),flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--method',choices=['B1','B2','B3','P1'],required=True)
    ap.add_argument('--start',default=str(PROJECT/'论文可复现实验/data/imported/M0_historical_warm_start.json'))
    ap.add_argument('--budget',type=float,default=180);ap.add_argument('--seed',type=int,default=101)
    ap.add_argument('--threads',type=int,default=2);ap.add_argument('--group-size',type=int,default=6)
    ap.add_argument('--phase',default='development');ap.add_argument('--output',required=True)
    run(ap.parse_args())
