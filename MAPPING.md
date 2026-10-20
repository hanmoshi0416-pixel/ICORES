# Paper <-> thesis <-> code map

One row per reported artefact.  "Submission" refers to
*Beyond Weighted Distance: Layout and Routing in a Multi-Floor Hospital*
(ICORES 2027); "Thesis" refers to the 结项论文
`【最终版】未来学者计划项目结项论文_未来医院.pdf`.

**Submission format (confirmed by the ICORES secretariat).**  Only one PDF
is accepted, no separate supplementary material, and the character count
includes references and appendices (figures are not counted).  Everything
therefore lives in a single PDF: main body Tables 1-5 plus an appendix with
Tables A.1-A.4.  Records that did not fit the character budget are cited to
this repository in Section 7.3 "Code and Data Availability".

## 1. Main paper

| Submission | Content | Thesis table | Experiment | Code | Artefact |
|---|---|---|---|---|---|
| **Table 1** `tab:case` | Case scale and area conditions: 5 floors, 88 positions, 57 departments, demand/capacity 16279 / 16280 m2, relaxation s = 0.08 (-> 17582.4 m2), floor areas 4820 / 4370 / 3370 / 2720 / 1000 m2 | 表3-1 重建案例的基本规模与原始面积 | E01 | `scripts/research.py prepare`; `data/base/hammerfest_case_bundle.json` | `results/frozen/config.json` |
| **Table 2** `tab:search` | Complete-layout objective, B1 / B2 / B3 / P1 at 180 s and 600 s, 12 runs each, mean / best / worst | 表5-1 空间布局正式比较结果 | E02 | `hpc_batch/.../analyze_formal.py --phase formal_v2` | `hpc_batch/空间布局实验重设计_20260929/正式实验分析/方法汇总.csv` |
| **Table 3** `tab:rules` | Six routing rules R0-R5 by per-edge cost | 表6-6 路径规则编号与成本定义 | E06 | `src/mf_hflp/sim/scenarios.py`, `src/mf_hflp/sim/network.py` | `tables/simulation_means.csv` |
| **Table 4** `tab:indep` | Independent test, L* minus M0: mean difference, 95 % CI, Holm-adjusted p | 表7-2 正式候选相对M0的独立测试结果; 表7-4 配对差值 | E05 | `scripts/research.py simulate` -> `scripts/analyze.py` | `tables/simulation_paired.csv` |
| **Table 5** `tab:did` | Difference-in-differences: routing gain (R3 - R0) on L* minus the same gain on M0, 20 seed-level pairs | 表7-5 空间布局与路径规则的交互作用 (差中之差 0.420, 95 % CI [0.328, 0.523]) | E08 | `scripts/research.py simulate` -> `scripts/analyze.py` | `tables/simulation_paired.csv` |
| **Figure 3** `fig:search` | Search configurations under equal budgets, mean with best-worst range | 图5-1 | E02 | `analyze_formal.py --figures` | `正式实验分析/F01_空间目标分布.*` |
| **Figure 2** `fig:building` | Five-floor case building, 88 positions, elevator groups, entrances | 图3-1 | E01 | `scripts/research.py prepare` | `figures/` |

## 2. Appendix of the submission PDF (Tables A.1-A.4)

The appendix is inside the single submission PDF, not a separate supplement.

| App. | Content | Thesis table | Experiment | Code | Artefact |
|---|---|---|---|---|---|
| **A.1** `tab:app-coverage` | Experiment batches behind every reported comparison, with run counts and seed ranges | 表7-1 运行验证安排; 表3-3 数据/模型/程序模块来源 | all | see below | `results/verification.json` |
| **A.2** `tab:app-control` | Control-layout comparison M0 -> L2 by routing rule (scenario-level summary) | 表7-3 三种布局在不同路径规则下的运行均值 | E06 / E08 | `research.py simulate` -> `analyze.py` | `tables/simulation_means.csv` |
| **A.3** `tab:app-pairs` | Objective decomposition of the control comparison by department pair: 28 improved (-1139), 19 worsened (+576), 1549 unchanged, net -563, 13670 -> 13107 | 表5-3 正式候选空间目标的分项变化 (L*: 72 / 42 / 1482, net -1327) | E10 | `scripts/analyze.py` | `hpc_batch/空间布局实验重设计_20260929/已有空间目标分解.csv` |
| **A.4** `tab:app-feas` | Feasibility (3/3 repeats) by relaxation and centre freedom: 0 / 4 / 6 / 7 / 8 / 10 / 12 % | 表5-4 固定楼层归属下的面积可行性 | E03 | `scripts/area_sensitivity.py`; cluster group E07 | `tables/area_fixed_centers.csv` |

