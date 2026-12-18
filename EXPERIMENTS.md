# All experiments in this project

Every experiment that was actually run for this study is listed here, in the
order the work was done.  Some of them are reported in the submission paper;
the rest are supporting or negative results that bound what the paper claims.
All of them are archived here, with the code that produced them.

Each entry states **what was run**, **why**, **what came out**, and **where the
code and the raw records are**.

The submission paper is

> *Joint Effects of Department Relocation and Routing Policies on In-Hospital Transport*
> (ICORES 2027)

Throughout, `M0` is the as-built layout, `L2` an earlier layer-by-layer layout
(16 moved centres), `L*` the layout selected in this study, and `M1..M3` three
perturbed starting layouts.

---

## Stage 0 - Preparation and instrumentation

These are not experiments in themselves; they are what makes the later stages
trustworthy.

### 0.1 Full-archive audit of the historical layout

* **What**: a file-level audit of all 414 records of the earlier delivery -
  duplicates removed, complete spatial states separated, and the actually-used
  centre input identified.
* **Why**: the later comparisons all take `M0` as their baseline, so `M0` has
  to be pinned to one unambiguous set of centres.
* **Result**: one canonical `M0`; objective 13670.  `tables/import_audit.csv`.
* **Code**: `hpc_batch/spatial_experiment_redesign_20260929/recheck_existing_spatial_experiments.py`,
  `tables/import_audit.csv`.

### 0.2 Solver benchmark

* **What**: the same model solved under solver/version settings, plus the
  discovery that a 200-round iteration cap made the group-based methods stop
  early; the cap was removed and wall-clock budget became the stop condition.
* **Why**: method comparisons are only fair if every method gets the same
  stopping rule.
* **Result**: `solver_benchmark.py` (current) and `solver_benchmark_v1.py`
  (the capped version, kept so the change is auditable).
  `hpc_batch/spatial_experiment_redesign_20260929/`.
* **Consequence**: every method comparison in this repository uses a
  wall-clock budget, never a round cap.

### 0.3 Correctness of the model against exhaustive enumeration

* **What**: small instances (2 functions x 4 locations, and 10 six-department
  instances) solved by brute-force enumeration and by the MILP, then compared.
* **Why**: a weighted-distance objective that nobody has checked against the
  true optimum cannot support any claim.
* **Result**: **12 / 12 enumerations match**, max absolute error
  1.5e-11; all ten six-department instances reach the enumerated optimum.
  `tables/small_correctness.csv`,
  `E09_six_department_exhaustive_crosscheck.csv`.
* **This is the single strongest correctness statement in the package.**

### 0.4 Numerical sensitivity of the model

* **What**: `q` in {10, 25, 50, 100}, the regular-day load penalty, and the
  hinge term re-solved to see which of them actually move the objective.
* **Why**: to report which components of the objective carry weight and which
  are inert.
* **Result**: `q` matters strongly (objective 31586 at q=10 against 207372 at
  q=100); **the regular-day load penalty contributes no incremental
  improvement** and the hinge term is 0 throughout.
  `tables/technical_sensitivity.csv`, `tables/mechanism_ablation.csv`.

---

## Stage 1 - Spatial search

### 1.1 Four search methods under equal budgets (E02)

* **What**: 96 solves = 4 methods x 4 starting layouts x 3 search seeds x
  2 budgets (180 s, 600 s).  Methods: **B1** single-pass layer-by-layer,
  **B2** multi-pass layer-by-layer, **B3** random group of six departments,
  **P1** cost-anchored group of six.
* **Why**: the paper's central spatial claim is that releasing the floor
  assignment inside one common model is worth doing; that needs a controlled
  four-way comparison, not one good run.
* **Result**: reported as Table 2 and Figure 3 of the paper.  The pairwise,
  same-start same-seed comparison favours B3 over B1 in **11 / 12** cells at
  180 s and **6 / 12** at 600 s - i.e. the advantage shrinks as the budget
  grows, which the paper states rather than hides.
* **Code / records**: `experiments/E02_search_configurations/`,
  `method_summary.csv`,
  `paired_method_comparison.csv`, `stratified_by_start.csv`.

### 1.2 Sensitivity to the starting layout (E04)

* **What**: the same 96 runs re-analysed stratified by starting layout
  (`M0` plus three perturbed starts `M1..M3`, objectives 15678 / 15618 / 14480).
