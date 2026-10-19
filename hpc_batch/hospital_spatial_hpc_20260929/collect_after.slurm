#!/bin/bash
#SBATCH --job-name=hosp-collect
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:10:00
#SBATCH --output=logs/collect_%j.out
#SBATCH --error=logs/collect_%j.err
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
sacct -j 63076345 --parsable2 --units=M --format=JobID,JobName,Partition,State,Elapsed,ElapsedRaw,AllocCPUS,TotalCPU,MaxRSS,ExitCode,NodeList > slurm_accounting.csv
"$PYTHON_BIN" - <<'PY'
from pathlib import Path
import csv,json,datetime
with Path('benchmark/formal_jobs.csv').open() as f: jobs=list(csv.DictReader(f))
missing=[];bad=[]
for r in jobs:
    p=Path('results/formal_v2')/r['id']/'result.json'
    if not p.exists():missing.append(r['id']);continue
    d=json.loads(p.read_text())
    if not d['valid']:bad.append(r['id'])
Path('completion_audit.json').write_text(json.dumps(dict(planned=len(jobs),result_files=len(jobs)-len(missing),missing=missing,invalid=bad,finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2))
print({'planned':len(jobs),'missing':missing,'invalid':bad})
PY
tar -czf ../formal_results_63076345.tar.gz.tmp results logs benchmark/validation formal_protocol.json benchmark/formal_jobs.csv environment.lock.txt slurm_accounting.csv completion_audit.json collect_after.slurm
mv ../formal_results_63076345.tar.gz.tmp ../formal_results_63076345.tar.gz
sha256sum ../formal_results_63076345.tar.gz > ../formal_results_63076345.sha256
cat completion_audit.json
