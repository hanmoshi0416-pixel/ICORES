# E08 - Archived control-layout and archived routing comparisons (归档控制布局与选路对照)

| | |
|---|---|
| **Submission paper** | Suppl. Table A.2 (tab:app-control), A.3 (tab:app-type), A.4 (tab:app-main); Table 5 (tab:did) |
| **Thesis (结项论文)** | 表7-3 三种布局在不同路径规则下的运行均值; 表7-4 选定布局相对初始布局的配对差值; 表7-5 空间布局与路径规则的交互作用 |
| **Engine** | `scripts/research.py simulate then scripts/analyze.py (paired bootstrap)` |
| **Runs** | control 200 = 2 layouts x 2 rules x 5 scenarios x 10 seeds (801-810); routing 600 = 6 rules x 5 scenarios x 20 seeds (801-820) |
| **Outputs** | tables/simulation_paired.csv, tables/simulation_means.csv |

## Reproduce

```bash
python experiments/E08_archived_control_and_routing/run.py
```

`--python /path/to/python3.12` selects a specific interpreter; the default is
the interpreter that launched the script.

## What this experiment does

Two archived comparison records plus the difference-in-differences
analysis.  The control comparison asks what the earlier layer-by-layer layout
L2 (16 moved centres, objective 13670 -> 13107, -4.12 %) does to *operation*,
not just to the static objective: aggregate travel rises slightly, mean waiting
falls slightly, completion is essentially unchanged.

Supplementary Table A.4 is the full R3-minus-R0 comparison on the as-built
layout over all five scenarios and eight metrics with Holm-adjusted p-values
(20 paired seeds per cell).  Table 5 of the main paper then subtracts the
routing gain measured on L* from the routing gain measured on M0: the
difference-in-differences for mean waiting is +0.420 min with a 95 % interval
of [0.328, 0.523], i.e. the routing gain *shrinks* once the layout has been
improved, which is why layout and routing effects cannot be added.

## Reading the numbers

These are archived batch records (seed ranges 801-820 for routing and
801-810 for the control comparison), not new independent samples; batches are
never pooled.  The emergency-time difference-in-differences interval contains
zero, so the interaction is claimed for waiting, delivery on-time rate and
travel only, and each service metric is interpreted separately.
