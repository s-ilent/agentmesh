
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json, sys
from pathlib import Path
from agentmesh.host import footprint_clearance,uv_audit,glb_structure
import shapely, trimesh
out=Path(sys.argv[1])
r=json.loads((out/"blender_metrics.json").read_text())
for key in ("uv0","uv1"): r[key]=uv_audit(r[key])
if "native_lod" in r:
    lod=r["native_lod"]
    for k in ("uv0","uv1"):
        lod[k]=uv_audit(lod[k])
        assert all(lod[k][x]==0 for x in ("overlap_pairs","degenerate","outside"))
    assert lod["sampled_distance_m"]<=.0002
r["glb"]=glb_structure(out/"fixture.glb")
r["dependencies"]={"shapely":shapely.__version__,"trimesh":trimesh.__version__}
scene=trimesh.load(out/"fixture.glb",force="scene",process=False)
r["trimesh_import"]={"meshes":len(scene.geometry),"triangles":sum(len(m.faces) for m in scene.geometry.values())}
a=[(0,0),(.18,0),(.18,.1),(0,.1)]
b=[(.205,0),(.245,0),(.245,.1),(.205,.1)]
c=[(.17,0),(.21,0),(.21,.1),(.17,.1)]
r["placement"]={"clear":footprint_clearance(a,b,.02),"overlap":footprint_clearance(a,c,.02)}
assert r["placement"]["clear"]["accepted"] and not r["placement"]["overlap"]["accepted"]
assert r["glb"]["triangles"]==r["low"]["triangles"]==r["trimesh_import"]["triangles"]
assert r["glb"]["primitives"]==1 and r["glb"]["materials"]==1
assert all(set(a)=={"POSITION","NORMAL","TANGENT","TEXCOORD_0","TEXCOORD_1"} for a in r["glb"]["attributes"])
assert all(v==0 for m in r["glb"]["texture_coordinates"] for v in m.values())
for key in ("uv0","uv1"): assert all(r[key][k]==0 for k in ("overlap_pairs","degenerate","outside"))
for key in ("high","low"): assert r[key]["nonmanifold_edges"]==r[key]["degenerate_faces"]==0
assert r["coverage"]["coverage"]>.999
r["status"]="fixture_pass"
r["limitations"]=["GLB structure and Trimesh import only; Khronos Validator not executed",
    "Coverage is hit/miss, not per-chart normal or mip quality",
    "LOD candidate not qualified for UV or silhouette preservation",
    "Synthetic fixture, not a production reference asset",
    "Manifold and OmooNodes not invoked by this fixture; meshoptimizer optional"]
r["bakes"]={k:Path(v).name for k,v in r["bakes"].items()}
(out/"qualification.json").write_text(json.dumps(r,indent=2))
print(json.dumps(r,indent=2))
