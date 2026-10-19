from pathlib import Path
import argparse,json,hashlib,sys
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
a=argparse.ArgumentParser();a.add_argument('index',type=int);args=a.parse_args()
p=json.loads((ROOT/'completion_suite/protocol.json').read_text())
for rel,digest in p['dependencies'].items():assert sha(ROOT/rel)==digest,rel
job=p['jobs'][args.index];out=ROOT/'completion_results'/job['id'];assert not (out/'result.json').exists(),'Refuse overwrite'
from spatial import b
b.save(out/'job.json',dict(job=job,protocol_sha256=sha(ROOT/'completion_suite/protocol.json')))
if job['experiment']=='E10':from stress import run
else:from spatial import run
result=run(job,out)
print(json.dumps({k:v for k,v in result.items() if k not in ['attempts','floors']},ensure_ascii=False),flush=True)
