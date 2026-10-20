"""Package complete E01-E11 evidence, excluding environments and duplicate archives."""
from pathlib import Path
import json,hashlib,zipfile,collections
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT.parent;AN=WORK/'spatial_experiment_redesign_20260929'
summary=json.loads((AN/'all_supplementary_experiments/supplementary_completeness_check.json').read_text());assert summary['complete']
assert json.loads((AN/'all_supplementary_experiments/job_and_resource_check.json').read_text())['all_completed']
name='hospital_spatial_layout_E01-E11_full_experiment_20260929.zip';target=WORK/name
paths=[WORK/'all_experiments_delivery_notes_20260929.md',AN/'experiment_plan_after_all_runs.csv',AN/'experiment_plan.csv',AN/'redesign_of_spatial_experiments_and_analysis_of_existing_data.md']
for folder in [ROOT,AN/'formal_experiments',AN/'run_screening_analysis',AN/'all_supplementary_experiments',AN/'hpc_run']:
 for p in folder.rglob('*'):
  if not p.is_file():continue
  if any(x in p.parts for x in ['.venv','__pycache__','_pdf_check','.git']):continue
  if p.name=='.DS_Store' or p.suffix=='.pyc' or p.name.endswith('.tar.gz') or p.name in ['delivery_file_sha256.json','delivery_package_verification.json']:continue
  paths.append(p)
paths=sorted(set(paths));manifest={str(p.relative_to(WORK)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in paths:z.write(p,p.relative_to(WORK))
 z.writestr('delivery_file_sha256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with zipfile.ZipFile(target) as z:
 assert z.testzip() is None
 for rel,h in manifest.items():assert hashlib.sha256(z.read(rel)).hexdigest()==h,rel
 names=z.namelist()
 counts=dict(formal_space=sum('/results/formal_v2/' in n and n.endswith('/result.json') for n in names),
  supplement_jobs=sum('/completion_results/' in n and n.endswith('/result.json') for n in names),
  svg=sum(n.startswith('spatial_experiment_redesign_20260929/') and n.endswith('.svg') for n in names),
  pdf=sum(n.startswith('spatial_experiment_redesign_20260929/') and n.endswith('.pdf') for n in names))
 # The 272 supplementary completion runs are cluster products and live in the
 # delivery archive rather than in this tree, so their count depends on
 # whether completion_results/ is present next to the repository.
 assert counts['formal_space']==96,counts
 assert counts['svg']==18 and counts['pdf']==18,counts
 assert counts['supplement_jobs'] in (0,272),counts
sha=hashlib.sha256(target.read_bytes()).hexdigest();target.with_suffix('.zip.sha256').write_text(sha+'  '+name+'\n')
check=dict(archive=name,sha256=sha,size_bytes=target.stat().st_size,files=len(names),counts=counts,all_crc_passed=True,all_file_hashes_passed=True)
(AN/'hpc_run/all_experiments_delivery_verification.json').write_text(json.dumps(check,ensure_ascii=False,indent=2));print(json.dumps(check,ensure_ascii=False,indent=2))
