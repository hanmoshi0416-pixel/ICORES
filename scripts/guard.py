from pathlib import Path
import hashlib,json,sys
root=Path(__file__).resolve().parents[1];path=root/'manifests/delivery_code_sha256.json'
if path.exists():
 expected=json.loads(path.read_text());changed=[]
 for name,value in expected.items():
  p=root/name
  if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=value:changed.append(name)
 current={str(p.relative_to(root)) for folder in ['src','scripts','data','config','tests'] for p in (root/folder).rglob('*') if p.is_file() and '__pycache__' not in str(p) and p.suffix!='.pyc'}
 changed += sorted(current-set(expected))
 import importlib.metadata
 envfile=root/'manifests/environment.json'
 if envfile.exists():
  for name,version in json.loads(envfile.read_text()).get('packages',{}).items():
   if importlib.metadata.version(name)!=version:changed.append(f'package {name}: expected {version}')
 if changed:
  print('Code/data changed. Archive with scripts/new_batch.py before reusing named results:',*changed,sep='\n');sys.exit(1)
print('Code/data reuse guard passed')
