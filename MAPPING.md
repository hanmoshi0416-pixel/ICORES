# Paper-to-code map (ICORES 2027 camera-ready)

One row per artefact in the camera-ready paper *Joint Effects of Department Relocation and Routing
Policies on In-Hospital Transport*. For each row: what the paper shows, which experiment
produced it, which code runs it, and where the stored output lives.

The camera-ready version has **nine main-body tables and five figures**.
The appendix was removed to meet the 20-page limit; per-run records, the
objective decomposition, the full feasibility table and the process replay
remain in this repository. Section 7.2 of the paper points readers here.

## 1. Main-body tables

| Paper element | Content | Experiment | Code | Stored output |
|---|---|---|---|---|
| **Table 1** `tab:notation` | Symbols, including $Q_i$, indexing sets and decision variables | E01 | `scripts/research.py prepare` | `results/frozen/config.json` |
| **Table 2** `tab:methods` | Executable description of B1/B2/B3/P1 | E09 | `hpc_batch/hospital_spatial_hpc_20260929/benchmark/solver_benchmark.py` | `hpc_batch/.../benchmark/formal_jobs.csv` |
| **Table 3** `tab:search` | Complete-layout objective at 180 s and 600 s, 12 runs per cell | E09 | `analyze_formal.py --phase formal_v2` | `tables/solver_results.csv` |
| **Table 4** `tab:rules` | Six routing rules and their edge costs | E06 | `src/mf_hflp/sim/scenarios.py`, `src/mf_hflp/sim/network.py` | `tables/network_edges.csv` |
| **Table 5** `tab:indep` | Independent test, $L^{*}-M_0$, 95 % CI and Holm-adjusted p | E05 | `scripts/research.py simulate` -> `scripts/analyze.py` | `tables/simulation_paired.csv` |
| **Table 6** `tab:did` | Difference-in-differences, 20 seed-level pairs (0.420 min, CI [0.328, 0.523]) | E06 | `scripts/research.py simulate` -> `scripts/analyze.py` | `tables/simulation_paired.csv` |
| **Table 7** `tab:demand` | Demand perturbations: wait / completion / on-time differences | new batch | see `docs/demand_lift_protocol.md` | `results/demand_lift_20261209/论文表1_需求扰动.csv`, `配对差_全量.csv` |
| **Table 8** `tab:lift` | Elevator-time sensitivity, 120 runs | new batch | see `docs/demand_lift_protocol.md` | `results/demand_lift_20261209/论文表2_电梯敏感性.csv` |
| **Table 9** `tab:stress` | Completion under combined stress, paired seeds | E07 | `scripts/research.py simulate` -> `scripts/analyze.py` | `E10_stress_paired_differences.csv`, `E10_failed_task_diagnostics.csv` |

Case numbers quoted in Section 3.1 are no longer tabulated: five floors, 57
departments, 88 positions, 16279 / 16280 m2 demand / capacity, floor areas
4820/4370/3370/2720/1000 m2, $s=0.08$ giving 17582.4 m2. Source:
`results/frozen/config.json` and `results/demand_lift_20261209/Qi_88.csv`.

## 2. Main-body figures

| Paper element | Content | Experiment | Code | Stored output |
|---|---|---|---|---|
| **Figure 1** `fig:framework` | Same patient, same departments, same order; positions change, route length 1.00 vs 1.51 | E01 | `scripts/research.py prepare` | `figures/paper/fig_framework.pdf` |
| **Figure 2** `fig:building` | Five-floor case building, 88 positions, lift groups and entrances | E01 | `hpc_batch/hospital_spatial_hpc_20260929/layout_renderer/` | `figures/paper/fig_building.pdf` |
| **Figure 3** `fig:search` | Search comparison, mean with best-worst whiskers | E09 | `analyze_formal.py --figures` | `figures/paper/fig_search.pdf`; source `hpc_batch/.../F01_spatial_objective_distribution.*` |
| **Figure 4** `fig:layout` | Department footprints of $L^{*}$ | E09 | `render_best_layout.py` | `figures/paper/fig_layout.pdf` |
| **Figure 5** `fig:results` | (a) independent-test paired differences; (b) routing gain before and after relocation | E05 / E06 | `scripts/analyze.py` | `figures/paper/fig_results.pdf`; source CSV `tables/simulation_paired.csv` |

A run-level process replay of the selected layout is available as
`src/mf_hflp/visualization_service.py` and the accompanying HTML viewer. It
is a process visualisation, not a statistical result, and is deliberately not
a paper figure. Alt text for all five figures is in
`figures/paper/DescriptionTexts.txt`.

## 3. Numbers quoted in running text but not tabulated

