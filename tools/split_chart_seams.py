"""Overlay source chart boundaries on an explicitly registered target domain."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.seam_overlay import split
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("spec",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    s=json.loads(a.spec.read_text());source=s["source"];target=s["target"]
    mode=s.get("registration","explicit")
    if mode=="cylindrical":
        from agentmesh.cylindrical_registration import transfer
        r,report=transfer(source["vertices_m"],source["faces"],source["charts"],source["corner_values"],target["vertices_m"],target["faces"],
            **s["frame"],max_distance_m=s["max_distance_m"],max_triangles=s.get("max_triangles",250000))
    elif mode=="explicit":
        r,report=split(source["parameter_uv"],source["faces"],source["charts"],source["corner_values"],target["parameter_uv"],target["faces"],target["vertices_m"],max_triangles=s.get("max_triangles",250000))
    else:raise ValueError("Unknown registration mode")
    a.out.mkdir(parents=True,exist_ok=False)
    with (a.out/"overlay.json").open("x") as f:json.dump({**{k:v.tolist() for k,v in r.items()},"schema":1,"units":"m"},f,separators=(",",":"),allow_nan=False)
    with (a.out/"report.json").open("x") as f:json.dump(report,f,indent=2,allow_nan=False)
    print(json.dumps(report,indent=2))
