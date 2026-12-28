"""Real curved hardware preview: attach, restore parts, export and report."""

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
from agentmesh.repacked_attach import attach_candidate,_uv,_tangent
from agentmesh.core import diagnostics,uv_triangles,export_glb
from agentmesh.assembly import assembled_positions
from agentmesh.chartmesh import mesh_charts
out=Path(sys.argv[sys.argv.index("--")+1]).resolve()
low=bpy.data.objects["LP"];high=bpy.data.objects["HP"]
old=low.data
a=mesh_charts(low,"UV0");uv1=_uv(old,old.uv_layers["UV1"]).copy()
with np.load(out/"raw"/"geometry.npz",allow_pickle=False) as g:
    offsets=g["assembly_offsets"]
    assembled=assembled_positions(a[3],a[2],offsets)
res=attach_candidate(low,out/"raw",out/"candidate",preview=True)
assert low.data!=old
t,s=_tangent(low.data,"UV0")
norm=np.array([tuple(n.vector) for n in low.data.corner_normals])
for v,p in zip(low.data.vertices,assembled):v.co=p
low.data.update();bpy.context.view_layer.update()
t2,s2=_tangent(low.data,"UV0")
norm2=np.array([tuple(n.vector) for n in low.data.corner_normals])
assert np.array_equal(s,s2)
assert np.array_equal(_uv(low.data,low.data.uv_layers["UV1"]),uv1)
res.update(unexplode_tangent_delta=float(np.max(np.linalg.norm(t2-t,axis=1))),
           unexplode_corner_normal_delta=float(np.max(np.linalg.norm(norm2-norm,axis=1))),
           low=diagnostics(low),high=diagnostics(high),uv1=uv_triangles(low,"UV1"),
           assembled_extent_m=np.ptp(np.array([tuple(v.co) for v in low.data.vertices]),axis=0).tolist())
assert res["unexplode_tangent_delta"]<=1e-4 and res["unexplode_corner_normal_delta"]<=1e-4
assert res["low"]["triangles"]==612 and res["low"]["nonmanifold_edges"]==0
high.hide_render=True;high.hide_set(True)
export_glb([low],out/"finished.glb")
(out/"export-metrics.json").write_text(json.dumps(res,indent=2))
