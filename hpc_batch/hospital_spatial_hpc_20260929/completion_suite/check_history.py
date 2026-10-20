from pathlib import Path
import sys,csv,json,hashlib,collections
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;OUT=ROOT/'history_audit'
sys.path.insert(0,str(ROOT/'benchmark'))
import solver_benchmark as b
from mf_hflp.types import LayoutSolution
rows=list(csv.DictReader((OUT/'historical_layout_audit.csv').open(encoding='utf-8-sig')));inst=b.instance();checked={}
for r in rows:
    sha=r['sha256']
    if sha in checked:continue
    p=OUT/'sources'/f'{sha}.json';assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
    raw=json.loads(p.read_text())
    if r['common_model_audit'] in ['valid','invalid']:
        sol=LayoutSolution.from_dict(raw);a=b.audit(inst,sol)
        assert a['valid']==(r['common_model_audit']=='valid')
        assert abs(a['objective']-float(r['objective_recomputed']))<1e-6
    checked[sha]=r['common_model_audit']
b.save(OUT/'saved_snapshot_recheck.json',dict(rows=len(rows),unique_sources=len(checked),sha256_verified=True,common_model_reaudit=True,
  statuses=dict(collections.Counter(checked.values())),note='Common +8% model audit. Original area12/different adjacency solutions need their own setting to assess original validity.'))
print('Verified',len(checked),'saved source snapshots')
