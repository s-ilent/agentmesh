"""Generate convex collision pieces for a prism from a measured footprint."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.profiles import polygon
from agentmesh.collision import prism_decompose

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("profile",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--max-vertices",type=int,default=16)
    a=p.parse_args()
    spec=json.loads(a.profile.read_text())
    r=prism_decompose(polygon(spec["outer_m"],spec.get("holes_m",[])),spec["depth_m"],
                      z_m=spec.get("z_m",0.),max_vertices=a.max_vertices)
    a.out.mkdir(parents=True,exist_ok=False)
    pieces=r.pop("pieces");r["pieces"]=[]
    for i,piece in enumerate(pieces):
        name=f"hull-{i:03d}.json"
        (a.out/name).write_text(json.dumps(piece,separators=(",",":"),allow_nan=False))
        r["pieces"].append({"file":name,"triangle_count":piece["triangle_count"],"volume_m3":piece["volume_m3"]})
    (a.out/"collision-report.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print(json.dumps(r,indent=2))
