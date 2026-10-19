from research import *
# Run after all other optimization/simulation jobs finish. Same model and budget;
# three solver seeds, no initial solution; right marginal is the only factor.
_,_,art=prepared();inst=small_instance(6,[1,8,20,29,35,40,49,59,66]);fm=synthetic_flows(6,206)
rows=[]
for repeat in range(3):
 for strong in (False,True):
  name=f'efficiency_r{repeat}_s{int(strong)}'
  # The generic runner's seed is fixed at 7: these are timing repeats, not independent search seeds.
  sol=solve_record(name,inst,fm,art,rho=0,budget=30,locks=False,strengthen=strong)
  rows.append(dict(name=name,repeat=repeat,strengthened=strong,runtime=sol.runtime_s,gap=sol.mip_gap,objective=sol.objective,bound=sol.metadata['backend_details']['best_bound'],status=sol.status))
csvout('efficiency_serial_repeats.csv',rows)
