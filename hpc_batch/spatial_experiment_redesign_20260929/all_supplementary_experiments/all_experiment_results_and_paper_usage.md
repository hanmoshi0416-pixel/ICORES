# E01-E11 Execution and Analysis of All Experiments

2026-9-29. This report completes the E01-E11 list of the earlier "Spatial Experiment Redesign and Analysis of Existing Data". The previous round of 96 spatial comparisons, 250 training runs, 1000 validation runs and 800 independent tests are all retained. This round adds 272 cluster jobs, of which 20 jobs each contain 20 stress simulations; therefore 272 must not be described as 272 simulations, and the 400 stress simulations must not be counted again as 400 scheduled jobs.

## 1. Item-by-item acceptance

|id|item|scale|status|description|
|---|---|---|---|---|
|E01|Full-archive audit of the historical layout|414 file records|executed and reviewed|Duplicate files, complete spatial states and the actual run centre inputs are deduplicated separately; incomparable files are listed separately|
|E02|Method comparison under equal budgets|96 runs|executed and reviewed|Reuses the complete formal results of the previous round|
|E03|Same-floor group selection ablation|12 runs|executed and reviewed|P1/B3 pairs with the same start and the same seed as in the previous round|
|E04|Four-start sensitivity|reuses 96 runs|executed and reviewed|Reuses the stratified analysis of the previous round|
|E05|Spatial-to-operational ranking|10 candidates / 1000 validation runs|executed and reviewed|The candidate library and the training rule are frozen|
|E06|Independent test on new tasks|800 runs|executed and reviewed|Executed after the selection was frozen; unfavourable results are retained|
|E07|Area and centre freedom|42 runs|executed and reviewed|Feasible, proven infeasible and unknown are recorded separately|
|E08|From-scratch assignment and diagnosis feedback|30 runs|executed and reviewed|Completing the experiment is not the same as the generation method succeeding|
|E09|Scale and reference solutions|150 runs / 30 instances|executed and reviewed|Plus exhaustive cross-checks of 10 6-department instances|
|E10|New stress mechanism|400 runs|executed and reviewed|Includes same-seed undisturbed controls and combined stress|
|E11|Limit on the number of changed centres|18 runs|executed and reviewed|The originally optional item was also executed; not treated as real construction cost|

"executed and reviewed" means that the prescribed settings, the raw results and the constraint / metric checks are all in place; it does not mean that every hypothesis holds, and it does not mean that the time-limited solve proved global optimality. Settings that are directly excluded by a necessary condition keep their proof records; no MILP with a known contradiction was re-run merely to increase the count.

## 2. The historical layouts are not an independent sample pool

A total of 414 layout-related file records are registered, corresponding to 362 distinct original files; under the common paper_manual adjacency, the business locks and the 8% area scenario, 277 records pass the complete spatial audit. After deduplication there are 110 complete spatial states and 97 centre-docking inputs. Different area allocations of the same centres should not be counted repeatedly as independent layout evidence in the current centre-docking simulation.

There are additionally 31 records that contain only the run centre mapping, 88 small-instance / incomplete / different-scale records, and 11 records that lack a readable complete spatial state. 7 records do not satisfy the common model: 3 of them come from the 12% area scenario and the other 4 from different adjacency settings; this shows that they cannot be mixed directly into the 8% main comparison, and it is not enough to assert that the original experiment itself was invalid. Snapshots of all original files, their provenance and SHA256 are stored in `hospital_spatial_hpc_20260929/history_audit/`.

## 3. E03: A same-floor group is not automatically better or worse

The difference is defined as the same-floor group objective minus the baseline objective; only a negative value is an improvement.

|baseline|same_floor_better|same|same_floor_worse|mean_difference|
|---|---|---|---|---|
|P1|12|0|0|-300.667|
|B3|0|0|12|990.75|

Each group contains 6 movable departments, with 4 common starts, 3 seeds and 600 s. floor_5 has only 4 movable departments, so the fixed group size puts it outside the candidate range of the same-floor groups; this ablation must not be interpreted as having changed the single factor of "cross-floor coordination". The original negative evidence of P1 against B3 remains valid, and it should not be rewritten as a general advantage because one ablation result happens to be favourable.

