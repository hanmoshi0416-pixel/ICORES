"""Verify complete operational evidence and analyze frozen held-out selections."""
from pathlib import Path
import argparse,csv,hashlib,json,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'operation_results'
LABELS={'average_wait_min':'Average waiting / min','emergency_average_total_min':'Average emergency total time / min',
        'delivery_on_time_all_generated_pct':'On-time rate of all delivery tasks / pp','average_travel_time_min':'Average travel time / min'}
def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False))
def csvout(p,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,keys);w.writeheader();w.writerows(rows)
def table(rows,fields):
    def f(v):return f'{v:.4f}' if isinstance(v,float) else str(v)
    return '\n'.join(['| '+' | '.join(fields)+' |','| '+' | '.join(['---']*len(fields))+' |']+
                     ['| '+' | '.join(f(r[k]) for k in fields)+' |' for r in rows])
def rank(values):
    a=np.asarray(values);return np.array([sum(a<v)+(sum(a==v)+1)/2 for v in a])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);ap.add_argument('--figures',action='store_true');args=ap.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=True)
    p=read(DATA/'protocol.json');selection=read(DATA/'selection.json')
    for rel,h in p['dependencies'].items():assert sha(ROOT/rel)==h,rel
    assert selection['protocol_sha256']==sha(DATA/'protocol.json')
    for rel,h in selection['validation_result_hashes'].items():assert sha(DATA/rel)==h,rel
    rows=[];expected_counts={};checks={}
    for phase,seedkey,names in [('validation','validation_seeds',[c['id'] for c in p['candidates']]),('test','test_seeds',selection['test_layouts'])]:
        rr=[read(f) for f in (DATA/phase).glob('*/*.json')]
        expected={(n,r,s,z) for n in names for r in p['rules'] for s in p['scenarios'] for z in p[seedkey]}
        assert len(rr)==len(expected) and {(r['layout'],r['rule'],r['scenario'],r['seed']) for r in rr}==expected
        assert all(r['protocol_sha256']==sha(DATA/'protocol.json') for r in rr)
        if phase=='test':assert all(r['selection_sha256']==sha(DATA/'selection.json') for r in rr)
        for sc in p['scenarios']:
            for seed in p[seedkey]:
                block=[r for r in rr if r['scenario']==sc and r['seed']==seed]
                assert len({r['task_sha256'] for r in block})==1
                assert len({r['generated_tasks'] for r in block})==1
                assert len({json.dumps(r['external_ports'],sort_keys=True) for r in block})==1
        expected_counts[phase]=len(expected)
        checks[phase]=dict(runs=len(rr),incomplete_runs=sum(r['completion_rate_pct']!=100 for r in rr),
                          failed_tasks=sum(r['failed_tasks'] for r in rr),permission_violations=sum(r['route_rule_violations'] for r in rr),
                          capacity_failures=sum(not r['capacity_audit'] for r in rr))
        rows.extend(rr)
    # Training task identities and disjoint seed sets are checked separately.
    assert not (set(p['training_seeds'])&set(p['validation_seeds']) or set(p['training_seeds'])&set(p['test_seeds']) or set(p['validation_seeds'])&set(p['test_seeds']))
    priors=[read(DATA/'priors'/f"{c['id']}.json") for c in p['candidates']]
    assert all(len(x['records'])==25 for x in priors)
    for sc in p['scenarios']:
        for seed in p['training_seeds']:
            assert len({next(r['task_sha256'] for r in x['records'] if r['scenario']==sc and r['seed']==seed) for x in priors})==1
    csvout(out/'all_run_results.csv',rows)
    evidence=dict(complete=True,counts=expected_counts,training_runs=25*len(priors),checks=checks,
                  all_task_hash_pairs_match=True,external_ports_fixed=True,selection_frozen=True,
                  raw_files_sha256={str(f.relative_to(DATA)):sha(f) for f in DATA.rglob('*.json')})
    save(out/'run_evidence_recheck.json',evidence)
    summaries=[]
    byid={c['id']:c for c in p['candidates']}
    for phase in ['validation','test']:
        names=sorted({r['layout'] for r in rows if r['phase']==phase})
        for name in names:
            for rule in p['rules']:
                rr=[r for r in rows if r['phase']==phase and r['layout']==name and r['rule']==rule]
                summaries.append(dict(phase=phase,layout=name,rule=rule,n=len(rr),spatial_objective=byid[name]['objective'],
                    moved_centers=byid[name]['changed_centers'],**{k:float(np.mean([r[k] for r in rr])) for k in p['endpoints']},
                    completion_rate_pct=float(np.mean([r['completion_rate_pct'] for r in rr])),failed_tasks=sum(r['failed_tasks'] for r in rr)))
    csvout(out/'layout_performance_summary.csv',summaries)
    results=[];scenario_deltas=[];rng=np.random.default_rng(9292026)
    testrows=[r for r in rows if r['phase']=='test'];lookup={(r['layout'],r['rule'],r['scenario'],r['seed']):r for r in testrows}
    for name in selection['test_layouts']:
        if name=='M0':continue
        for rule in p['rules']:
            for metric in p['endpoints']:
                matrix=np.array([[lookup[name,rule,sc,z][metric]-lookup['M0',rule,sc,z][metric] for sc in p['scenarios']] for z in p['test_seeds']],dtype=float)
                block=matrix.mean(axis=1);mean=float(block.mean())
                boots=block[rng.integers(0,len(block),(10000,len(block)))].mean(axis=1)
                low,high=np.quantile(boots,[.025,.975])
                flips=(block*rng.choice([-1,1],(19999,len(block)))).mean(axis=1)
                pv=(1+int(np.count_nonzero(abs(flips)>=abs(mean)-1e-12)))/20000
                results.append(dict(layout=name,rule=rule,metric=metric,paired_seed_blocks=20,scenarios=5,
                    difference=mean,ci95_low=float(low),ci95_high=float(high),p_signflip=pv,
                    favorable_mean=mean>0 if metric=='delivery_on_time_all_generated_pct' else mean<0,
                    inference_scope='paired synthetic task seeds in this fixed hospital; pointwise CI'))
                for j,sc in enumerate(p['scenarios']):
                    scenario_deltas.append(dict(layout=name,rule=rule,metric=metric,scenario=sc,paired_n=20,difference=float(matrix[:,j].mean())))
    ordered=sorted(range(len(results)),key=lambda i:results[i]['p_signflip']);running=0.
    for k,i in enumerate(ordered):
        running=max(running,min(1.,results[i]['p_signflip']*(len(ordered)-k)));results[i]['p_holm']=running
    csvout(out/'holdout_test_paired_differences.csv',results);csvout(out/'holdout_test_by_scenario.csv',scenario_deltas)
    extras=[]
    for name in selection['test_layouts']:
        if name=='M0':continue
        for rule in p['rules']:
            for metric in ['p95_wait_min','clean_dirty_edge_minute_conflicts','public_dirty_edge_minute_conflicts','average_distance','waste_average_total_min']:
                ds=[lookup[name,rule,sc,z][metric]-lookup['M0',rule,sc,z][metric] for sc in p['scenarios'] for z in p['test_seeds']]
                extras.append(dict(layout=name,rule=rule,metric=metric,difference=float(np.mean(ds)),
                    interpretation='Additional descriptive endpoint; no prespecified significance claim'))
    csvout(out/'other_operational_metrics.csv',extras)
    correlations=[]
    for rule in p['rules']:
        rr=[r for r in summaries if r['phase']=='validation' and r['rule']==rule]
        for metric in p['endpoints']:
            a=rank([r['spatial_objective'] for r in rr]);b=rank([r[metric] for r in rr])
            corr=float(np.corrcoef(a,b)[0,1]) if np.std(a)>0 and np.std(b)>0 else None
            correlations.append(dict(rule=rule,metric=metric,candidates=len(rr),spearman_descriptive=corr))
    csvout(out/'spatial_vs_operational_rank_correlation.csv',correlations)
    selrows=[dict(rule=k,selected_layout=v) for k,v in selection['rules'].items()]
    primary=[dict(layout=r['layout'],path_rule=r['rule'],wait_change_min=r['difference'],ci95_low=r['ci95_low'],ci95_high=r['ci95_high'],holm_p=r['p_holm']) for r in results if r['metric']=='average_wait_min']
    service_name=selection['rules']['S3_service']
    service_rows=[dict(path_rule=r['rule'],metric=r['metric'],difference_vs_M0=r['difference']) for r in extras if r['layout']==service_name]
    report=f'''# Operational Screening and Independent Test of the Candidate Spatial Layouts

Training and validation of {len(p['candidates'])} deduplicated candidates and an independent test of {len(selection['test_layouts'])} frozen layouts are complete: {25*len(priors)} training runs, {expected_counts['validation']} validation runs and {expected_counts['test']} test runs. All task hashes are paired consistently, and the fixed external entrances did not move with the layout.

## How the layout was selected

Each spatial method provides one 600 s representative at the historical start point and one at the other start points, and the historical M0 and the earlier L2 of the paper are added. Duplicate actual operational inputs are merged and the provenance mapping is retained. The candidates were not chosen on the basis of operational results.

Each candidate estimates its own load prior from five training seeds in each of the five scenarios. The validation set uses ten new seeds per scenario and evaluates the distance path and the linear-load path separately; the layout selection reads only the validation results of the linear-load rule. The test set uses twenty independent new seeds per scenario, and both path rules are checked after the layout is frozen.

{table(selrows,['rule','selected_layout'])}

S1 selects the lowest spatial objective; S2 selects the lowest average waiting time among the candidates in which all tasks complete and no permission is violated; S3 additionally requires that the average emergency total time on the validation set does not exceed that of M0 and that the on-time rate of all generated delivery tasks is not below that of M0, and then sorts by waiting time, number of changed centres and identifier. M0 may itself be selected, and the rules may select the same layout. The service thresholds here are relative screening rules within this case; they are not clinical safety standards and not a statistical proof of non-inferiority.

## Do the tasks not used for selection still support the benefit?

{table(primary,['layout','path_rule','wait_change_min','ci95_low','ci95_high','holm_p'])}

All of the above are "candidate minus M0", and only a negative waiting difference indicates an improvement. When the interval crosses zero, the current data cannot rule out no difference; a stable benefit must not be claimed merely because the mean is slightly lower. All four metrics and the per-scenario data are in the CSVs; delivery differences are in percentage points and the other time differences in minutes.

The intervals use 10000 paired bootstrap resamples over the 20 simulation seed blocks, keeping the five scenarios within a block and pooling them with equal weight; the thousands of tasks are not treated as independent samples. P values use 19999 paired sign flips, and Holm corrects simultaneously across all {len(results)} layout, rule and endpoint comparisons; the 95% intervals are pointwise intervals, not simultaneous confidence intervals. The inference is limited to the synthetic task mechanism of this case.

The number of incomplete runs was {checks['validation']['incomplete_runs']} in validation and {checks['test']['incomplete_runs']} in the test. Permission violations were {checks['validation']['permission_violations']} and {checks['test']['permission_violations']} respectively, and corridor capacity check failures were {checks['validation']['capacity_failures']} and {checks['test']['capacity_failures']} respectively. Completion, failure and the on-time rate denominator are retained in the per-run results.

The time averages refer to completed tasks; if the completion rate drops in a later scenario, a lower average time must not be read as an improvement on its own. All test tasks in this batch completed, so this change in the denominator did not occur.

## Other metrics that must not be hidden, and the cost of the changes

{table(service_rows,['path_rule','metric','difference_vs_M0'])}

This set of additional metrics provides supplementary description and adds no post-hoc significance conclusion. The P95 waiting difference and the waste-stream total time difference are in minutes, the distance keeps the distance unit of the model, and the shared-corridor occupancy proxy is in edge-minutes; none of them can be interpreted directly as infection risk. The {service_name} layout selected by the service rule changed {byid[service_name]['changed_centers']} department centres relative to the historical layout, and the engineering renovation cost did not enter the main optimisation objective of this round.

The mean improvement of the four prespecified primary metrics must be distinguished from "improvement on every metric". For example, a lower average waiting time can coincide with a higher tail waiting time, and the corridor co-occupancy under a given path rule may also increase. All of these metrics are retained in the results tables and must not be hidden by re-selecting the layout after the fact.

## How the paper should use this

This evidence supports a complete case chain that moves from "proposing one spatial layout" to "generating candidates under a uniform computation budget, selecting with validation tasks and testing with new tasks". It does not guarantee that all metrics improve in the same direction, and it does not delete unfavourable metrics. Differences between the rankings induced by the spatial objective and by the operational objectives should be discussed as results, not eliminated by reweighting.

`layout_performance_summary.csv` and `spatial_vs_operational_rank_correlation.csv` give the performance of the candidate library. The correlations are based on a limited, spatially screened set of candidates, are descriptive only, and prove neither causal relations nor general laws. Whether a layout is finally adopted must be judged by looking at emergency care, delivery, waiting, movement, spatial constraints and the extent of the changes together, and not on the waiting metric alone.

The main evidence still missing is: from-scratch generation with the floor assignment released, the complete feasibility boundary under area relaxation, more independent cases and new stress scenarios. The existing 8% area scenario, the single hospital and the operational representation based on department centre docking remain limitations on the scope of applicability.
'''
    (out/'run_screening_and_holdout_test_notes.md').write_text(report)
    if args.figures:plot(summaries,results,selection,out)
    print(json.dumps(dict(counts=expected_counts,checks=checks,selection=selection['rules'],primary=primary),ensure_ascii=False,indent=2))

