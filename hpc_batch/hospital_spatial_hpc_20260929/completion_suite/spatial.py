"""Additional E03/E07/E08/E09/E11 experiments; original frozen benchmark unchanged."""
from pathlib import Path
import sys,copy,time,math,random,hashlib,json,platform,resource
import numpy as np
import pulp,highspy
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmark'))
import solver_benchmark as b
from mf_hflp.types import LayoutSolution
from hammerfest.data import Instance


def finite(v):return float(v) if v is not None and math.isfinite(v) else None

def solve_model(m,deadline,seed,log,initial=None,gap=0):
    if time.monotonic()>=deadline-.01:return dict(status='budget_before_solver',has_solution=False,bound=None,gap=None)
    class Solver(pulp.HiGHS):
        def callSolver(self,lp):
            lp.solverModel.setOptionValue('time_limit',max(.001,deadline-time.monotonic()))
            if initial:
                vs=[v for v in lp.variables() if v.name in initial]
                lp.solverModel.setSolution(len(vs),np.array([v.index for v in vs],dtype=np.int32),np.array([initial[v.name] for v in vs],dtype=np.float64))
            super().callSolver(lp)
    highspy.Highs.resetGlobalScheduler(True)
    m.solve(Solver(msg=False,threads=2,timeLimit=max(.001,deadline-time.monotonic()),gapRel=gap,random_seed=seed,
                   log_file=str(log),output_flag=True,log_to_console=False))
    h=m.solverModel;info=h.getInfo()
    good=h.getSolution().value_valid and m.valid(1e-5)
    return dict(status=h.modelStatusToString(h.getModelStatus()),has_solution=bool(good),bound=finite(info.mip_dual_bound),gap=finite(info.mip_gap),solver_s=h.getRunTime())


def floor_model(inst,assignment,floor,fixed_centers=None):
    fs=[f for f in inst.functions if assignment[f]==floor];loc=inst.locations_on_floor(floor)
    m=pulp.LpProblem('floor_feasibility',pulp.LpMinimize)
    keys=[(f,i) for f in fs for i in loc]
    x={k:pulp.LpVariable('x_%s_%s'%k,cat='Binary') for k in keys}
    w={k:pulp.LpVariable('w_%s_%s'%k,cat='Binary') for k in keys}
    t={k:pulp.LpVariable('t_%s_%s'%k,0,1) for k in keys}
    # Pure feasibility: objective is intentionally not the spatial distance.
    m+=0
    for f in fs:
        m+=pulp.lpSum(x[f,i] for i in loc)==1
        m+=pulp.lpSum(inst.area_location[i]*t[f,i] for i in loc)>=inst.area_function[f]
        m+=pulp.lpSum(w[f,i] for i in loc)<=inst.max_spread[f]
        for i in loc:
            m+=x[f,i]<=w[f,i]
            m+=w[f,i]<=pulp.lpSum(x[f,j] for j in loc if i==j or i in inst.neighbors.get(j,[]))
            m+=t[f,i]<=w[f,i];m+=t[f,i]>=inst.delta*w[f,i]
            m+=t[f,i]>=min(1.,inst.gamma*inst.area_function[f]/inst.area_location[i])*x[f,i]
        if inst.window_required(f):m+=pulp.lpSum(w[f,i] for i in loc if inst.is_window_location(i))>=1
        lock=inst.center_locked_to(f)
        if lock is not None:m+=pulp.lpSum(x[f,i] for i in loc if i==lock)==1
        if fixed_centers is not None:m+=pulp.lpSum(x[f,i] for i in loc if i==fixed_centers[f])==1
        for i in inst.covers_required(f):m+=pulp.lpSum(w[f,j] for j in loc if j==i)==1
    for i in loc:
        m+=pulp.lpSum(t[f,i] for f in fs)<=1
        m+=pulp.lpSum(w[f,i] for f in fs)<=inst.max_funcs_per_node[i]
        m+=pulp.lpSum(x[f,i] for f in fs)<=inst.max_centers[i]
    return m,x,w,t