| Claim | File |
|---|---|
| Network: 266 nodes, 449 edges, capacities and strategy penalties | `tables/network_edges.csv` |
| Inferred connectors: nine same-floor links, capacity 14 task-load units each; length = Euclidean distance between endpoints (eight approx. 3.57 m, one approx. 14.08 m), assigned in `src/mf_hflp/sim/network.py` | `tables/network_edges.csv` (category `inferred_connector`; column `capacity` = 14.0, column `distance` = length) |
| Pair decomposition of $L^{*}$: 72 improve (-2972), 42 worsen (+1645) | `existing_objective_decomposition.csv` |
| Area feasibility by relaxation and centre freedom | `tables/area_fixed_centers.csv` |
| Correctness checks on 6/10/14-department instances | `tables/small_correctness.csv`, `E09_six_department_exhaustive_crosscheck.csv` |
| Sensitivity to $\alpha$ and time step $\Delta$ | `tables/technical_sensitivity.csv` |
| Candidate selected by lowest waiting alone | `candidate_list_spatial_screening.csv` |
| Flow co-occupancy by class pair | `other_operational_metrics.csv` |
| Frozen input hashes and task-set digests | `manifests/`, `results/verification.json` |
| Stress failure classes (Sec. 6.6): capacity x0.7 -> 1,280 with no feasible route; combined -> 1,848 no feasible route + 10,897 visitor/outpatient with a route but unfinished by min 1,800 (12,745); counted over 4 layouts x 2 rules x 10 seeds | `E10_failure_reason_classes.csv`, `E10_failed_task_diagnostics.csv` |
| Scenario weighting and punctuality precision; Table 6 rerun intervals | `docs/round3_reporting_notes.md` |

## 4. Batches

| Batch | Design | Runs | Experiment | Where |
|---|---|---|---|---|
| From-scratch floor assignment | 3 variants x 10 seeds | 30 | E04 | cluster group E08 |
| Search configurations | 4 starts x 3 seeds x 2 budgets | 96 jobs | E09 | `hpc_batch/hospital_spatial_hpc_20260929/results/formal_v2/` |
| Area-relaxation feasibility | 7 relaxations x 2 centre settings x 3 repeats | 42 | E03 | cluster group E07 |
| Relocation-count limits | 6 limits x 3 seeds | 18 | E04 | cluster group E11 |
| Candidate screening | 10 candidates, 3 selection conditions | 250 + 1000 | E05 | `results/runs/` |
| Independent test | 4 layouts x 2 rules x 5 scenarios x 20 seeds | 800 | E05 | `results/runs/` (seeds 72001--72020) |
| Factorial experiment | 3 layouts x 6 rules x 5 scenarios x 20 seeds | 1800 | E06 | `results/runs/` (seeds 74001--74020) |
| Stress suite | 4 layouts x 2 rules x 5 conditions x 10 seeds (73001--73010) | 400 | E07 / E10 | `E10_all_400_simulations.csv`, `E10_stress_summary.csv`, `E10_failed_task_diagnostics.csv` |
| Demand perturbations | 2 layouts x 2 rules x 10 seeds x 6 levels | 240 | new | `results/demand_lift_20261209/` (seeds 81001--81010) |
| Elevator-time sensitivity | 2 layouts x 2 rules x 10 seeds x 3 levels | 120 | new | `results/demand_lift_20261209/` (seeds 81001--81010) |
| Archived control comparison | 2 layouts x 2 rules x 5 scenarios x 10 seeds | 200 | E08 | `results/runs/` (seeds 801--810) |
| Archived routing comparison | 6 rules x 5 scenarios x 20 seeds | 600 | E08 | `results/runs/` (seeds 801--820) |
| Archived capacity sweep | 5 scales x 2 rules x 10 seeds | 100 | E07 | `results/runs/` (seeds 841--850) |

The small-instance correctness checks of Section 4.5 use exhaustive
enumeration rather than seed replicates and are therefore not listed above.
`run_all.py` executes the reproducible subset in the documented order;
cluster batches are archived and their analyses can be re-run locally.

## 5. Reproducing one configuration

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt
python experiments/E11_analysis_figures_and_verification/run.py --python .venv/bin/python
python experiments/E02_search_configurations/run.py --python .venv/bin/python
```

Each `experiments/E*/run.py` accepts `--python <interpreter>` and resolves
paths relative to the repository root. `README.md` lists the full layout;
`ENVIRONMENT.md` records solver versions, licence constraints and known limits.
For the new perturbation batch, follow `docs/demand_lift_protocol.md`; the
four CLI switches default to neutral values and do not change frozen results.
