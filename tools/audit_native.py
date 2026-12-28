"""Independent host audit of the native Blender fixtures."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
from agentmesh.host import uv_audit,glb_structure
out=Path(sys.argv[1])
r=json.loads((out/"native_metrics.json").read_text())
l=r["lod"]
for k in ("uv0","uv1"):
    l[k]=uv_audit(l[k])
    assert all(l[k][x]==0 for x in ("overlap_pairs","degenerate","outside"))
l["glb"]=glb_structure(out/"lod.glb")
assert l["glb"]["triangles"]==l["triangles_after"] and l["glb"]["primitives"]==2
assert all(set(a)=={"POSITION","NORMAL","TANGENT","TEXCOORD_0","TEXCOORD_1"} for a in l["glb"]["attributes"])
assert l["seam_corner_keys_retained"]==66 and l["max_corner_normal_error_degrees"]<.2
r["scope"]="Synthetic pre-UV boolean and post-UV LOD fixtures; not a production bake or mip validation."
(out/"qualification.json").write_text(json.dumps(r,indent=2))
print(json.dumps(r,indent=2))
