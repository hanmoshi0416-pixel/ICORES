from pathlib import Path
import json,csv,collections,statistics,hashlib
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT.parent;OUT=WORK/'spatial_experiment_redesign_20260929/all_supplementary_experiments'
def rd(n):return list(csv.DictReader((OUT/n).open(encoding='utf-8-sig')))
def table(rs,cols):
 return '\n'.join(['|'+'|'.join(cols)+'|','|'+'|'.join(['---']*len(cols))+'|']+['|'+'|'.join(str(r.get(c,'')) for c in cols)+'|' for r in rs])
failure_diagnosis=json.loads((OUT/'E10_failure_diagnostic_review.json').read_text());
r=json.loads((OUT/'supplementary_completeness_check.json').read_text());h=json.loads((ROOT/'history_audit/summary.json').read_text())
areas=rd('E07_area_feasibility.csv');scale=rd('E09_scale_and_reference_bounds.csv');moves=rd('E11_centre_change_limits.csv');stress=rd('E10_stress_summary.csv');fresh=rd('E08_from_scratch_generation.csv');failure=rd('E08_per_candidate_failure_reasons.csv');abl=rd('E03_same_floor_ablation_paired.csv')
status=[]
for e,name,size,notes in [
 ('E01','Full-library audit of historical layouts',str(h['layout_records'])+' file records','Duplicate files, complete spatial states and actual operational centre inputs are deduplicated separately; non-comparable files are listed separately'),
 ('E02','Method comparison at equal budget','96 runs','Reuses the complete formal results of the previous round'),
 ('E03','Same-floor grouping ablation','12 runs','Paired against P1/B3 of the previous round with the same start point and seed'),
 ('E04','Four-start-point sensitivity','Reuse 96 runs','Reuses the previous stratified analysis'),
 ('E05','Spatial-operational ranking','10 candidates / 1000 validation','Candidate library and training rules are frozen'),
 ('E06','Independent test on new tasks','800 runs','Executed after the selection was frozen, retaining unfavourable results'),
 ('E07','Area and centre freedom','42 runs','Feasible, proven infeasible and unknown are recorded separately'),
 ('E08','From-scratch assignment with diagnostic feedback','30 runs','Completing the experiment does not mean the generation method succeeded'),
 ('E09','Scale and reference solutions','150 runs / 30 instances','Plus 10 six-department instances cross-checked by exhaustive enumeration'),
 ('E10','New stress mechanisms','400 runs','Includes same-seed unperturbed controls and combined stress'),
 ('E11','Limit on the number of centre changes','18 runs','The original unlimited option was also executed; not treated as real construction cost')]:status.append(dict(id=e,item=name,scale=size,status='Executed and reviewed',description=notes))
