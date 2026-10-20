"""Summarize all completed development trials, never cherry-pick runs."""
from pathlib import Path
import csv,json
ROOT=Path(__file__).resolve().parent
rows=[]
for p in sorted((ROOT/'pilot').glob('*/result.json')):
    row=json.loads(p.read_text());row['run_id']=p.parent.name
    s=json.loads((p.parent/'solution.json').read_text())
    row['center_signature']=str(sorted(s['centers'].items()))
    rows.append(row)
if not rows:raise SystemExit('No completed trials')
with (ROOT/'development_pilot_results.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
text=['# Spatial Layout Development Pilot Results','',f'{len(rows)}/12 runs completed. All of the following are local development trials and are not mixed with the formal HPC trials.',
      'Each run uses a 180 s total time budget and 2 threads; two processes run concurrently on the local machine. The initial solution objective is 13670.',
      'The shared model uses two-sided marginal equality linearisation; when compared directly with the old version, both the model implementation and the budget have changed, so the difference cannot be attributed to the algorithm alone.',
      '','|method|seed|final objective|improvement rate|actual seconds|changed centres|peak memory MB|complete audit|','|---|---:|---:|---:|---:|---:|---:|---|']
for r in rows:
    text.append(f"|{r['method']}|{r['seed']}|{r['final_objective']}|{r['improvement_pct']:.3f}%|{r['wall_s']:.2f}|{r['changed_centers']}|{r['peak_rss_mb']:.1f}|{r['valid']}|")
text+=['','## Current Scope of Interpretation','',
       '- B1 is single-pass floor by floor, B2 is multi-pass floor by floor, B3 is joint adjustment of a randomly selected group, and P1 is joint adjustment of a group selected by high linkage cost.',
       '- The methods share the same constraints and solver interface; the optimal status or gap of a restricted subproblem does not represent a global optimum for the whole hospital.',
       '- Same building, same start point, 3 search seeds per method; this round only checks the program, the search behaviour, and the resource requirements, and makes no generalisation or significance claim.',
       '- All configurations are kept, including those without improvement; P1 outperforming the baseline is not a premise of the experiment.',
       '- The iteration cap is 200 and reaching the cap stops the run early; the formal protocol must state this stopping rule explicitly.',
       '- This round did not evaluate multi-flow operations, so a lower spatial objective does not indicate better delivery or emergency performance.']
(ROOT/'development_pilot_results.md').write_text('\n'.join(text)+'\n')
print(json.dumps({'completed':len(rows),'methods':sorted({r['method'] for r in rows}),'all_valid':all(r['valid'] for r in rows),'best_objective':min(r['final_objective'] for r in rows)},ensure_ascii=False))