## 4. E07: Reinterpreting the area margin

|area|fixed_centres|released_centres|
|---|---|---|
|0%|proven_infeasible 3/3|proven_infeasible 3/3|
|4%|proven_infeasible 3/3|proven_infeasible 3/3|
|6%|proven_infeasible 3/3|feasible 3/3|
|7%|proven_infeasible 3/3|feasible 3/3|
|8%|feasible 3/3|feasible 3/3|
|10%|feasible 3/3|feasible 3/3|
|12%|feasible 3/3|feasible 3/3|

This is the complete area, adjacency, centre and business constraint feasibility check under the fixed historical floor assignment. The objective of the released-centre rows was not minimised, so the distance objective of their feasible solutions must not be compared with the best observed objective of the main experiment as a ranking of the algorithms. 0% and 4% already violate the total-area necessary condition of at least one floor; their three seed records are not three independent statistical pieces of evidence. The lowest feasible tested level is also not the exact minimum over a continuous area parameter.

## 5. E08: Does from-scratch generation hold up

|method|fully_feasible|mean_candidates|proven_cuts|distinct_valid_assignments|
|---|---|---|---|---|
|single|0/10|1|0|0|
|multiple|0/10|5|0|0|
|diagnostic|0/10|5|50|0|

This experiment did not import the historical floor assignment. Both multi-candidate methods use at most 5 candidates; the diagnostic group excludes a floor / department combination only after the independent within-floor feasibility MILP has proven it infeasible. A timeout does not produce an infeasibility exclusion. This round tested 110 candidates in total; the failure states aggregate to floor_4, proven infeasible: 110. The complete failure records are in `E08_per_candidate_failure_reasons.csv`, and the upper-level assignment, the lower-level state and the log of every candidate are kept as well.

If the above feasibility rate is not enough to support from-scratch generation, the paper must keep the boundary of "spatial optimisation under an existing floor assignment" and must not treat a solvable upper level as a solvable whole-hospital layout. What this experiment answers is the actual capability under the current implementation and budget; it neither proves that the problem is globally infeasible nor guarantees that a longer budget would succeed.

## 6. E09: Small-scale reference solutions and bounds

The differences below are relative to the reference feasible solution obtained by the complete fixed-floor MILP within 120 s; each of the four methods gets 60 s. A negative value means that a method is better than the time-limited reference solution, which is allowed while the reference is not yet proven optimal.

|size|reference_proved|B1_mean_difference_pct|B2_mean_difference_pct|B3_mean_difference_pct|P1_mean_difference_pct|
|---|---|---|---|---|---|
|6|10/10|0.197|0.197|0.0|0.0|
|10|10/10|1.048|0.62|0.048|0.518|
|14|0/10|0.367|0.02|-0.28|1.371|

Of the 30 instances, 20 have a reference that is proven optimal; for the rest the valid bound and the reference feasible solution must be reported, and they must not be labelled as an optimality gap. In addition, the legal centre configurations of all 10 6-department instances are enumerated and the MILP reference results are cross-checked independently, see `E09_six_department_exhaustive_crosscheck.csv`. These are constructed complete small-hospital models that keep the fixed floors, the centre locks, the area and the adjacency requirements, but they do not include the full complexity of a real hospital; they are not 30 additional real hospitals.

## 7. E10: How the fixed layouts perform under the new stress

The 4 layouts selected in the previous round are kept; nothing is re-selected and no prior is retrained. The following extract shows B1_other, which was selected by the service rule in the previous round, and M0; the full results of the other layouts are in the table as well.

