# Environment, solvers and known limits

## 1. Interpreter and packages

The archive was produced with **Python 3.12** on an Apple M4 machine with
24 GiB of RAM, using 2 solver threads.  Exact versions are in
`requirements-lock.txt` and the machine / solver snapshot is in
`manifests/environment.json`.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-lock.txt
python experiments/E11_analysis_figures_and_verification/run.py --python .venv/bin/python
```

A virtual environment cannot be copied between machines; the setup script
rebuilds it from the lock file:

```bash
PYTHON_BIN=/path/to/python3.12 bash scripts/setup.sh
```

If the architecture or Python version differs, keep the installation error log
and do **not** silently upgrade packages and then reuse the archived results.
A different CPU, a different solver version or a differently loaded time-limited
solve can return different feasible solutions and gaps.

## 2. Gurobi licence status (important)

The user-supplied Gurobi key was submitted to the vendor's `grbgetkey`
activation service and rejected with **ERROR 203** - the vendor does not permit
the installation under the applicable US regulations.  No user licence file was
obtained, and editing local paths cannot change that.

Consequences, stated explicitly so that no reader has to guess:

* The bundled **restricted** `gurobipy` licence was used only to verify that
  small models can be solved (`status=2`, `objective=1` on the test model).
  That proves nothing about the 57 x 88 instance.
* The **complete model and the allocation polish use HiGHS** (native ARM
  build).  Every number reported in the paper comes from HiGHS and must not be
  relabelled as a Gurobi result.
* If a full, lawfully obtained Gurobi licence becomes available later, point
  the environment variable at the vendor-generated licence file.  A licence
  would let the large model use Gurobi; it would not guarantee a shorter proof
  of optimality.
* Private licence material lives outside this package and is not included.

## 3. Cluster batches

The 96-run search array (E02) and the completion-suite groups E07 / E08 / E10 /
E11 (E03, E04, E07) were executed on the **SJTU pi cluster** CPU partition with
Slurm and HiGHS 1.15.1.  They are re-submitted with
`hpc_batch/hospital_spatial_hpc_20260929/job_array.slurm` and
`hpc_batch/hospital_spatial_hpc_20260929/completion_suite/job.slurm`.

The corresponding `run.py` entry points re-run only the **analysis**, which is
solve-free and deterministic; the archived per-run outputs are committed so the
analysis can be repeated without a queue.

## 4. Solver-log compression

`hpc_batch/hospital_spatial_hpc_20260929/results/formal_v2/*/solver.log` is
shipped as `solver.log.gz`.  A single HiGHS log reaches 22 MB; the full tree is
about 480 MB decompressed and about 146 MB compressed.  `analyze_formal.py`
hashes `solver.log`, so `experiments/E02_search_configurations/run.py`
decompresses it automatically (idempotent; the `.gz` files are kept).

## 5. Fonts and figures

`analyze_formal.py --figures` requires Microsoft YaHei and looks for it at the
macOS Word font path.  Without that font the flag raises instead of silently
substituting a fallback.  Omit `--figures` to produce only the CSV tables; the
archived figures are committed under
`hpc_batch/spatial_experiment_redesign_20260929/formal_experiments/` and `figures/`.

## 6. Known limits that running the code does not remove

* Real-hospital entrance review, space-availability sign-off, evacuation and
  daylighting design, real demand / capacity calibration, cross-hospital
  generalisation, and a literature novelty search all remain open.
* The complete MILP does not beat the common initial solution within 120 s and
  its gap stays large.
* The regular-day load penalty gives no incremental benefit.
* The added local method improves static indicators while some operational
  indicators worsen.
* The over-threshold term is a daily throughput proxy at T = 1440; it has no
  per-edge occupancy duration, no peak timing and no contact mechanism, so it
  must not be read as precise congestion, contact or infection risk.
* Technical instances are size-controlled synthetic cases that reuse the
  reconstructed network distances but set area and occupancy limits to unit
  allocations; they are not a small ward of a real hospital.