* **Why**: a method that only wins from one start is not a method.
* **Result**: stratified tables delivered with the formal batch; starting
  layout explains a substantial part of the spread, which is why the paper
  reports mean / best / worst rather than a single number.
* **Code / records**: `formal_experiments/stratified_by_start.csv`.

### 1.3 Same-floor ablation (E03 in the completion suite)

* **What**: 12 paired runs - for each start and seed, compare the baseline
  against a variant constrained to keep each selected group on one floor.
* **Why**: separates "the search helps" from "letting departments change
  floor is what helps".
* **Result**: with the same-floor restriction **B3 still improves in all 12
  paired cells** (by +364 to +1941) while **P1 degrades in all 12 cells**
  (by -56 to -529).  So the benefit of the group methods is not purely a
  floor-crossing effect.
  `all_supplementary_experiments/E03_same_floor_ablation_paired.csv`.

### 1.4 From-scratch floor assignment (E08)

* **What**: 30 solves = 3 upper-level variants (single candidate, multiple
  candidates, diagnosis-feedback) x 10 seeds, 600 s, **without reading the
  historical floor assignment**.
* **Why**: the paper improves a given layout; a reader will ask whether the
  method could generate a layout from nothing.
* **Result**: **all 30 runs fail to produce a valid assignment** within 600 s
  (`valid = False` for every run).
  `all_supplementary_experiments/E08_from_scratch_generation.csv`, `E08_per_candidate_failure_reasons.csv`.
* **How this is reported**: a bounded negative result.  Completing the
  experiment is not the same as succeeding at it, and the paper does not claim
  from-scratch generation.

### 1.5 Centre-change limits (E11)

* **What**: 18 solves = 6 limits on how many department centres may move
  (0 / 4 / 8 / 12 / 16 / unlimited) x 3 seeds, 600 s.
* **Why**: a hospital can only move so many departments; the paper should say
  what each level of disruption buys.
* **Result** (mean over 3 seeds): 0 moved -> **13670** (the historical
  objective); 4 -> **13307**; 8 -> **13246**; 12 -> **13177**; 16 -> **12901**;
  unlimited -> **12626**.  The improvement is *not* monotone in the number of
  moved centres - 16 moved centres buy less than 12 in some seeds - so this
  count is a proxy for the scale of a refit, not a construction area, an
  investment or a retrofit cost.
* **How this is reported**: the improvement is *not* monotone in the number of
  moved centres, so this count is a proxy for the scale of a refit - not a
  construction area, an investment or a retrofit cost.

### 1.6 Area relaxation and centre freedom (E03 / E07)

* **What**: 42 solves = 7 relaxation levels (0-12 %) x 2 centre settings
  (frozen / released) x 3 repeats, feasibility only.
* **Why**: the paper needs one relaxation value that is feasible for every
  method, otherwise the methods are not compared on the same feasible region.
* **Result**: frozen centres first feasible at **8 %**, released centres at
  **6 %**.  The paper therefore uses **s = 0.08** throughout.
  `tables/area_fixed_centers.csv`,
  `all_supplementary_experiments/E07_area_feasibility.csv`.
* **Caution**: the feasibility objective is not comparable across relaxation
  levels; the paper never compares "best objective" between columns.

### 1.7 Complete-model MILP, local search, polishing (E09)

* **What**: the complete 57-function x 88-position model solved under four
  flow / penalty configurations A-D at 120 s, then a local move / swap
  heuristic with full origin-destination scoring and a fixed-centre MILP
  feasibility check, then occupancy and area-share polishing that moves no
  centre.
* **Why**: to find out whether the full model is solvable to optimality, and
  whether the cheap local method is competitive with it.
* **Result**: **within 120 s the complete MILP does not improve on the common
  initial solution and the gap stays large.**  The local heuristic does improve
  static indicators while some operational indicators get worse.
  **No optimality claim is made.**  `tables/solver_results.csv`,
  `tables/local_*_trace.csv`, `tables/polishing.csv`.

### 1.8 Scale and reference bounds

* **What**: 150 solves over 30 instances of 6, 10 and 14 departments, against
  reference objectives and bounds, plus the ten exhaustive six-department
  cross-checks of stage 0.3.
* **Why**: to show how the heuristics behave as the instance grows, not just at
  n = 57.
