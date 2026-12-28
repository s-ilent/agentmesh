
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.roofs import convex_roof
from agentmesh.orthogonal_roofs import build as orthogonal_roof
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("spec",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--mode",choices=("convex","orthogonal"),default="convex")
    a=p.parse_args();s=json.loads(a.spec.read_text())
    if a.mode=="orthogonal":
        r=orthogonal_roof(s["outline_m"],holes=s.get("holes_m",[]),pitch_deg=s["pitch_deg"],base_z=s.get("base_z_m",0.))
    else:
        if s.get("holes_m"):raise ValueError("Convex mode cannot contain holes")
        r=convex_roof(s["outline_m"],s["pitch_deg"],base_z=s.get("base_z_m",0.))
    with a.out.open("x") as f:json.dump(r,f,separators=(",",":"),allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k not in ("vertices","faces")},indent=2))
