from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT.parent/'spatial_experiment_redesign_20260929/all_supplementary_experiments';OUT.mkdir(exist_ok=True)
rs=list(csv.DictReader((ROOT/'completion_accounting.csv').open(),delimiter='|'))
main=[r for r in rs if r['JobID'].startswith('63083793_') and '.' not in r['JobID']]
assert len(main)==272 and {int(r['JobID'].split('_')[1]) for r in main}==set(range(272))
assert all(r['State']=='COMPLETED' and r['ExitCode']=='0:0' for r in main)
info=dict(main_array_job=63083793,collector_job=63083994,all_completed=True,completed_jobs=len(main),
 allocated_cpu_hours=sum(int(r['ElapsedRaw'])*int(r['AllocCPUS']) for r in main)/3600,
 maximum_job_elapsed_s=max(int(r['ElapsedRaw']) for r in main),
 note='Allocated CPUs x actual elapsed time, not a billing statement; solver budgets are separately recorded in result.json.')
(OUT/'job_and_resource_check.json').write_text(json.dumps(info,ensure_ascii=False,indent=2));print(json.dumps(info,ensure_ascii=False,indent=2))
