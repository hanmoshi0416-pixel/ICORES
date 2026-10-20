"""E01: inventory saved layout-like JSONs, canonicalize and audit in common model."""
from pathlib import Path
import os,sys,json,hashlib,csv,collections,shutil
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;WORK=ROOT.parent
sys.path.insert(0,str(ROOT/'benchmark'))
import solver_benchmark as b
from mf_hflp.types import LayoutSolution
from mf_hflp.io import load_simulation_data,centers_to_allocation,allocation_to_centers
OUT=ROOT/'history_audit';OUT.mkdir(exist_ok=True);(OUT/'sources').mkdir(exist_ok=True)
inst=b.instance();data=load_simulation_data();rows=[];reject=[];cache={};scanned=0

def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
for folder,dirs,files in os.walk(WORK):
    dirs[:]=[d for d in dirs if d not in ['.git','.venv','node_modules','__pycache__','history_audit','completion_results','completion_suite','_build','.cache','venv']]
    for name in sorted(files):
        if not name.endswith('.json') or name.startswith('._'):continue
        p=Path(folder)/name
        if p.stat().st_size>4_000_000:continue
        scanned+=1
        try:
            raw=p.read_bytes();v=json.loads(raw)
        except (ValueError,UnicodeDecodeError):continue
        if not isinstance(v,dict) or 'centers' not in v or not isinstance(v['centers'],dict):continue
        sha=hashlib.sha256(raw).hexdigest();rel=str(p.relative_to(WORK))
        if sha in cache:r=dict(cache[sha]);r['source']=rel;rows.append(r);continue
        r=dict(source=rel,sha256=sha,stored_model=v.get('model_name'),stored_status=v.get('status'),stored_objective=v.get('objective'),stored_runtime_s=v.get('runtime_s'),
               metadata=json.dumps(v.get('metadata',{}),ensure_ascii=False),has_full_fields=all(k in v for k in ['placements','fractions','assignment']))
        try:centers={int(k):int(x) for k,x in v['centers'].items()}
        except (ValueError,TypeError):
            try:
                centers=allocation_to_centers(v)
                r.update(center_count=len(centers),centers_hash=digest(centers),common_model_audit='operational_mapping_only',objective_recomputed=None,violations='No complete area allocation proof in simulation input',full_state_hash=None,operation_input_hash=digest(centers))
                if set(centers)==set(inst.functions):r['objective_recomputed']=sum(inst.prox(f,g)*inst.dist(centers[f],centers[g]) for f in inst.functions for g in inst.functions if f<g)
                (OUT/'sources'/f'{sha}.json').write_bytes(raw);cache[sha]=dict(r);rows.append(r)
            except Exception as error:reject.append(dict(source=rel,reason='Unsupported center schema: '+str(error),sha256=sha))
            continue
        r['center_count']=len(centers);r['centers_hash']=digest(centers)
        r.update(common_model_audit='not_applicable',objective_recomputed=None,violations='',full_state_hash=None,operation_input_hash=None)
        if set(centers)==set(inst.functions) and all(i in inst.locations for i in centers.values()):
            r['objective_recomputed']=sum(inst.prox(f,g)*inst.dist(centers[f],centers[g]) for f in inst.functions for g in inst.functions if f<g)
            vv=dict(v);vv.setdefault('model_name','unknown');vv.setdefault('status','unknown');vv.setdefault('placements',{});vv.setdefault('fractions',{});vv.setdefault('assignment',{})
            try:
                s=LayoutSolution.from_dict(vv);check=b.audit(inst,s);r['common_model_audit']='valid' if check['valid'] else 'invalid';r['violations']='; '.join(check['violations'])
                state=dict(centers=s.centers,placements={f:sorted(set(ls)) for f,ls in s.placements.items()},fractions={f'{f}:{i}':round(t,9) for (f,i),t in s.fractions.items() if abs(t)>1e-10})
                r['full_state_hash']=digest(state)
                allocation=centers_to_allocation(s,base_allocation=data['alloc_1'],location_to_floor=inst.floor_of);r['operation_input_hash']=digest(allocation_to_centers(allocation))
                r['floor_hash']=digest({f:inst.floor_of[i] for f,i in s.centers.items()})
            except (KeyError,ValueError,TypeError) as e:r['common_model_audit']='unreadable_or_incomplete';r['violations']=str(e)
        else:r['violations']='Different/small/incomplete function or location universe; cannot claim common hospital audit.'
        (OUT/'sources'/f'{sha}.json').write_bytes(raw);cache[sha]=dict(r);rows.append(r)
keys=sorted({k for r in rows for k in r})
with (OUT/'historical_layout_audit.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,keys);w.writeheader();w.writerows(rows)
b.save(OUT/'other_centre_schema_registry.json',reject)
summary=dict(non_numeric_schemas=len(reject),scanned_json_count=scanned,layout_records=len(rows),unique_raw_files=len(cache),statuses=dict(collections.Counter(r['common_model_audit'] for r in rows)),
 unique_centers=len({r['centers_hash'] for r in rows}),unique_valid_complete_states=len({r['full_state_hash'] for r in rows if r['common_model_audit']=='valid'}),
 unique_valid_operational_inputs=len({r['operation_input_hash'] for r in rows if r['common_model_audit']=='valid'}),
 scope='All readable JSON <=4MB with top-level centers map in project; excluded caches/environments/build and this new completion suite. Raw source snapshots retained by SHA. Invalid means fails the COMMON paper_manual/+8% model, not necessarily its original different experiment model. Historical timing without explicit budget is unknown. State equality rounds fractions to 9 decimal places; raw SHA retained. Operational input equivalence uses extracted department centers with fixed network/ports, not irrelevant room-fraction serialization.',
 audit_source_sha256=b.sha(b.__file__),instance='paper_manual,locks,on,+8%')
b.save(OUT/'summary.json',summary);print(json.dumps(summary,ensure_ascii=False,indent=2))
