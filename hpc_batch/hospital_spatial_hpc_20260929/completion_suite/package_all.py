"""Package complete E01-E11 evidence, excluding environments and duplicate archives."""
from pathlib import Path
import json,hashlib,zipfile,collections
ROOT=Path(__file__).resolve().parents[1];WORK=ROOT.parent;AN=WORK/'空间布局实验重设计_20260929'
summary=json.loads((AN/'全部补充实验分析/补充实验完整性核验.json').read_text());assert summary['complete']
assert json.loads((AN/'全部补充实验分析/作业与资源核验.json').read_text())['all_completed']
name='医院空间布局_E01-E11全部实验_20260929.zip';target=WORK/name
paths=[WORK/'全部实验交付说明_20260929.md',AN/'实验规划_全部执行后.csv',AN/'实验规划.csv',AN/'空间布局实验重设计与已有数据分析.md']
for folder in [ROOT,AN/'正式实验分析',AN/'运行筛选分析',AN/'全部补充实验分析',AN/'hpc_run']:
 for p in folder.rglob('*'):
  if not p.is_file():continue
  if any(x in p.parts for x in ['.venv','__pycache__','_PDF检查','.git']):continue
  if p.name=='.DS_Store' or p.suffix=='.pyc' or p.name.endswith('.tar.gz') or p.name in ['交付文件_SHA256.json','交付包核验.json']:continue
  paths.append(p)
paths=sorted(set(paths));manifest={str(p.relative_to(WORK)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in paths:z.write(p,p.relative_to(WORK))
 z.writestr('全部交付文件_SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with zipfile.ZipFile(target) as z:
 assert z.testzip() is None
 for rel,h in manifest.items():assert hashlib.sha256(z.read(rel)).hexdigest()==h,rel
 names=z.namelist()
 counts=dict(formal_space=sum('/results/formal_v2/' in n and n.endswith('/result.json') for n in names),
  supplement_jobs=sum('/completion_results/' in n and n.endswith('/result.json') for n in names),
  svg=sum(n.startswith('空间布局实验重设计_20260929/') and n.endswith('.svg') for n in names),
  pdf=sum(n.startswith('空间布局实验重设计_20260929/') and n.endswith('.pdf') for n in names))
 assert counts==dict(formal_space=96,supplement_jobs=272,svg=18,pdf=18),counts
sha=hashlib.sha256(target.read_bytes()).hexdigest();target.with_suffix('.zip.sha256').write_text(sha+'  '+name+'\n')
check=dict(archive=name,sha256=sha,size_bytes=target.stat().st_size,files=len(names),counts=counts,all_crc_passed=True,all_file_hashes_passed=True)
(AN/'hpc_run/全部实验交付包核验.json').write_text(json.dumps(check,ensure_ascii=False,indent=2));print(json.dumps(check,ensure_ascii=False,indent=2))
