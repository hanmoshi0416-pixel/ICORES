# E07 - Stress suite and capacity sweep (压力套件与容量扫描)

| | |
|---|---|
| **Submission paper** | Section 6.6; Suppl. Table A.1 (rows 8 and 11) |
| **Thesis (结项论文)** | 表7-9 压力试验失败原因; 表7-10 一致性核查; 补充实验 E10 |
| **Engine** | `scripts/research.py simulate (stress conditions) and completion_suite group E10` |
| **Runs** | stress suite 800 = 4 layouts x 2 rules x 5 conditions x 10 seeds, with and without the load filter; capacity sweep 100 = 5 scales x 2 rules x 10 seeds |
| **Outputs** | results/runs/*.json, tables/simulation_means.csv, hpc_batch/.../operation_results/ (E10) |

## Reproduce

```bash
python experiments/E07_stress_and_capacity_sweep/run.py
```

`--python /path/to/python3.12` selects a specific interpreter; the default is
the interpreter that launched the script.

## What this experiment does

Pushes the operation model until it breaks: demand x1.5, all edge
capacities x0.7, all flow speeds x0.8, and their combination, next to a
same-seed undisturbed control; plus a capacity-scaling sweep (0.02 in the
extreme case) that only tests when the load proxy becomes active.

This is where the paper's over-threshold term is shown to be a *daily
throughput proxy* and not a calibrated congestion, contact or infection model.
Section 6.6 reports which tasks fail and why, and the capacity sweep is
archived in the supplementary material.

## Reading the numbers

The 0.02 capacity multiplier is a stress setting used to activate the
proxy, not a real hospital calibration and not a recommended management
parameter.  Failure counts must be read together with completion rate and with
the on-time rate over *all* generated tasks, otherwise survivors-only reporting
inflates performance.
