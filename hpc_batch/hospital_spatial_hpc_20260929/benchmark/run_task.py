from pathlib import Path
import argparse,csv,subprocess,sys
ROOT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--manifest',default=str(ROOT/'pilot_jobs.csv'));ap.add_argument('--index',type=int,required=True);ap.add_argument('--phase',default='development_hpc');a=ap.parse_args()
with open(a.manifest,newline='') as f:rows=list(csv.DictReader(f))
row=rows[a.index]
out=ROOT.parent/'results'/a.phase/row['id']
cmd=[sys.executable,str(ROOT/'solver_benchmark.py'),'--method',row['method'],'--seed',row['seed'],'--budget',row['budget'],'--threads','2','--phase',a.phase,'--output',str(out)]
if row.get('start'):cmd+=['--start',str(ROOT.parent/row['start'])]
subprocess.run(cmd,check=True)
