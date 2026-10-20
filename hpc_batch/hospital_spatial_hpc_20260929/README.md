> **Latest complete re-run: E01-E11 have been executed.  Start with
> `completion_suite/README.md` in this package.  The text below is the
> operational record of the earlier spatial and operational-evaluation batch.**

# Hospital spatial layout experiments: SJTU cluster operation and reproduction guide

Batch date: 29 September 2026.  The runs used the CPU partition of the
Shanghai Jiao Tong University pi cluster with open-source HiGHS 1.15.1.  No
Gurobi and no GPU were used.  No account credential is written into this file
or into the archive.

## 1. Directories and evidence

Local working package: `hospital_spatial_hpc_20260929/`.

Remote working directory:

```
/lustre/home/acct-bohan.feng/bohan.feng/hospital_spatial_runs/20260929/hospital_spatial_hpc_20260929
```

The login node is used for uploading, editing, submitting and checking status.
The solve jobs run on compute nodes through Slurm; nothing is solved on the
login node.

The actual job records are:

- `63072474`: installed the dependencies and ran the model verification;
  completed with exit code 0.
- `63072751_0`: a single CPU-queue trial run, completed with exit code 0;
  objective 13670 -> 13046, full spatial audit passed.
- `63076345`: the 96-job formal array experiment, 32 concurrent jobs, two
  cores and 8 GB per job; completion is recorded in `job_registry.json` and
  in the saved Slurm accounting.

## 2. Environment of this batch

Remotely, a dedicated `.venv` was created with Python 3.12.2 from
`miniconda3/24.3.0`, with the dependency versions

```
highspy==1.15.1
numpy==2.5.3
PuLP==3.3.2
```

The `.venv` is a Linux environment and cannot be replaced by copying a macOS
virtual environment.  The first installation is completed by an environment
check job on a compute node.  When it is already installed, no repeat is
needed:

```bash
ssh bohan.feng@pilogin.hpc.sjtu.edu.cn
cd /lustre/home/acct-bohan.feng/bohan.feng/hospital_spatial_runs/20260929/hospital_spatial_hpc_20260929
module load miniconda3/24.3.0
export PYTHON_BIN="$PWD/.venv/bin/python"
"$PYTHON_BIN" -m pip freeze
```

The verification program `benchmark/check_benchmark.py` covers the algebraic
feasibility of warm starts for the six hospital neighbourhoods, the
comparison of small-instance enumerated optima (41 / 75 / 47) with the solver
result, the rejection of illegal layouts and the retention of the start point
when the budget runs out.  It calls the optimiser and therefore has to run
through Slurm.

## 3. What the formal experiment actually did

The common model keeps the floor assignment fixed and optimises the centre
positions, the spatial occupancy and the area shares; the effect of departments
whose space was not released on area, occupancy and centre counts is
retained.  Business locks, adjacency, window position, area and same-floor
requirements all enter the check.  The current study scenario adds 8 % to the
original case areas; this does not represent a real hospital area
measurement.

The four methods:

| Method | How the spatial variables are released | Stopping rule |
|---|---|---|
| B1 single-pass layer-by-layer | adjust floors 5 -> 4 -> 3 -> 2 -> 1 in turn | one pass finished or the total budget exhausted |
| B2 multi-pass layer-by-layer | repeat the same order | total budget exhausted, at most 30 s per call |
| B3 random group | pick six movable departments uniformly at random and adjust them jointly | as above |
| P1 cost-anchored group | pick the anchor from the department pairs with the highest weighted contact cost, then extend to six departments | as above |

Four starting layouts: the historical feasible start and three pre-generated,
checked perturbation starts.  All four are the same building with the same
floor assignment - they are not four hospitals.  The three search seeds are
201, 202 and 203; the two total algorithm budgets are 180 s and 600 s.  That
is `4 x 4 x 3 x 2 = 96` runs.  The task order is shuffled and frozen before
submission.

The algorithm budget covers modelling, solving, candidate auditing and
recording; it excludes the shared input loading and the initial audit.  The
final modelling, audit and solver return may exceed the budget slightly, and
both the raw wall-clock time and the overrun are stored.  A 1 % gap on a
sub-problem is not the global gap of the whole hospital.

P1 is a strategy under test, not a presumed improvement over the random
group.  Records without improvement are kept; if it turns out to be worse,
the paper must not announce the strategy as effective.

## 4. How to inspect the jobs

```bash
squeue -j 63076345
sacct -j 63076345 --format=JobID,State,Elapsed,AllocCPUS,TotalCPU,MaxRSS,ExitCode
```

`PENDING` only means queued; `RUNNING` only means running; `COMPLETED` and
exit code `0:0` are necessary but not sufficient - the result files, the
input version and the constraints also have to be checked.  `JobArrayTaskLimit`
means the concurrency cap of this array was reached, not that the experiment
failed.

