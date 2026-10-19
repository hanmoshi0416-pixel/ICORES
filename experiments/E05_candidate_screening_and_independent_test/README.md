# E05 - Candidate screening and independent test (候选筛选与独立测试)

| | |
|---|---|
| **Submission paper** | Table 4 (tab:indep); Section 6.1; Suppl. Table A.1 (rows 5 and 6) |
| **Thesis (结项论文)** | 表7-1 空间布局更新后的运行验证安排 (候选筛选 250/1000, 原独立测试 800); 表7-2 正式候选相对M0的独立测试结果 |
| **Engine** | `scripts/research.py simulate (independent test) and scripts/analyze.py` |
| **Runs** | screening 250 + 1000; independent test 800 = 4 layouts x 2 rules x 5 scenarios x 20 seeds (72001-72020) |
| **Outputs** | results/runs/*.json, tables/simulation_means.csv, tables/simulation_paired.csv, tables/simulation_runs.csv |

## Reproduce

```bash
python experiments/E05_candidate_screening_and_independent_test/run.py
```

`--python /path/to/python3.12` selects a specific interpreter; the default is
the interpreter that launched the script.

## What this experiment does

Ten candidate layouts are screened on training seeds under three
selection conditions, and the selected layout is then tested on seeds that took
no part in the selection.  The independent test runs four layouts x two routing
rules (R0, R3) x five demand scenarios x twenty seeds.

Table 4 of the submission paper reports the paired difference between the
selected layout L* and the as-built layout M0, with 95 % intervals and
Holm-adjusted p-values, for mean waiting, emergency total time, delivery
on-time rate and mean travel.  The thesis version of the same numbers is
表7-2 (-0.5630 min waiting under R0, -3.6845 min travel, +1.2120 percentage
points on-time).

## Reading the numbers

Comparisons are always paired on identical scenario and identical seed,
so the two layouts serve exactly the same task list.  Intervals are 10 000
seed-level paired bootstrap resamples with a fixed resampling seed
(20260925); they are per-item descriptive intervals without multiplicity
correction inside an item - the Holm-adjusted p-values are the confirmatory
quantities.  Delivery on-time rate keeps failed tasks in the denominator.
