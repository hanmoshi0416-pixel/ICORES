"""Audit every planned formal run, then write descriptive tables and vector figures.

No optimization is invoked. Four starts share one hospital and floor assignment;
search seeds are not independent hospitals. No population confidence intervals.
"""
from pathlib import Path
import argparse, csv, hashlib, itertools, json, statistics, sys
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'benchmark'))
from solver_benchmark import instance, audit
from mf_hflp.io import load_solution

METHODS = ['B1', 'B2', 'B3', 'P1']
LABELS = {'B1': 'single-pass floor-wise', 'B2': 'multi-pass floor-wise', 'B3': 'random grouping', 'P1': 'cost-based grouping'}
COLORS = {'B1': '#31688e', 'B2': '#5b8967', 'B3': '#bb853d', 'P1': '#876798'}

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def read(p):
    return json.loads(Path(p).read_text())

def write_json(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False))

def write_csv(p, rows):
    if not rows:
        p.write_text('')
        return
    with p.open('w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def markdown_table(rows, fields):
    def fmt(v):
        return f'{v:.3f}' if isinstance(v, float) else str(v)
    return '\n'.join(['| ' + ' | '.join(fields) + ' |', '| ' + ' | '.join(['---'] * len(fields)) + ' |'] +
                     ['| ' + ' | '.join(fmt(r[k]) for k in fields) + ' |' for r in rows])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--output', type=Path, default=ROOT / 'analysis')
    ap.add_argument('--figures', action='store_true')
    ap.add_argument('--phase', default='formal_v2')
    args = ap.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    protocol = read(ROOT / 'formal_protocol.json')
    with (ROOT / 'benchmark/formal_jobs.csv').open(newline='') as f:
        planned = list(csv.DictReader(f))
    assert len(planned) == 96 and len({r['id'] for r in planned}) == 96
    assert {(r['method'], Path(r['start']).stem, int(r['seed']), int(r['budget'])) for r in planned} == set(
        itertools.product(METHODS, ['start0', 'start1', 'start2', 'start3'], [201, 202, 203], [180, 600]))
    assert digest(ROOT / 'benchmark/formal_jobs.csv') == protocol['source_files']['benchmark/formal_jobs.csv']
    for name, expected in protocol['source_files'].items():
        # Validation output contains timing from the remote rerun; it is an
        # output rather than a solver/input dependency.
        if name == 'benchmark/validation/checks.json':
            continue
        assert digest(ROOT / name) == expected, f'Source/input drift: {name}'
    inst = instance()
    rows, missing, failures, hashes, events_by_id, solutions = [], [], [], {}, {}, {}
    for job in planned:
        run = ROOT / 'results' / args.phase / job['id']
        if not (run / 'result.json').exists():
            missing.append(job['id'])
            continue
        try:
            r = read(run / 'result.json')
            p = read(run / 'protocol.json')
            assert r['valid'] is True and r['phase'] == args.phase
            assert r['method'] == job['method'] and r['seed'] == int(job['seed'])
            assert r['budget_s'] == int(job['budget']) and p['threads'] == 2
            assert p['code_sha256'] == protocol['source_files']['benchmark/solver_benchmark.py']
            assert p['start_sha256'] == digest(ROOT / job['start'])
            assert p['solver'] == '1.15.1' and p['iteration_cap'] is None
            s, start = load_solution(run / 'solution.json'), load_solution(ROOT / job['start'])
            checked = audit(inst, s)
            assert checked['valid'], checked
            assert read(run / 'audit.json')['valid']
            assert all(inst.floor_of[s.centers[f]] == inst.floor_of[start.centers[f]] for f in inst.functions)
            # Recompute the objective directly from all unordered pairs, independently
            # of reported result.json and the solver's objective expression.
            value = sum(inst.prox(f, g) * inst.dist(s.centers[f], s.centers[g])
                        for f, g in itertools.combinations(sorted(inst.functions), 2))
            initial = sum(inst.prox(f, g) * inst.dist(start.centers[f], start.centers[g])
                          for f, g in itertools.combinations(sorted(inst.functions), 2))
            assert abs(value - r['final_objective']) < 1e-6
            assert abs(initial - r['initial_objective']) < 1e-6
            assert abs((initial - value) / initial * 100 - r['improvement_pct']) < 1e-6
            assert sum(s.centers[f] != start.centers[f] for f in inst.functions) == r['changed_centers']
            ev = read(run / 'events.json')
            assert len(ev) == r['iterations'] and sum(e['accepted'] for e in ev) == r['accepted']
            assert all(b['incumbent'] <= a['incumbent'] + 1e-6 for a, b in zip(ev, ev[1:]))
            assert ev and abs(ev[-1]['incumbent'] - value) < 1e-6
            assert (run / 'solver.log').stat().st_size > 0
            for filename in ['result.json', 'solution.json', 'protocol.json', 'events.json', 'audit.json', 'solver.log']:
                hashes[str((run / filename).relative_to(ROOT))] = digest(run / filename)
            first = next((e['elapsed_s'] for e in ev if e['accepted']), None)
            r.update(run_id=job['id'], start=Path(job['start']).stem, hostname=p['hostname'],
                     first_improvement_s=first, budget_overrun_s=max(0., r['wall_s'] - r['budget_s']),
                     start_sha256=p['start_sha256'], code_sha256=p['code_sha256'],
                     solution_sha256=digest(run / 'solution.json'))
            rows.append(r)
            events_by_id[job['id']] = ev
            solutions[job['id']] = s
        except Exception as exc:
            failures.append({'run_id': job['id'], 'error': repr(exc)})
    evidence = dict(planned=96, found=len(rows) + len(failures), validated=len(rows), missing=missing,
                    failures=failures, complete=len(rows) == 96 and not failures,
                    provenance_sha256=hashes,
                    limitation='Recomputed all final objectives and constraints; does not prove optimality or model realism.')
    write_json(out / 'completeness_and_review.json', evidence)
    write_csv(out / 'per_run_results.csv', rows)
    if not evidence['complete']:
        raise SystemExit(f'Incomplete: {len(rows)}/96 validated, {len(missing)} missing, {len(failures)} failed; no final ranking written')
    summaries, strata, pairs = [], [], []
    for budget in [180, 600]:
        for method in METHODS:
            rr = [r for r in rows if r['budget_s'] == budget and r['method'] == method]
            values = [r['final_objective'] for r in rr]
            summaries.append(dict(budget_s=budget, method=method, description=LABELS[method], runs=len(rr),
                objective_mean=statistics.mean(values), objective_median=statistics.median(values), best_objective=min(values),
                worst_objective=max(values), objective_std=statistics.stdev(values),
                mean_improvement_pct=statistics.mean(r['improvement_pct'] for r in rr),
                runs_with_improvement=sum(r['final_objective'] < r['initial_objective'] for r in rr),
                mean_wallclock_s=statistics.mean(r['wall_s'] for r in rr),
                max_budget_overrun_s=max(r['budget_overrun_s'] for r in rr),
                peak_memory_mb=max(r['peak_rss_mb'] for r in rr)))
            for start in ['start0', 'start1', 'start2', 'start3']:
                ss = [r for r in rr if r['start'] == start]
                strata.append(dict(budget_s=budget, method=method, start=start, runs=len(ss),
                    initial_objective=ss[0]['initial_objective'], objective_mean=statistics.mean(r['final_objective'] for r in ss),
                    mean_improvement_pct=statistics.mean(r['improvement_pct'] for r in ss),
                    best_objective=min(r['final_objective'] for r in ss), worst_objective=max(r['final_objective'] for r in ss)))
        lookup = {(r['method'], r['start'], r['seed']): r for r in rows if r['budget_s'] == budget}
        for method, reference in [('B2', 'B1'), ('B3', 'B1'), ('P1', 'B1'), ('P1', 'B3')]:
            deltas = [lookup[(method, start, seed)]['final_objective'] - lookup[(reference, start, seed)]['final_objective']
                      for start in ['start0', 'start1', 'start2', 'start3'] for seed in [201, 202, 203]]
            pairs.append(dict(budget_s=budget, method=method, reference=reference, paired_runs=len(deltas),
                objective_diff_mean=statistics.mean(deltas), objective_diff_median=statistics.median(deltas),
                wins=sum(d < 0 for d in deltas), ties=sum(d == 0 for d in deltas), losses=sum(d > 0 for d in deltas),
                interpretation='paired by identical start point and seed; negative differences are better; descriptive statistics, not independent hospital samples'))
    write_csv(out / 'method_summary.csv', summaries)
    write_csv(out / 'stratified_by_start.csv', strata)
    write_csv(out / 'paired_method_comparison.csv', pairs)
    diagnostics = []
    for r in rows:
        ev = events_by_id[r['run_id']]
        statuses = {}
        for e in ev:
            statuses[e['status']] = statuses.get(e['status'], 0) + 1
        diagnostics.append(dict(run_id=r['run_id'], method=r['method'], budget_s=r['budget_s'],
            start=r['start'], calls=len(ev), unique_groups=len({tuple(e['group']) for e in ev}),
            accepted=sum(e['accepted'] for e in ev),
            invalid_incumbents=sum(e.get('incumbent_valid') is False for e in ev),
            builds_exhausting_budget=sum(e['status']=='budget_before_solver' for e in ev),
            build_seconds=sum(e['build_s'] for e in ev),
            statuses=json.dumps(statuses,ensure_ascii=False)))
    write_csv(out / 'neighbourhood_search_diagnostics.csv', diagnostics)
    base = load_solution(ROOT / 'common_starts/start0.json')
    best = min((r for r in rows if r['budget_s'] == 600), key=lambda r: (r['final_objective'], r['run_id']))
    s = solutions[best['run_id']]
    contributions = []
    for f, g in itertools.combinations(sorted(inst.functions), 2):
        before = inst.prox(f, g) * inst.dist(base.centers[f], base.centers[g])
        after = inst.prox(f, g) * inst.dist(s.centers[f], s.centers[g])
        contributions.append(dict(department_a=f, department_b=g, coupling_weight=inst.prox(f, g), contribution_before=before, contribution_after=after, change=after-before))
    assert abs(sum(r['change'] for r in contributions) - (best['final_objective'] - 13670)) < 1e-6
    write_csv(out / 'best_observed_all_department_pairs.csv', contributions)
    changed = [dict(department=f, centre_before=base.centers[f], centre_after=s.centers[f], floor=inst.floor_of[s.centers[f]])
               for f in sorted(inst.functions) if base.centers[f] != s.centers[f]]
    write_csv(out / 'best_observed_centre_changes.csv', changed)
    # Representative candidates are not selected using operational outcomes.
    selected, seen = [], set()
    for method in METHODS:
        for scope in ['start0', 'other_starts']:
            candidates = [r for r in rows if r['budget_s'] == 600 and r['method'] == method and
                          ((r['start'] == 'start0') if scope == 'start0' else (r['start'] != 'start0'))]
            pick = min(candidates, key=lambda r: (r['final_objective'], r['run_id']))
            cent = json.dumps(solutions[pick['run_id']].centers, sort_keys=True)
            sh = hashlib.sha256(cent.encode()).hexdigest()
            duplicate = next((r['run_id'] for r in selected if r['center_hash'] == sh), '')
            selected.append(dict(method=method, scope=scope, run_id=pick['run_id'], objective=pick['final_objective'],
                                 center_hash=sh, duplicate_of=duplicate,
                                 solution=f"results/{args.phase}/{pick['run_id']}/solution.json"))
            seen.add(sh)
    write_csv(out / 'candidate_list_spatial_screening.csv', selected)
    diagnostic_summary={m:dict(calls=statistics.median(r['calls'] for r in diagnostics if r['method']==m and r['budget_s']==600),
        unique=statistics.median(r['unique_groups'] for r in diagnostics if r['method']==m and r['budget_s']==600)) for m in METHODS}
    p1 = [r for r in pairs if r['method'] == 'P1' and r['reference'] == 'B3' and r['budget_s'] == 600][0]
    text = f'''# Formal Spatial Layout Experiment Results on the SJTU HPC cluster (Slurm)

Results were obtained for all 96/96 runs and re-verified against the complete spatial constraints and objective. Four methods, four common start points, three search seeds and two time budgets form the complete experiment grid; no record without improvement was deleted.

## What this round answers

This round tests the following question: **under an existing floor assignment and an 8% area relaxation, when the within-floor spatial layout is adjusted under the same time budget, which search strategy reaches a lower feasible objective, and does the answer depend on the start point?**

The four start points belong to the same building and the same floor assignment; the three seeds are search repetitions, not three hospitals. The evaluation value is the sum of contact weights multiplied by centre distances, and it has no physical time unit. A lower objective does not automatically mean shorter waiting or a higher material on-time rate.

## Results for all methods

{markdown_table(summaries, ['budget_s','method','runs','objective_mean','objective_median','best_objective','worst_objective','runs_with_improvement','mean_wallclock_s'])}

Each table cell aggregates three runs from each of the four start points, with equal weight on the start points. The standard deviation and the range are in the CSV and describe the run-to-run dispersion of this case only; they must not be interpreted as cross-hospital confidence intervals. B1 may stop early after completing one pass, and its time budget is an upper bound. The other methods iterate over the remaining wall-clock budget. The time budget includes every modelling, solve, candidate check and logging step; generic data loading and initial checks are not counted.

## Paired comparison at identical start point and seed

{markdown_table(pairs, ['budget_s','method','reference','paired_runs','objective_diff_mean','wins','ties','losses'])}

The objective difference is "method minus reference", and only negative values are improvements. At 600 s, the cost-based grouping P1 gives {p1['wins']} wins, {p1['ties']} ties and {p1['losses']} losses against the random grouping B3, with a mean objective difference of {p1['objective_diff_mean']:.3f}. This result must be reported as it stands; it must not be written up as a core innovation already proved effective merely because the strategy is targeted.

In the 600 s records, the median number of calls of P1 is {diagnostic_summary['P1']['calls']} and the median number of distinct department groups is only {diagnostic_summary['P1']['unique']}; the corresponding values for B3 are {diagnostic_summary['B3']['calls']} and {diagnostic_summary['B3']['unique']}. This shows that the current P1 repeats a small number of neighbourhoods many times, which is a checkable sign of stagnation; it is still not possible to conclude from this alone that the entire performance gap is caused by repeated grouping. The neighbourhood-diagnostics CSV retains the number of calls, the number of distinct groups and the number of acceptances for every run.

B1 allocates the remaining budget to the floors it has not yet processed, whereas B2 allows at most 30 s per call and rebuilds the model each time, so the two differ in more than the number of loop iterations. The results must therefore not be summarised as "multi-pass methods are generally worse than single-pass methods"; what is compared here are these two specific budget-allocation configurations. B3/P1 use the same six-department group size, the same subproblem model and a single time limit, which gives a more direct control on whether targeted grouping is effective.

## Best observed layout and its scope

The observed layout with the lowest objective among the 600 s experiments is `{best['run_id']}`, with objective {best['final_objective']}; it improves on the historical start point 13670 by {(13670-best['final_objective'])/13670*100:.3f}%, and {len(changed)} department centres differ from the historical start point. It is **the best result among the candidates actually run here**, with no proof of whole-hospital global optimality. The gap/lower bound in the subproblem logs cannot replace optimality evidence for the full model. The pairwise contribution decomposition of departments and all centre changes are stored in separate CSV files, which retain both the improving and the worsening department pairs.

`candidate_list_spatial_screening.csv` selects one representative per method as the lowest 600 s spatial objective at the historical start point and one at the other start points, with ties broken by run identifier; duplicate centre mappings are flagged. Candidate screening uses only the spatial results. After the historical start point and the earlier L2 of the paper are added, a common-task operational evaluation is carried out; the actual completion status and results are governed by the separate "Operational Screening and Held-out Test Notes", and the final operational layout must not be identified on the basis of this spatial experiment alone.

## Checkable evidence and experiments still missing

- `completeness_and_review.json`: completeness of the 96 results, the re-check status and the SHA256 of the original files.
- `per_run_results.csv`: time budget, elapsed time, objective, start, host, code hash, memory and so on for every run; the result directories retain the logs, layouts, constraint audits and iteration records.
- `stratified_by_start.csv`: start-point sensitivity; the most favourable start point must not be shown alone.
- Same CPU partition, same HiGHS version, 2 threads per job; different jobs run in parallel and a single MILP does not span nodes. Shared nodes may still exhibit load fluctuation, so the run times only support comparisons at limited budgets on this platform.
- This spatial batch directly covers E02 and E04; the comparison of P1 against random grouping in E03 can be reused, but the same-floor grouping ablation has not been done. E05/E06 are reported by the separate operational-evaluation batch; the E07 area-sensitivity extension, the E08 regeneration of floor assignments, the E09 scale experiments and the E10 new-stress tests are not replaced by these 96 runs.
- All current methods are based on the historical floor assignment; they must not be written up as directly generating a whole-hospital optimal layout from an empty building, and they must not be written up as proving algorithmic superiority by adding HPC resources.
'''
    (out / 'formal_results_and_paper_wording.md').write_text(text)
    if args.figures:
        plot(rows, strata, pairs, events_by_id, out)
    print(json.dumps(dict(validated=96, best_600=best, paired_p1_b3=p1), ensure_ascii=False, indent=2))

def plot(rows, strata, pairs, evs, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    font = Path('/Applications/Microsoft Word.app/Contents/Resources/DFonts/msyh.ttc')
    if not font.exists():
        raise RuntimeError('Microsoft YaHei not found; supply a licensed local font, do not silently substitute')
    for fp in [font, font.with_name('msyhbd.ttc')]:
        if fp.exists(): font_manager.fontManager.addfont(str(fp))
    plt.rcParams.update({'font.family': font_manager.FontProperties(fname=str(font)).get_name(),
        'svg.fonttype': 'path', 'pdf.fonttype': 42, 'font.size': 10, 'axes.unicode_minus': False,
        'axes.spines.top': False, 'axes.spines.right': False})
    def finish(fig, name, note):
        fig.text(.07, .035, note, fontsize=8.5, color='#52616a')
        for ext in ['svg', 'pdf', 'png']:
            fig.savefig(out / f'{name}.{ext}', dpi=190)
        plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.4), sharey=True)
    fig.subplots_adjust(left=.085, right=.98, bottom=.22, top=.82, wspace=.15)
    for ax, budget in zip(axes, [180, 600]):
        for k, method in enumerate(METHODS):
            for si, start in enumerate(['start0', 'start1', 'start2', 'start3']):
                vals = [r['final_objective'] for r in rows if r['budget_s'] == budget and r['method'] == method and r['start'] == start]
                xs = [k + (si-1.5)*.13 + (j-1)*.025 for j in range(3)]
                ax.scatter(xs, vals, s=32, marker=['o','s','^','D'][si], color=COLORS[method], alpha=.8, linewidths=.4, edgecolors='white')
            values = [r['final_objective'] for r in rows if r['budget_s'] == budget and r['method'] == method]
            ax.plot([k-.29,k+.29], [statistics.median(values)]*2, color='#243746', lw=1.5)
        ax.set_title(f'{budget} s budget', loc='left')
        ax.set_xticks(range(4), [m+'\n'+LABELS[m] for m in METHODS])
        ax.grid(axis='y', alpha=.16)
    axes[0].set_ylabel('full_spatial_objective (lower is better)')
    fig.suptitle('Spatial layout search results under the same budget', x=.085, ha='left', y=.96, fontsize=15)
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([],[],color='#52616a',marker=marker,linestyle='None',label=label)
        for marker,label in zip(['o','s','^','D'],['historical start','perturbed start 1','perturbed start 2','perturbed start 3'])],
        frameon=False,ncol=4,loc='upper left',bbox_to_anchor=(.078,.925),fontsize=9)
    finish(fig, 'F01_spatial_objective_distribution', '12 runs per method per budget level; points are single runs, four marker shapes distinguish the start points; short bars are medians. All results are shown.')
    fig, axes = plt.subplots(1,2,figsize=(11.8,5.4),sharey=True)
    fig.subplots_adjust(left=.085,right=.98,bottom=.20,top=.79,wspace=.18)
    for ax,budget in zip(axes,[180,600]):
        actual_end=max(budget,max(r['wall_s'] for r in rows if r['budget_s']==budget))+.01
        grid=np.r_[np.linspace(0,budget,121),actual_end]
        for method in METHODS:
            curves=[]
            for r in rows:
                if r['method']!=method or r['budget_s']!=budget: continue
                times=np.array([0.]+[e['elapsed_s'] for e in evs[r['run_id']]])
                values=np.array([r['initial_objective']]+[e['incumbent'] for e in evs[r['run_id']]])
                curves.append(values[np.maximum(0,np.searchsorted(times,grid,side='right')-1)])
            a=np.array(curves)
            ax.step(grid,np.median(a,axis=0),where='post',lw=1.6,color=COLORS[method],label=method)
            ax.fill_between(grid,np.quantile(a,.25,axis=0),np.quantile(a,.75,axis=0),step='post',color=COLORS[method],alpha=.09)
        ax.set_title(f'{budget} s budget',loc='left');ax.set_xlabel('Cumulative wall-clock time / s');ax.set_xlim(0,actual_end);ax.set_xticks(np.linspace(0,budget,7));ax.grid(axis='y',alpha=.16)
    axes[0].set_ylabel('Incumbent feasible objective');axes[1].legend(frameon=False,ncol=4,loc='upper right',bbox_to_anchor=(1,1.25))
    fig.suptitle('Feasible objectives obtained during the solve',x=.085,ha='left',y=.96,fontsize=15)
    finish(fig,'F02_objective_time_curves','Lines are medians, shading is the interquartile range; the final return is drawn at its actual time (exceeding the budget by at most about 0.4 s), and the terminating solution is kept after an early stop.')
    fig,axes=plt.subplots(1,2,figsize=(11.8,5.0),sharey=True)
    fig.subplots_adjust(left=.085,right=.9,bottom=.22,top=.83,wspace=.15)
    matrices=[]
    for budget in [180,600]:
        matrices.append(np.array([[next(r['mean_improvement_pct'] for r in strata if r['budget_s']==budget and r['method']==m and r['start']==s)
                                  for m in METHODS] for s in ['start0','start1','start2','start3']]))
    maximum=max(float(a.max()) for a in matrices)
    for ax,budget,a in zip(axes,[180,600],matrices):
        im=ax.pcolormesh(np.arange(5)-.5,np.arange(5)-.5,a,cmap='Blues',vmin=0,vmax=maximum,shading='flat',rasterized=False)
        ax.set_ylim(3.5,-.5)
        ax.set_xticks(range(4),METHODS);ax.set_yticks(range(4),['historical start','perturbed start 1','perturbed start 2','perturbed start 3']);ax.set_title(f'{budget} s budget',loc='left')
        for i in range(4):
            for j in range(4):ax.text(j,i,f'{a[i,j]:.2f}%',ha='center',va='center',color='white' if a[i,j]>maximum*.6 else '#243746')
    cax=fig.add_axes([.925,.22,.018,.61]);cb=fig.colorbar(im,cax=cax,label='Improvement relative to its own start point / %')
    cb.solids.set_rasterized(False)
    cb.solids.set_edgecolor('face')
    fig.suptitle('Sensitivity of the search results to the initial spatial layout',x=.085,ha='left',y=.96,fontsize=15)
    finish(fig,'F03_start_sensitivity','Each cell is the mean improvement over the three search seeds; the four start points come from the same building and the same floor assignment and do not represent four independent hospitals.')
    fig,axes=plt.subplots(1,2,figsize=(11.8,5.2),sharey=True)
    fig.subplots_adjust(left=.09,right=.98,bottom=.23,top=.82,wspace=.15)
    for ax,budget in zip(axes,[180,600]):
        look={(r['method'],r['start'],r['seed']):r for r in rows if r['budget_s']==budget}
        for k,(m,ref) in enumerate([('B2','B1'),('B3','B1'),('P1','B1'),('P1','B3')]):
            ds=[look[m,s,z]['final_objective']-look[ref,s,z]['final_objective'] for s in ['start0','start1','start2','start3'] for z in [201,202,203]]
            ax.scatter(k+np.linspace(-.23,.23,len(ds)),ds,s=28,color=COLORS[m],edgecolors='white',linewidths=.3)
            ax.plot([k-.27,k+.27],[statistics.mean(ds)]*2,color='#243746',lw=1.5)
            ax.axhline(0,color='#687881',lw=.9,ls='--');ax.set_xticks(range(4),['B2 − B1','B3 − B1','P1 − B1','P1 − B3']);ax.set_title(f'{budget} s budget',loc='left');ax.grid(axis='y',alpha=.16)
    axes[0].set_ylabel('Objective difference at identical start point and seed (negative is better)')
    fig.suptitle('Item-wise paired comparison, retaining improvements and regressions',x=.09,ha='left',y=.96,fontsize=15)
    finish(fig,'F04_paired_method_differences','Each point is one difference at an identical start point and seed; short bars are means. Descriptive statistics on a limited sample; no cross-hospital significance conclusion is drawn from this.')

if __name__ == '__main__':
    main()
