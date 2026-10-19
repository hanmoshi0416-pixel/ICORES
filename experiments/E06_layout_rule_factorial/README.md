# E06 - Layout x routing-rule factorial experiment F01 (布局与路径规则因子实验)

| | |
|---|---|
| **Submission paper** | Table 3 (tab:rules); Section 6.3; Suppl. Table A.2 (tab:app-control), A.3 (tab:app-type) |
| **Thesis (结项论文)** | 表6-6 路径规则编号与成本定义; 表7-3 三种布局在不同路径规则下的运行均值; 图7-4 各类任务等待变化 |
| **Engine** | `scripts/research.py simulate then scripts/analyze.py` |
| **Runs** | F01: 1800 = 3 layouts x 6 rules x 5 scenarios x 20 seeds (74001-74020) |
| **Outputs** | tables/simulation_means.csv, tables/simulation_paired.csv, tables/F19_heatmap.csv, figures/F*.png|pdf |

## Reproduce

```bash
python experiments/E06_layout_rule_factorial/run.py
```

`--python /path/to/python3.12` selects a specific interpreter; the default is
the interpreter that launched the script.

## What this experiment does

Crosses three layouts (M0 as-built, L2 control, L* selected) with six
routing rules (R0 strategic distance, R1 transit time, R2 equal-cost
dispersion, R3 linear load, R4 inverse residual capacity, R5 convex load) over
five demand scenarios.

Table 3 of the submission paper defines the six rules by their per-edge cost.
Supplementary Table A.2 is the scenario-level summary of the M0 -> L2 control
comparison taken from this factorial, and A.3 breaks the same comparison down
by task type.  The interaction reported in Table 5 of the main paper comes from
the same records (see E08).

## Reading the numbers

R0 is not plain geometric shortest-path routing: it minimises the
product of edge length and the original program's strategic penalty (1.12 on
corridor edges for waste / restricted policies, 1.05 on elevator-hall edges for
clean / waste / restricted policies), while reported travel still accumulates
physical edge length.  R3, R4 and R5 share the same frozen training
utilisation and differ only in how the additional cost grows.  R5's convex penalty is
deliberately strong and makes waiting worse, so it is reported as a negative
result rather than a recommendation.
