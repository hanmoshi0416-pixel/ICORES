# Demand-perturbation and elevator-time sensitivity batch

This note describes the 360 new runs that support Tables 7 and 8 of the
camera-ready paper (Sections 6.4--6.5). The original archived outputs and the
validation report are in `results/demand_lift_20261209/`.

## Design

| Factor | Levels | Runs | Paper |
|---|---|---|---|
| Type mix (`--mix`) | 0.7, 1.3 | 2 x 80 = 160 | Table 7 |
| Release/deadline shift (`--shift`, min) | -60, +60 | 2 x 80 = 160 | Table 7 |
| Service time (`--service`) | 0.8, 1.2 | 2 x 80 = 160 | Table 7 |
| Elevator time (`--lift`) | 0.8, 1.0, 1.2 | 3 x 40 = 120 | Table 8 |

Each demand cell is 2 layouts (M0, B1_other = L*) x 2 rules (R0 distance,
R3 linear) x 2 levels x 10 seeds. Seeds are 81001--81010, disjoint from the
independent test (72001--72020) and factorial F01 (74001--74020) batches.
The lift cells have 2 layouts x 2 rules x 10 seeds; the 1.0 level was rerun
on 81001--81010 rather than reusing the F01 outputs, so paired differences are
computed on identical seed batches.

`--mix` scales all fifteen task-type multipliers together; it changes the task
count (779 at 0.7, 1115 at baseline, 1450 at 1.3), not only the composition.
`--shift` moves every release and deadline by the same offset (wrap at 1440,
deadline capped at 1800); the two directions coincide to three decimals, so
the paper reports one `+/-60 min` row. `--service` multiplies per-stop service
times and rounds to the nearest integer. `--lift` scales both elevator terms
(wait and per-floor time) and leaves route lengths unchanged. Layouts and the
frozen load prior are fixed; no re-training was done.

## Code changes needed to reproduce

The frozen simulator does not expose these factors on the command line. Add
four arguments to the operation-run parser and thread them into task
generation and network construction:

```python
p.add_argument('--mix', type=float, default=1.0)
p.add_argument('--shift', type=int, default=0)
p.add_argument('--service', type=float, default=1.0)
p.add_argument('--lift', type=float, default=1.0)
```

Scale the fifteen `multipliers` in the scenario copy by `mix`, shift
`release_time` and `deadline` by `shift`, round `dwell_after_stop` by
`service`, and build the network with scaled elevator terms:

```python
info = op.DATA['dataset_info'].get('footprint', {})
net = HospitalNetwork(
    op.DATA['layout'], op.DATA['distance'], alloc,
    op.DATA['dataset_info'].get('functions', {}),
    float(info.get('elevator_wait_units', 2)) * lift,
    float(info.get('elevator_per_floor_units', 1)) * lift,
    external_port_reference_allocation=op.DATA['alloc_1'])
```

Do not use `--speed` as a substitute: it changes walking speed only and leaves
elevator time untouched. The four arguments default to their neutral values,
so the frozen baseline is unchanged.

## Commands

```bash
for mix in 0.7 1.3; do for lay in M0 B1_other; do for rule in distance linear; do
  for s in {81001..81010}; do
    python run.py --layout "$lay" --rule "$rule" --scenario baseline \
      --seed "$s" --mix "$mix" --shift 0 --service 1.0 --lift 1.0
  done; done; done; done

for sh in -60 60; do ... --shift "$sh" ...; done
for sv in 0.8 1.2; do ... --service "$sv" ...; done
for lf in 0.8 1.0 1.2; do ... --lift "$lf" ...; done
```

`B1_other` is the selected layout $L^{*}$ in the paper. Each level is
2 layouts x 2 rules x 10 seeds = 40 runs; three demand levels give 240 and the
three lift levels give 120, so 360 runs in total.

## Audit and statistics

The run manifest and summary are in `results/demand_lift_20261209/`:

| File | Use |
|---|---|
| `全部新运行.csv` | 360-run manifest with configuration, audit flags, task SHA-256 and metrics |
| `配对差_全量.csv` | paired differences for every level, rule and metric |
| `论文表1_需求扰动.csv` | source of paper Table 7 (two shift directions are identical and merged) |
| `论文表2_电梯敏感性.csv` | source of paper Table 8 |
| `Qi_88.csv` | 88 position areas; unrounded sum 16280 m2, at s = 0.08 sum 17582.4 m2 |
| `校验报告.txt` | acceptance report: 360/360 runs, 0 audit failures, 0 task-hash mismatches |

Differences are $L^{*} - M_0$ paired on seed: mean over 10 seed-level pairs.
Intervals are 2000-resample percentile bootstrap intervals (seed 20271205),
descriptive only; no p-values are reported for this batch. `mix` scales all
15 type multipliers, so task counts change (779 / 1450 against 1115); `shift`
wraps start times on 1440 min and caps deadlines at 1800 min; `service` rounds
scaled dwell times; `lift` scales both elevator terms and is re-run at factor
1.0 with seeds 81001--81010 rather than reusing the main batch.

Environment: Python 3.12.16, numpy 2.5.3, pandas 3.0.6, PuLP 3.3.2,
highspy 1.15.1, matplotlib 3.11.2, pillow 12.3.0. The frozen input bundle
matches the original 8594-file delivery byte-for-byte.
