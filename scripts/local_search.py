#!/usr/bin/env python3
"""New deterministic full-OD center-neighborhood heuristic with exact allocation oracle.
Added during 2026-09-25 audit; not part of student's historical implementation.
"""
from research import *
from mf_hflp.validation import audit_locked_solution

def run(label,art,rho,max_checks=60,max_rounds=6):
    inst,fm,_=prepared();warm=load_solution(ROOT/'data/imported/M0_historical_warm_start.json')
    target=R/f'solutions/local_{label}.json'
    if target.exists():return
    start=time.time();current=copy.deepcopy(warm);checks=0;events=[]
    def score(centers):
        s=copy.copy(current);s.centers=centers
        ev=evaluate_layout(s,flow_matrices=fm,artifacts=art,inst=inst,exposure_window_min=1440)
        return ev['weighted_efficiency']+rho*ev['exposure_hinge']
    cost=score(current.centers)
    # Geometry-independent candidate eligibility; joint allocation checked by MILP.
    eligible={}
    for f in inst.functions:
        eligible[f]=[]
        for i in inst.locations:
            if inst.center_locked_to(f) is not None and i!=inst.center_locked_to(f):continue
            if inst.locked_to_floor(f) is not None and inst.floor_of[i]!=inst.locked_to_floor(f):continue
            if inst.floor_of[i] in inst.forbidden_floors(f):continue
            area=sum(sorted([inst.area_location[j] for j in [i]+inst.neighbors.get(i,[])],reverse=True)[:inst.max_spread[f]])
            if area+1e-6<inst.area_function[f]:continue
            if not set(inst.covers_required(f)).issubset({i,*inst.neighbors.get(i,[])}):continue
            eligible[f].append(i)
    for iteration in range(max_rounds):
        candidates=[];c=current.centers
        moves=[{f:i} for f in inst.functions for i in eligible[f] if i!=c[f]]
        moves += [{f:c[g],g:c[f]} for f in inst.functions for g in inst.functions if f<g and c[g]!=c[f] and c[g] in eligible[f] and c[f] in eligible[g]]
        for move in moves:
            trial={**c,**move}
            if any(sum(j==i for j in trial.values())>inst.max_centers[i] for i in set(move.values())):continue
            if any(inst.floor_of[trial[f]]!=inst.floor_of[trial[g]] for f,g in inst.same_floor_pairs()):continue
            value=score(trial)
            if value<cost-1e-6:candidates.append((value,tuple(sorted(move.items())),trial))
        candidates.sort(key=lambda x:(x[0],x[1]));accepted=False
        for value,move,trial in candidates:
            if checks>=max_checks:break
            checks+=1;candidate=copy.deepcopy(current);candidate.centers=trial;candidate.assignment={f:inst.floor_of[i] for f,i in trial.items()}
            event=dict(round=iteration,check=checks,move=dict(move),candidate_objective=value,previous_objective=cost)
            try:
                # The oracle optimizes occupancy/fractions with centers fixed.
                oracle=polish_fixed_center_allocation(candidate,inst,time_limit=10,threads=2)
                if not oracle.audit['valid']:raise RuntimeError('allocation audit rejected')
                current=oracle.solution;cost=value;event.update(accepted=True,elapsed=time.time()-start);accepted=True
            except (RuntimeError,ValueError) as e:event.update(accepted=False,reason=str(e),elapsed=time.time()-start)
            events.append(event)
            if accepted:break
        announce(f'local_{label}: round {iteration}, checks {checks}, cost {cost:.4f}, accepted {accepted}')
        if not accepted or checks>=max_checks:break
    current.model_name='local_'+label;current.status='FeasibleHeuristic';current.objective=cost;current.mip_gap=None;current.runtime_s=time.time()-start
    current.metadata=dict(method='new deterministic best-improvement center moves/swaps with fixed-center MILP allocation oracle',original_code=False,full_OD=True,q=100,rho=rho,window_min=1440,max_checks=max_checks,max_rounds=max_rounds,oracle_time_limit=10,initial_source='data/imported/M0_historical_warm_start.json',backend='HiGHS oracle',events=events,centers_changed=sum(current.centers[f]!=warm.centers[f] for f in inst.functions),no_global_bound=True)
    save(target,current.to_dict());save(R/f'audits/local_{label}.json',audit_polished_allocation(current,inst));csvout(f'local_{label}_trace.csv',events)

if __name__=='__main__':
    _,_,art=prepared();common=common_network(art)
    for label,a,rho in [('A',common,0),('B',art,0),('C',common,10),('D',art,10)]:run(label,a,rho)