def assign_errors(inst,assignment):
    errors=[]
    if set(assignment)!=set(inst.functions):return ['incomplete_assignment']
    for f,e in assignment.items():
        if e not in inst.floors:errors.append('invalid_floor')
        if inst.locked_to_floor(f) not in (None,e) or e in inst.forbidden_floors(f):errors.append('floor_lock')
        for i in [inst.center_locked_to(f),*inst.covers_required(f)]:
            if i is not None and inst.floor_of[i]!=e:errors.append('fixed_location_floor')
    for f,g in inst.same_floor_pairs():
        if assignment[f]!=assignment[g]:errors.append('same_floor')
    return errors


def arrange(inst,assignment,deadline,seed,out,fixed_centers=None):
    assert not assign_errors(inst,assignment)
    s=LayoutSolution('floor_feasibility','unknown',None,0,None,{}, {}, {},dict(assignment));records=[]
    # Fixed order and equal share of remaining time; failed partials retained.
    for k,e in enumerate(sorted(inst.floors,reverse=True)):
        fs=[f for f in inst.functions if assignment[f]==e]
        demand=sum(inst.area_function[f] for f in fs);capacity=sum(inst.area_location[i] for i in inst.locations_on_floor(e))
        if demand>capacity+1e-6:
            rec=dict(floor=e,functions=fs,status='proven_infeasible_area',has_solution=False,demand=demand,capacity=capacity)
        else:
            floor_deadline=time.monotonic()+max(0.,deadline-time.monotonic())/(len(inst.floors)-k)
            m,x,w,t=floor_model(inst,assignment,e,fixed_centers)
            rec=solve_model(m,floor_deadline,seed,out/f'floor{e}.log')
            rec.update(floor=e,functions=fs,demand=demand,capacity=capacity,variables=len(m.variables()),constraints=len(m.constraints))
            if rec['has_solution']:
                for f in fs:
                    s.centers[f]=next(i for ff,i in x if ff==f and x[f,i].value()>.5)
                    s.placements[f]=[i for ff,i in w if ff==f and w[f,i].value()>.5]
                s.fractions.update({(f,i):float(v.value()) for (f,i),v in t.items() if i in s.placements[f]})
        records.append(rec)
        if not rec['has_solution']:
            b.save(out/'partial.json',s.to_dict())
            return None,records
    check=b.audit(inst,s);assert check['valid'],check
    s.objective=check['objective'];s.status='Feasible';b.save(out/'solution.json',s.to_dict());b.save(out/'audit.json',check)
    return s,records


def samefloor_group(inst,s,rng,size):
    avail=[f for f in inst.functions if inst.center_locked_to(f) is None]
    floors={e:[f for f in avail if inst.floor_of[s.centers[f]]==e] for e in inst.floors}
    eligible={e:fs for e,fs in floors.items() if len(fs)>=size}
    scored=[(inst.prox(f,g)*inst.dist(s.centers[f],s.centers[g]),f,g,e) for e,fs in eligible.items() for f in fs for g in fs if f<g and inst.prox(f,g)>0]
    scored.sort(reverse=True)
    if scored:
        _,f,g,e=scored[rng.randrange(min(20,len(scored)))];group=[f,g]
    else:
        e=rng.choice(sorted(eligible));group=[rng.choice(eligible[e])]
    while len(group)<size:
        group.append(max((sum(inst.prox(h,k)*inst.dist(s.centers[h],s.centers[k]) for k in group),rng.random(),h) for h in eligible[e] if h not in group)[2])
    assert len(group)==size and len({inst.floor_of[s.centers[f]] for f in group})==1
    return sorted(group)


