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
LABELS = {'B1': '单轮逐层', 'B2': '多轮逐层', 'B3': '随机选组', 'P1': '代价选组'}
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
    write_json(out / '完整性与复核.json', evidence)
    write_csv(out / '逐次运行结果.csv', rows)
    if not evidence['complete']:
        raise SystemExit(f'Incomplete: {len(rows)}/96 validated, {len(missing)} missing, {len(failures)} failed; no final ranking written')
    summaries, strata, pairs = [], [], []
    for budget in [180, 600]:
        for method in METHODS:
            rr = [r for r in rows if r['budget_s'] == budget and r['method'] == method]
            values = [r['final_objective'] for r in rr]
            summaries.append(dict(预算秒=budget, 方法=method, 说明=LABELS[method], 次数=len(rr),
                目标均值=statistics.mean(values), 目标中位数=statistics.median(values), 最好目标=min(values),
                最差目标=max(values), 目标标准差=statistics.stdev(values),
                平均改善百分比=statistics.mean(r['improvement_pct'] for r in rr),
                有改善次数=sum(r['final_objective'] < r['initial_objective'] for r in rr),
                平均实耗秒=statistics.mean(r['wall_s'] for r in rr),
                最大预算超出秒=max(r['budget_overrun_s'] for r in rr),
                最大内存MB=max(r['peak_rss_mb'] for r in rr)))
            for start in ['start0', 'start1', 'start2', 'start3']:
                ss = [r for r in rr if r['start'] == start]
                strata.append(dict(预算秒=budget, 方法=method, 起点=start, 次数=len(ss),
                    初始目标=ss[0]['initial_objective'], 目标均值=statistics.mean(r['final_objective'] for r in ss),
                    平均改善百分比=statistics.mean(r['improvement_pct'] for r in ss),
                    最好目标=min(r['final_objective'] for r in ss), 最差目标=max(r['final_objective'] for r in ss)))
        lookup = {(r['method'], r['start'], r['seed']): r for r in rows if r['budget_s'] == budget}
        for method, reference in [('B2', 'B1'), ('B3', 'B1'), ('P1', 'B1'), ('P1', 'B3')]:
            deltas = [lookup[(method, start, seed)]['final_objective'] - lookup[(reference, start, seed)]['final_objective']
                      for start in ['start0', 'start1', 'start2', 'start3'] for seed in [201, 202, 203]]
            pairs.append(dict(预算秒=budget, 方法=method, 参照=reference, 配对数=len(deltas),
                目标差均值=statistics.mean(deltas), 目标差中位数=statistics.median(deltas),
                胜=sum(d < 0 for d in deltas), 平=sum(d == 0 for d in deltas), 负=sum(d > 0 for d in deltas),
                解释='同起点同种子配对；负差更好；描述性统计，不是独立医院样本'))
    write_csv(out / '方法汇总.csv', summaries)
    write_csv(out / '按起点分层.csv', strata)
    write_csv(out / '配对方法比较.csv', pairs)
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
    write_csv(out / '邻域搜索诊断.csv', diagnostics)
    base = load_solution(ROOT / 'common_starts/start0.json')
    best = min((r for r in rows if r['budget_s'] == 600), key=lambda r: (r['final_objective'], r['run_id']))
    s = solutions[best['run_id']]
    contributions = []
    for f, g in itertools.combinations(sorted(inst.functions), 2):
        before = inst.prox(f, g) * inst.dist(base.centers[f], base.centers[g])
        after = inst.prox(f, g) * inst.dist(s.centers[f], s.centers[g])
        contributions.append(dict(科室一=f, 科室二=g, 联系权重=inst.prox(f, g), 原贡献=before, 新贡献=after, 变化=after-before))
    assert abs(sum(r['变化'] for r in contributions) - (best['final_objective'] - 13670)) < 1e-6
    write_csv(out / '最佳观测方案_全部科室对.csv', contributions)
    changed = [dict(科室=f, 原中心=base.centers[f], 新中心=s.centers[f], 楼层=inst.floor_of[s.centers[f]])
               for f in sorted(inst.functions) if base.centers[f] != s.centers[f]]
    write_csv(out / '最佳观测方案_中心变更.csv', changed)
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
    write_csv(out / '运行评价候选清单_空间筛选.csv', selected)
    diagnostic_summary={m:dict(calls=statistics.median(r['calls'] for r in diagnostics if r['method']==m and r['budget_s']==600),
        unique=statistics.median(r['unique_groups'] for r in diagnostics if r['method']==m and r['budget_s']==600)) for m in METHODS}
    p1 = [r for r in pairs if r['方法'] == 'P1' and r['参照'] == 'B3' and r['预算秒'] == 600][0]
    text = f'''# 交大超算空间布局正式实验结果

96/96 组已获得结果，并重新通过完整空间约束及目标复核。四种方法、四个共同起点、三个搜索种子、两档时间预算构成完整实验组合；没有删除无改善记录。

## 这次回答了什么

这次检验的是：**在已有楼层分配和 8% 面积放宽条件下，用相同预算调整层内空间，哪种搜索策略得到的可行目标更低，是否依赖起点？**

四个起点属于同一座建筑、同一楼层分配；三个种子是搜索重复，不是三所医院。评价值是联系权重乘中心距离之和，没有物理时间单位。更低目标不自动等于更短等待或更高物资准时率。

## 全部方法结果

{markdown_table(summaries, ['预算秒','方法','次数','目标均值','目标中位数','最好目标','最差目标','有改善次数','平均实耗秒'])}

每个表格单元汇总四起点各三次运行，起点等权。标准差和范围见 CSV，属于本案例运行离散程度；不解释为跨医院置信区间。B1 完成一轮后允许提前终止，其预算是上限。其他方法按剩余墙钟预算迭代。时间预算包含每次建模、求解、候选检查与日志，通用数据读取与初始检查不计入。

## 相同起点、种子的配对比较

{markdown_table(pairs, ['预算秒','方法','参照','配对数','目标差均值','胜','平','负'])}

目标差为“方法减参照”，负值才是改善。600 秒下，代价选组 P1 相比随机选组 B3 为 {p1['胜']} 胜、{p1['平']} 平、{p1['负']} 负，平均目标差 {p1['目标差均值']:.3f}。该结果必须原样报告；不能仅因策略具有针对性就写成已证明有效的核心创新。

600 秒记录中，P1 的调用次数中位数为 {diagnostic_summary['P1']['calls']}，不同科室组数量中位数仅为 {diagnostic_summary['P1']['unique']}；B3 对应为 {diagnostic_summary['B3']['calls']} 和 {diagnostic_summary['B3']['unique']}。这说明当前 P1 大量重复少量邻域，属于可复查的停滞迹象；尚不能仅据此断定全部性能差距都由重复选组造成。邻域诊断 CSV 保留每次运行的调用、不同组数及接受次数。

B1 将剩余预算分配给尚未处理楼层，而 B2 每次调用最多 30 秒并重复建模，两者不只相差循环次数。因此不能把结果概括为“多轮方法普遍劣于单轮方法”；此次比较的是这两种具体预算分配配置。B3/P1 使用相同六科室组规模、同一子问题模型和单次时限，对针对性选组是否有效提供了更直接的对照。

## 最佳观测方案及其范围

600 秒实验中目标最低的观测方案是 `{best['run_id']}`，目标 {best['final_objective']}；相对历史起点 13670 改善 {(13670-best['final_objective'])/13670*100:.3f}%，相对历史起点有 {len(changed)} 个科室中心改变。它是**此次已运行候选中的最好结果**，没有整院全局最优证明。子问题日志中的 gap/下界不能替代全模型的最优性证据。科室对贡献分解和所有中心变更已另存 CSV，保留改善与恶化的科室对。

`运行评价候选清单_空间筛选.csv` 按每种方法在历史起点和其他起点的 600 秒最低空间目标各选一个代表，平局按运行编号排序；重复中心映射已标记。候选筛选仅使用空间结果。加入历史起点和论文旧 L2 后开展共同任务运行评价；实际完成状态与结果以独立的《运行筛选与留出测试说明》为准，不能单凭本空间实验认定最终运行方案。

## 可复查依据与尚缺实验

- `完整性与复核.json`：96 个结果的完整性、重新检查状态、原文件 SHA256。
- `逐次运行结果.csv`：每次预算、耗时、目标、起点、主机、代码哈希、内存等；结果目录保留日志、布局、约束审计和迭代记录。
- `按起点分层.csv`：起点敏感性；不得仅展示最有利起点。
- 同一 CPU 分区、同一版本 HiGHS、每任务 2 线程；不同任务并行，单次 MILP 不跨节点。共享节点仍可能存在负载波动，运行时间只支持本平台有限预算的比较。
- 本空间批次直接覆盖 E02、E04；E03 中 P1 对随机选组的比较可复用，但同层选组消融尚未做。E05/E06 由独立运行评价批次报告；E07 面积敏感性扩展、E08 重新生成楼层分配、E09 规模实验、E10 新压力测试没有被这 96 组替代。
- 当前方法均基于历史楼层归属；不能写成从空白建筑直接生成整院最优布局，不能写成通过增加超算资源证明算法先进性。
'''
    (out / '正式实验结果与论文表述.md').write_text(text)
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
        ax.set_title(f'{budget} 秒预算', loc='left')
        ax.set_xticks(range(4), [m+'\n'+LABELS[m] for m in METHODS])
        ax.grid(axis='y', alpha=.16)
    axes[0].set_ylabel('完整空间目标（越低越好）')
    fig.suptitle('相同预算下的空间布局搜索结果', x=.085, ha='left', y=.96, fontsize=15)
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([],[],color='#52616a',marker=marker,linestyle='None',label=label)
        for marker,label in zip(['o','s','^','D'],['历史起点','扰动起点 1','扰动起点 2','扰动起点 3'])],
        frameon=False,ncol=4,loc='upper left',bbox_to_anchor=(.078,.925),fontsize=9)
    finish(fig, 'F01_空间目标分布', '每方法每档预算 12 次；点为单次结果，四种点形区分起点；短横线为中位数。全部结果均显示。')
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
        ax.set_title(f'{budget} 秒预算',loc='left');ax.set_xlabel('累计墙钟时间 / 秒');ax.set_xlim(0,actual_end);ax.set_xticks(np.linspace(0,budget,7));ax.grid(axis='y',alpha=.16)
    axes[0].set_ylabel('在手可行目标');axes[1].legend(frameon=False,ncol=4,loc='upper right',bbox_to_anchor=(1,1.25))
    fig.suptitle('求解过程中已获得的可行目标',x=.085,ha='left',y=.96,fontsize=15)
    finish(fig,'F02_目标时间曲线','线为中位数，阴影为四分位范围；末次返回按实际时间显示（最多超出约 0.4 秒），提前结束后保留终止解。')
    fig,axes=plt.subplots(1,2,figsize=(11.8,5.0),sharey=True)
    fig.subplots_adjust(left=.085,right=.9,bottom=.22,top=.83,wspace=.15)
    matrices=[]
    for budget in [180,600]:
        matrices.append(np.array([[next(r['平均改善百分比'] for r in strata if r['预算秒']==budget and r['方法']==m and r['起点']==s)
                                  for m in METHODS] for s in ['start0','start1','start2','start3']]))
    maximum=max(float(a.max()) for a in matrices)
    for ax,budget,a in zip(axes,[180,600],matrices):
        im=ax.pcolormesh(np.arange(5)-.5,np.arange(5)-.5,a,cmap='Blues',vmin=0,vmax=maximum,shading='flat',rasterized=False)
        ax.set_ylim(3.5,-.5)
        ax.set_xticks(range(4),METHODS);ax.set_yticks(range(4),['历史起点','扰动起点 1','扰动起点 2','扰动起点 3']);ax.set_title(f'{budget} 秒预算',loc='left')
        for i in range(4):
            for j in range(4):ax.text(j,i,f'{a[i,j]:.2f}%',ha='center',va='center',color='white' if a[i,j]>maximum*.6 else '#243746')
    cax=fig.add_axes([.925,.22,.018,.61]);cb=fig.colorbar(im,cax=cax,label='相对各自起点的改善 / %')
    cb.solids.set_rasterized(False)
    cb.solids.set_edgecolor('face')
    fig.suptitle('搜索结果对初始空间方案的敏感性',x=.085,ha='left',y=.96,fontsize=15)
    finish(fig,'F03_起点敏感性','每格为三个搜索种子的平均改善；四个起点来自同一建筑、同一楼层分配，不代表四所独立医院。')
    fig,axes=plt.subplots(1,2,figsize=(11.8,5.2),sharey=True)
    fig.subplots_adjust(left=.09,right=.98,bottom=.23,top=.82,wspace=.15)
    for ax,budget in zip(axes,[180,600]):
        look={(r['method'],r['start'],r['seed']):r for r in rows if r['budget_s']==budget}
        for k,(m,ref) in enumerate([('B2','B1'),('B3','B1'),('P1','B1'),('P1','B3')]):
            ds=[look[m,s,z]['final_objective']-look[ref,s,z]['final_objective'] for s in ['start0','start1','start2','start3'] for z in [201,202,203]]
            ax.scatter(k+np.linspace(-.23,.23,len(ds)),ds,s=28,color=COLORS[m],edgecolors='white',linewidths=.3)
            ax.plot([k-.27,k+.27],[statistics.mean(ds)]*2,color='#243746',lw=1.5)
        ax.axhline(0,color='#687881',lw=.9,ls='--');ax.set_xticks(range(4),['B2 − B1','B3 − B1','P1 − B1','P1 − B3']);ax.set_title(f'{budget} 秒预算',loc='left');ax.grid(axis='y',alpha=.16)
    axes[0].set_ylabel('相同起点与种子的目标差（负值更好）')
    fig.suptitle('逐项配对比较，保留改善与退步',x=.09,ha='left',y=.96,fontsize=15)
    finish(fig,'F04_配对方法差异','每点为一组相同起点、相同种子的差；短横线为均值。有限样本描述，未据此作跨医院显著性结论。')

if __name__ == '__main__':
    main()
