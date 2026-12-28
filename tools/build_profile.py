
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.profiles import polygon,offset,extrude
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("spec",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
    s=json.loads(a.spec.read_text());region=polygon(s["outer_m"],s.get("holes_m",[]))
    if "offset_m" in s:region=offset(region,s["offset_m"],join=s.get("join","mitre"))
    result=extrude(region,s["depth_m"],z_m=s.get("z_m",0.))
    with a.output.open("x") as f:json.dump(result,f,separators=(",",":"),allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k not in ("vertices","faces")},indent=2))