def group_solve(inst,warm,group,deadline,seed,out,move_limit=None,reference=None):
    begun=time.monotonic();m,x,w,t,initial,fixed=b.build(inst,warm,group)
    if move_limit is not None:
        outside=[f for f in inst.functions if f not in group]
        used=sum(warm.centers[f]!=reference.centers[f] for f in outside)
        m+=pulp.lpSum(v for (f,i),v in x.items() if i!=reference.centers[f])<=move_limit-used
        assert m.valid(1e-3)
    rec=solve_model(m,deadline,seed,out,initial,gap=.01)
    rec.update(group=list(group),build_and_solve_s=time.monotonic()-begun,accepted=False,objective_before=b.objective(inst,warm))
    if not rec['has_solution']:return warm,rec
    s=copy.deepcopy(warm)
    for f in group:
        s.centers[f]=next(i for ff,i in x if ff==f and x[f,i].value()>.5)
        s.placements[f]=[i for ff,i in w if ff==f and w[f,i].value()>.5]
    s.fractions={k:v for k,v in s.fractions.items() if k[0] not in group}
    s.fractions.update({k:float(v.value()) for k,v in t.items() if k[1] in s.placements[k[0]]})
    check=b.audit(inst,s);rec['audit']=check
    if move_limit is not None:assert sum(s.centers[f]!=reference.centers[f] for f in inst.functions)<=move_limit
    if check['valid']:
        assert abs(pulp.value(m.objective)+fixed-check['objective'])<1e-3
        rec['objective_after']=check['objective']
        if check['objective']<rec['objective_before']-1e-7:s.objective=check['objective'];rec['accepted']=True;return s,rec
    return warm,rec


def local_search(inst,s,method,budget,seed,out,group_size=6,move_limit=None):
    start=copy.deepcopy(s);initial=b.objective(inst,s);rng=random.Random(seed);begun=time.monotonic();deadline=begun+budget;events=[];iteration=0
    floors=sorted(inst.floors,reverse=True)
    while time.monotonic()<deadline-.05:
        if method=='B1' and iteration>=len(floors):break
        if method in ['B1','B2']:group=[f for f in inst.functions if inst.floor_of[s.centers[f]]==floors[iteration%len(floors)]]
        elif method=='P1_samefloor':group=samefloor_group(inst,s,rng,group_size)
        else:group=b.choose_group(inst,s,method,rng,iteration,min(group_size,len([f for f in inst.functions if inst.center_locked_to(f) is None])))
        remaining=deadline-time.monotonic();span=remaining/(len(floors)-iteration) if method=='B1' else min(30.,remaining)
        if move_limit is None:
            s,rec=b.solve_group(inst,s,group,min(deadline,time.monotonic()+span),seed,2,out/'solver.log')
        else:s,rec=group_solve(inst,s,group,min(deadline,time.monotonic()+span),seed,out/'solver.log',move_limit,start)
        rec.update(iteration=iteration,elapsed_s=time.monotonic()-begun,incumbent=b.objective(inst,s));events.append(rec);iteration+=1
        with (out/'events.jsonl').open('a') as h:h.write(json.dumps(rec)+'\n')
    s.objective=b.objective(inst,s);check=b.audit(inst,s);assert check['valid']
    b.save(out/'solution.json',s.to_dict());b.save(out/'audit.json',check)
    return dict(valid=True,initial_objective=initial,final_objective=s.objective,iterations=iteration,accepted=sum(e['accepted'] for e in events),
                changed_centers=sum(s.centers[f]!=start.centers[f] for f in inst.functions),wall_s=time.monotonic()-begun,
                unique_groups=len({tuple(sorted(e['group'])) for e in events}),budget_s=budget)


