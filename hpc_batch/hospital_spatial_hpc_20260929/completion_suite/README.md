# E01-E11 supplementary experiment execution notes

This batch fills the gaps in the original spatial experiment plan; the
previous batch of E02/E04/E05/E06 and the corresponding raw results are not
overwritten.  The formal supplementary protocol is `protocol.json`; the
inputs, the code hashes and all 272 jobs were frozen before execution, and
the main array job is 63083793.

## Job matrix

|ID|Content of this batch|Scale|
|---|---|---:|
|E01|Registration of all identifiable historical spatial solutions and of the simulation centre mappings, common-model audit, deduplication|read-only local scan, no solve|
|E03|Same-floor group of 6 departments, compared with the previous round's P1 and B3|4 starts x 3 seeds x 600 s = 12 runs|
|E07|0/4/6/7/8/10/12 % area; centres fixed and released, floors fixed|7 x 2 x 3 = 42 runs, 600 s cap per run|
|E08|From-scratch floor assignment; single, multiple candidates, diagnosis feedback|3 methods x 10 seeds = 30 runs, 600 s cap per run|
|E09|Synthetic instances of 6/10/14 departments, 10 cases per level|30 instances x 5 solver configurations = 150 runs|
|E10|Four frozen layouts; single and combined stress conditions and a control|4 x 5 conditions x 10 seeds x 2 path rules = 400 simulations, in 20 jobs|
|E11|At most 0/4/8/12/16/unlimited centres moved|6 x 3 seeds x 600 s = 18 runs|

The E03 same-floor group must keep 6 movable departments.  floor_5 has only 4
departments whose centres are not locked, so it cannot be drawn as a
same-floor group; the other four floors have 16, 14, 12 and 9 respectively.
This comparison includes a change in the selectable range of the groups, so
it cannot be claimed that only the cross-floor coordination factor was
isolated.

The E09 complete fixed-floor MILP reference has a time limit of 120 s, and
B1/B2/B3/P1 all have 60 s.  It tests solution quality within the same
feasible region; it cannot be claimed to establish the global optimum of the
free-floor case or generalisation to real hospitals.  The three sizes are
pre-defined by the constructor; all instances are retained and no hard case
was removed.

E07 is a pure feasibility solve with no minimisation of spatial distance.
Its output objective only describes feasible layouts; the "best objective"
must not be compared across different area levels on that basis.  Settings
such as 0 % and 4 % whose infeasibility has already been proved by a
necessary condition may exit early; repeated solves are not different
hospitals, and no statistical significance should be computed for a
determinate area contradiction.

The common objective of the E08 upper level is the weighted floor distance
plus a very small fixed seed perturbation, and it does not read the
historical floors or centres.  The upper level allows at most 45 s per
candidate; the multiple-candidate lower level allows at most 75 s, the
single-candidate lower level uses the remaining budget, and the complete
total time limit is 600 s.  The two multiple-candidate groups allow at most 5
candidates each, and both exclude the complete assignments that have already
been tried, so that different candidates are produced.  The diagnostic group
adds a floor-exclusion constraint only for the department combinations that
the independent within-floor model has proved infeasible; a timeout is not
treated as infeasibility.  The feasibility rates of the three groups are the
actual results under the prescribed search budget; they do not guarantee
that from-scratch generation necessarily succeeds.

The new E10 stress is based on the baseline task generator: demand x1.5,
concurrent capacity of all edges x0.7, travel speed of all flows x0.8, and
the combination of the three, plus an undisturbed same-seed control.
Although the capacity parameter is named `capacity_per_min`, the original
simulation uses it as a concurrent occupancy amount and it must not be
interpreted as a throughput rate.  The event-advance step is 0.25 minutes,
the tasks arrive within 0-1440 minutes, and the simulation stops at 1800
minutes.  Seeds 73001-73010 are used; the old load priors are not retrained
and the layout is not re-selected.  Waiting and emergency time under the
completion condition must be reported together with the failure rate and the
on-time rate over all generated tasks, to avoid survivor bias.

E11 constrains the number of centre changes in the whole hospital relative
to the historical start, including the departments already changed outside
this neighbourhood.  The number of changed centres is a proxy for the scale
of the adjustment, not a construction area, an investment or a hospital
conversion cost.  The observed results of a time-limited search need not
improve monotonically with the limit.

## Cluster re-run

Keep the old directory, run in another unpacked directory, and delete or
move `completion_results/` out of the copied directory (only the new copy is
processed, the original records stay untouched).  Use the Linux virtual
environment already configured for this account.  Do not run `prepare.py` and
overwrite the existing frozen protocol.

