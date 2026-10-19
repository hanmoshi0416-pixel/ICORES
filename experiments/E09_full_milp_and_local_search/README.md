# E09 - Complete-model MILP, local search and fixed-centre polishing (完整MILP、局部搜索与固定中心整理)

| | |
|---|---|
| **Submission paper** | Section 4; Suppl. Table A.1 (row: search configurations, full/local); Section 5.2 |
| **Thesis (结项论文)** | 表4-1 逐层求解; 表4-3 统一预算搜索配置; 表5-2 中心调整; 表7-6 负载系数敏感性 (部分) |
| **Engine** | `scripts/research.py full|polish, scripts/local_search.py` |
| **Runs** | full_A..full_D (57x88 MILP, q=10, budget 120 s); local_A..local_D (heuristic, q=100, <=60 allocation checks, 6 rounds); polish stage per solution |
| **Outputs** | results/solutions/{full_*,local_*}.json, results/polished/, tables/solver_results.csv, tables/local_*_trace.csv, tables/polishing.csv |

## Reproduce

```bash
python experiments/E09_full_milp_and_local_search/run.py --budget 120
```

`--python /path/to/python3.12` selects a specific interpreter; the default is
the interpreter that launched the script.

## What this experiment does

Solves the complete 57-function x 88-position model with HiGHS under a
common initial solution, common q and common constraints for the four
flow/penalty configurations A-D, then applies the added local move/swap
heuristic with full origin-destination scoring and a fixed-centre MILP
feasibility check, then polishes occupancy and area shares without moving any
centre.

This is where the honest negative result lives: within the 120 s budget the
complete MILP does not improve on the common initial solution and the gap stays
large, so the paper does not claim optimality for the full model.

## Reading the numbers

`full_*` uses HiGHS because the user-supplied Gurobi key was rejected by
the vendor with ERROR 203; the bundled restricted Gurobi licence was only used
to validate small models.  `local_*` has no valid global lower bound, so its
gap is left empty and its raw objective must not be compared with the objective
of a differently-formulated model.  `status = Time limit reached` means
time-out, not infeasibility; `has_solution` and `status` must be read together
in `tables/solver_results.csv`.
