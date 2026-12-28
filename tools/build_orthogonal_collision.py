
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.orthogonal_collision import decompose
if __name__=="__main__":
    p=argparse.ArgumentParser(description="Exact box collision proxies for a closed orthogonal metre mesh")
    p.add_argument("mesh",type=Path);p.add_argument("report",type=Path)
    p.add_argument("--max-cells",type=int,default=250000)
    a=p.parse_args();s=json.loads(a.mesh.read_text())
    if s.get("schema")!=1 or s.get("units")!="m":raise ValueError("Expected metre triangle mesh schema")
    r=decompose(s["vertices"],s["faces"],max_cells=a.max_cells)
    with a.report.open("x") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2))
