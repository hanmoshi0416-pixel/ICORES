# Paper to code map



One row per artefact reported in the ICORES 2027 submission

*Beyond Weighted Distance: Layout and Routing in a Multi-Floor Hospital*.

For each row: what the paper shows, which experiment produces it, which code

runs it, and where the stored output lives.



The submission is a single PDF: main-body Tables 1-5 and Figures 1-6, plus

Appendix Tables A.1-A.4.  Section 7.3 of the paper points readers here for the

per-run records that are too large to print.



## 1. Main body



| Paper element | Content | Experiment | Code | Stored output |

|---|---|---|---|---|

| **Table 1** `tab:case` | Case scale and area conditions: 5 floors, 88 positions, 57 departments, demand/capacity 16279 / 16280 m2, relaxation s = 0.08 (-> 17582.4 m2), floor areas 4820 / 4370 / 3370 / 2720 / 1000 m2 | E01 | `scripts/research.py prepare`; `data/base/hammerfest_case_bundle.json` | `results/frozen/config.json` |

| **Table 2** `tab:search` | Complete-layout objective, B1 / B2 / B3 / P1 at 180 s and 600 s, 12 runs each, mean / best / worst | E02 | `hpc_batch/hospital_spatial_hpc_20260929/analyze_formal.py --phase formal_v2` | `method_summary.csv` |

| **Table 3** `tab:rules` | Six routing rules R0-R5 by per-edge cost | E06 | `src/mf_hflp/sim/scenarios.py`, `src/mf_hflp/sim/network.py` | `tables/simulation_means.csv` |

| **Table 4** `tab:indep` | Independent test, L* minus M0: mean difference, 95 % CI, Holm-adjusted p | E05 | `scripts/research.py simulate` -> `scripts/analyze.py` | `tables/simulation_paired.csv` |

| **Table 5** `tab:did` | Difference-in-differences: routing gain (R3 - R0) on L* minus the same gain on M0, 20 seed-level pairs (0.420, 95 % CI [0.328, 0.523]) | E08 | `scripts/research.py simulate` -> `scripts/analyze.py` | `tables/simulation_paired.csv` |

| **Figure 1** `fig:framework` | Research scope, validation levels and the evidence chain of the study | E01 | `scripts/research.py prepare` | `figures/F01.pdf` |

| **Figure 2** `fig:building` | Five-floor case building, 88 positions, elevator groups, entrances | E01 | `scripts/research.py prepare`; `hpc_batch/hospital_spatial_hpc_20260929/layout_renderer/` | `hpc_batch/hospital_spatial_hpc_20260929/layout_renderer/data/` |

| **Figure 3** `fig:search` | Search configurations under equal budgets, mean with best-worst range | E02 | `analyze_formal.py --figures` | `hpc_batch/spatial_experiment_redesign_20260929/formal_experiments/F01_spatial_objective_distribution.*` |

| **Figure 4** `fig:layout` | Department footprints of the selected layout, one common scale | E02 | `hpc_batch/hospital_spatial_hpc_20260929/render_best_layout.py` | `hpc_batch/spatial_experiment_redesign_20260929/formal_experiments/best_observed_layout_drawings/` |

| **Figure 5** `fig:view` | The visualisation tool and its floor plans | E01 | `src/mf_hflp/visualization_service.py` | `figures/F15.pdf` |

| **Figure 6** `fig:results` | Paired effects of the selected layout against the historical start | E05 / E08 | `scripts/research.py simulate` -> `scripts/analyze.py` | `figures/F17.pdf` |



## 2. Appendix (Tables A.1-A.4)



| Appendix table | Content | Experiment | Code | Stored output |

|---|---|---|---|---|

| **A.1** `tab:app-coverage` | Experiment batches behind every reported comparison, with run counts and seed ranges | all | see Section 3 below | `results/verification.json` |

| **A.2** `tab:app-control` | Control-layout comparison M0 -> L2 by routing rule (scenario-level summary) | E06 / E08 | `research.py simulate` -> `analyze.py` | `tables/simulation_means.csv` |

