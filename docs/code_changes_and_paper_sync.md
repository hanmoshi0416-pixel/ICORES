# Code changes and paper-synchronisation notes

## Original material and the boundary of the outputs

The original code lives in "Attachment 4: the proposed new method MF-HFLP";
this project is a separate directory, copied and then modified.
`manifests/original_source.json` records the hashes of the original files.
`data/imported/` brings in only two historical layouts that have passed the
current area, adjacency and lock audit, and they serve as the initial solution
and the historical reference.  The earlier paper draft is not overwritten, so
that the old narrative cannot mix into the new results.

## Changes made in this work

| File | Change | Why it was needed | Acceptance evidence |
|---|---|---|---|
| `src/mf_hflp/io.py`, `sim/network.py` | Layouts carry explicit `centers`; a centre without a positive share is rejected | prevents an optimised centre from being replaced by the largest-share entrance | explicit-centre test; polishing dynamic invariance |
| `sim/network.py` | Deterministic traversal order for the connectivity repair | removes reconstruction differences caused by the Python hash seed | three-process hash-seed test; full OD and path cross-check |
| `multinetwork.py` | Stores edge length and permissions; fixed reference for external entrances | allows edge-by-edge distance verification and figure tracing | 30,976 path-distance checks |
| `sim/simulation.py` | Real path distance; real permission counts; complete failure list; on-time rate over all generated tasks | removes mixed integer distances and hard-coded zero violations | distance, capacity and time identity tests, plus failure tests |
| `sim/event_simulation.py` (new) | Event queue on real edge arrival times | avoids the bias of reserving future resources for a whole chain | two-task timing micro-example; paired runs against the old engine |
| `research_protocol.py` (new) | Adjacent D-D load-weighted demand; shared-path ablation; network fingerprint | one data definition, and no bridging across non-D drop-off points | OD extraction test, identical demand across the four configurations |
| `solver.py` | HiGHS, feasible initial solution, native status / bound / gap, integer and constraint checks, strengthened-objective switch, native log and callbacks | fits ARM and prevents a time-limited solution from being called optimal | enumeration, infeasible model, unified scoring |
| `hammerfest/portable_solver.py` (new) and the assignment tidier | Native HiGHS on ARM; lexicographic stage check of `sol_status` | the original CBC binary does not run on this machine, and a time limit must not impersonate stage optimality | tidier unit tests and an independent constraint audit |
| `scripts/research.py` and the other new scripts | Fixed train / test split, checkpoint reuse, per-run JSON, input hashes, bootstrap, plotting and acceptance | lets the data and the implementation be traced back from a result | `verify.py` and the delivery manifest |
| `scripts/local_search.py` (new) | Centre move / swap plus a fixed-centre MILP feasibility check | the short-budget complete MILP did not improve the initial solution, so an actionable approximation was added | full candidate trace, strict objective decrease, spatial feasibility |

## What the paper has to be changed for

1. Demand is no longer the task counts produced by the old generator after
   anchoring every virtual port to a function.  The new main experiment uses
   **adjacent D-D task load units per day**, averaged over the training seeds.
   Non-D segments cover external entrances and internal service points such
   as pharmacy and blood bank; their segments do not enter the optimisation
   objective, but the full task chain is kept in the simulation.  The counting
   definition and the unit in the formulas have to be changed, and old and new
   F matrices must not be mixed in one comparison table.
2. The daily load and the 1440-minute threshold share a time range, but edge
   occupancy duration and peaks are still ignored; call it a "daily load
   over-threshold proxy".  It is inactive in the ordinary experiments, so it
   cannot keep being presented as a proven main innovation.  The variable name
   `exposure_hinge` is kept only for interface compatibility and does not
   imply risk semantics.
3. The added local search needs its own method subsection, pseudocode,
   termination rule and complexity discussion.  The candidate assignment check
   uses a lexicographic MILP; if stage optimality is not proven within 10 s the
   candidate is conservatively rejected, and that rejection must not be
   described as mathematical infeasibility.
4. The class-wise network and the four task classes are still not
   task-by-task consistent.  The paper has to list the permission differences
   for emergency, blood products and deceased handling.  Without rebuilding a
   complete fine-grained task network, a fully consistent operational
   optimisation must not be claimed.
5. The new simulation engine is a minute-discrete, edge-capacity,
   non-preemptive event dispatch.  It is not a simulation of real hospital
   elevator scheduling.  Priority only breaks ties between tasks arriving at
   the same instant; it is not an all-the-way emergency-first guarantee.
6. The complete model's ~76 % gap and its failure to improve on the common
   initial solution must appear in the results and in the limitations.  The
   unified static improvement of the local search and the paired operational
   changes are reported separately and do not substitute for one another.
7. The fixed-centre polishing of this batch mainly verifies idempotence and
   operational invariance.  The number of times the same layout was polished
   must not be used to manufacture six independent "optimisation success
   cases".
8. Figure F04 is a conceptual distinction between models.  The current
   transport network still treats some position adjacencies as connections and
   repairs connectivity automatically.  Real doors and circulation routes need
   manual verification, so a fully independent and realistic transport graph
   must not be claimed.
9. The differences between the code of this batch and the earlier results
   have to be kept in the internal version record.  The external paper still
   develops from the research question, the model, the algorithm and the
   verification, and it still formally cites the inherited data, model and
   reference literature.

## Parts of the original software that are not accepted

This research pipeline does not depend on the original web application, the
cluster Slurm scripts, the external repro plotting or the installation patch
script.  Their legacy tests fail for missing directories, architecture
incompatibility, old metric semantics and macOS temporary-path differences;
the logs are in `logs/tests_initial.log` and `tests_regression.log`.  Only the
core tests explicitly listed for this run and the independent acceptance may
be described as passing.

## A new fact in a figure is not a proof of novelty

Agreement with the enumeration on small instances proves the implementation is
correct, not that the work is novel.  Engineering reliability fixes do not
automatically become academic contributions.  The fact that the local search
is new *in this project* does not mean the literature contains no comparable
method.  Any later novelty grading has to rest on a literature comparison
and on ablation evidence, not on the number of files or figures.