* **Result**: of 150 runs, the heuristics **match the proven reference
  optimum in 46 / 50** instances at n = 6 and **34 / 50** at n = 10; at
  n = 14 only 11 / 50 match and a gap to the reference bound remains.
  `all_supplementary_experiments/E09_scale_and_reference_bounds.csv`.

---

## Stage 2 - Operational evaluation

### 2.1 Candidate screening (E05, first half)

* **What**: 250 + 1000 runs over ten candidate layouts under three selection
  conditions on training seeds, with the candidate library and the training
  rule frozen.
* **Why**: to choose one layout on a declared rule instead of picking the one
  that happens to look best.
* **Result**: `L*` is the selected layout.
  `all_run_results.csv`, `layout_performance_summary.csv` under `run_screening_analysis/`.

### 2.2 Spatial-to-operational rank correlation

* **What**: rank correlation between the static spatial objective and the
  operational metrics across the candidate library.
* **Why**: the paper argues the two must be considered jointly; this measures
  how far apart they actually are.
* **Result**: `spatial_vs_operational_rank_correlation.csv`,
  `other_operational_metrics.csv`.

### 2.3 Independent test on unseen tasks (E05, second half)

* **What**: 800 runs = 4 layouts x 2 routing rules x 5 demand scenarios x
  20 seeds (72001-72020), on seeds that took no part in the selection.
* **Why**: the selection used training seeds; the reported gain must come from
  data the selection never saw.
* **Result**: reported as Table 4 of the paper - paired difference between
  `L*` and `M0` under R0: **-0.563 min mean waiting** (95 % [-0.697, -0.434]),
  **-3.685 min mean travel**, **+1.212 pp on-time**.
  `tables/simulation_paired.csv`, `run_screening_analysis/holdout_test_paired_differences.csv`.

### 2.4 Layout x routing-rule factorial F01 (E06)

* **What**: 1800 runs = 3 layouts (`M0`, `L2`, `L*`) x 6 routing rules
  (R0 strategic distance, R1 transit time, R2 equal-cost dispersion, R3 linear
  load, R4 inverse residual capacity, R5 convex load) x 5 scenarios x 20 seeds.
* **Why**: separates "the layout changed the outcome" from "the routing rule
  changed the outcome".
* **Result**: reported as Table 3 of the paper (the six rules by their
  per-edge cost) with the `M0 -> L2` control comparison as Appendix A.2.
  `tables/simulation_means.csv`, `tables/F19_heatmap.csv`.

### 2.5 Task-level split of the control comparison

* **What**: the `M0 -> L2` comparison broken down by task class.
* **Why**: an aggregate can hide offsetting effects between staff, visitor,
  inpatient and delivery traffic.
* **Result**: **staff -3.00, visitor +1.71, inpatient +2.04** - the aggregate
  improvement is not uniform across traffic classes.
  `tables/simulation_paired.csv`.

### 2.6 Archived routing comparison and difference-in-differences (E08)

* **What**: 600 routing runs (6 rules x 5 scenarios x 20 seeds, 801-820) and
  200 control runs (2 layouts x 2 rules x 5 scenarios x 10 seeds, 801-810),
  then a difference-in-differences: the routing gain measured on `L*` minus
  the routing gain measured on `M0`.
* **Why**: the obvious question is whether a better layout and a better
  routing rule can simply be added together.
* **Result**: **they cannot.**  The waiting DiD is **+0.420 min**
  (95 % [0.328, 0.523]) - the routing gain *shrinks* once the layout has been
  improved.  Reported as Table 5 of the paper.
* **Caution**: the emergency-time DiD interval contains zero, so the
  interaction is claimed for waiting, on-time rate and travel only.

### 2.7 Stress conditions (E07 / E10)

* **What**: 400 stress runs = 4 layouts x 2 rules x 5 conditions x 10 seeds (73001-73010),
  each condition read against a same-seed undisturbed control: demand x1.5,
  capacities x0.7, speeds x0.8, and their combination; plus a capacity-scaling
  sweep (100 runs = 5 scales x 2 rules x 10 seeds).