### Material that left the appendix to fit the character budget

These were appendix tables of an earlier draft.  In the single-PDF version they
are folded into the body text or cited to this repository, so a reader following
the old numbering should use the pointer below.

| Was | Content | Now |
|---|---|---|
| A.3 `tab:app-type` | Task-level deltas for the control comparison under the distance rule (staff -3.00, visitor +1.71, inpatient +2.04) | body text, Appendix "Reading the Tables" |
| A.4 `tab:app-main` | Full R3-minus-R0 comparison on the as-built layout, 20 paired seeds per cell, all five scenarios | **repository** (`tables/simulation_paired.csv`, `results/runs/` seeds 801-820); body Table 5 reports the waiting column as a difference-in-differences |
| A.7 `tab:app-network` | Network composition and edge capacities (corridor 118/18, door 100/8, lift 40/4, lift hall 20/5, internal 154/10, inferred 9/14, service port 8/12) | body text, Section 5.1 (corridor 18, internal 10, door 8, lift hall 5, lift 4); full edge list in `tables/network_edges.csv` |
| A.8 `tab:app-flows` | Four flow classes, task types and execution rights | body text, Section 5.2 |
| A.9 `tab:app-scen` | Scenario multipliers applied to baseline task volumes | body text, Section 5.2 |
| (archived capacity sweep) | 5 scales x 2 rules x 10 seeds | **repository** (`results/runs/` seeds 841-850) |

## 3. Batches listed in Appendix Table A.1

| Batch (A.1 row) | Design | Runs | Experiment | Where |
|---|---|---|---|---|
| From-scratch floor assignment | 3 variants x 10 seeds | 30 | E04 | cluster group E08 |
| Search configurations | 4 starts x 3 seeds x 2 budgets | 96 jobs | E02 | `hpc_batch/.../results/formal_v2/` |
| Area-relaxation feasibility | 7 relaxations x 2 centre settings x 3 repeats | 42 | E03 | cluster group E07 |
| Relocation-count limits | 6 limits x 3 seeds | 18 | E04 | cluster group E11 |
| Candidate screening | 10 candidates, 3 selection conditions | 250 + 1000 | E05 | `results/runs/` |
| Independent test | 4 layouts x 2 rules x 5 scenarios x 20 seeds | 800 | E05 | `results/runs/` (seeds 72001-72020) |
| Factorial F01 | 3 layouts x 6 rules x 5 scenarios x 20 seeds | 1800 | E06 | `results/runs/` (seeds 74001-74020) |
| Stress suite | 4 layouts x 2 rules x 5 conditions x 10 seeds, with/without load filter | 800 | E07 | `results/runs/`, `hpc_batch/.../operation_results/` |
| Archived control comparison | 2 layouts x 2 rules x 5 scenarios x 10 seeds | 200 | E08 | `results/runs/` (seeds 801-810) |
| Archived routing comparison | 6 rules x 5 scenarios x 20 seeds | 600 | E08 | `results/runs/` (seeds 801-820) |
| Archived capacity sweep | 5 scales x 2 rules x 10 seeds | 100 | E07 | `results/runs/` (seeds 841-850) |

Small-instance correctness checks (Section 4.5 of the submission) use
exhaustive enumeration instead of seed replicates and are therefore not listed
in A.1; they are produced by `scripts/research.py small`
(`tables/small_correctness.csv`, `tables/enumeration_all_assignments.csv`).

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
| Bootstraph resampling seed | 20260925, 10 000 paired resamples |
| Configurations A-D | A = common paths, no penalty; B = class-specific paths, no penalty; C = common paths, with penalty; D = class-specific paths, with penalty |
| `full_*` | 57 x 88 MILP, q = 10, rho in {0, 10}, beta = 0, 1440 min, common initial solution M0 |
| `local_*` | added heuristic, q = 100, at most 60 allocation feasibility checks, 6 rounds, 10 s per check |