def upper(inst,deadline,seed,out,excluded,diagnostics):
    m=pulp.LpProblem('new_floor_assignment',pulp.LpMinimize);F=inst.functions;E=inst.floors
    p={(f,e):pulp.LpVariable(f'p_{f}_{e}',cat='Binary') for f in F for e in E}
    pairs=[(f,g) for f in F for g in F if f<g and inst.prox(f,g)>0]
    y={(f,e,g,d):pulp.LpVariable(f'y_{f}_{e}_{g}_{d}',0,1) for f,g in pairs for e in E for d in E}
    rng=random.Random(seed)
    # Same perturbed floor-distance proxy across arms; no historical assignment.
    m+=pulp.lpSum(inst.prox(f,g)*float(inst.floor_distance[e-1,d-1])*v for (f,e,g,d),v in y.items())+pulp.lpSum(rng.random()*.01*v for v in p.values())
    for f in F:
        m+=pulp.lpSum(p[f,e] for e in E)==1
        for e in E:
            if inst.locked_to_floor(f) not in (None,e) or e in inst.forbidden_floors(f):m+=p[f,e]==0
        for i in [inst.center_locked_to(f),*inst.covers_required(f)]:
            if i is not None:m+=p[f,inst.floor_of[i]]==1
    for e in E:
        m+=pulp.lpSum(inst.area_function[f]*p[f,e] for f in F)<=sum(inst.area_location[i] for i in inst.locations_on_floor(e))
        m+=pulp.lpSum(p[f,e] for f in F)<=sum(inst.max_centers[i] for i in inst.locations_on_floor(e))
    for f,g in inst.same_floor_pairs():
        for e in E:m+=p[f,e]==p[g,e]
    for f,g in pairs:
        for e in E:m+=pulp.lpSum(y[f,e,g,d] for d in E)==p[f,e]
        for d in E:m+=pulp.lpSum(y[f,e,g,d] for e in E)==p[g,d]
    for old in excluded:m+=pulp.lpSum(p[f,e] for f,e in old.items())<=len(F)-1
    # Only proven, independent floor-feasibility failures generate these cuts.
    for e,fs in diagnostics:m+=pulp.lpSum(p[f,e] for f in fs)<=len(fs)-1
    rec=solve_model(m,deadline,seed,out/'upper.log')
    assignment={f:next(e for e in E if p[f,e].value()>.5) for f in F} if rec['has_solution'] else None
    if assignment:assert not assign_errors(inst,assignment)
    return assignment,rec


def from_scratch(job,out):
    inst=b.instance();begun=time.monotonic();deadline=begun+job['budget'];excluded=[];diagnostics=[];attempts=[];best=None;first=None
    max_candidates=1 if job['method']=='single' else 5
    for k in range(max_candidates):
        if time.monotonic()>=deadline-.1:break
        folder=out/f'candidate{k}';folder.mkdir()
        # All arms share the same upper allocation, even the first candidate.
        ass,rec=upper(inst,min(deadline,time.monotonic()+45),job['seed']+k,folder,excluded,diagnostics)
        entry=dict(index=k,upper=rec,assignment=ass)
        if ass is None:attempts.append(entry);break
        lower_deadline=deadline if job['method']=='single' else min(deadline,time.monotonic()+75)
        s,records=arrange(inst,ass,lower_deadline,job['seed']+k,folder)
        entry['floors']=records;entry['valid']=s is not None;entry['elapsed_s']=time.monotonic()-begun
        if s:
            if first is None:first=time.monotonic()-begun
            if best is None or s.objective<best.objective:best=s
        else:
            fail=records[-1]
            if job['method']=='diagnostic' and fail['status'] in ['Infeasible','proven_infeasible_area']:
                diagnostics.append((fail['floor'],fail['functions']));entry['added_proven_floor_cut']=True
            else:entry['added_proven_floor_cut']=False
        excluded.append(ass);attempts.append(entry);b.save(out/'attempts.json',attempts)
    if best:b.save(out/'solution.json',best.to_dict());b.save(out/'audit.json',b.audit(inst,best))
    return dict(valid=best is not None,first_feasible_s=first,final_objective=best.objective if best else None,attempts=attempts,
                proven_floor_cuts=len(diagnostics),wall_s=time.monotonic()-begun,budget_s=job['budget'],imported_historical_assignment=False)


