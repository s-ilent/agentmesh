import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy
from agentmesh import primitives
from agentmesh.normal_audit import audit
bpy.ops.wm.read_factory_settings(use_empty=True)
o=primitives.box('manufactured plate',(.16,.09,.025),bevel=.002,segments=4)
bpy.context.view_layer.update()
# Major flat planes are explicitly identified by their face area on this fixture.
ids=[p.index for p in o.data.polygons if p.area>.001]
assert len(ids)==6
before=audit(o,ids,max_angle_deg=1.)
# Bad comparison uses the same geometry, no custom normals, all faces smooth.
q=o.copy();q.data=o.data.copy();bpy.context.collection.objects.link(q)
bpy.context.view_layer.objects.active=q
bpy.ops.object.select_all(action='DESELECT');q.select_set(True)
if q.data.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
for f in q.data.polygons:f.use_smooth=True
q.data.update();bpy.context.view_layer.update()
bad=audit(q,ids,max_angle_deg=1.)
assert before['passes'] and not bad['passes'],(before,bad)
print('RESULT',json.dumps(dict(weighted={k:v for k,v in before.items() if k!='details'},unweighted={k:v for k,v in bad.items() if k!='details'})))