with (OUT/'E01-E11_final_acceptance.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,status[0]);w.writeheader();w.writerows(status)
area_summary=[]
for pct in [0,4,6,7,8,10,12]:
 row={'area_relaxation':str(pct)+'%'}
 for m,cn in [('fixed','fixed_centre'),('free','released_centre')]:
  ss=collections.Counter(x['state'] for x in areas if int(x['area'])==pct and x['scope']==m)
  row[cn]='; '.join({'feasible':'feasible','proven_infeasible':'proven infeasible','unknown_time_limit':'unknown at time limit'}[k]+f' {v}/3' for k,v in ss.items())
 area_summary.append(row)
abrows=[]
for base in ['P1','B3']:
 ss=[float(x['difference']) for x in abl if x['baseline']==base]
 abrows.append({'control':base,'same_floor_better':sum(x<0 for x in ss),'equal':sum(x==0 for x in ss),'same_floor_worse':sum(x>0 for x in ss),'mean_objective_diff':round(statistics.mean(ss),3)})
fr=[]
for m,cn in [('single','single assignment'),('multiple','multiple candidates'),('diagnostic','diagnostic feedback')]:
 ss=[x for x in fresh if x['method']==m];valid=[x for x in ss if x['valid']=='True']
 fr.append({'method':cn,'complete_feasible':f'{len(valid)}/10','mean_candidates':round(statistics.mean(int(x['candidates']) for x in ss),2),'proved_floor_exclusion_cuts':sum(int(x['cuts']) for x in ss),'distinct_successful_assignments':len({x['assignment_hash'] for x in valid})})
sc=[]
for n in [6,10,14]:
 ex=[x for x in scale if int(x['size'])==n and x['method']=='exact'];row={'n_departments':n,'reference_proved_optimal':str(sum(x['reference_proved']=='True' for x in ex))+'/10'}
 for m in ['B1','B2','B3','P1']:
  vals=[float(x['difference_pct']) for x in scale if int(x['size'])==n and x['method']==m];row[m+' mean diff %']=round(statistics.mean(vals),3)
 sc.append(row)
mv=[]
for cap in ['0','4','8','12','16','unlimited']:
 ss=[x for x in moves if x['cap']==cap]
 mv.append({'change_limit':'unlimited' if cap=='unlimited' else cap,'mean_spatial_objective':round(statistics.mean(float(x['objective']) for x in ss),3),'lowest_observed_objective':min(float(x['objective']) for x in ss),'actual_changes':','.join(x['changed_centers'] for x in sorted(ss,key=lambda x:x['seed']))})
st=[]
for rule in ['distance','linear']:
 for condition in ['control','demand_150','capacity_70','speed_80','combined']:
  base=next(x for x in stress if x['rule']==rule and x['setting']==condition and x['layout']=='M0')
  chosen=next(x for x in stress if x['rule']==rule and x['setting']==condition and x['layout']=='B1_other')
  st.append({'path':rule,'condition':condition,'new_wait_min':round(float(chosen['average_wait_min']),3),'wait_diff_vs_M0_min':round(float(chosen['average_wait_min'])-float(base['average_wait_min']),3),
   'new_on_time_pct':round(float(chosen['delivery_on_time_all_generated_pct']),3),'on_time_diff_vs_M0_pp':round(float(chosen['delivery_on_time_all_generated_pct'])-float(base['delivery_on_time_all_generated_pct']),3),'new_failed_tasks':chosen['failed_tasks']})
text=f'''# E01-E11 Full Execution and Analysis of All Experiments

29 September 2026. This report completes the E01-E11 checklist left open by the earlier "Redesign of Spatial Layout Experiments and Analysis of Existing Data". The previous round's 96 spatial comparisons, 250 training runs, 1000 validation runs and 800 independent tests are all retained. This round adds 272 HPC jobs, of which 20 jobs each contain 20 stress simulations; therefore 272 must not be described as 272 simulations, and the 400 stress simulations must not be counted again as 400 scheduling jobs.

## 1. Item-by-item acceptance

{table(status,['id','item','scale','status','description'])}

"Executed and reviewed" means that the planned settings, the raw results and the constraint/metric checks are complete. It does not mean that all assumptions hold, nor that the time-limited solves proved global optimality. Settings excluded directly by a necessary condition keep their proof records; no MILP known to be contradictory was re-run merely to increase the count.

## 2. Historical layouts are not an independent sample library

A total of {h['layout_records']} layout-related file records were registered, corresponding to {h['unique_raw_files']} distinct raw files. Under the common paper_manual adjacency, business locking and 8% area scenario, {h['statuses']['valid']} records passed the complete spatial audit. After deduplication there are {h['unique_valid_complete_states']} complete spatial states and {h['unique_valid_operational_inputs']} centre-docking inputs. Different area allocations over the same centres should not be counted again as independent layout evidence in the current centre-docking simulation.

There are a further 31 records that contain only operational centre mappings, 88 small-instance/incomplete/different-scale records, and 11 records that lack a readable complete spatial state. Seven records do not satisfy the common model: three of them come from the 12% area scenario and the other four from different adjacency settings. This shows that they cannot be mixed directly into the 8% main comparison, and it is not sufficient to assert that the original experiments are invalid in themselves. Snapshots of all original files, their provenance and their SHA256 are stored in `hospital_spatial_hpc_20260929/history_audit/`.

## 3. E03: a same-floor group is not automatically better or worse

The difference is defined as the same-floor-group objective minus the control objective; only negative values are improvements.

{table(abrows,['control','same_floor_better','equal','same_floor_worse','mean_objective_diff'])}

Each group has 6 movable departments, 4 common start points, 3 seeds and 600 s. floor_5 has only 4 movable departments, so the fixed group size places it outside the range of same-floor-group candidates. This ablation must not be interpreted as having changed the single factor "cross-floor synergy". The original negative evidence for P1 against B3 remains valid and must not be rewritten into a general advantage merely because one ablation result happens to look better.

## 4. E07: reinterpreting the area margin

{table(area_summary,['area_relaxation','fixed_centre','released_centre'])}

This is a complete area, adjacency, centre and business feasibility check under the fixed historical floor assignment. The objective of the released-centre condition is not minimised, so the distance objective of its feasible solutions must not be compared against the best observed value of the main experiment as a comparison of algorithmic quality. 0% and 4% already violate the total-area necessary condition of at least one floor; their three seed records are not three independent pieces of statistical evidence. The lowest feasible tested level is also not the exact minimum over a continuous area parameter.

## 5. E08: does from-scratch generation hold?

{table(fr,['method','complete_feasible','mean_candidates','proved_floor_exclusion_cuts','distinct_successful_assignments'])}

This experiment imports no historical floor assignment. Both multiple-candidate methods use at most 5 candidates; the diagnostic group excludes a floor-department combination only after an independent within-floor feasibility MILP has proven it infeasible. A time-out produces no infeasibility exclusion constraint. This round examined {len(failure)} candidates in total, and the failure states are summarised as {'; '.join('Floor '+key[0]+', '+('proven infeasible' if key[1]=='floor_Infeasible' else key[1])+': '+str(n) for key,n in collections.Counter((x['failure_floor'],x['status']) for x in failure).items())}. The complete failure records are in `E08_per_candidate_failure_reasons.csv`, which also retains the upper-level assignment, the lower-level state and the log of every candidate.

If the feasible rates above are insufficient to support from-scratch generation, the paper must retain the boundary "spatial optimisation under an existing floor assignment" and must not treat a solution at the upper level as a solution for the hospital-wide layout. This experiment answers what the current implementation achieves under the current budget; it neither proves that the problem is globally infeasible nor guarantees that a longer budget would succeed.

## 6. E09: small-scale reference solutions and bounds

The differences below are relative to the reference feasible solution obtained by the complete fixed-floor MILP within 120 s; each of the four methods gets 60 s. A negative value means that a method beats the time-limited reference solution, which is allowed as long as the reference is not yet proved optimal.

{table(sc,['n_departments','reference_proved_optimal','B1_mean_diff_pct','B2_mean_diff_pct','B3_mean_diff_pct','P1_mean_diff_pct'])}

Of the 30 instances, {r['E09_proved']} references are proved optimal; for the rest the valid bound and the reference feasible solution must be reported and must not be labelled as an optimality gap. In addition, all 10 six-department instances enumerate the legal centre configurations to independently cross-check the MILP reference results, see `E09_six_department_exhaustive_crosscheck.csv`. These are constructed complete small-hospital models that retain the fixed floors, centre locking, area and adjacency requirements but do not include the full complexity of a real hospital; they are not 30 additional real hospitals.

## 7. E10: how the fixed layouts perform under new stress

The four layouts selected in the previous round are retained, without re-selection and without retraining the priors. The table below extracts B1_other and M0, which were selected by the service rule of the previous round; results for all other layouts are included in the table as well.

{table(st,['path','condition','new_wait_min','wait_diff_vs_M0_min','new_on_time_pct','on_time_diff_vs_M0_pp','new_failed_tasks'])}

control is unperturbed; demand_150 is 1.5 times the demand; capacity_70 is 0.7 times the concurrent capacity; speed_80 is 0.8 times the speed; combined applies all three at once. Each condition uses 10 new seeds, and the task hashes are paired consistently across all layouts and path rules. Across the 400 simulations the total number of failed tasks is {r['stress_failed_tasks']}; the capacity and permission checks of all completed events pass. Failed tasks must not be removed from the denominator of the on-time rate.

After the planned paths were reconstructed, {failure_diagnosis['counts'].get('planned_path_individual_capacity_infeasible',0)} of the failed tasks have paths containing edges whose capacity is below the payload of a single task; such a path cannot carry the task even when nobody queues. A further {failure_diagnosis['counts'].get('queue_or_service_delayed_past_horizon',0)} tasks have paths that can accommodate them individually and would finish before the deadline without queueing, yet in practice ran past the simulation horizon because of queueing or service delay. The complete classification is in `E10_failure_reason_classes.csv`. The first class proves that the selected path is not executable; it does not prove that all alternative paths are not executable. The current routing filters permissions only and does not filter edge capacity by single-task payload, and this limitation must be retained: the failures must not all be attributed to congestion.

The paired intervals resample 10000 times over the 10 seeds; they are pointwise descriptive 95% intervals with no simultaneous confidence guarantee, and this round does not re-select layouts on the basis of significance. Waiting and emergency times are conditional on completed tasks and must be interpreted together with the failure counts and the on-time rate over all generated tasks. P95 is the per-simulation quantile averaged afterwards; it must not be described as the overall P95 pooled over all tasks.

## 8. E11: number of changes versus spatial benefit

{table(mv,['change_limit','mean_spatial_objective','lowest_observed_objective','actual_changes'])}

The three results come from the fixed B3 program and seeds 201-203, each with a time limit of 600 s; the cap counts the hospital-wide centre changes relative to the historical start point. The curve of a time-limited search need not be monotone, and the point at which "more changes were allowed but no better solution was found" must not be deleted. Zero changes still allow the area shares to be reallocated, but the centre-distance objective should not change. The number of centres is not the renovation cost.

## 9. Figures, code and reproduction entry points

Six new figure groups F07-F12 were added, each supplied as SVG, PDF and PNG; together with the 12 groups of the previous round there are 18 groups. The text is set in Microsoft YaHei, the SVG uses glyph outlines and the PDF embeds the font. The CSVs retain every instance/seed and all unfavourable results.

- Run and parameter documentation: `hospital_spatial_hpc_20260929/completion_suite/README.md`
- Frozen protocol and hashes: `protocol.json` in the same directory
- Raw supplementary results: `hospital_spatial_hpc_20260929/completion_results/`
- Raw computation logs: `hospital_spatial_hpc_20260929/logs/completion_63083793_*.out/.err`
- Full recheck and source-file hashes: `supplementary_completeness_check.json` in this directory

What this round completes is the listed set of experiments; it does not automatically certify every claim of the paper as valid. The paper must revise its contributions, scope and conclusions on the basis of the positive and negative evidence; the current delivery does not cover the main text of the original paper.
'''
(OUT/'all_experiment_results_and_paper_usage.md').write_text(text)
(WORK/'spatial_experiment_redesign_20260929/experiment_plan_after_all_runs.csv').write_text((OUT/'E01-E11_final_acceptance.csv').read_text(encoding='utf-8-sig'),encoding='utf-8-sig')
print('Saved final experiment report and E01-E11 ledger')