def synthetic(n,seed):
    rng=random.Random(seed);F=list(range(1,n+1));per=n//2;L=list(range(1,n+5));nf=per+2
    floor={i:1+(i>nf) for i in L};centers={f:(f if f<=per else nf+f-per) for f in F};assignment={f:floor[centers[f]] for f in F}
    dist=np.zeros((len(L),len(L)),dtype=int)
    for i in L:
        for j in L:dist[i-1,j-1]=abs((i-1)%nf-(j-1)%nf)*3+abs(floor[i]-floor[j])*9
    prox=np.zeros((n,n),dtype=int)
    for f in F:
        for g in F:
            if f<g:prox[f-1,g-1]=prox[g-1,f-1]=rng.randint(0,9)
    inst=Instance(F,L,[1,2],{f:rng.randint(5,8) for f in F},{i:10. for i in L},dist,np.array([[0,9],[9,0]]),{},prox,
        floor_of=floor,neighbors={i:[j for j in L if j!=i and floor[j]==floor[i] and abs(j-i)==1] for i in L},
        max_centers={i:1 for i in L},max_funcs_per_node={i:2 for i in L},window_locations=L[::2],max_spread={f:2 for f in F},
        locks={'center_in_location':{str(centers[1]):[1]},'locked_to_windows':[1]},delta=.15,gamma=.10,area_increase_pct=0,n_functions=n,n_locations=len(L),n_floors=2)
    warm=LayoutSolution('synthetic_constructed','Feasible',None,0,None,centers,{f:[i] for f,i in centers.items()},
                        {(f,i):inst.area_function[f]/10 for f,i in centers.items()},assignment)
    assert b.audit(inst,warm)['valid'];warm.objective=b.objective(inst,warm)
    return inst,warm


def run(job,out):
    out.mkdir(parents=True,exist_ok=True);begun=time.monotonic()
    if job['experiment']=='E03':result=local_search(b.instance(),b.load_solution(ROOT/job['start']),'P1_samefloor',job['budget'],job['seed'],out)
    elif job['experiment']=='E11':result=local_search(b.instance(),b.load_solution(ROOT/'common_starts/start0.json'),'B3',job['budget'],job['seed'],out,move_limit=job['limit'])
    elif job['experiment']=='E07':
        inst=b.load_hammerfest_instance(apply_locks=True,neighbor_mode='paper_manual',area_increase_pct=job['area'],layout_neighbor_hops=1)
        base=b.load_solution(ROOT/'common_starts/start0.json');assignment={f:inst.floor_of[i] for f,i in base.centers.items()}
        s,records=arrange(inst,assignment,begun+job['budget'],job['seed'],out,base.centers if job['method']=='fixed' else None)
        state='feasible' if s else ('proven_infeasible' if records[-1]['status'] in ['Infeasible','proven_infeasible_area'] else 'unknown_time_limit')
        result=dict(valid=s is not None,state=state,final_objective=s.objective if s else None,floors=records,wall_s=time.monotonic()-begun)
    elif job['experiment']=='E08':result=from_scratch(job,out)
    elif job['experiment']=='E09':
        inst,warm=synthetic(job['size'],job['instance_seed']);payload={k:v for k,v in vars(inst).items()};payload['distance']=inst.distance.tolist();payload['floor_distance']=inst.floor_distance.tolist();payload['proximity_matrix']=inst.proximity_matrix.tolist()
        b.save(out/'instance.json',payload);b.save(out/'start.json',warm.to_dict())
        if job['method']=='exact':
            t=time.monotonic();m,x,w,tv,initial,fixed=b.build(inst,warm,inst.functions);rec=solve_model(m,t+job['budget'],job['seed'],out/'solver.log',initial,gap=0)
            s=copy.deepcopy(warm)
            if rec['has_solution']:
                s.centers={f:next(i for ff,i in x if ff==f and x[f,i].value()>.5) for f in inst.functions}
                s.placements={f:[i for ff,i in w if ff==f and w[f,i].value()>.5] for f in inst.functions}
                s.fractions={k:float(v.value()) for k,v in tv.items() if k[1] in s.placements[k[0]]}
            check=b.audit(inst,s);assert check['valid'];s.objective=check['objective'];b.save(out/'solution.json',s.to_dict());b.save(out/'audit.json',check)
            result=dict(valid=True,final_objective=s.objective,initial_objective=warm.objective,wall_s=time.monotonic()-t,**rec)
        else:result=local_search(inst,warm,job['method'],job['budget'],job['seed'],out)
    else:raise ValueError(job)
    result.update(job=job,hostname=platform.node(),total_wall_s=time.monotonic()-begun,peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/(1024**2 if sys.platform=='darwin' else 1024))
    b.save(out/'result.json',result);return result
