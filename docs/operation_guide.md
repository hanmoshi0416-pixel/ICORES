# Hospital multi-flow layout study: operation and reproduction guide

This directory is a standalone experiment copy.  It does not overwrite the
original code, the historical results, or the earlier paper draft.  The
official entry points are `run.command` and `scripts/research.py`; the older
E1-E8 pipeline, the web demo and the cluster scripts are kept as historical
implementations and are not the acceptance entry points for this batch.

## 1. Local environment and licences

A `.venv` exists on Python 3.12; the exact package versions are in
`requirements-lock.txt`, and the machine and solver versions in
`manifests/environment.json`.  The machine is an Apple M4 with 24 GiB of
memory, and the formal solves use two threads.  Being able to run the software
does not mean an unlimited licence has been obtained.

The user-supplied Gurobi key was submitted to the official `grbgetkey`
activation service, which returned **ERROR 203**: installation is not
permitted under United States regulations.  No user licence file was obtained.
This has to be resolved by Gurobi directly; changing local paths cannot fix
it.  The restricted licence bundled with `gurobipy` was used only to validate
small models; the complete model and the polishing stage use the native ARM
build of HiGHS.  Nothing in this directory works around the licence
restriction.

Official references: [licence setup without the full
package](https://support.gurobi.com/hc/en-us/articles/360059842732-How-do-I-set-up-a-license-without-installing-the-full-Gurobi-package),
[grbgetkey versus pip installation](https://support.gurobi.com/hc/en-us/articles/360047265972-grbgetkey-command-not-found).
Private authorisation material lives in `.private/`, must not be sent to
students or attached to the paper, and is excluded from the shareable archive.

## 2. Open a terminal and check

```bash
cd <repository root>
.venv/bin/python scripts/check_environment.py
```

On first receipt, run `.venv/bin/python scripts/check_hashes.py` for a
read-only integrity check; it never rewrites the recorded values.
`verify.py` is the scientific acceptance pass after recomputation and it
refreshes the delivery manifest - the two have different purposes.

Seeing `status=2` with `objective=1` on a small model only proves that the
restricted build can solve that test model.  It does **not** prove that the
57 x 88 instance is solvable.  When moving to another machine, unpack the
whole shareable archive and rebuild the locked environment:

```bash
PYTHON_BIN=/path/to/python3.12 bash scripts/setup.sh
```

A virtual environment cannot be copied between machines; the setup script
rebuilds it from the lock file.  On an incompatible architecture or Python
version, keep the installation error log and do not upgrade packages and then
reuse the original results.  A different CPU, a different solver version or a
different load during a time-limited solve may all return different feasible
solutions and different gaps.

## 3. One-command run

Double-click `run.command` in Finder, or run

```bash
bash run.command > logs/one_click.log 2>&1
```

The pipeline is: environment check -> core tests -> freeze inputs ->
small instances and enumeration -> complete MILP -> added local improvement ->
fixed-centre polishing -> simulation -> serial timing experiment ->
summaries and figures -> acceptance.  Results that already match a
configuration are reused instead of consuming solver time again, and each
stage is named in the log.  Check `passed` in `results/verification.json`; a
zero exit status or the sight of a rendered figure is not sufficient evidence
that everything is correct.

## 4. Stages, commands and products

| Command (run from the repository root) | Purpose | Main products |
|---|---|---|
| `.venv/bin/python scripts/research.py prepare` | Build the internal adjacent task-segment OD matrices on fixed training seeds; freeze network, parameters and hashes | `results/frozen/`, `tables/od_coverage.csv` |
| `.venv/bin/python scripts/research.py small` | Full enumeration of 2-4 functions; 4/6/8-function ablations; comparisons over q, rho, stress capacity and the strengthened objective | `results/solutions/small_*.json`, `bench_*.json` |
| `.venv/bin/python scripts/research.py full --budget 120` | Four complete HiGHS MILPs with the same initial solution, the same q and the same constraints | `full_A` to `full_D`, with raw status, bound and gap |
| `.venv/bin/python scripts/local_search.py` | Added full-OD centre move / swap, with a fixed-centre MILP check of spatial feasibility | `local_A` to `local_D`, with every candidate check and acceptance |
| `.venv/bin/python scripts/area_sensitivity.py` | Check fixed-centre spatial feasibility under 0/4/8/12 % area expansion | `tables/area_fixed_centers.csv`; this is not whole-layout feasibility |
| `.venv/bin/python scripts/research.py polish` | Occupancy and area-share tidying that moves no centre, with per-stage optimality acceptance | `results/polished/`, `tables/polishing.csv` |
| `.venv/bin/python scripts/research.py simulate` | Test seeds 101-120; five scenarios, four multiplier perturbations, elevator-outage and old-engine comparisons | per-run JSON under `results/runs/`, representative compressed full traces |
| `.venv/bin/python scripts/efficiency.py` | Serial repeats of the strengthened comparison while no other job of this project is running | `tables/efficiency_serial_repeats.csv`, native logs and callback traces |
| `.venv/bin/python scripts/analyze.py` | Recompute full-OD scores, build paired bootstrap intervals, render every figure | `tables/`, `figures/` |
| `.venv/bin/python scripts/report.py` | Build the result report and the paper-ready material from the results | `docs/results_report.md`, `paper_material/` |
| `.venv/bin/python scripts/verify.py` | Independently recompute objectives; check feasibility, traces, alias reuse and completeness | `results/verification.json`, delivery hashes |

When running a single stage, `export PYTHONPATH="$PWD/src"` first.  The main
scripts load `src` themselves.  On an error, read `logs/` and
`results/errors/`, resolve the error before continuing, and never go straight
to plotting.

## 5. What the experimental settings mean

- Training: baseline scenario, averaged over seeds 1-10.  Test: seeds 101-120,
  disjoint from training; the perturbation and old-engine comparisons use
  101-110.
- Configuration A: all flow classes share one path, no penalty; B: class-wise
  paths, no penalty; C: shared path with penalty; D: class-wise paths with
  penalty.  Within one configuration the demand and the feasible region stay
  identical.
- `full_*`: 57-function x 88-position MILP, q=10, rho either 0 or 10, beta=0,
  1440-minute day scale.  The initial solution comes from the same historical
  feasible layout `M0`; it is not a "re-optimised M0".
- `local_*`: the heuristic added in this study, q=100, at most 60 assignment
  feasibility checks, 6 rounds, 10 s per assignment check.  It has no valid
  global lower bound, so the gap is left empty, it is not called globally
  optimal, and its raw objective is not compared with the objective of a
  differently formulated model.
- The technical instances are synthetic control-size cases: they reuse the
  position distances of the reconstructed network but set areas, occupancy
  caps and so on to unit assignments.  They are not small wards of a real
  hospital.
- T = 1440 puts daily demand and the daily threshold on the same time range.
  The over-threshold term remains a **daily throughput proxy for total load**.
  It contains no per-edge occupancy duration, no peak instant and no contact
  mechanism, and must not be read as an exact congestion, contact or infection
  risk.
- The extreme stress experiment multiplies capacity by 0.02 purely to show
  when the proxy activates; 0.02 is not a hospital calibration value and not a
  recommended management parameter.
- The internal OD matrix counts only the D-D segment adjacent to each original
  task chain, weighted by task occupancy units.  External drop-off points are
  not folded in as departments that would move with the layout.  The excluded
  non-D segments are those tied to external entrances and to internal service
  points such as pharmacy and blood bank; they are still evaluated in the
  full simulation with fixed external entrances.  The four aggregated networks
  and the fine-grained task policies still differ - see the revision notes.
- Dependency-driven automatic connections and all centre mappings follow
  deterministic rules.  Internal service points such as pharmacy and blood
  bank move with their departments; external entrances and building transport
  edges are fixed.

## 6. How to read a result

Every solution JSON carries `status`, `objective`, `mip_gap`, `centers`,
`placements`, `fractions` and `metadata`.  `Time limit reached` means the run
stopped on time; having a centre set does not mean global optimality.
`Optimal` still has to be read against the 1 % tolerance of the setting; only
the enumeration cross-check independently proves the optimum for those small
instances.

Every run JSON corresponds to one combination of layout, scenario, seed,
demand, capacity and engine.  `execution=executed` means it was really run;
`reused_identical_state` means the building graph, the centre mapping and the
task list were identical, so the deterministic output of `source_run_id` was
reused.  These aliases are **not** new independent samples and must never be
used to inflate the sample size.

Means are compared **paired on identical scenario and identical seed**.
Intervals are 10 000 seed-level paired bootstrap resamples with a fixed
resampling seed (20260925).  The main experiments use 20 seeds per cell and
the perturbations 10.  The 95 % intervals are per-item descriptive intervals
without multiplicity correction.  Travel, waiting, emergency and co-occupancy
differences are better when smaller; completion rate and on-time rate
differences are better when larger.  Mean completion time and the overall
completion rate must be read together - failed tasks are never dropped.

Figures are written as PNG and as vector PDF; `tables/figure_index.csv` gives
the source of each.  F15 shows explicit centres and is **not** a constructible
area-splitting drawing.  The heat maps show occupancy load and are not
infection heat maps.  Every figure uses the results of this run or explicitly
labelled definitional micro-examples; no assumed improvement rates are used.

## 7. Changing parameters, budgets or data

Do not change a parameter and then reuse the historical result of the same
name.  Archive first:

```bash
.venv/bin/python scripts/new_batch.py
bash run.command > logs/one_click.log 2>&1
```

Archiving saves the current source code and all results, then creates empty
output directories.  After editing the configuration in
`scripts/research.py`, the check counts in `scripts/local_search.py`, or the
data files, run again.  To raise the budget of the complete model, for example:
`.venv/bin/python scripts/research.py full --budget 900`.  Afterwards re-run
polish, simulate, analyze, report and verify, and update the budget recorded
in the paper notes; the one-command script still defaults to 120 s and must be
changed in step.

If a valid full Gurobi licence is later obtained lawfully, point an
environment variable at the official file; this directory contains no user
activation key.  A licence would allow Gurobi on large models but would not
guarantee a shorter proof of optimality.  The complete results delivered here
come from HiGHS and must not be rewritten as Gurobi results.

## 8. Acceptance, and the work a run cannot replace

This batch accepts the research computational pipeline only.  The full legacy
test suite that depends on the original web, HPC and external plotting
components does **not** all pass; the first-failure logs are archived.  The
core regression set and the independent verification for this run are reported
separately.  Do not restate "the core pipeline passes" as "all functionality
of the original software passes".

A machine cannot substitute for a real hospital entrance review, a signed-off
spatial availability check, evacuation and daylighting design, real
demand and capacity calibration, cross-hospital generalisation, a literature
novelty search, and it cannot write the acknowledgements or claim the
contributions on the authors' behalf.  Those items stay open in the project
status table.