"""12 development trials; local timing is not pooled with HPC formal trials."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import csv,json,subprocess,sys,time,hashlib
ROOT=Path(__file__).resolve().parent
rows=[dict(id=f'{m}_{s}',method=m,seed=s,budget=180) for m in ['B1','B2','B3','P1'] for s in [101,102,103]]
with (ROOT/'pilot_jobs.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,rows[0].keys());w.writeheader();w.writerows(rows)
def run(row):
    folder=ROOT/'pilot'/row['id'];folder.mkdir(parents=True,exist_ok=True)
    code=hashlib.sha256((ROOT/'solver_benchmark_v1.py').read_bytes()).hexdigest()
    if (folder/'result.json').exists():
        assert json.loads((folder/'protocol.json').read_text())['code_sha256']==code
        return json.loads((folder/'result.json').read_text())
    with (folder/'console.log').open('w') as log:
        result=subprocess.run([sys.executable,str(ROOT/'solver_benchmark_v1.py'),'--method',row['method'],'--seed',str(row['seed']),
            '--budget',str(row['budget']),'--phase','development_parallel_local','--output',str(folder)],stdout=log,stderr=subprocess.STDOUT)
    if result.returncode:return dict(method=row['method'],seed=row['seed'],error='nonzero_exit',returncode=result.returncode)
    return json.loads((folder/'result.json').read_text())
done=[]
with ThreadPoolExecutor(max_workers=2) as pool:
    tasks=[pool.submit(run,r) for r in rows]
    for f in as_completed(tasks):
        row=f.result();done.append(row)
        (ROOT/'pilot_progress.json').write_text(json.dumps({'completed':len(done),'planned':12,'results':done},ensure_ascii=False,indent=2))
        print(json.dumps({'completed':len(done),**row},ensure_ascii=False),flush=True)
assert not any('error' in d for d in done), 'Failed trials retained; inspect logs'
print('PILOT_COMPLETE',flush=True)
