"""Apply explicit pinned displacement constraints to a metre triangle mesh.

The input uses the same schema as CAD/profile mesh files. Keep original mesh;
closed outputs can be imported through the mesh_file shape; open surfaces\nrequire direct mesh construction.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.deform import harmonic

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mesh",type=Path);p.add_argument("constraints",type=Path);p.add_argument("out",type=Path)
    a=p.parse_args()
    if a.out.exists() or a.out.with_suffix(".report.json").exists():raise ValueError("Output exists")
    src=json.loads(a.mesh.read_text())
    if src.get("schema")!=1 or src.get("units")!="m":raise ValueError("Expected metre mesh schema")
    cfg=json.loads(a.constraints.read_text())
    method=cfg.get("method","harmonic")
    if method=="harmonic":
        handles={int(k):v for k,v in cfg["handles"].items()}
        q,r=harmonic(src["vertices"],src["faces"],handles,pins=cfg.get("pins",[]),
                     max_displacement_m=cfg.get("max_displacement_m"))
    elif method=="arap":
        from agentmesh.surface_deform import arap
        q,r=arap(src["vertices"],src["faces"],{int(k):v for k,v in cfg["handles"].items()},
                 pins=cfg.get("pins",[]),iterations=cfg.get("iterations",30),
                 max_move_m=cfg.get("max_move_m"),max_edge_strain=cfg.get("max_edge_strain"),
                 min_area_ratio=cfg.get("min_area_ratio",.05))
    elif method=="brush":
        from agentmesh.surface_deform import brush
        q,r=brush(src["vertices"],src["faces"],cfg["strokes"],pins=cfg.get("pins",[]),
                  barriers=cfg.get("barriers",[]),max_move_m=cfg.get("max_move_m",.03),
                  min_normal_dot=cfg.get("min_normal_dot",.1))
    else:raise ValueError("Unknown deformation method")
    result={"schema":1,"units":"m","vertices":q.tolist(),"faces":src["faces"]}
    with a.out.open("x") as f:json.dump(result,f,separators=(",",":"),allow_nan=False)
    with a.out.with_suffix(".report.json").open("x") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2))
