from pathlib import Path
import zipfile,hashlib,json,difflib,csv
root=Path(__file__).resolve().parents[1]
# Name of the baseline bundle inside the delivery archive.  The archive keeps
# its original Chinese folder names, so this literal cannot be translated.
original=root.parent/'附件四：提出的新方法MF-HFLP'
patch=[];changes=[]
for folder in ['src','scripts','tests']:
 for p in sorted((root/folder).rglob('*.py')):
  if '__pycache__' in str(p):continue
  rel=p.relative_to(root);op=original/rel;before=op.read_text() if op.exists() else '';after=p.read_text()
  if before!=after:
   patch.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='original/'+str(rel),tofile='research/'+str(rel)))
   changes.append(dict(file=str(rel),status='modified' if op.exists() else 'added',sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(root/'docs/code_change_patch.diff').write_text(''.join(patch))
with (root/'tables/code_changes.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,['file','status','sha256']);w.writeheader();w.writerows(changes)
# Add the diff before the final verify pass, then package with --zip only.
if '--zip' in __import__('sys').argv:
 # File name of the shareable archive as it is written next to the
 # repository.  It is an external artefact name, kept verbatim.
 target=root.parent/'医院多流布局_代码结果与操作指南_可分享.zip'
 allowed=['src','scripts','data','config','tests','docs','logs','manifests','results','tables','figures','paper_material']
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name in allowed:
   for p in sorted((root/name).rglob('*')):
    if p.is_file() and '__pycache__' not in str(p) and p.suffix!='.pyc' and p != root/'logs/package.json':
     z.write(p,Path(root.name)/p.relative_to(root))
  for name in ['README.md','run.command','requirements-lock.txt','requirements.txt','pyproject.toml','.gitignore']:
   z.write(root/name,Path(root.name)/name)
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  assert all(not any(x in name for x in ['.private/','.venv/','gurobi.lic','activation.log']) for name in z.namelist())
 print(json.dumps(dict(zip=str(target),bytes=target.stat().st_size,sha256=hashlib.sha256(target.read_bytes()).hexdigest()),ensure_ascii=False))
