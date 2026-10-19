from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parent
rows=[]
for p in sorted((ROOT/'results').glob('*/*/result.json')):
    d=json.loads(p.read_text());protocol=json.loads((p.parent/'protocol.json').read_text())
    d.update(run_id=p.parent.name,hostname=protocol['hostname'],code_sha256=protocol['code_sha256'],start_sha256=protocol['start_sha256'])
    rows.append(d)
if rows:
    with (ROOT/'results_summary.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
print(json.dumps({'completed_results':len(rows),'invalid_results':sum(not r['valid'] for r in rows)},ensure_ascii=False))