def plot(summaries,results,selection,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    fp=Path('/Applications/Microsoft Word.app/Contents/Resources/DFonts/msyh.ttc');assert fp.exists()
    font_manager.fontManager.addfont(str(fp));bold=fp.with_name('msyhbd.ttc')
    if bold.exists():font_manager.fontManager.addfont(str(bold))
    plt.rcParams.update({'font.family':font_manager.FontProperties(fname=str(fp)).get_name(),'font.size':10,
                        'svg.fonttype':'path','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,'axes.unicode_minus':False})
    def finish(fig,name):
        for ext in ['svg','pdf','png']:fig.savefig(out/f'{name}.{ext}',dpi=190)
        plt.close(fig)
    # Ordered rows avoid obscured scatter labels among nearly tied candidates.
    names=[r['layout'] for r in sorted([r for r in summaries if r['phase']=='validation' and r['rule']=='linear'],key=lambda r:(r['spatial_objective'],r['layout']))]
    fig,axes=plt.subplots(1,3,figsize=(12,6.4),sharey=True);fig.subplots_adjust(left=.16,right=.98,bottom=.18,top=.82,wspace=.25)
    for j,(metric,title) in enumerate([('spatial_objective','Spatial objective'),('average_wait_min','Validation waiting / min'),('delivery_on_time_all_generated_pct','Validation delivery on-time rate / %')]):
        look={r['layout']:r for r in summaries if r['phase']=='validation' and r['rule']=='linear'}
        vals=[look[n][metric] for n in names]
        for k,n in enumerate(names):
            axes[j].scatter(vals[k],k,s=48,marker='s' if n in selection['rules'].values() else 'o',color='#326f90' if n not in ['M0','L2'] else '#87939b')
        axes[j].set_title(title,loc='left');axes[j].grid(axis='x',alpha=.18)
    axes[0].set_yticks(range(len(names)),names);axes[0].invert_yaxis()
    fig.suptitle('Spatial objective and operational performance of the same candidate library',x=.16,ha='left',fontsize=15,y=.96)
    fig.text(.16,.89,'linear-load path; five scenarios equally weighted, 10 validation seeds per scenario',fontsize=10,color='#52616a')
    fig.text(.16,.07,'Ordered by spatial objective from low to high; square markers are layouts selected by at least one rule. The validation data are used for selection and cannot replace the independent test.',fontsize=8.5)
    finish(fig,'F05_candidate_layout_comparison')
    for rule in ['distance','linear']:
        fig,axes=plt.subplots(2,2,figsize=(12,8));fig.subplots_adjust(left=.17,right=.98,bottom=.17,top=.86,hspace=.55,wspace=.4)
        names=sorted({r['layout'] for r in results if r['rule']==rule})
        for ax,(metric,label) in zip(axes.flat,LABELS.items()):
            rr={r['layout']:r for r in results if r['rule']==rule and r['metric']==metric}
            for k,n in enumerate(names):
                r=rr[n];ax.errorbar(r['difference'],k,xerr=[[max(0,r['difference']-r['ci95_low'])],[max(0,r['ci95_high']-r['difference'])]],
                    fmt='o',color='#326f90' if n!='L2' else '#87939b',capsize=3,markersize=5,elinewidth=1.2)
            ax.axvline(0,color='#77838c',lw=.9,ls='--');ax.set_yticks(range(len(names)),names);ax.invert_yaxis()
            ax.set_title(label,loc='left');ax.grid(axis='x',alpha=.15);ax.set_xlabel('Candidate − historical layout M0')
        fig.suptitle('Paired differences in the independent test: '+('distance path' if rule=='distance' else 'linear-load path'),x=.17,ha='left',fontsize=15,y=.96)
        fig.text(.17,.065,'Points are mean differences with the five scenarios equally weighted; bars are pointwise 95% intervals resampled over the 20 seed blocks; negative is better for times, positive is better for delivery percentage points.',fontsize=8.5)
        fig.text(.17,.028,'All frozen layouts are retained; the intervals are neither cross-hospital inference nor simultaneous confidence intervals. Corrected P values and per-scenario data are in the companion CSVs.',fontsize=8.5)
        finish(fig,'F06_holdout_test_'+rule)

if __name__=='__main__':main()
