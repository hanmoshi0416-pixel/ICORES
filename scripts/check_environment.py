import sys,platform,json,os
os.environ.setdefault("MPLCONFIGDIR",str(__import__("pathlib").Path(__file__).resolve().parents[1]/".mplconfig"))
from pathlib import Path
import pulp,highspy,gurobipy as gp,numpy,matplotlib
root=Path(__file__).resolve().parents[1]
result={'python':sys.version,'machine':platform.machine(),'highs':highspy.Highs().version(),'gurobi':gp.gurobi.version(),'license_file_exists':(root/'.private/gurobi.lic').exists()}
try:
 m=gp.Model();m.Params.OutputFlag=0;x=m.addVar(vtype=gp.GRB.BINARY);m.setObjective(x,gp.GRB.MAXIMIZE);m.optimize()
 result['gurobi_small_probe']={'status':m.Status,'objective':m.ObjVal};m.dispose()
except gp.GurobiError as e:result['gurobi_small_probe']={'error':str(e)}
print(json.dumps(result,indent=2,ensure_ascii=False))
