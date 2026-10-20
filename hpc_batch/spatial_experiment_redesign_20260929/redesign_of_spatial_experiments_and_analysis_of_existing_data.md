# Redesign of the Spatial Experiments and Analysis of the Existing Data

Date: 2026-09-29. Scope: re-analysis of the saved results and design of the next round of experiments. No solver call was made in this round, no new hospital simulation was run, and neither the paper nor the existing results were modified. The proposed new methods, seeds and sample sizes are all still to be implemented.

## 1. First state clearly what we are trying to prove

The spatial experiments do have to be redone, but the task must not be read as "run more and more until a layout is found that looks good on every metric". One complete feasible layout is enough to show that the model can produce a layout, but it is not enough to show that the solution method is better than a reasonable control, and it is not enough to support the claim that this layout is the operationally optimal choice for the hospital.

Four questions have to be answered separately:

1. Feasibility: given the building, the demand and the business constraints, can a complete compliant layout be generated?
2. Solving capability: under the same inputs, start point and computational budget, which method finds a better spatial layout more easily?
3. Selection basis: faced with several feasible layouts, how are departmental contact, running time, service assurance and degree of adjustment traded off?
4. External test: does a layout selected on the development data remain effective on tasks and stress scenarios that took no part in the selection?

"Improvement from a known start point" and "generating a layout from scratch" are two separate experiment groups. The former share the historical start point; the historical computation cost is not counted in the added improvement time, but it must be disclosed. The latter must not import the historical centres or the floor assignment behind the scenes.

## 2. Re-analysis of the existing evidence

The re-check script is `recheck_existing_spatial_experiments.py` in the same directory. The script reads the existing solutions, the case distances and the contact matrix, recomputes the full objective, reads the existing simulation CSVs and pairs them by task hash; it calls neither the solver nor the simulation. The full feasibility still refers to the original audit record; the spatial audit was not re-run in this round.

### 2.1 Advantages of the current layout and the comparison gap

|Layout|Per-floor time limit|Full spatial objective (lower is better)|Improvement over the historical start point|Number of changed centres|Total saved subproblem time|
|---|---:|---:|---:|---:|---:|
|L1 historical feasible start point|Historical computation|13670|0|0|Not mixed with the time added in this round|
|5->4->3->2->1|10 s|13514|1.1412%|16|32.87 s|
|1->2->3->4->5|10 s|13526|1.0534%|7|32.58 s|
|3->1->5->2->4|10 s|13526|1.0534%|7|32.62 s|
|L2 main paper layout, 5->4->3->2->1|30 s|13107|4.1185%|16|92.39 s|

Conclusions and limits:

- 13107 has the lowest objective among the saved layouts above, but 30 s and 10 s are not the same budget, so its ordering or its method cannot be declared optimal on that basis.
- 1->2->3->4->5 and 3->1->5->2->4 have exactly the same centres, occupancy and area shares; therefore the three 10 s orders produce only two distinct spatial solutions.
- None of the four improved layouts changes the floor assignment of any department; all of them still depend on the same historical floor assignment.
- Each setting has only one saved result, which is not yet enough to judge the stability with respect to the start point, the time limit and the randomness of the solver search.
- The times above are the sum of the saved runtimes of the individual subproblems, not a complete end-to-end timing. In future the model construction, the repair, the audit, the simulation and the total elapsed time must all be recorded as well.

### 2.2 The spatial objective improvement does not hold for every department pair

Of the 1596 department pairs, 28 have a reduced weighted contact distance, 19 have an increased one, and 1549 have an unchanged objective component. The improvement contribution is -1139, the adverse contribution +576, the net change -563. Note: "an unchanged objective component" does not mean that the physical distance is completely unchanged; zero-weight department pairs are included as well.

This supports an overall improvement of the weighted objective, but it does not support the claim that all important business contacts improve. The paths and the operational changes of business chains such as emergency-imaging and surgery-sterile-supply should be listed separately; the list of business chains must be fixed by the business definition and must not be reduced after the fact to the chains that happen to benefit.