Each run writes to `results/formal_v2/<run index>/`:

| File | Purpose |
|---|---|
| protocol.json | method, seed, budget, host, solver version, SHA-256 of code and start point |
| result.json | complete spatial objective, improvement ratio, iterations, acceptances, memory, actual elapsed time |
| solution.json | centres, occupancies and area shares, usable for drawing the layout and for the later operational evaluation |
| audit.json | the full spatial check as saved |
| events.json / events.jsonl | per-neighbourhood, incumbent objective, elapsed time, solver status and sub-problem bound |
| solver.log | the native HiGHS log |
| checkpoint.json | the most recent accepted improving solution; it may be absent when nothing improved |

The Slurm standard output and error are in
`logs/63076345_<task index>.out/.err`.  The program refuses to overwrite an
existing `result.json`.  On a failure the record is kept and the stage is
re-run under a different name; a failed record is never silently replaced.

## 5. How to re-run

**The commands below actually consume cluster quota.  Do not re-run them just
to look at results.**  Changing the stage name prevents overwriting this
batch's formal results; the code, the inputs and the versions stay frozen.

```bash
export PYTHON_BIN="$PWD/.venv/bin/python"
export MANIFEST=benchmark/formal_jobs.csv
export EXPERIMENT_PHASE=formal_replicate_01
sbatch -p cpu --mem=8G --job-name=hosp-spatial-replicate --array=0-95%32 job_array.slurm
```

Use `--array=0` to re-run only row 0 of the manifest.  One job is a single
process with two CPU threads; the array's parallelism only lets different
experiments run at the same time and does not mean one MILP used 64 cores or
several nodes.

The frozen job manifest and the hashes of inputs and code are in
`formal_protocol.json`, matching `benchmark/formal_jobs.csv`.  Installation
and development pilots are not mixed into the formal method statistics.

## 6. How to download

Transfer goes through the university data node:

```bash
scp bohan.feng@data.hpc.sjtu.edu.cn:/lustre/home/acct-bohan.feng/bohan.feng/hospital_spatial_runs/20260929/formal_results_63076345.tar.gz .
```

This command only downloads the results that have already been packaged.
File existence and hash consistency should be checked before and after the
transfer.  The archive contains the raw results, the logs, the formal
protocol and the job accounting; it contains neither the virtual environment
nor any credential.

## 7. Local recomputation and plotting

The analysis program does not re-solve.  First unpack the archive's
`results/`, `logs/` and formal protocol into the working package, then run
from the parent of the working package:

```bash
export MPLCONFIGDIR=/private/tmp/hospital_mpl_cache
<repo>/.venv/bin/python hospital_spatial_hpc_20260929/analyze_formal.py \
  --output spatial_experiment_redesign_20260929/formal_experiments --figures
```

The plotting environment is Matplotlib 3.11.2; the Chinese font is the
locally installed Microsoft YaHei.  Commercial fonts are not distributed with
the package, so another machine has to supply a licensed font itself.  SVG
converts the glyphs to vector paths so that no font is missing on another
machine; PDF embeds the fonts.  PNG is for preview only - the paper should use
PDF or SVG, and there is no need to screenshot and lose sharpness.

To analyse a re-run stage, add `--phase formal_replicate_01` and use a
different output directory.  The program checks all 96 runs one by one; on a
missing, failed or mismatched run it saves the check result and exits without
producing a final ranking.

The outputs include the per-run data, the method summary, the stratification
by start point, the paired differences, the neighbourhood diagnostics, the
per-department-pair contribution and the centre changes of the best observed
solution, plus four sets of SVG / PDF / PNG figures.  Method comparison pairs
on the same start and the same seed and reports all observed differences; the
three search seeds are not dressed up as a cross-hospital significance test.

## 8. What the paper may say once these data exist

**May be written**: under this case, this fixed floor assignment and this
unified compute budget, the feasible objective, the improvement ratio, the
sensitivity to the starting layout and the search performance of each method.
The layout with "the lowest observed objective among this batch of
candidates" can be shown.

**Not yet writable**: whole-hospital global optimality, generating a complete
hospital layout from scratch, improvement on every operational metric,
effectiveness in other hospitals.  The frozen candidates must first be
evaluated with a common task set, and the final choice must then be verified
on tasks that took no part in the selection, before the spatial results can be
connected to the multi-flow operational conclusions.

Official operation documentation:

- https://docs.hpc.sjtu.edu.cn/login/sshlogin.html
- https://docs.hpc.sjtu.edu.cn/job/jobsample1.html
- https://docs.hpc.sjtu.edu.cn/job/partition.html

