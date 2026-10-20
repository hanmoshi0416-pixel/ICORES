from pathlib import Path
import json,csv
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT.parent;AN=WORK/'spatial_experiment_redesign_20260929/all_supplementary_experiments'
r=json.loads((AN/'supplementary_completeness_check.json').read_text());a=json.loads((AN/'job_and_resource_check.json').read_text());assert r['complete'] and a['all_completed']
h=json.loads((ROOT/'history_audit/summary.json').read_text());x=r['E08']
t=f'''# Hospital Spatial Layout: Full E01-E11 Experiment Delivery

2026-09-29. Every E01-E11 item listed previously has been executed and reviewed under the preset settings, and the previously optional E11 has also been completed. **Experiment completion does not mean that every hypothesis holds**, especially since from-scratch generation has not yet succeeded, so the paper method cannot be claimed to be fully mature.

## Read These Files First

1. [All experiment results and paper usage notes](spatial_experiment_redesign_20260929/all_supplementary_experiments/all_experiment_results_and_paper_usage.md): per-item results, negative findings, the wording the paper may adopt, and the boundaries.
2. [E01-E11 final acceptance table](spatial_experiment_redesign_20260929/all_supplementary_experiments/E01-E11_final_acceptance.csv): corresponds to the original list and no longer lists only pending items.
3. [Supplementary experiment operation and reproduction guide](hospital_spatial_hpc_20260929/completion_suite/README.md): environment, inputs, run commands, meaning of the outputs, and the acceptance procedure.
4. [Previous round of main spatial comparison](spatial_experiment_redesign_20260929/formal_experiments/formal_results_and_paper_wording.md) and [previous independent run test](spatial_experiment_redesign_20260929/run_screening_analysis/run_screening_and_holdout_test_notes.md): the existing evidence stays unchanged.

## Scale of Completion

- Previous round: 96 spatial comparisons, 250 workload training runs, 1000 validation runs, 800 independent test runs.
- This round: 12 same-floor ablations, 42 area feasibility runs, 30 from-scratch generations, 150 small-instance solves, 18 adjusted count constraints, giving 252 spatial experiment records in total.
- This round also adds 400 new stress simulations, split over 20 jobs.
- A unified audit of {h['layout_records']} historical layout-related file records, keeping {h['unique_raw_files']} snapshots of distinct files.
- All 272 newly added jobs on the main array 63083793 are COMPLETED with exit code 0:0; the actually allocated CPU time is about {a['allocated_cpu_hours']:.3f}, which is not a billing amount. Both the jobs and the raw logs are kept.

Cumulatively 2450 valid run simulations (250 training, 1000 validation, 800 independent test, 400 new stress). The voided batch affected by the earlier incorrect emergency summary is still kept separately and is not counted in the figures above. The spatial records include settings that a necessary condition directly proved infeasible, so not every record can be advertised as the solver having produced a complete layout.

## Key Conclusions and Limitations

1. The layout objective screened and independently tested in the previous round is 12343, an improvement of 9.707% over the historical 13670; this is not a global optimum. The new stress experiments did not re-select this layout after the fact.
2. With the old centres fixed, the 6% and 7% area relaxations are infeasible; once the centres are released, both levels obtain a complete feasible solution. Among the tested levels 6% is feasible, but 6% has not been proved to be the minimum over the continuous parameter.
3. The three from-scratch generation groups each ran 10 times, and the current complete-feasible counts are {x['single']['feasible']}/10, {x['multiple']['feasible']}/10, and {x['diagnostic']['feasible']}/10 respectively. All 110 candidates fail at floor_4; a feasible upper-floor assignment must not be written up as a feasible complete layout.
4. Of the 30 small instances, {r['E09_proved']} complete fixed-floor references are proved optimal and the rest retain time-limited references and bounds; the 10 smallest instances additionally received an exhaustive cross-check.
5. Of the 535280 task instances in the stress simulation, 14025 did not complete; among them 3128 have a scheduled route that contains an edge unable to carry that single task. All failures are saved and classified by cause, so robustness under all stress conditions cannot be declared. The shared-corridor occupancy proxy is not infection risk, and adjusting the number of centres is not construction cost.

## Code, Raw Data, and Figures

The main code and the raw evidence are in `hospital_spatial_hpc_20260929/`. The newly added raw spatial and simulation records are in `completion_results/`, the historical snapshots in `history_audit/`, and the frozen protocol and programs in `completion_suite/`. The objective and the constraints of every solution can be recomputed from the raw JSON; every setting has either a run log or an explicit necessary-condition proof.

There are 18 research figure sets in total, each with SVG, vector PDF, and PNG: 12 from the previous round and six new ones, F07-F12. The font is Microsoft YaHei, with SVG converted to glyph paths and the font embedded in the PDF. The statistical figures correspond to complete CSVs, and the five-floor building drawings reuse the original building drawing code.

The new complete package is `hospital_spatial_layout_E01-E11_full_experiment_20260929.zip`; the old 45MB delivery package corresponds only to the previous stage and is not the current final experiment package. The original plan and the stage reports are kept as historical records; this note and the final acceptance table are the current state.

This delivery covers all listed experiments and the data analysis. It does not directly overwrite the main text of the original paper, and it does not present unsuccessful methods as accomplished results. The contributions, the scope of applicability, and the conclusions of the paper should be updated on the basis of this evidence.
'''
(WORK/'all_experiments_delivery_notes_20260929.md').write_text(t)
p=ROOT/'README.md';text=p.read_text()
notice='> **Latest complete re-run: E01-E11 have been executed. Please read `all_experiments_delivery_notes_20260929.md` at the top level of the same package and `completion_suite/README.md` first. The text below mainly keeps the operational record of the previous batch of spatial and operational evaluations.**\n\n'
if notice not in text:p.write_text(notice+text)
print('Saved latest delivery index')
