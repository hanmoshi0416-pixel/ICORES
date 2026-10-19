from research import *
rows=[]
for pct in (0.,4.,8.,12.):
 inst=load_hammerfest_instance(apply_locks=True,neighbor_mode='paper_manual',area_increase_pct=pct,layout_neighbor_hops=1)
 for name,path in [('historical_M0',ROOT/'data/imported/M0_historical_warm_start.json'),('local_A',R/'solutions/local_A.json'),('local_D',R/'solutions/local_D.json')]:
  sol=load_solution(path);start=time.time()
  try:
   out=polish_fixed_center_allocation(sol,inst,time_limit=20,threads=2)
   row=dict(layout=name,area_increase_pct=pct,status='fixed_centers_feasible',valid=out.audit['valid'],occupied=sum(map(len,out.solution.placements.values())),seconds=time.time()-start)
   save(R/f'area/{name}_area{pct:g}.json',out.solution.to_dict())
  except (RuntimeError,ValueError) as e:
   message=str(e)
   row=dict(layout=name,area_increase_pct=pct,status='fixed_centers_infeasible' if 'Infeasible' in message else 'unresolved',valid=False,seconds=time.time()-start,error=message)
  rows.append(row);announce(str(row))
  csvout('area_fixed_centers.csv',rows)
