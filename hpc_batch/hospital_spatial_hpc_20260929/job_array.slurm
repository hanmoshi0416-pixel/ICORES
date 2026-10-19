#!/bin/bash
# Resource and partition choices are provided explicitly at submission.
#SBATCH --job-name=hosp-spatial-dev
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=00:15:00
#SBATCH --output=logs/%A_%a.out
#SBATCH --error=logs/%A_%a.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from bundle root}"
: "${PYTHON_BIN:?Set PYTHON_BIN to an existing verified Linux Python environment}"
export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
"$PYTHON_BIN" benchmark/run_task.py --manifest "${MANIFEST:-benchmark/pilot_jobs.csv}" --index "${SLURM_ARRAY_TASK_ID:?}" --phase "${EXPERIMENT_PHASE:-development_hpc}"
