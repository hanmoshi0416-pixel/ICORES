# E11 - Analysis, figures and independent verification (汇总绘图与独立验收)

| | |
|---|---|
| **Submission paper** | All figures (fig:*); Suppl. A.1 coverage note; the reproducibility claim itself |
| **Thesis (结项论文)** | 表3-3 数据/模型/程序模块来源; 表7-10 一致性核查 |
| **Engine** | `scripts/analyze.py, scripts/report.py, scripts/verify.py, scripts/check_environment.py` |
| **Runs** | 1 each (deterministic recomputation; 35 core tests + 14 independent verification groups) |
| **Outputs** | figures/F01..F23.{png,pdf}, tables/*.csv, 论文插入材料/, results/verification.json, manifests/ |

## Reproduce

```bash
python experiments/E11_analysis_figures_and_verification/run.py
```

`--python /path/to/python3.12` selects a specific interpreter; the default is
the interpreter that launched the script.

## What this experiment does

Recomputes the full-OD scores, builds the paired bootstrap intervals,
renders every figure, regenerates the Chinese result report and the paper
insertion material, and finally re-runs the independent verification: it
recomputes objectives from the saved solutions, checks spatial feasibility,
checks trajectories, checks alias reuse and checks completeness of the
delivery.

`results/verification.json` -> `passed` is the acceptance flag.  A zero exit
code alone is not sufficient evidence.

## Reading the numbers

`scripts/verify.py` is a scientific acceptance check and
`scripts/check_hashes.py` is a read-only integrity check; they serve different
purposes and neither rewrites the other's record.  Figures are written as both
PNG and vector PDF; F15 shows explicit centres and is not a buildable area
partition, and the heat map is an occupancy-load map, not an infection map.
