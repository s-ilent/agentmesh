"""Create separate convex metre-mesh collision proxies."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.polyhedral_collision import decompose
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mesh",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--max-planes",type=int,default=48)
    p.add_argument("--max-cells",type=int,default=512)
    p.add_argument("--max-hulls",type=int,default=64)
    p.add_argument("--no-merge",action="store_true")
    a=p.parse_args();s=json.loads(a.mesh.read_text())
    if s.get("schema")!=1 or s.get("units")!="m":raise ValueError("Expected metre triangle mesh schema")
    r=decompose(s["vertices"],s["faces"],max_planes=a.max_planes,max_cells=a.max_cells,max_hulls=a.max_hulls,merge=not a.no_merge)
    a.out.mkdir(parents=True,exist_ok=False);pieces=r.pop("pieces");r["pieces"]=[]
    for i,piece in enumerate(pieces):
        name=f"hull-{i:03d}.json"
        (a.out/name).write_text(json.dumps(piece,separators=(",",":"),allow_nan=False))
        r["pieces"].append(dict(file=name,volume_m3=piece["volume_m3"],triangle_count=piece["triangle_count"]))
    (a.out/"collision-report.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print(json.dumps(r,indent=2))