* **Why**: to find where the operational model stops being informative.
* **Result** (mean over the 8 layout x rule cells of each condition):
  control, demand x1.5 and speeds x0.8 all complete **100 %** of tasks;
  capacities x0.7 complete **98.6 %** (1280 failed tasks in total); the
  **combined** condition completes **90.5 %** with **12745 failed tasks** and
  roughly doubles mean waiting.  **This is where the paper shows its
  over-threshold term is a daily throughput proxy, not a calibrated
  congestion, contact or infection model.**
  `all_supplementary_experiments/E10_stress_summary.csv`, `E10_failure_reason_classes.csv`,
  `E10_failed_task_diagnostics.csv`, `E10_stress_paired_differences.csv`.

---

## Stage 3 - Reporting, figures and verification

### 3.1 Objective decomposition by department pair (E10)

* **What**: the full origin-destination objective recomputed pair by pair over
  1596 department pairs and split into improved / worsened / unchanged.
* **Why**: a single net number hides whether anything got worse.
* **Result**: for `M0 -> L2`, **28 pairs improve (-1139), 19 worsen (+576),
  1549 unchanged, net -563** (13670 -> 13107).  For `M0 -> L*`, 72 improve
  (-2972), 42 worsen (+1645), net -1327 (9.707 %).  Reported as Appendix A.3.
  `all_supplementary_experiments` archive, `hpc_batch/.../existing_objective_decomposition.csv`.
* **Caution**: neither decomposition accounts for relocation cost, equipment
  re-installation or lost clinic sessions.

### 3.2 Analysis, figures and independent verification (E11)

* **What**: recomputation of all full-OD scores, paired bootstrap intervals,
  every figure, and finally an independent verification pass.
* **Result**: **all 14 verification groups pass** -
  finite non-negative OD demand; all 30976 distance path pairs with 0 policy
  violations; all paths obey permissions; 12 / 12 enumeration matches; eight
  full layouts re-verified feasible; 1760 run records consistent with the JSON
  files; paired tasks identical across layouts; 0 route permission violations;
  event-trace time decomposition and capacity limits exact; 800 executed runs
  consistent with 960 cached aliases; polishing invariance over 10 pairs;
  area-sensitivity incumbents; 22 figures present with sources.
  `results/verification.json`.
* **A zero exit code alone is not sufficient evidence - `passed: true` is the
  acceptance flag.**

### 3.3 Driver and trace diagnostics

* **What**: native and micro traces of the routing engine, path listings, and
  serial-repeat timing of the strengthened solver.
* **Why**: to show the engine's behaviour is reproducible and not an artefact
  of one scheduling accident.
* **Result**: `tables/F06_paths.csv`, `F14_native_trace.csv`,
  `F16_micro_trace.csv`, `efficiency_serial_repeats.csv`.

---

## Coverage summary

| Stage | Experiments | Reported in the paper |
|---|---|---|
| 0 Preparation | 0.1-0.4 | correctness partly, sensitivity as a limitation |
| 1 Spatial search | 1.1-1.8 | 1.1 (Table 2, Fig. 3), 1.6 (A.4), 1.7 (Section 4) |
| 2 Operational | 2.1-2.7 | 2.3 (Table 4), 2.4 (Table 3, A.2), 2.6 (Table 5), 2.7 (Section 6.6) |
| 3 Reporting | 3.1-3.3 | 3.1 (A.3), 3.2 (reproducibility claim) |

Experiments **not** claimed in the paper but archived here because they were
really run: the full-archive audit (0.1), the solver benchmark and the
iteration-cap fix (0.2), `q` and mechanism sensitivity (0.4), starting-layout
sensitivity (1.2), the same-floor ablation (1.3), the from-scratch failure
(1.4), the centre-change limits (1.5), the complete-model negative result
(1.7), the scale study (1.8), candidate screening and rank correlation
(2.1-2.2), the task-class split (2.5), and the driver traces (3.3).

---

## Where things live

```
experiments/E01..E11/   one directory per experiment, with run.py + README.md
src/mf_hflp/           the proposed model and its solver driver
src/hammerfest/        the reference implementation, kept for comparison
scripts/               engine scripts of the locally reproducible batch
hpc_batch/             archived cluster batches and their analyses
tables/                every reported number as CSV
results/               per-run outputs, solutions, frozen inputs, verification
figures/               figures F01-F23 as PNG + vector PDF
tests/                 35 core regression tests
```

**[MAPPING.md](MAPPING.md)** maps each paper element to the code and the
stored output; **[EXPERIMENTS.md](EXPERIMENTS.md)** is this file.