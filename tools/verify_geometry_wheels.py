"""Check candidate wheel identity offline before any explicit installation.
Hash verification establishes byte identity, not safety or qualification.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json,hashlib
from pathlib import Path
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("wheelhouse",type=Path);a=p.parse_args()
    lock=json.loads((_ROOT/"config/geometry-backend-candidates.json").read_text())
    result=[]
    for row in lock["wheels"]:
        f=a.wheelhouse/row["filename"]
        digest=hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None
        result.append(dict(filename=f.name,present=f.is_file(),sha256=digest,expected_sha256=row["sha256"],matches=digest==row["sha256"]))
    print(json.dumps(result,indent=2))
    if not all(r["matches"] for r in result):raise SystemExit(2)
