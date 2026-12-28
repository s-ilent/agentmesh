
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.multiview import solve

if __name__=="__main__":
    p=argparse.ArgumentParser(description="Fit calibrated reference cameras and reconstruct named metric landmarks")
    p.add_argument("input",type=Path);p.add_argument("report",type=Path)
    a=p.parse_args();r=solve(json.loads(a.input.read_text()))
    with a.report.open("x") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2,allow_nan=False))