|rule|setting|new_layout_wait_min|wait_mean_difference_vs_M0_min|new_layout_delivery_on_time_all_generated_pct|on_time_mean_difference_vs_M0_pp|new_layout_failed_tasks|
|---|---|---|---|---|---|---|
|distance|control|1.466|-0.125|93.92|-0.12|0|
|distance|demand_150|11.095|-1.514|87.66|3.54|0|
|distance|capacity_70|52.395|-0.192|87.2|3.22|160|
|distance|speed_80|1.487|-0.159|90.0|0.88|0|
|distance|combined|101.448|0.69|70.23|13.55|1589|
|linear|control|1.407|0.02|93.92|-0.16|0|
|linear|demand_150|10.701|-0.147|87.66|1.34|0|
|linear|capacity_70|50.5|-0.339|87.15|0.18|160|
|linear|speed_80|1.422|-0.003|90.0|0.8|0|
|linear|combined|88.153|-0.4|70.2|3.63|1589|

control is the undisturbed case; demand_150 is 1.5 times the demand; capacity_70 is 0.7 times the concurrent capacity; speed_80 is 0.8 times the speed; combined applies all three at the same time. Each condition uses 10 new seeds, and the task hashes are paired consistently across all layouts and path rules. Across the 400 simulations the total number of failed tasks is 14025; the capacity and permission checks of all completed events passed. Failed tasks must not be removed from the denominator of the on-time rate.

After the prescribed paths were reconstructed further, the paths of 3128 failed tasks contain edges whose capacity is smaller than the load of a single task; such a path cannot carry that task even if nobody queues. For another 10897 tasks the path capacity can hold the task on its own and without queueing the task would finish before the deadline, yet in reality it exceeded the simulation deadline because of queueing or service delay. The complete classification is in `E10_failure_reason_classes.csv`. The first class proves that the chosen path is not executable; it does not prove that all alternative paths are not executable. The current routing filters only permissions and does not filter edge capacity by single-task load; this limitation must be kept, and all failures must not be blamed on congestion.

The paired intervals resample the 10 seeds 10000 times; they are per-item descriptive 95% intervals with no simultaneous confidence guarantee, and this round does not re-select the layout on the basis of significance. Waiting / emergency time is conditional on the completed tasks and must be interpreted together with the number of failures and the on-time rate over all generated tasks. P95 is the quantile of each simulation averaged afterwards, and it must not be described as the overall P95 of all pooled tasks.

## 8. E11: Number of changes versus spatial gain

|cap|mean_spatial_objective|best_observed_objective|changed_centers|
|---|---|---|---|
|0|13670.0|13670.0|0,0,0|
|4|13306.667|13262.0|4,4,4|
|8|13246.0|13230.0|8,8,8|
|12|13177.0|13145.0|12,12,12|
|16|12901.333|12603.0|16,16,16|
|unlimited|12626.333|12587.0|20,25,23|

The three results come from the fixed B3 program with seeds 201-203 and a time of 600 s each; the cap constraint is computed from the number of changed centres of the whole hospital relative to the historical start. The curve of a time-limited search need not be monotone, and the points where "more changes were allowed but no better solution was found" must not be removed. A zero change also allows the area shares to be reallocated, but the centre-distance objective should not change. The number of centres is not the same as the cost of the refit.

## 9. Figures, code and reproduction entry points

F07-F12, that is 6 new figure sets in total, each provided as SVG, PDF and PNG; together with the 12 sets of the previous round this makes 18 in total. The Chinese font is Microsoft YaHei, the SVG uses glyph paths and the PDF embeds the fonts. The CSVs keep every instance / seed and all unfavourable results.

- Run and parameter documentation: `hospital_spatial_hpc_20260929/completion_suite/README.md`
- Frozen protocol and hashes: `protocol.json` in the same directory
- Raw supplementary results: `hospital_spatial_hpc_20260929/completion_results/`
- Raw computation logs: `hospital_spatial_hpc_20260929/logs/completion_63083793_*.out/.err`
- Complete re-check and source file hashes: `supplementary_completeness_check.json` in this directory

What this round completes is the listed experiments; it does not automatically declare all the paper's claims to be established. The paper has to revise its contributions, its scope of applicability and its conclusions on the basis of the positive and negative evidence; the current delivery does not cover the body of the original paper.
