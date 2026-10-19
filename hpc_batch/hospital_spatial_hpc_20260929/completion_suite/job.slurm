#!/bin/bash
#SBATCH --job-name=hosp-complete
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=logs/completion_%A_%a.out
#SBATCH --error=logs/completion_%A_%a.err
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
"$PYTHON_BIN" completion_suite/run_job.py "${SLURM_ARRAY_TASK_ID:?}"
