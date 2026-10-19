#!/bin/bash
#SBATCH --job-name=hosp-complete-collect
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:10:00
#SBATCH --output=logs/completion_collect_%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
sacct -j 63083793 -P --format=JobID,State,ExitCode,ElapsedRaw,AllocCPUS,MaxRSS,NodeList > completion_accounting.csv
"$PYTHON_BIN" - <<'PY'
from pathlib import Path
import json,collections,hashlib
p=json.load(open('completion_suite/protocol.json'));rs=[]
for j in p['jobs']:
 f=Path('completion_results')/j['id']/'result.json'
 r=json.loads(f.read_text());assert r['job']==j;rs.append(r)
summary={'jobs':len(rs),'counts':dict(collections.Counter(r['job']['experiment'] for r in rs)),'protocol_sha256':hashlib.sha256(Path('completion_suite/protocol.json').read_bytes()).hexdigest()}
Path('completion_collection.json').write_text(json.dumps(summary,indent=2));print(summary)
PY
tar -czf ../completion_results_63083793.tar.gz --exclude='__pycache__' completion_results completion_suite completion_accounting.csv completion_collection.json logs/completion_63083793_*.out logs/completion_63083793_*.err
sha256sum ../completion_results_63083793.tar.gz > ../completion_results_63083793.tar.gz.sha256