## 9. Drawing the new building layouts with the original code

The original building-drawing module is preserved unchanged in
`layout_renderer/`, with its source and SHA-256 in
`source_provenance.json`.  No new building outline was invented.  After the
verification, run:

```bash
export MPLCONFIGDIR=/private/tmp/hospital_mpl_cache
<repo>/.venv/bin/python hospital_spatial_hpc_20260929/render_best_layout.py \
  --analysis spatial_experiment_redesign_20260929/formal_experiments
```

This reads the complete solution with the lowest spatial objective among the
600 s runs of this batch and draws the five-storey building with the original
`draw_single_floor_solution`; the output goes to `best_observed_layout_drawings/` under
the analysis directory.  Each floor is written as SVG, PDF and PNG, and
`drawing_source.json` binds the exact run index and the hash of the solution file.
The fonts come from the local Microsoft Office installation, and the Chinese
department names reuse the name table that was already checked in the
previous version.

The drawing shows only the department centres, occupancies and area shares of
the current model.  It adds no unimplemented rooms, staff paths or
operational effects.  It is not a construction drawing, and the area-share
illustration must not be read as a precise measurement of a department
boundary.

## 10. A necessary condition on the total area

```bash
<repo>/.venv/bin/python hospital_spatial_hpc_20260929/check_area_necessary.py \
  --output spatial_experiment_redesign_20260929/hpc_run
```

This script only computes totals and never calls the solver.  The case has a
total demand of 16279 m2 against an original total capacity of 16280 m2;
near-equal totals do not mean the space can be allocated under the spatial
and business conditions.  Under the historical floor assignment, floor 3 has
a demand of 3531 against an original capacity of 3370, so the necessary
relaxation is at least `3531/3370 - 1 = 4.777 %`.  The 0 % and 4 % levels of
the fixed-floor experiment are therefore excluded by this total-area
necessary condition; 6 %, 7 %, 8 % and so on still have to be checked for
adjacency, centres, occupancy and the other constraints.  Fitting the totals
is not the same as full feasibility, and 8 % must not be announced as the
minimum feasible value.

## 11. Operational evaluation of the candidates and the independent test

`operations/engine.py` reuses the path, event-advance and time-step classes
of the original project directly, with no algorithmic change.
`engine_sources.json` records the hashes of the original files and class
code; `regression_check.json` verifies that the complete output for the
historical task 805 under the two path rules matches the original program.
The new `operations/run.py` handles candidate registration, task grouping,
load training, metric aggregation and the pre-declared selection.

The rules of this batch were frozen before verification: from each method one
600 s representative from the historical start and one from another start,
plus `M0` and the earlier `L2` from the paper, deduplicated by the actual
simulation input, giving 10 candidates.  Each candidate trains a load prior
of the same form on its own; a prior dedicated to another layout cannot be
borrowed.

| Stage | Seeds per scenario | Runs per candidate | Purpose |
|---|---|---:|---|
| Training | 70001-70005 | 25 | distance-path load prior for the five scenarios |
| Validation | 71001-71010 | 100 | five scenarios, two path rules, to select the layout |
| Test | 72001-72020 | 200 | after the selection is frozen, check the effect on new tasks |

The path rules are shortest distance and a linear load cost whose coefficient
is fixed at 1; the time step is 0.25 minutes.  The five scenarios are equally
weighted.  These new seed numbers do not appear in the earlier project
protocol or scripts; each round also checks that the actual task hashes are
identical across layouts.

The layout selection reads only the validation results under the linear load
rule:

- S1: the lowest spatial objective, ties broken by index.
- S2: among candidates where all validation tasks complete and all permissions
  hold, the lowest mean waiting, ties broken by number of changed centres and
  then by index.
- S3: on top of the basic conditions of S2, the mean emergency total time is
  no higher than `M0` and the on-time rate over all generated delivery tasks
  is no lower than `M0`; then ordered by waiting, number of changed centres
  and index.  `M0` stays selectable.

These relative thresholds are research screening rules, not hospital clinical
standards and not a non-inferiority proof.  The three rules may well select
the same layout.  The test uses the deduplicated set of the selected layout
with `M0` and `L2`; the selection must not be changed after looking at the
test results.

### Running and saving

The raw results are in `operation_results/`, containing `protocol.json`,
`allocations/`, `priors/`, `validation/`, `selection.json`, `test/` and the
representative task records in `task_records/`.  Every record contains the
task hash, the stage, the metrics, the completed and failed counts, the
capacity and permission checks, and the signature of the external entrances.
The test results additionally bind the hash of the frozen selection file.

On the cluster the stages run in dependency order: prepare -> train_validate
-> select -> test, using `operations/job.slurm` with one 1-core 4-GB job per
candidate and no GPU.  When the index exceeds the number of deduplicated
candidates the job is explicitly skipped, and a skipped job must not be
counted as a simulation experiment.

