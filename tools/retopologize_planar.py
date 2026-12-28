"""Reduce planar interiors while retaining all patch boundaries."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.planar_topology import simplify
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mesh",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
    s=json.loads(a.mesh.read_text())
    if s.get("schema")!=1 or s.get("units")!="m":raise ValueError("Expected metre mesh")
    if a.output.exists() or a.output.with_suffix(".report.json").exists():raise ValueError("Output exists")
    v,f,c,r=simplify(s["vertices"],s["faces"],labels=s.get("labels"))
    with a.output.open("x") as o:json.dump(dict(schema=1,units="m",vertices=v.tolist(),faces=f.tolist(),labels=c.tolist()),o,separators=(",",":"),allow_nan=False)
    with a.output.with_suffix(".report.json").open("x") as o:json.dump(r,o,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in r.items() if k not in ("source_vertex_indices","patch_records")},indent=2))
