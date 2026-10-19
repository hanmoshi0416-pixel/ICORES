from pathlib import Path
import sys,json,hashlib,random
ROOT=Path(__file__).resolve().parents[1];HERE=ROOT/'completion_suite'
sys.path.insert(0,str(HERE))
from spatial import b

def main():
    assert not (HERE/'protocol.json').exists(),'Do not overwrite frozen protocol'
    jobs=[]
    def add(exp,**kw):jobs.append(dict(id=f'{exp}_{sum(j["experiment"]==exp for j in jobs):03}',experiment=exp,**kw))
    for start in range(4):
        for seed in [201,202,203]:add('E03',method='P1_samefloor',start=f'common_starts/start{start}.json',seed=seed,budget=600)
    for area in [0,4,6,7,8,10,12]:
        for method in ['fixed','free']:
            for seed in [301,302,303]:add('E07',area=area,method=method,seed=seed,budget=600)
    for method in ['single','multiple','diagnostic']:
        for seed in range(401,411):add('E08',method=method,seed=seed,budget=600)
    for size in [6,10,14]:
        for rep in range(10):
            for method in ['exact','B1','B2','B3','P1']:add('E09',size=size,instance_seed=80000+size*100+rep,method=method,seed=501+rep,budget=120 if method=='exact' else 60)
    selection=json.loads((ROOT/'operation_results/selection.json').read_text())
    settings={'control':dict(demand=1.,capacity=1.,speed=1.),'demand_150':dict(demand=1.5,capacity=1.,speed=1.),
      'capacity_70':dict(demand=1.,capacity=.7,speed=1.),'speed_80':dict(demand=1.,capacity=1.,speed=.8),
      'combined':dict(demand=1.5,capacity=.7,speed=.8)}
    for name in selection['test_layouts']:
        for sc,setting in settings.items():add('E10',layout=name,setting_id=sc,setting=setting,seed=None,budget=None)
    for limit in [0,4,8,12,16,None]:
        for seed in [201,202,203]:add('E11',limit=limit,method='B3',seed=seed,budget=600)
    random.Random(92831).shuffle(jobs)
    deps=[p for folder in ['completion_suite','benchmark','vendor/src','vendor/data','common_starts'] for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ['.py','.json','.csv'] and p.name!='protocol.json']
    deps += [ROOT/'operations/run.py',ROOT/'operations/engine.py',ROOT/'operation_results/selection.json',ROOT/'operation_results/protocol.json']
    deps += list((ROOT/'operation_results/priors').glob('*.json'))+list((ROOT/'operation_results/allocations').glob('*.json'))
    protocol=dict(version='completion_suite_v1',jobs=jobs,counts={e:sum(j['experiment']==e for j in jobs) for e in sorted(set(j['experiment'] for j in jobs))},
      selection_sha256=b.sha(ROOT/'operation_results/selection.json'),dependencies={str(p.relative_to(ROOT)):b.sha(p) for p in sorted(set(deps))},
      E03='Same size=6 targeted within-floor group; only floors with >=6 unlocked departments eligible. Selection domain changes as intended; all other benchmark code unchanged.',
      E07='7 areas x 2 scopes x 3 seeds. 600s end-to-end. Pure floor feasibility, fixed historical assignment. Complete space audit required. Necessary area proof can terminate without solver. Unknown time limit != infeasible. Any objective is descriptive, not optimized.',
      E08='No historical floors or centers imported. 600s maximum; single one candidate, other arms at most five. Upper45s, lower75s per multi candidate, single lower remaining. Upper objective floor-distance + seeded 0.01 perturbation. All multicandidate arms exclude exact attempted assignments for diversity; diagnostic arm additionally excludes proven-infeasible independent floor sets. Never infer cuts from timeout. Different successful objectives are feasibility outcomes, not spatial optimization comparisons.',
      E09='30 complete constructed synthetic hospitals, fixed known floor assignment, 3 scales6/10/14, 10 instances each. Exact full fixed-floor MILP120s vs four same-domain methods60s. One prespecified search seed per instance. Reference only labelled optimum if statusOptimal and zero gap. Cannot infer clinical realism or free-floor optimality.',
      E10='Frozen E06 four layouts, 3 individual shocks plus combined and paired control;10 NEW seeds73001..73010,2 rules,400 simulations. Historical per-layout priors frozen, no retraining/reselection. Conditional-completed wait/time metrics reported beside failures and all-generated delivery. Seeds checked against project scripts before freeze.',
      E11='B3 groups6, historical common start, 600s,3 seeds,move caps0/4/8/12/16/unlimited. Exact global count relative to start including fixed outside departments; moved centers not construction cost.',
      stopping='Budgeted runs count as performed even if no feasible solution is found; do not change protocol to force favorable results.',
      statistics='E03/E07/E08/E09/E11 descriptive or instance-paired results; no treating search seeds as independent hospitals. Stress bootstrap10000 on10 seed blocks; all declared pairwise contrasts reported without posthoc layout choice.')
    b.save(HERE/'protocol.json',protocol)
    print(json.dumps(protocol['counts']))
if __name__=='__main__':main()
