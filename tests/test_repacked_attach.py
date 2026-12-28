"""Blender preview attachment and negative controls, with actual staged bake."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh.repacked_attach import attach_candidate,_uv
from agentmesh.core import export_glb,uv_triangles
from agentmesh.chartmesh import mesh_charts,mesh_digest
out=Path(sys.argv[sys.argv.index("--")+1]).resolve()
low=bpy.data.objects["LP"];old=low.data
uv1=_uv(old,old.uv_layers["UV1"]).copy()
before=mesh_digest(mesh_charts(low,"UV0"));neg=[]
def rejected(label,call):
    try:call()
    except (ValueError,FileNotFoundError):neg.append(label)
    else:raise AssertionError(label)
    assert low.data==old
rejected("explicit_preview_required",lambda:attach_candidate(low,out/"raw",out/"candidate"))
v=old.vertices[0];p=v.co.copy();v.co.x+=.01
rejected("changed_geometry",lambda:attach_candidate(low,out/"raw",out/"candidate",preview=True))
v.co=p;old.update()
assert mesh_digest(mesh_charts(low,"UV0"))==before
loop=old.uv_layers["UV1"].data[0];saved=loop.uv.copy();loop.uv.x+=.01
rejected("changed_uv1",lambda:attach_candidate(low,out/"raw",out/"candidate",preview=True))
loop.uv=saved;old.update()
f=out/"candidate"/"albedo.png";payload=f.read_bytes()
try:
    f.write_bytes(payload+b"x")
    rejected("modified_texture",lambda:attach_candidate(low,out/"raw",out/"candidate",preview=True))
finally:f.write_bytes(payload)
res=attach_candidate(low,out/"raw",out/"candidate",preview=True)
assert low.data!=old and np.array_equal(_uv(low.data,low.data.uv_layers["UV1"]),uv1)
assert np.array_equal(_uv(old,old.uv_layers["UV1"]),uv1)
res["negative_controls"]=neg
res["uv1"]=uv_triangles(low,"UV1")
export_glb([low],out/"finished.glb")
(out/"export-metrics.json").write_text(json.dumps(res,indent=2))
