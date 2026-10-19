"""Read-only integrity check. Unlike verify.py, never refreshes the manifest."""
from pathlib import Path
import hashlib,json,sys
root=Path(__file__).resolve().parents[1]
manifest=json.loads((root/'manifests/delivery_sha256.json').read_text())
bad=[]
for name,value in manifest.items():
 p=root/name
 if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=value:bad.append(name)
print(json.dumps(dict(files_checked=len(manifest),passed=not bad,missing_or_changed=bad),ensure_ascii=False,indent=2))
sys.exit(bool(bad))
