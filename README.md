# ICORES 2027 - reproduction package



Reproduction package for the ICORES 2027 camera-ready paper.

> **Beyond Weighted Distance: A Controlled Evaluation of Department Relocation and Routing Rules in a Multi-Floor Hospital**

This repository contains **all code, frozen inputs and archived results behind
every experiment reported in the paper**. Each experiment has its own
directory under `experiments/` with a one-line entry script and a README that
names the exact paper tables and figures, the engine script and the output
files. The demand-perturbation and elevator-time batch is documented in
`docs/demand_lift_protocol.md`, with archived outputs in
`results/demand_lift_20261209/`.



The map from paper to code is in **[MAPPING.md](MAPPING.md)**; environment and

licensing constraints are in **[ENVIRONMENT.md](ENVIRONMENT.md)**.



> The paper PDF itself is distributed by the publisher and is not duplicated
> here. The five paper figures and their alt text are in `figures/paper/`.



---



## 1. Repository layout



```

ICORES/

├── README.md              this file

├── MAPPING.md             paper element  <->  code  <->  stored output

├── ENVIRONMENT.md         interpreters, solvers, licence status, known limits

├── experiments/           ONE DIRECTORY PER EXPERIMENT (entry script + README)

│   ├── _common.py         shared launcher (path setup, log decompression)

│   ├── E01_frozen_inputs_and_network/

│   ├── E02_search_configurations/

│   ├── E03_area_relaxation_feasibility/

│   ├── E04_from_scratch_and_relocation_limits/

│   ├── E05_candidate_screening_and_independent_test/

│   ├── E06_layout_rule_factorial/

│   ├── E07_stress_and_capacity_sweep/

│   ├── E08_archived_control_and_routing/

│   ├── E09_full_milp_and_local_search/

│   ├── E10_objective_decomposition/

│   └── E11_analysis_figures_and_verification/

├── src/                   algorithm library: mf_hflp (proposed) + hammerfest (reference)

├── scripts/               engine scripts of the reproducible batch (research.py, ...)

├── data/                  frozen case inputs and imported historical solutions

├── config/                neighbour / narrative configuration

├── results/               archived per-run outputs, solutions, frozen artefacts

├── tables/                every number that appears in a paper table, as CSV

├── figures/               F01-F23 as PNG + vector PDF

├── manifests/             environment snapshot and integrity hashes

├── tests/                 35 core regression tests

├── docs/                  original operation guide, result report, code-change notes

├── paper_material/            paper-ready tables, LaTeX figure set, quotable experiment text

└── hpc_batch/             SJTU pi cluster batches (96-run search array, completion suite)

```



## 2. Quick start



```bash

# 1. create the environment (Python 3.12 is what the results were produced with)

python3.12 -m venv .venv

.venv/bin/pip install -r requirements-lock.txt     # exact locked versions

#   or, for a fresh resolution:  .venv/bin/pip install -r requirements.txt



# 2. check the environment before anything else

python experiments/E11_analysis_figures_and_verification/run.py --python .venv/bin/python

#   (E11 first runs scripts/check_environment.py)



# 3. reproduce one experiment, e.g. the search comparison behind Table 2

python experiments/E02_search_configurations/run.py --python .venv/bin/python



# 4. or run the whole reproducible batch in order

python run_all.py --python .venv/bin/python

```



Every `run.py` accepts `--python <interpreter>`; without it the interpreter

that launched the script is used.  All `run.py` scripts resolve paths relative

to the repository root, so they can be launched from anywhere.



## 3. Pipeline order



`E01 -> E09 -> E05/E06/E07/E08 -> E10 -> E11`, with `E02`, `E03`, `E04` being

archived cluster batches (their analyses are re-run locally; re-executing the

solves needs a Slurm queue).



`run_all.py` executes the reproducible batch in the documented order:



```

research.py prepare -> small -> full -> local_search -> area_sensitivity

-> polish -> simulate -> efficiency -> analyze -> report -> verify

```



Results that already match a configuration are reused rather than recomputed,

so a full re-run costs seconds when nothing changed and hours when everything

is invalidated.



## 4. How to read a result



* Every solution JSON has `status`, `objective`, `mip_gap`, `centers`,

  `placements`, `fractions`, `metadata`.  `Time limit reached` is a time-out,

  not infeasibility.

* Every run JSON has `execution`, which is either `executed` or

  `reused_identical_state`.  Aliases are **not** independent samples and must

  not be counted as extra replicates.

* Means are compared **paired on identical scenario and identical seed**.

  Intervals are 10 000 seed-level paired bootstrap resamples with a fixed

  resampling seed (20260925); they are per-item descriptive intervals.  The

  Holm-adjusted p-values are the confirmatory quantities.

* Travel / wait / emergency-time / co-occupancy differences are better when

  smaller; completion rate and on-time rate are better when larger.  Mean

  completion time and overall completion rate must be read together - failed

  tasks are never dropped.



## 5. What this package does *not* claim



See `docs/results_report.md` and `docs/code_changes_and_paper_sync.md`.  In short:



* The complete MILP does **not** improve on the common initial solution within

  a 120 s budget and its gap stays large, so no optimality claim is made.

* The regular-day load penalty contributes **no** incremental improvement.

* The added local method improves static indicators while some operational

  indicators get worse.

* Real-hospital calibration, cross-hospital validation and a novelty check on

  the added method are still open.

* The over-threshold term is a **daily throughput proxy**; it is not a

  calibrated congestion, contact or infection model.



## 6. Provenance



The repository is a reorganised copy of the delivery package

`医院实验代码_数据_结果与操作指南_20261019.zip`.  Only files were moved,

renamed and wrapped: **no algorithm, model, solver-call or objective

definition was changed.**  `docs/code_change_patch.diff` records the code changes

made in that delivery relative to the original code line.

