import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh import primitives,mesh_edit,seam_overlay_blender
from agentmesh.core import diagnostics
bpy.ops.wm.read_factory_settings(use_empty=True)
a=sys.argv[sys.argv.index("--")+1:]
s=json.loads(Path(a[0]).read_text());o=primitives.solid("Recovered parent",s["vertices"],s["faces"])
bpy.context.view_layer.update()
before=diagnostics(o)
edges=[tuple(map(int,e.vertices)) for e in o.data.edges if abs(o.data.vertices[e.vertices[0]].co.z-o.data.vertices[e.vertices[1]].co.z)>.099 and np.linalg.norm(np.array(o.data.vertices[e.vertices[0]].co)[:2]-np.array(o.data.vertices[e.vertices[1]].co)[:2])<1e-7]
assert len(edges)==4
q,r=mesh_edit.bevel_edges(o,edges,width_m=.003,segments=4,max_error_m=.004)
assert diagnostics(o)==before and r["after"]["nonmanifold_edges"]==0
seams=seam_overlay_blender.create("Registered curved seam",a[1])
assert len(seams.data.polygons)==44
assert seams.data.uv_layers.get("UVMap") is not None
print("RESULT",json.dumps(dict(parent_triangles=before["triangles"],replacement_bevel_triangles=r["after"]["triangles"],replacement_bevel_edges=len(edges),overlay_triangles=len(seams.data.polygons),source_unchanged=True)))
