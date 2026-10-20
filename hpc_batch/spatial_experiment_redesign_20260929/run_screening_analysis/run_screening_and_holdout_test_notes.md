# Operational screening and independent test of the candidate spatial layouts

The training and validation of the 10 deduplicated candidates and the independent test of the 4 frozen layouts are complete: 250 training runs, 1000 validation runs, 800 test runs. All task hashes are paired consistently; the fixed external entrances did not move with the layouts.

## How the layout was selected

Each spatial method contributes one 600 s representative from the historical start point and one from another start point, and the historical M0 and the earlier L2 of the paper are added. Duplicated actual run inputs are merged and the source mapping is kept. The candidates were not picked on the basis of the operational results.

Each candidate estimates its own load prior with five training seeds for each of the five scenarios. The validation set uses ten new seeds per scenario and evaluates the distance path and the linear load path separately; the layout selection reads only the validation results of the linear load rule. The test set uses twenty independent new seeds per scenario, and after the layout is frozen the two path rules are checked separately.

| rule | selected_layout |
| --- | --- |
| S1_spatial | B1_other |
| S2_wait | B2_start0 |
| S3_service | B1_other |

S1 selects the lowest spatial objective; S2 selects the lowest mean waiting among the candidates in which all tasks complete and the permissions hold; S3 additionally requires that the mean emergency total time on the validation set is not higher than M0 and that the on-time rate over all generated delivery tasks is not lower than M0, and then orders by waiting, by the number of changed centres and by the index. M0 can also be selected, and the rules can select the same layout. The service threshold here is a relative screening rule within the case; it is not a clinical safety standard and not a statistical non-inferiority proof.

## Do the tasks that took no part in the selection still support the gain

| layout | rule | waiting_difference_min | ci95_low | ci95_high | p_holm |
| --- | --- | --- | --- | --- | --- |
| B1_other | distance | -0.5630 | -0.6965 | -0.4341 | 0.0012 |
| B1_other | linear | -0.0687 | -0.1080 | -0.0289 | 0.0160 |
| B2_start0 | distance | 0.0820 | 0.0574 | 0.1054 | 0.0012 |
| B2_start0 | linear | -0.1247 | -0.1463 | -0.1044 | 0.0012 |
| L2 | distance | -0.0433 | -0.0602 | -0.0260 | 0.0018 |
| L2 | linear | -0.0410 | -0.0569 | -0.0256 | 0.0018 |

All of the above are "candidate minus M0", and only a negative waiting difference indicates an improvement. When the interval crosses zero, the current data are not enough to rule out no difference; a stable gain must not be claimed merely because the mean is slightly lower. All four metrics and the per-scenario data are in the CSV; the delivery differences are in percentage points and the other time differences in minutes.

Over the 20 simulation seed blocks, the intervals use 10000 paired bootstrap resamples; within one block the five scenarios are kept together and aggregated with equal weight, and the thousands of tasks are not treated as independent samples. The p-values use 19999 paired sign flips, and Holm corrects all 24 layout, rule and endpoint comparisons simultaneously; the 95% intervals are per-item intervals, not simultaneous confidence intervals. The inference is limited to the synthetic task mechanism of this case.

The number of incomplete runs is 0 in the validation and 0 in the test. The permission violations are 0 and 0; the corridor capacity check failures are 0 and 0. The completion, failure and on-time rate denominators are kept in the per-run results.

The time averages refer to the completed tasks; if the completion rate drops in a later scenario, a lower time average must not be read on its own as an improvement. All test tasks of this batch completed, so this denominator change did not occur.

## The other metrics and the adjustment cost that must not be hidden

| rule | metric | difference_vs_M0 |
| --- | --- | --- |
| distance | p95_wait_min | -2.9025 |
| distance | clean_dirty_edge_minute_conflicts | -48.2475 |
| distance | public_dirty_edge_minute_conflicts | 94.2850 |
| distance | average_distance | -27.7276 |
| distance | waste_average_total_min | -11.1586 |
| linear | p95_wait_min | 0.1100 |
| linear | clean_dirty_edge_minute_conflicts | -47.2650 |
| linear | public_dirty_edge_minute_conflicts | -101.8925 |
| linear | average_distance | -27.7449 |
| linear | waste_average_total_min | -12.3739 |

This set of additional metrics is a supplementary description and adds no post-hoc significance conclusion. The P95 waiting difference and the waste average total time difference are in minutes, the distance keeps the distance unit of the model, and the shared-corridor occupancy proxy is in edge-minutes and cannot be read directly as infection risk. The B1_other layout selected by the service rule changed 35 department centres relative to the historical layout, and the engineering modification cost did not enter the main optimisation objective of this round.

The mean improvement of the four prespecified primary metrics must be distinguished from "an across-the-board improvement in all metrics". A lower mean waiting, for example, can come together with a higher tail waiting, and the shared-corridor occupancy under a path rule may also increase. All of these metrics are kept in the results table, and they must not be hidden by re-selecting the layout after the fact.

## How the paper may use this

This evidence advances "proposing one spatial layout" into a complete case chain of "generating candidates under a unified compute budget - selecting with validation tasks - testing on new tasks". It does not guarantee that all metrics improve in the same direction, and it does not delete the unfavourable metrics. The difference in the ranking by the spatial objective and by the operational objective should be discussed as a result, not removed by changing the weights.

`layout_performance_summary.csv` and `spatial_vs_operational_rank_correlation.csv` give the performance of the candidate library. The correlation is based on a limited set of candidates that have passed the spatial screening; it is descriptive only and proves neither causality nor a general law. Whether a given layout is finally adopted must be decided by looking at the emergency, delivery, waiting, movement, spatial constraints and the extent of the adjustment together, and not on the waiting time alone.

The main evidence that is still missing is: from-scratch generation with a released floor assignment, the complete feasibility boundary under area relaxation, more independent cases and new stress scenarios. The existing 8% area scenario, the single hospital and the operational representation based on department centre docking remain limitations on the scope of applicability.
