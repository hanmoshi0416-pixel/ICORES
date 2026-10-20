# E02 - Search configurations under equal budgets





| | |


|---|---|


| **Paper element** | Table 2 (tab:search); Figure 3 (fig:search) |


| **Engine** | `hpc_batch/hospital_spatial_hpc_20260929/analyze_formal.py (analysis) + job_array.slurm (execution)` |


| **Runs** | 96 jobs = 4 methods x 4 starting layouts x 3 search seeds x 2 budgets (180 s, 600 s); 12 runs per cell of Table 2 |


| **Outputs** | hpc_batch/spatial_experiment_redesign_20260929/formal_experiments/{method_summary.csv, paired_method_comparison.csv, stratified_by_start.csv, per_run_results.csv}; rerun writes to results/E02_formal_analysis/ |





## Reproduce





```bash


python experiments/E02_search_configurations/run.py


```





`--python /path/to/python3.12` selects a specific interpreter; the default is


the interpreter that launched the script.





## What this experiment does





Compares four ways of releasing the spatial variables inside one common


model with fixed floor assignment: B1 single-pass layer-by-layer, B2


multi-pass layer-by-layer, B3 random group of six departments, P1


cost-anchored group of six.  Four starting layouts (the historical feasible


layout plus three pre-generated perturbed starts), three search seeds


(201/202/203) and two total algorithm budgets (180 s, 600 s) give 96 jobs.





Table 2 of the submission paper reports, for each method and budget, the mean,


best and worst complete-layout objective over the 12 runs (4 starts x 3 seeds).


The archived numbers are in `method_summary.csv`; the pairwise, same-start same-seed


comparison quoted in the text (`11/12` for B3 against B1 at 180 s, `6/12` at


600 s) is in `paired_method_comparison.csv`.





## Reading the numbers





The 96 jobs were executed on the SJTU pi cluster (Slurm, CPU


partition, HiGHS 1.15.1) through `job_array.slurm`; the archived per-run outputs


are under `hpc_batch/hospital_spatial_hpc_20260929/results/formal_v2/`.  The


`run.py` entry point only re-runs the *analysis*, which is solve-free and


deterministic: it re-reads the 96 archived runs, re-checks the input hashes


against `formal_protocol.json`, and rewrites the summary tables.  Re-executing


the 96 solves needs a Slurm queue (see `docs/`), and a different machine or


solver version may return different time-limited incumbent solutions, so the


archived objective values are the ones reported in the paper.