```bash
module load miniconda3/24.3.0
export PYTHON_BIN=/lustre/home/acct-bohan.feng/bohan.feng/hospital_spatial_runs/20260929/hospital_spatial_hpc_20260929/.venv/bin/python
sbatch --account=acct-bohan.feng --array=0-271%32 completion_suite/job.slurm
```

Each job uses 2 cores and 8 GB; at most 32 jobs run concurrently; the
scheduler wall-clock limit of a single job is 20 minutes, which only covers
overhead such as input verification and output, while the actual algorithm
budget is limited by the protocol.  Do not run the solve on the login node.
The code is checked against the frozen hashes item by item, and existing
output is refused rather than overwritten.  A time-limited search on a new
platform may return a different objective, so bit-exact reproduction of a
particular time-limited solution must not be demanded; the saved solutions
can be used directly to recompute the constraints and the objective.

## Local analysis

At the top level of the complete delivery package, create `.venv-analysis`
using the previous guide, or use the existing `<repo>/.venv/bin/python` on
this machine.  No new solve is run:

```bash
.venv-analysis/bin/python hospital_spatial_hpc_20260929/completion_suite/analyze.py --output spatial_experiment_redesign_20260929/all_supplementary_experiments --figures
```

`--figures` requires the locally installed Microsoft Office Microsoft YaHei;
without that font, drop the option and check the tables only.  The CSVs use
UTF-8 with a BOM and are suitable for Excel.  SVG converts the glyphs to
paths, PDF embeds the fonts, PNG is for preview.  The stress intervals are
resampled with the 10 seeds paired and are per-item descriptive 95 %
intervals without simultaneous coverage; a few significant results must not
be picked out of them to form an overall claim of superiority.

The whole-history audit `audit_history.py` reads the historical files of the
original project directory and outputs `history_audit/`.  The complete
package keeps the original candidate snapshots and the source mapping; a
scan in a new directory that contains only the delivery package does not
produce the same list of historical files, so the saved snapshots and the
audit table should be used for the verification.  An audit failure means
that the common paper_manual/8 % constraint of this batch is not satisfied;
it cannot be taken directly to mean that the earlier experiments, which used
a different setting, were wrong.


## Acceptance criteria

1. All 272 planned jobs have a completion record, the exit code, the log and
   the complete result correspond; every algorithm budget has an actual
   wall-clock record.
2. All saved solutions claimed to be feasible are re-audited and the
   complete objective is recomputed; E11 additionally checks the global
   change-count limit, and E03 checks that each group is exactly 6
   departments on one floor.
3. Every E08 diagnostic constraint is traced item by item to the independent
   within-floor "proof of infeasibility"; a timeout result is not accepted
   in place of a proof.
4. E09 keeps a reference bound for all 30 instances; the 10 smallest
   instances are additionally cross-checked by exhaustive enumeration.  Where
   the reference is not proved optimal, the label "optimality gap" is not
   used.
5. E10 checks that the 400 planned combinations have no missing or duplicate
   entry, that the task hashes are identical across layouts, that the
   selection file hash is unchanged, that the external ports are fixed, and
   that generated = completed + failed.
6. Each figure is checked item by item against the data, states its unit and
   sample size, and the SVG/PDF are verified to contain no embedded bitmap.

A run whose budget ended without a solution can be kept as a complete and
valid "time-limited, unknown" experiment record; a code exception, a missing
output or a setting that was not run cannot be treated this way and must be
fixed or explicitly listed.


## Further diagnosis of the stress failures

`diagnose_failures.py` only rebuilds the frozen paths and does not re-run the
event simulation.  It checks the number of all failure files and the task
hashes, and distinguishes: the prescribed path contains an edge whose
capacity is exceeded by the single-task load; the simulation deadline is
exceeded even without queuing; and the deadline is exceeded because of
queuing or deferred service.  Among the 14025 failed tasks measured in this
batch, 3128 belong to the first class and 10897 to the third class.  The
first class only proves that the selected path cannot carry that task; it
does not prove that no other feasible path exists.  The current routing does
not filter the edge capacity by the single-task load, which should be
discussed as a limitation of the method.

```bash
.venv-analysis/bin/python hospital_spatial_hpc_20260929/completion_suite/diagnose_failures.py
```

It reads the fixed results of this batch and outputs the failure details and
the classification table.  This post-hoc mechanism analysis does not change
the prescribed stress experiment and does not delete any failure record.
