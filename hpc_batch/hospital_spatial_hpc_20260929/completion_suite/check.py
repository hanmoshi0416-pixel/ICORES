from pathlib import Path
import sys,copy,time,tempfile,itertools
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
import spatial as s
out=HERE/'development_checks';out.mkdir(exist_ok=True)
inst,warm=s.synthetic(6,99901)
# Feasibility extraction and full audit, fixed center construction.
ans,records=s.arrange(inst,warm.assignment,time.monotonic()+10,9,out,warm.centers)
assert ans and s.b.audit(inst,ans)['valid']
bad=copy.deepcopy(inst);bad.area_location={i:.1 for i in bad.locations}
ans2,r2=s.arrange(bad,warm.assignment,time.monotonic()+5,9,out/'infeasible')
assert ans2 is None and r2[-1]['status']=='proven_infeasible_area'
# Exact zero movement cap cannot alter objective/centers; includes outside count.
same,rec=s.group_solve(inst,warm,[2,3,4,5,6],time.monotonic()+10,9,out/'move0.log',0,warm)
assert same.centers==warm.centers
# No reference assignment enters new upper; upper/lower can find a valid toy case.
up=out/'upper';up.mkdir(exist_ok=True)
a,rr=s.upper(inst,time.monotonic()+10,9,up,[],[])
assert a and not s.assign_errors(inst,a)
ans3,r3=s.arrange(inst,a,time.monotonic()+10,9,up)
assert ans3 and s.b.audit(inst,ans3)['valid']
# Within-floor ablation actually returns six unlocked departments in one floor.
hosp=s.b.instance();base=s.b.load_solution(s.ROOT/'common_starts/start0.json')
g=s.samefloor_group(hosp,base,s.random.Random(901),6)
assert len(g)==6 and len({hosp.floor_of[base.centers[f]] for f in g})==1
s.b.save(out/'checks.json',dict(feasible_floor_audited=True,necessary_infeasibility_detected=True,zero_move_cap_preserved=True,
 new_upper_lower_audited=True,same_floor_group=g,source_sha256=s.b.sha(HERE/'spatial.py')))
print('PASS: feasibility, necessary proof, movement cap, upper/lower, ablation group')
