#!/bin/bash
#SBATCH --job-name=hosp-op-collect
#SBATCH --partition=cpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:05:00
#SBATCH --output=logs/op_collect_%j.out
#SBATCH --error=logs/op_collect_%j.err
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
sacct -j 63083563,63083564,63083575,63083576 --parsable2 --units=M --format=JobID,JobName,State,Elapsed,ElapsedRaw,AllocCPUS,TotalCPU,MaxRSS,ExitCode,NodeList > operation_results/slurm_accounting.csv
tar -czf ../operation_results_63083576.tar.gz.tmp operation_results operation_results_v1_metric_bug operations/job.slurm operations/collect.slurm logs/op_*
mv ../operation_results_63083576.tar.gz.tmp ../operation_results_63083576.tar.gz
sha256sum ../operation_results_63083576.tar.gz > ../operation_results_63083576.sha256
