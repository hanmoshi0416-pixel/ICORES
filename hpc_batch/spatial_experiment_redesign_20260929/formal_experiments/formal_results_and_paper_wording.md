# SJTU cluster formal spatial layout experiment results

Results have been obtained for 96/96 cells, and they have been re-checked against the full spatial constraints and the objective. The four methods, the four common start points, the three search seeds and the two time budgets form a complete experiment grid; no record without improvement was deleted.

## What this round answers

What was tested here is: **under the existing floor assignment and with 8% area relaxation, when the within-floor space is adjusted with the same budget, which search strategy reaches a lower feasible objective, and does it depend on the start point?**

The four start points belong to the same building and the same floor assignment; the three seeds are search repeats, not three hospitals. The evaluation value is the sum of contact weights multiplied by centre distances, and it has no physical time unit. A lower objective does not automatically mean shorter waiting or a higher material on-time rate.

## Results of all methods

| budget_s | method | runs | objective_mean | objective_median | best_objective | worst_objective | runs_with_improvement | mean_wallclock_s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 180 | B1 | 12 | 13901.250 | 13506.000 | 12864 | 15408 | 12 | 180.165 |
| 180 | B2 | 12 | 14287.083 | 14013.500 | 13482 | 15542 | 12 | 180.146 |
| 180 | B3 | 12 | 12953.667 | 12967.000 | 12612 | 13201 | 12 | 179.984 |
| 180 | P1 | 12 | 14080.667 | 13979.000 | 13482 | 14991 | 12 | 180.038 |
| 600 | B1 | 12 | 12776.583 | 12859.500 | 12343 | 13288 | 12 | 543.816 |
| 600 | B2 | 12 | 14130.750 | 13863.000 | 13426 | 15478 | 12 | 600.239 |
| 600 | B3 | 12 | 12761.500 | 12695.500 | 12507 | 13049 | 12 | 600.010 |
| 600 | P1 | 12 | 14052.917 | 13932.000 | 13482 | 14991 | 12 | 600.036 |

Each table cell aggregates three runs from each of the four start points, with the start points weighted equally. The standard deviation and the range are in the CSV; they describe the dispersion of the runs in this case and are not interpreted as a cross-hospital confidence interval. B1 is allowed to terminate early once one pass is complete, so its budget is an upper limit. The other methods iterate on the remaining wall-clock budget. The time budget covers the modelling, the solving, the candidate auditing and the logging of each call; the shared data loading and the initial audit are not counted.

## Paired comparison on the same start point and seed

| budget_s | method | reference | paired_runs | objective_diff_mean | wins | ties | losses |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 180 | B2 | B1 | 12 | 385.833 | 1 | 3 | 8 |
| 180 | B3 | B1 | 12 | -947.583 | 11 | 0 | 1 |
| 180 | P1 | B1 | 12 | 179.417 | 6 | 0 | 6 |
| 180 | P1 | B3 | 12 | 1127 | 0 | 0 | 12 |
| 600 | B2 | B1 | 12 | 1354.167 | 0 | 0 | 12 |
| 600 | B3 | B1 | 12 | -15.083 | 6 | 0 | 6 |
| 600 | P1 | B1 | 12 | 1276.333 | 0 | 0 | 12 |
| 600 | P1 | B3 | 12 | 1291.417 | 0 | 0 | 12 |

The objective difference is "method minus reference", and only a negative value is an improvement. At 600 s, the cost-anchored group P1 scores 0 wins, 0 ties and 12 losses against the random group B3, with a mean objective difference of 1291.417. This result must be reported as it stands; the strategy must not be written up as a proven effective core innovation merely because it is targeted.

In the 600 s records, the median number of calls of P1 is 2009.5, while the median number of distinct department groups is only 17.0; the corresponding values for B3 are 6270.0 and 6268.5. This indicates that the current P1 repeats a small number of neighbourhoods many times, which is a checkable sign of stagnation; it cannot yet be concluded from this alone that the whole performance gap is caused by repeated group selection. The neighbourhood diagnostics CSV keeps the calls, the number of distinct groups and the number of acceptances of every run.

B1 assigns the remaining budget to the floors that have not been processed yet, whereas B2 rebuilds the model and uses at most 30 s per call, so the two differ in more than the number of repetitions. The result must therefore not be summarised as "multi-pass methods are generally worse than single-pass methods"; what is compared here are these two specific budget-allocation configurations. B3/P1 use the same six-department group size, the same sub-problem model and the same per-call time limit, which gives a more direct control on whether targeted group selection is effective.

## Best observed layout and its scope

The observed layout with the lowest objective in the 600 s experiments is `B1_start2_s202_t600`, with an objective of 12343; relative to the historical start point of 13670 this is an improvement of 9.707%, and 35 department centres changed relative to the historical start point. It is **the best result among the candidates run in this round**, and there is no whole-hospital global optimality proof. The gap / lower bound in the sub-problem logs cannot replace optimality evidence for the full model. The decomposition of the contribution by department pair and all centre changes are stored in separate CSVs, keeping both the improved and the worsened department pairs.

`candidate_list_spatial_screening.csv` takes one representative per method, namely the lowest 600 s spatial objective at the historical start point and at another start point, with ties broken by the run index; duplicate centre mappings are flagged. The candidate screening uses the spatial results only. After the historical start point and the earlier L2 of the paper are added, a common-task operational evaluation is carried out; the actual completion status and the results are governed by the separate "Operational Screening and Holdout Test Notes", and the final operational layout must not be identified on the basis of this spatial experiment alone.

## Auditable evidence and the experiments that are still missing

- `completeness_and_review.json`: the completeness of the 96 results, the re-check status and the SHA256 of the original files.
- `per_run_results.csv`: the budget, elapsed time, objective, start point, host, code hash and memory of every run; the results directory keeps the logs, the layouts, the constraint audits and the iteration records.
- `stratified_by_start.csv`: the sensitivity to the start point; the most favourable start point must not be shown alone.
- The same CPU partition, the same HiGHS version, 2 threads per task; different tasks run in parallel and a single MILP does not span nodes. A shared node may still show load fluctuations, so the run times only support comparisons on this platform under a limited budget.
- This spatial batch directly covers E02 and E04; the comparison of P1 against the random group in E03 can be reused, but the same-floor group selection ablation has not been done yet. E05/E06 are reported by the separate operational evaluation batch; the E07 area sensitivity extension, the E08 regeneration of the floor assignment, the E09 scale experiment and the E10 new stress test are not replaced by these 96 cells.
- All current methods are based on the historical floor assignment; they must not be written up as directly generating the optimal whole-hospital layout from an empty building, and they must not be written up as proving the algorithmic superiority through additional cluster resources.
