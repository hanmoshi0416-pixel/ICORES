# Cluster resources and execution status of this round

Updated: 2026-9-29. This round has really executed the local development pilots; no SJTU cluster job has yet been connected to or submitted. The body of the paper is left unchanged, and no development result has been replaced by a formal conclusion.

## 1. How the cluster can accelerate this

This batch of tasks suits CPU parallelism; the current code does not call the GPU, and there is no cross-node distributed MILP. The different methods, start points and search seeds are mutually independent and can be computed at the same time with a Slurm array. Giving a single model more CPU cores does not guarantee linear speed-up, while a large memory does help with larger joint models.

The official SJTU material lists the Siyuan entrance `sylogin.hpc.sjtu.edu.cn` and the CPU queue `64c512g`, with 64 cores and 512 GB per node, allocated at 8 GB per core. It is recommended to use 2 cores and 16 GB per task in the development stage, to verify 1 item first and then at most 8 items at the same time; in practice the account permissions and the queue limits decide. The algorithm budgets of the 96-run draft sum to 37440 seconds, that is 10.4 hours of serial budget or 20.8 core-hours. The ideal pure-compute budget at 8-way parallelism is about 1.3 hours; this is not the actual completion time, and queueing, scheduling, hardware performance, modelling and checking all affect both the elapsed time and the accounting.

The official material consulted in this round:

- [SSH login and second-factor authentication](https://docs.hpc.sjtu.edu.cn/login/sshlogin.html)
- [Partition configuration](https://docs.hpc.sjtu.edu.cn/job/partition.html)
- [Array job example](https://docs.hpc.sjtu.edu.cn/job/jobsample1.html)

No directly usable SSH configuration was found on this machine. The old Slurm scripts in the project can only prove that jobs were prepared earlier; they cannot prove that a connection exists now, that resources have been obtained, or that a licence is valid. The current package uses HiGHS and needs no Gurobi licence.

## 2. What has been completed

1. A restricted spatial MILP shared by the 4 strategies has been implemented: B1 single-pass layer-by-layer, B2 multi-pass layer-by-layer, B3 random group, P1 high-contact-cost group. The fixed floor assignment and the complete spatial restrictions are kept.
2. The algebraic feasibility of the warm starts of the 6 hospital neighbourhoods has been verified; 3 small instances agree with the enumerated solution; it has been verified that illegal solutions are rejected and that a known feasible solution is kept when the budget runs out.
3. All 12 local development pilot runs of the first round have finished and have all passed the complete spatial audit. 3 seeds per method, a 180 s time limit, and a 200-round cap as well; the machine runs 2 tasks concurrently, so they are not mixed with the formal cluster timings.
4. It was found that the 200-round cap made the group-based methods stop early. The original version is kept as `solver_benchmark_v1.py`; the current `solver_benchmark.py` has removed that cap and uses the wall-clock budget as the main stopping condition.
5. The additional 4 30 s retests after the fix have all completed and passed the spatial checks. They are a separate development batch and must not be merged with the 180 s data into one ranking.
6. L1 and 3 random cost-perturbation start points have been generated; the 4 sets of centres all differ and all passed the spatial check. The objectives of the new start points are 15678, 15618 and 14480 respectively; the higher objective is a result of the start-point diversity, not of the optimisation. These start points still share the historical floor assignment and are not 4 independent hospitals.
7. A cluster package with an English directory layout, the pinned dependencies, the array job script, the draft 96-row formal job manifest, the result collector and the file hashes have been prepared.

## 3. Observed results and limitations

The best objective of B1 in the first round is 12648, and relative to the historical start point of 13670 this is a decrease of 7.476%. This is the best single value of the development pilot; it cannot replace the average performance of the method, and it cannot be attributed to the strategy alone; compared with the old version, both the budget and the linearisation implementation have changed.

In the first round all three search seeds of P1 stopped at 13496, and the 30 s retest with the corrected stopping rule is still 13496. The 30 s retest of B3 gives 12872. The current evidence does not support "P1 is better". A comparison across multiple start points on a unified platform is needed; if there is still no gain, the claim of a core innovation should be dropped, or a separate development version should explain and test a new basis for the group selection.

The results of the 30 s retest:

|method|final_objective|wall_s|iterations|
|---|---:|---:|---:|
|B1|13517|30.056|5|
|B2|13255|30.032|3|
|B3|12872|29.963|895|
|P1|13496|29.982|247|

Both B3/P1 have already broken through the original 200-round cap and used about 30 s. The peak memory of the first round is about 0.07-1.14GB, which reflects only the scale of this round; it cannot be used to guarantee that the memory of a larger cross-floor model is also sufficient.

The operational simulation, the candidate selection and the holdout test of the new layouts have not been carried out in this round. A lower spatial objective does not mean that the operational metrics improve across the board. All results are kept, and no result without improvement was deleted to make the new method look better.

## 4. Files and reproduction

- `development_pilot_results.md` and the CSV of the same name: the complete results of the 12 first-round runs.
- `development_pilot_comparison.svg`: a vector figure in Microsoft YaHei, with a note on the 200-round limit.
- `stopping_condition_fix_retest.csv`: the 4 30 s retests of the second round.
- `pilot/`: the per-run solutions, states, events and audits of the first round.
- `budget_fix_checks/`: the per-run results and the native solver logs after the fix.
- `validation/checks.json`: the small-instance validation results.
- `common_starts/`: the common start points and the generation records.
- `pilot_dataset_manifest.json`: the hashes of the data and of the dependent code.
- The sibling directory `hospital_spatial_hpc_20260929/`: the cluster package; the README contains the operating steps.

The first round used `solver_benchmark_v1.py`; the current version has changed, and the new program must not be passed off as the execution code of the old pilot. The old version switched off the native text log, so its solver files are empty and the native status / lower bound are kept in the structured events.json; v2 has enabled the native log and has passed the non-empty and repeated-call record checks.

The common model uses two-sided marginal linearisation, residual capacity and the exact contact cost of the fixed external departments. B1 is the layer-by-layer baseline under the unified implementation, not a verbatim reproduction of the algorithm of the reference paper. The lower bound of a restricted sub-problem is not a global lower bound of the whole hospital.

## 5. What information is still needed before submitting

The actual access route (SSH alias / login entrance, or web page / Code Server), the queues the account may use and the existing working directory have to be known. When a shared or student account is used, the account holder should confirm that the account may be used for this project. Passwords, verification codes and licence keys should not be sent in the chat; the person themselves can complete the authentication.

Once the access route is available, first perform a read-only resource check and a single-task verification on a compute node, then freeze the formal version and the 96-item manifest and submit. The formal experiments should be unified on the same kind of cluster node as far as possible; if two kinds of hardware are to be compared, report them separately as a hardware experiment and do not mix the speeds or the algorithmic advantage. The from-scratch floor repair, the operational selection and the holdout experiment that are not yet implemented should continue to be advanced item by item according to the experiment plan; this package must not be described as saying that all the paper's experiments are already complete.