### 2.3 The spatial improvement did not automatically turn into a broad operational improvement

Reading the 200 bridge records in `all_runs.csv` from the original project tree: 2 layouts x 2 routing rules x 5 scenarios x 10 seeds. All 100 layout pairs have the same task hash, the step size is 0.25 min, and the completion rate in the current records is 100% throughout. The table below gives the descriptive means with the five fixed scenarios weighted equally under the distance routing rule; it is not a new significance test.

|Metric|L1 historical layout|L2 spatially improved layout|L2 - L1|Interpretation|
|---|---:|---:|---:|---|
|Mean path distance, model distance units|206.6158|205.5660|-1.0498|Improvement|
|Mean travel time, min|33.2849|33.3825|+0.0976|About 5.85 s longer|
|Mean waiting time, min|8.7423|8.6981|-0.0442|About 2.65 s shorter|
|Mean total emergency time, min|48.7140|48.6928|-0.0212|Small decrease; a reliable gain cannot be judged from the mean alone|
|Delivery on-time rate, denominator is all generated delivery tasks|90.042%|89.612%|-0.430 percentage points|Worse|

Under the linear-load routing rule the mean travel time likewise rises by about 0.0962 min and the delivery on-time rate falls by 0.442 percentage points. The complete per-scenario results are kept in the CSVs. The direction is consistent under both routing rules, but this still involves only the same pair of layouts and the same building.

The research question can therefore be made concrete: among the candidate layouts that satisfy the building constraints, does a layout selected purely on contact distance diverge in ranking from the operational evaluation of the actual tasks? Can candidate generation and independent operational screening under a limited computational budget yield a layout with more stable service performance?

This is not about hiding the unfavourable result, but about using it as direct evidence for the next research question.

### 2.4 The limits of the area experiment and of solving from scratch

The existing area experiment fixes the centres for L1 and L2 separately and tests relaxation ratios of 0%, 4%, 5%, 6%, 7%, 8% and 12%, 14 settings in total. The saved records have no feasible assignment in the first five levels and a feasible assignment at 8% and 12%. It answers "at what area capacity can these two fixed-centre sets be assigned", not "are the original area conditions still feasible once centres may move or floors may change".

In the existing from-scratch floor assignment the first stage has a solution, but the later floor_4 is infeasible and floor_2 has no time-limited feasible solution. The two must be recorded separately: proving infeasibility and timing out without finding a solution are not the same state. Nor can the failure of this procedure be written up as proof that the whole hospital model is necessarily infeasible.

## 3. What the reference paper can lend, and what can no longer be packaged as novelty

The reference paper *An Optimization-Based Approach to Facility Layout Planning in Hospitals* has been read closely for the experimental dimensions of Chapter 7 and the solver comparison of Section 8.3 (printed pages 84-91, around PDF pages 102-109). Its comparisons include solving the whole model, solving each layer independently, bottom-up, top-down, ordering by department count, starting from the priority floor, repeated layer-by-layer solving, and jointly solving some floors. Chapter 7 also discusses area, adjacency, weights and the number of solving stages.

What can be borrowed is the way of organising the work: "fix the comparable conditions - change exactly one factor - report both solution quality and computational effort - explain the business result". Changing the solving order, sweeping the floors repeatedly, using two stages, or using an off-the-shelf solver cannot by itself be presented as a new algorithm.

The check against the external literature also shows that hierarchical hospital layout and fix-and-optimize have already been studied, and that combining simulation with optimisation is not a blank area:

- Helber et al., 2016, hierarchical hospital layout and fix-and-optimize: [the university's official research record](https://research.uni-hannover.de/en/publications/a-hierarchical-facility-layout-planning-approach-for-large-and-co/). In this round the research record and the abstract were consulted; a full re-reading of the paper is not claimed.
- Bhosekar et al., 2020, simulation and optimisation of a hospital material transport system: [the author's preprint abstract](https://arxiv.org/abs/2006.10031). It studies AGVs and the transport system, and is not exactly the same department-layout problem as this paper.
- A 2023/2024 related study was found that combines resource-flow and spatial-adjacency optimisation with simulation evaluation: [the publisher's entry](https://www.sciencedirect.com/science/article/pii/S2352710223016455). In this round only the search abstract was obtained and full-text access on the publisher's side was restricted; no claim is made on this basis as to whether the specific algorithm is the same as or different from the one here.

The following novelty can therefore only be listed as candidate research contributions awaiting validation; it cannot yet be written up as established novelty.

## 4. The proposed main line and the two priority directions

### 4.1 Main line

The contact requirements of the hospital's functional departments and the requirements of the actual task running are not fully consistent. First generate several feasible spatial layouts under the given building and business constraints, then analyse the differences in spatial objective, degree of adjustment and operational performance; select the layout according to the service requirements fixed in advance, and finally test it on tasks that took no part in the selection.

### 4.2 Priority direction 1: joint adjustment of high-cost department groups

The existing layer-by-layer solving adjusts only one layer per run; tightly coupled departments across layers can hold each other back. The proposal is that, in the main experiment with the floor assignment fixed, a small group of strongly connected departments with a large current contribution is released and their centres, occupancy and area shares are adjusted jointly, with all other departments fixed. The released departments may come from two floors, but that does not mean that departments are allowed to move across floors.

First form candidate groups by ranking the weighted distance contribution of the department pairs in the current layout, then re-optimise them jointly under conditions on group size, adjustable space and business locks. Each run accepts only solutions that pass the full spatial audit and do not increase the main spatial objective; the reasons for rejection are stored. The scoring uses only the current layout and the inputs and never reads the held-out operational results. Same-floor groups and cross-floor groups must be recorded separately, to explain where the improvement comes from.

The key control is "the same group size and the same repair model, but with the department groups chosen at random". If the targeted group selection is not better than the random group selection, it should be downgraded to an engineering search strategy rather than packaged as core novelty. Joint adjustment itself is a mature optimisation idea; the potential contribution lies in the basis for group selection under hospital constraints, in the control of the group size, and in reproducible evidence of effectiveness.

### 4.3 Priority direction 2: layout selection with service requirements

For the same frozen candidate library, compare "select by spatial objective", "select by mean waiting time" and "satisfy the service requirements first". The last rule should first check task completion, permission violations, emergency time and delivery punctuality, and only then compare waiting time and degree of adjustment. All thresholds, priorities and tie-handling rules are fixed before the validation results are revealed.

When a threshold has no clinical or managerial basis it can only be called a scenario assumption of the study, not a hospital safety standard. Several tolerances on the relative change from the baseline can be used for a sensitivity study, showing in full under which conditions an acceptable layout exists; if none exists, the baseline is kept as it is, or it is reported that no candidate satisfies the conditions.

This is only "operational evaluation guiding layout selection". It may be called simulation-feedback optimisation only if the simulation results actually determine the subsequent spatial neighbourhood, cost or constraint and the feedback process is recorded; a single evaluation must not be written up as a closed-loop algorithm.

### 4.4 Reinforcing direction: linking the floor assignment to within-floor feasibility

If the paper is still to emphasise generating the hospital layout from scratch, this direction must be added: the upper level produces several floor assignments, the lower level verifies the configurability of their centres and areas, and on failure the department combination that caused the failure is recorded and the floor assignment is repaired or replaced.

The minimum control set is: one floor assignment; several candidate assignments without diagnostic feedback; several candidates with diagnostic repair. Under the same total time and the same maximum number of candidates, separate the effect of "having tried more often" from the effect of the feedback.

In the implementation, an exclusion constraint that "proves infeasibility" must not be added when the time limit expires without a solution. Even if the lower level is judged infeasible, it must still be checked whether that judgement depends on the already fixed centres of the other layers; only an infeasibility proof that is genuinely valid for the upper-level combination to be excluded may become a logical exclusion constraint. Otherwise only a heuristic avoidance can be recorded, and it must remain revocable. The first version should be explicitly called candidate screening and repair, and must not claim Benders decomposition or a convergence guarantee.

This direction answers the existing gap more directly than changing the order, but it is also more expensive to implement. If there is not enough time, the paper's conclusion should be narrowed to "layout improvement under an existing floor assignment" rather than covering up the from-scratch failure with more local experiments.

## 5. The method group of the main experiment

All methods are first compared under the same floor assignment, the same area scenario, the same complete constraints and the same main spatial objective.

|ID|Method|Purpose|Current status|
|---|---|---|---|
|B0|Common feasible start point without adjustment|Measures whether there is an improvement; not ranked on computational efficiency|Existing|
|B1|Single-pass layer-by-layer solving in a fixed order|Baseline of the existing method|Existing; total budget and logging must be unified|
|B2|Multi-pass layer-by-layer solving in a fixed order|Rules out the explanation "it is only that more was computed"|Unified version to be implemented|
|B3|Random group selection, joint re-optimisation|Strong control for P1 with the same group size and the same repairer|To be implemented|
|P1|Group selection by contact cost, joint re-optimisation|Verifies whether targeted group selection is effective|To be implemented, to be validated|

The point is not to bolt on a genetic algorithm, a particle swarm or an ant colony. Start with methods that are structurally close and that clearly isolate the factor responsible for the improvement. On small instances, use a complete MILP as the reference; as long as the original algorithm of the paper has not been reproduced, B1 can only be called a unified implementation of that reference idea, and must not be given the name of that paper's algorithm with a claim that it has won.

The budget is unified to two end-to-end levels, 180 s and 600 s, with two threads per process. The one-off common input reading may be listed separately, but the modelling, the group selection, the repair and the checking that are specific to each method must be timed. Each solver call may use only the remaining budget; the small timeout caused by the last call is recorded. The multi-pass and the joint methods must not be given more total time. When B1 finishes early it may stop, and its incumbent solution at its actual time is compared with the incumbent at the common deadline; the benefit of the further improvement by B2/B3/P1 must be shown as a time curve as well.

The main trial should first prepare 4 mutually distinct common start points that pass the full audit: L1 and 3 pre-generated feasible perturbed solutions. They still come from the same case and the same historical floor assignment, so they can only test local sensitivity to the start point and must not be called 4 hospitals. Every method receives the same set of start points; the common cost of generating the start points is listed separately and its allocation explained.

4 start points x 4 methods x 3 search seeds x 2 budget levels = 96 runs. The 3 search seeds are there to test the randomness of the search; for a deterministic method with no genuine random entry point, do not duplicate identical runs to fill the count. Repeats based on the time limit can measure wall-clock variation, but they are not independent problem instances. Tuning is done first on separate small-scale development instances; P1 must not be modified repeatedly on the basis of the results of the formal main comparison.

The nominal budget of the 96-run setting sums to 10.4 hours; this is only the arithmetic of the computational budget, not a measured runtime and not the total project schedule. First run a pilot of 1 start point x 4 methods x 3 seeds x 180 s = 12 runs, checking memory, progress and the logs; if the method or the protocol changes afterwards, these 12 runs are development data only and are not mixed into the formal experiment.

## 6. Experiment plan

|ID|Question to be answered|Design and scale|Core metrics and analysis|Suggested figures|Current status / priority|
|---|---|---|---|---|---|
|E01|Are the existing layouts comparable, and are they duplicated?|Register all existing centres, occupancy, shares, floor assignment, source and budget; de-duplicate separately by full spatial state, centre state and operational input state|Full objective recomputation, storage audit, duplicate count, source and budget gaps|Layout source table, de-duplication table|Partly completed in this round, P0; a unified whole-archive audit is still to be done|
|E02|Which method is more effective under the same budget?|B1/B2/B3/P1, 4 common start points x 3 search seeds x 180/600 s, 96 runs in total; B0 listed separately|Incumbent best objective, time to first improvement, share of successful improvements, peak memory, objective-time curve|Performance table, time curve, paired point plot|Not completed, P0|
|E03|Does the targeted group selection actually contribute?|P1 reuses E02 against B3; in addition the P1 cross-layer joint group is changed to a single-layer group of the same size, 4 start points x 3 seeds x 600 s = 12 runs|Spatial objective difference, improvement per unit time, share of successful neighbourhoods, affected department pairs|Ablation table, contribution decomposition figure|Not completed, P1|
|E04|Is the method effective only from one start point?|Reuse the four start points of E02; stratify the method effect by start point, keeping the failures and the no-improvement runs|Improvement rate per start point, range, worst performance; diversity of layouts with the same objective but different centres/area|Start point-method heat map|Main start point available, extension not completed, P0|
|E05|Is the distance-optimal also the operationally optimal?|Freeze 8-12 de-duplicated candidates, including L1/L2 and one representative of each method; the same training/validation tasks, with no method given a monopoly on the number of candidates|Rank differences between the spatial objective and waiting/emergency/punctuality; descriptive Spearman correlation; trade-off between candidates|Spatial objective-operational scatter plot, candidate evaluation table|2 layouts and 200 runs exist, the candidate range is insufficient, P0|
|E06|Is the layout selection rule effective on new tasks?|Compare three rules in the same library: minimum spatial objective, minimum mean waiting time, service requirements first; at most 3 selected layouts + L1/L2, 5 scenarios x 20 new seeds x 2 routing rules, at most 1000 simulations|Paired difference, 95% interval, pre-specified primary metrics, multiple-comparison correction, punctuality over failures and over all generated tasks|Selection basis table, hold-out set difference figure|Not completed, P0|
|E07|Is the 8% area relaxation only the result of locking the old centres?|For each level 0/4/6/7/8/10/12%, compare two scopes: fixed centres, and released centres with fixed floors; 3 time-limited attempts per level, at most 42 in total; the cross-layer release is strengthened separately|Feasible / proven infeasible / timed out and unknown; objective, time to first feasibility, feasibility rate|Feasibility status matrix, area-objective curve|The 14 old fixed-centre settings are done, the released centres are still to be done, P1|
|E08|Can the historical floor assignment be escaped?|Single upper level, several candidates without feedback, several candidates with diagnostic repair, 10 search seeds x 600 s, at most 30 runs, including all the time of the upper and the lower level|Full feasibility rate, time to first feasibility, failure reasons, objective and layout diversity|Failure classification table, feasibility rate and time figure|The old single attempt failed; reinforcing direction, P1; P0 if from-scratch generation is claimed|
|E09|How far is the solution from optimal on small instances?|3 size levels x 10 pre-generated instances per level; reference full MILP with a 120 s limit, 4 methods with 60 s each, one pre-set search seed per instance; repeats may be added|Objective on the same instance, feasibility rate, gap to the proven optimum; when optimality is not proven only the bound is reported|Scale-time table, optimality gap distribution|Not completed, P1|
|E10|Is the layout still usable when it meets new stress?|At most 5 layouts frozen before E06, 3 perturbations of higher demand / lower capacity / lower speed x 10 new seeds x 2 routing rules, at most 300 runs; additional combined scenarios are added|Completion, timeout, emergency tail time, punctuality, waiting; the fixed layout is not reselected|Stress variation figure, service degradation table|There are perturbation experiments on the original layouts, but not yet on the newly selected layouts, P1|
|E11|How many departments have to be moved before there is a benefit?|If an implementation cost is to be added, use the number of moved centres 0/4/8/12/16/unlimited as the exploration levels, fix everything else, 3 search seeds per level|Benefit-move count trade-off; the centre count is not the actual retrofit cost|Trade-off curve|Optional, P2|

The "small instances" of E09 must be made explicit: are they complete synthetic hospitals, or fixed-boundary subproblems of a large hospital? The latter can only support local solving capability and must not pass as multi-hospital generalisation. When they are generated, keep the records of area, adjacency, locks and the known feasible construction; the failed samples are also registered, and not only the instances that are easy to solve. For instances without a global proof, do not use the label "optimality gap"; use "difference from the reference feasible solution" or a valid upper and lower bound interval.

## 7. How to generate the candidates and select the final layout

### 7.1 Generation and de-duplication

First keep L1, L2 and the two existing distinct 10 s layouts as the historical candidates, mark their source and budget, and do not count them as independent successful runs of the new methods. The outputs of the new methods record all intermediate incumbent solutions under a unified protocol. When 8-12 candidates are selected from the candidate library for the operational evaluation, each method uses the same quota or a unified spatial quality-diversity rule that is blind to the operational results; P1 must not be given more chances to be selected.

Layout diversity has at least three kinds: different centre mappings; different complete area allocations; different operational model inputs. A layout in which only the area shares change while the centres and the operational network inputs are exactly the same may produce the same simulation under the current centre-stopping model, and the result for exactly the same inputs can be reused, but a hash mapping must be kept and it is not an independent sample.

It is not acceptable to keep only the few near-duplicates with the lowest spatial objective; layouts that are within a certain range of the spatial objective and differ in centre structure are to be kept. The accepted range of objective degradation and the diversity threshold are fixed before the operational validation data are read; only the sensitivity to different thresholds is examined, and the threshold is not moved afterwards just to admit some "good-looking" layout.

### 7.2 The use of the three task data sets

Training set: build the path load priors or the feedback costs. Validation set: compare the candidate layouts, select the layout and the parameters. Final test set: once the layout and the parameters are frozen, it is only evaluated.

The proposed sizes are 5 seeds/scenario for training, 10 seeds/scenario for validation and 20 seeds/scenario for testing. The concrete seed numbers must be checked against all the numbers already used in the project before implementation and frozen together with the task hashes; in this round the numbers that have not yet been checked are not written up as an effective protocol. Tasks such as 801-820 that have already been seen must not be called an unseen test set again.

Different layouts change the corridor loads. If the load priors are re-estimated for every layout, the same training tasks and the same training budget must be used, so that the comparison is "layout plus the same training procedure"; a prior that is specific to one layout must not be lent to another layout without saying so. The distance routing rule serves as the control that does not depend on a training prior, and is reported separately from the linear rule trained by the fixed procedure.

### 7.3 The three selection rules

S1: minimum full spatial objective; ties are broken by a pre-defined layout ID.

S2: minimum mean waiting time on the validation set; any unfinished task must be listed separately as a failure, and it is not allowed to look like less waiting time merely because only the completed tasks are counted. All candidates must still pass the spatial feasibility and permission checks.

S3: first satisfy the completion rate, the permission, the emergency and the delivery requirements, and then select from the candidates the layout with lower waiting time and fewer centre changes. The primary metrics and the priorities are written into the configuration file; when no candidate satisfies the conditions, report "no qualifying candidate" and do not relax the requirements on the spot. Filtering with point estimates from the validation set is only a decision rule, not a proof of statistical non-inferiority.

The three rules may select the same layout; that is a result and must not be forced into different layouts. They may lose to the baseline on the test set; nor may another layout be chosen after looking at the test results and still be called the layout selected on the validation set.

If a set of non-dominated solutions really has to be shown, it is called only "an empirical trade-off set within this candidate library", not a global Pareto front. The operational metrics carry estimation error, so the figure should show the uncertainty or at least state that the set is built from the means alone.

## 8. How the data are analysed

### 8.1 Spatial optimisation

The same instance, start point, search seed and budget form a comparison block. Report the objective, the improvement ratio, the worst value, the number of successes and the elapsed time for all runs. Keep the cases with no solution, with no improvement and with an abnormal termination; do not report only the average of the successful results. Because the warm start is feasible in the first place, the final feasibility rate may stay at 100% throughout, so the share of runs that found a new improvement and the candidate audit pass rate should also be reported, to avoid "everything succeeds just because the start point was kept".

The main figure is the objective as a function of cumulative wall-clock time, not only the last bar; the incumbent best can be updated only after a feasible solution has been obtained and verified. If a future joint or multi-pass update makes the full objective worse, it must not be counted as an improvement even if the subproblem objective is smaller.

The 4 perturbed start points and the 3 search seeds of one hospital are not 12 independent hospitals. In the main case the emphasis is on the paired difference, the range and the stability; if a cross-instance inference is wanted, the independently constructed instances of E09 are the unit, and the scope of the synthetic data must be stated. The existing 10 s settings have one run per group, and no spurious significance test is performed.

### 8.2 Multi-flow operation

Fix the scenario and the seed, give every layout the same task list; check that the task hashes, the request times, the types and the service demands agree. The unit of statistical analysis is the complete simulation replicate; the thousands of tasks inside one run are not thousands of independent samples. Give the differences and the paired bootstrap intervals for each scenario separately; if the scenarios are combined, aggregate with the pre-specified equal weights or business weights, and do not change the weights because of the results.

The equal-weight analysis of the five scenarios must keep its meaning of "the overall performance of the design scenarios"; it is not the overall average of a natural hospital population. If the same seed is used to construct the tasks across scenarios, the combined interval resamples the scenarios together by seed block, to avoid ignoring the correlation. The 20 test runs are only the starting scale; first estimate the interval width from the development data and fix the sample size or a legitimate precision stopping rule before the formal test.

Fix 2-3 primary metrics in advance, for example the mean waiting time, the total emergency time and the punctuality over all generated deliveries; the completion rate and the permission violations act as necessary constraints. For the main comparisons, for example S3 against S1, S3 against L1 and each scenario, fix the family of tests in advance and apply the Holm correction. The other metrics are kept as exploratory results and are not promoted to primary results merely because they are significant. Not significant does not mean equivalent or non-inferior.

For every time metric, also give the proportion of unfinished tasks; when there are unfinished tasks, a method that completes all of them must not be declared better by directly comparing the mean of the completed subset. Failed tasks and undelivered tasks still enter the corresponding completion-rate and punctuality denominators; where necessary, set a uniform observation window and report the censoring.

### 8.3 Why it becomes better or worse

Decompose the spatial objective by department pair, by within-floor and by cross-layer contacts; decompose the running time into travel, waiting and service; analyse the critical business chains and the high-load edges. If the path gets shorter but the movement gets slower, the edge speeds, the stairs and lifts and the rounding of the times have to be checked further, and it must not be attributed automatically to congestion.

The scatter plot and the rank correlation between the spatial objective and the operational results only describe the association within the candidate library and are not to be read as a causal effect or a general law. Similar layouts produced by different methods are not independent hospital samples. The clean/dirty co-occupancy metric can only express the spatial and temporal co-occupancy in the model and cannot be read directly as a probability of infection.

## 9. What has to be recorded and plotted

For every solve, save at least: experiment ID, method, instance hash, start point hash, code version, solver version, search seed, threads, wall-clock budget, actual time of each stage, peak memory, native status, whether a feasible solution was obtained, valid lower bound and gap, full objective, changed departments, floor assignment, audit report, final solution.

For every operational evaluation, save at least: candidate layout ID, training/validation/test role, rule, prior hash, scenario, seed, task hash, time step, number of completed/failed tasks, metric denominators, overall metrics, classified metrics and the necessary task-level trajectories.

Suggested new core figures:

1. Objective-time curve at equal budget: the horizontal axis is the cumulative seconds, the vertical axis the full spatial objective, faceted by start point.
2. Start point-method heat map: each cell is the improvement ratio, with the failures and the no-improvement cases also marked.
3. Spatial objective-operational performance scatter plot: the horizontal axis the spatial objective, the vertical axis the waiting time or the punctuality, the colour indicates the method, and the selected layout is highlighted separately.
4. Candidate layout trade-off plot: the number of moved departments against the spatial improvement, or the emergency time against the delivery punctuality; do not mix the units.
5. Hold-out task paired difference plot: the mean difference and the 95% interval by scenario, with the favourable direction made explicit.
6. Area setting-feasibility matrix: "proven infeasible" and "timed out and unknown" are shown with different symbols.
7. Before-and-after building plan of the key departments: use the original building drawing code, the same scale and the same colours, and mark the moved departments and their business contacts.

Tables to keep: the inputs and the common conditions, the method definitions, the complete results, the ablation, the basis of the candidate selection, the hold-out test and the failure reasons. The existing figures are uniformly set in Microsoft YaHei and keep the SVG/PDF; the new figures follow this convention.

## 10. The execution order for the student over the next few days

|Order|Task|Acceptance criterion|
|---|---|---|
|Day 1|Freeze the inputs, tidy the candidate library, the de-duplication, the unified audit and the timing interface|It is possible to state the origin of every layout; all methods use the same constraints and objective; E01 completed|
|Day 2|Implement B2/B3/P1, do the small-scale validation and the 12 development pilot runs|The joint model agrees with the full objective; no crash when there is no solution and no overwriting of the incumbent feasible solution; memory and time budget are controllable|
|Day 3|Freeze the methods and the parameters, run E02/E03, output all the spatial layouts|Fair comparison table, time curve, ablation results; even if there is no better result it is kept|
|Day 4|Freeze the candidates, train the priors, validate the selection, register S1/S2/S3|The number of candidates is fair; the reason for the selection is re-checkable; the test tasks have not been used for the selection|
|Day 5|Run the hold-out test and the necessary area checks, update the main text and the figures|It is possible to explain which layout was finally chosen, why, under which conditions it works and what it costs|

The above is a work order and a rough organisational suggestion, not a guarantee of the completion time. E08 from-scratch generation, E09 multi-instance and E10 stress test are scheduled according to the scope of the study; if the paper is to claim building a hospital from scratch or broad generalisation, the corresponding evidence must not be omitted.

## 11. How the paper should be rewritten

Chapter 4: the spatial solving method and the fair comparison; first define the common conditions, then show the effect of the methods; state the "origin of the historical layouts" and the "scope of from-scratch generation" explicitly.

Chapter 5: the candidate layouts, the spatial results and the structural features needed for the selection. L2 is not announced in advance as the final optimum; the feasible candidates and their trade-offs are introduced instead.

Chapter 6: the multi-flow running model and the evaluation rules, explaining how different layouts are mapped onto the same task system and how training and testing are separated.

Chapter 7: the spatial-running relationship, the candidate selection, the validation on unseen tasks and the stress test. The final layout figure is updated from the frozen selection result; if the final selection is not the current L2, the numbers, the figure captions, the running inputs and the replays in the whole text must be changed accordingly, and not only one building drawing replaced.

How the novelty is stated is decided by the results: only if the targeted joint adjustment is effective can a method improvement be claimed; only if the operational filtering is stably better than the spatial filtering can a decision value be claimed; only if the repair raises the feasibility rate of from-scratch generation can a contribution of the linking mechanism be claimed. If only the conflict of objectives in a single case has been proved, it should be written honestly as an experimental finding with limits, and three points of novelty must not be assembled out of it.

## 12. Files and how to recompute

- `existing_layout_comparison.csv`: the records of the 5 existing layouts, with the full objective, the times and the state hashes.
- `existing_objective_decomposition.csv`: the per-component contribution of the objective for the 1596 department pairs.
- `existing_layout_performance_equal_scenarios.csv`: the descriptive results for the two routing rules.
- `existing_layout_performance_by_scenario.csv`: the same-task comparison broken down by scenario.
- `existing_data_recheck.json`: the source hashes, the pairing verification and the analysis limitations.
- `experiment_plan.csv`: the execution table that can be forwarded to the student.

Run from the repository root: `.venv/bin/python hpc_batch/spatial_experiment_redesign_20260929/recheck_existing_spatial_experiments.py`. This command only recomputes the descriptive summaries of the existing data and starts no new experiment. The new experiments are not implemented yet, and the E02-E11 of this file must not be cited as completed results.
