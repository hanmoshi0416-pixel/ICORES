#!/bin/bash
#SBATCH --job-name=hosp-operation
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:10:00
#SBATCH --output=logs/op_%A_%a.out
#SBATCH --error=logs/op_%A_%a.err
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
if [[ "$OP_PHASE" == prepare || "$OP_PHASE" == select ]]; then
  "$PYTHON_BIN" operations/run.py "$OP_PHASE"
else
  "$PYTHON_BIN" - "$OP_PHASE" "${SLURM_ARRAY_TASK_ID:?}" <<'PY'
import sys,json,subprocess
from pathlib import Path
phase,index=sys.argv[1],int(sys.argv[2])
p=Path('operation_results')
n=len(json.loads((p/('protocol.json' if phase=='train_validate' else 'selection.json')).read_text())['candidates' if phase=='train_validate' else 'test_layouts'])
if index<n: subprocess.run([sys.executable,'operations/run.py',phase,'--index',str(index)],check=True)
else: print('Unused deduplicated candidate slot',index)
PY
fi