| **A.3** `tab:app-pairs` | Objective decomposition of the control comparison by department pair: 28 improved (-1139), 19 worsened (+576), 1549 unchanged, net -563, 13670 -> 13107 | E10 | `scripts/analyze.py` | `existing_objective_decomposition.csv` |

| **A.4** `tab:app-feas` | Feasibility (3/3 repeats) by relaxation and centre freedom: 0 / 4 / 6 / 7 / 8 / 10 / 12 % | E03 | `scripts/area_sensitivity.py`; cluster group E07 | `tables/area_fixed_centers.csv` |



Numbers that the paper quotes in running text but does not tabulate are in the

same files: network composition and edge capacities in

`tables/network_edges.csv`, task classes and scenario multipliers in

`data/simulation/scenarios.json`, and the full per-indicator R3-minus-R0

comparison in `tables/simulation_paired.csv`.



## 3. Batches listed in Table A.1



| Batch | Design | Runs | Experiment | Where |

|---|---|---|---|---|

| From-scratch floor assignment | 3 variants x 10 seeds | 30 | E04 | cluster group E08 |

| Search configurations | 4 starts x 3 seeds x 2 budgets | 96 jobs | E02 | `hpc_batch/hospital_spatial_hpc_20260929/results/formal_v2/` |

| Area-relaxation feasibility | 7 relaxations x 2 centre settings x 3 repeats | 42 | E03 | cluster group E07 |

| Relocation-count limits | 6 limits x 3 seeds | 18 | E04 | cluster group E11 |

| Candidate screening | 10 candidates, 3 selection conditions | 250 + 1000 | E05 | `results/runs/` |

| Independent test | 4 layouts x 2 rules x 5 scenarios x 20 seeds | 800 | E05 | `results/runs/` (seeds 72001-72020) |

| Factorial F01 | 3 layouts x 6 rules x 5 scenarios x 20 seeds | 1800 | E06 | `results/runs/` (seeds 74001-74020) |

| Stress suite | 4 layouts x 2 rules x 5 conditions x 10 seeds, with/without load filter | 800 | E07 | `results/runs/`, `hpc_batch/hospital_spatial_hpc_20260929/operation_results/` |

| Archived control comparison | 2 layouts x 2 rules x 5 scenarios x 10 seeds | 200 | E08 | `results/runs/` (seeds 801-810) |

| Archived routing comparison | 6 rules x 5 scenarios x 20 seeds | 600 | E08 | `results/runs/` (seeds 801-820) |

| Archived capacity sweep | 5 scales x 2 rules x 10 seeds | 100 | E07 | `results/runs/` (seeds 841-850) |



The small-instance correctness checks of Section 4.5 use exhaustive enumeration

rather than seed replicates and are therefore not listed in Table A.1; they are

produced by `scripts/research.py small` (`tables/small_correctness.csv`,

`tables/enumeration_all_assignments.csv`).



## 4. Seed and configuration conventions



| Item | Value |

|---|---|

| Training seeds | 1-10 (baseline scenario) |

| Test seeds | 101-120 (independent test), 101-110 for perturbation and legacy-engine controls |

| Search seeds (cluster) | 201, 202, 203 |

| Feasibility repeats | 301, 302, 303 |

| Independent test | 72001-72020 |

| Factorial F01 | 74001-74020 |

| Archived routing | 801-820; archived control 801-810; capacity sweep 841-850 |

| Bootstrap resampling seed | 20260925, 10 000 paired resamples |

| Configurations A-D | A = common paths, no penalty; B = class-specific paths, no penalty; C = common paths, with penalty; D = class-specific paths, with penalty |

| `full_*` | 57 x 88 MILP, q = 10, rho in {0, 10}, beta = 0, 1440 min, common initial solution M0 |

| `local_*` | added heuristic, q = 100, at most 60 allocation feasibility checks, 6 rounds, 10 s per check |