To re-run, copy the tree into a new working directory, keep the complete
spatial results as input, but do not copy `operation_results/` or the old
failed-batch results; leave the original directory untouched.  The already
verified remote virtual environment can be reused.  The four stage entry
points are:

```bash
"$PYTHON_BIN" operations/run.py prepare
"$PYTHON_BIN" operations/run.py train_validate --index 0
"$PYTHON_BIN" operations/run.py select
"$PYTHON_BIN" operations/run.py test --index 0
```

The train / validate / test commands really run the simulation and have to
be used on a compute node; `--index` is the position in the frozen candidate
list or in the selected list.  The whole batch has to be run candidate by
candidate - running only index 0 and then selecting is not valid.  The actual
array script and the job numbers of this batch are saved with the results.

### A problem that was found and fixed

The first version of the run summary wrote the emergency type as `emergency`
when the real type is `emergency_patient`, which left the emergency mean
empty.  The selection program raised an error and the independent test never
started.  The faulty version is kept in full in
`operation_results_v1_metric_bug/`, together with the original code, and must
not be used for paper results.

The corrected version `layout_selection_v2_emergency_metric` uses the right
type and cross-checks the recomputed emergency mean against the engine's raw
summary, allowing for the two-decimal rounding in the raw summary.  The check
in `emergency_metric_check.json` uses the historical task 805.  Training and
validation were re-executed after the fix; the test results were not used for
tuning, and the faulty records were not overwritten.

### Analysis command

```bash
export MPLCONFIGDIR=/private/tmp/hospital_mpl_cache
<repo>/.venv/bin/python hospital_spatial_hpc_20260929/operations/analyze.py \
  --output spatial_experiment_redesign_20260929/run_screening_analysis --figures
```

The program first checks the complete task combinations, the task hashes, the
frozen selection hash, the external entrances and the software dependencies,
and only then writes the summaries, the paired differences, the 95 %
intervals and the SVG / PDF output.  The resampling pairs by simulation seed
block and keeps the association of the five scenarios within a seed; tasks
inside one simulation are never treated as independent samples.  The p-values
over all layouts, path rules and the four endpoints receive a uniform Holm
correction, while the intervals remain per-item intervals.

## 12. Independent reproduction from the complete delivery package

After unpacking `hospital_spatial_layout_complete_cluster_results_20260929.zip`,
run the following in a terminal inside the unpacked directory.  The archive
contains neither the virtual environment nor commercial fonts; the
dependencies can be reinstalled by version.  Use Python 3.12:

```bash
python3.12 -m venv .venv-analysis
.venv-analysis/bin/python -m pip install -r hospital_spatial_hpc_20260929/requirements-analysis.txt
export MPLCONFIGDIR=/tmp/hospital_mpl_cache
.venv-analysis/bin/python hospital_spatial_hpc_20260929/analyze_formal.py --output review_output/spatial
.venv-analysis/bin/python hospital_spatial_hpc_20260929/operations/analyze.py --output review_output/operational
.venv-analysis/bin/python hospital_spatial_hpc_20260929/check_area_necessary.py --output review_output/area
```

The recomputation above saves the objectives, constraints and statistics of
the solutions; it does not re-run the 96 optimisations.  The
`<repo>/.venv/bin/python` used earlier is the interpreter path of the
original machine and becomes `.venv-analysis/bin/python` on a new one.  The
spatial analysis runs before the building drawing.  Add `--figures` to
redraw the statistical figures; the building-drawing entry point is
`render_best_layout.py --analysis review_output/spatial`.

The plotting program currently uses the local Microsoft YaHei file
`/Applications/Microsoft Word.app/Contents/Resources/DFonts/msyh.ttc`.  On
another machine a lawful and usable Microsoft YaHei has to be provided and
the font path adjusted in the three plotting entry points; otherwise run the
data analysis without `--figures`.  The delivered SVG files contain glyph
paths and the PDF files embed the glyphs, so reading them does not depend on
this font being installed locally.

The frozen run protocol contains six `vendor/data/simulation/._*.json`
metadata files that were produced at upload time.  They take no part in the
model computation, but they do take part in the frozen dependency hashes, so
the complete package keeps them for verification as they were.  Do not delete
them and then read the hash mismatch as a model error.

`delivery_file_sha256.json` inside the archive gives the per-file checksums, and
the `.sha256` file of the same name outside the archive gives the checksum
of the archive itself.  The original faulty batch is explicitly in
`operation_results_v1_metric_bug/` and must not be merged with the valid
results.  Neither the local nor the remote virtual environment, the Office
font nor the login credentials are packaged.