from pathlib import Path
import shutil,datetime
root=Path(__file__).resolve().parents[1];dest=root/'archives'/datetime.datetime.now().strftime('%Y%m%d_%H%M%S');dest.mkdir(parents=True,exist_ok=False)
for name in ['src','scripts','data','config','docs']:
 shutil.copytree(root/name,dest/name,ignore=shutil.ignore_patterns('__pycache__'))
for name in ['results','tables','figures','logs','manifests','paper_material']:
 p=root/name
 if p.exists():shutil.move(str(p),str(dest/name))
 p.mkdir(exist_ok=True)
for name in ['requirements-lock.txt','requirements.txt','run.command','README.md','pyproject.toml']:
 shutil.copy2(root/name,dest/name)
print('Archived previous batch:',dest)
