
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
from agentmesh import primitives,mesh_edit,surface_masks
from agentmesh.core import diagnostics
bpy.ops.wm.read_factory_settings(use_empty=True)
o=primitives.box('plate',(.1,.08,.02));bpy.context.view_layer.update()
segments=surface_masks.edge_segments(o)
assert len(segments)==12 and not surface_masks.edge_segments(o,side='concave')
k=surface_masks.curvature(o);assert np.all(k>0)
keys=[list(e.vertices) for e in o.data.edges if all(o.data.vertices[i].co.z>.009 for i in e.vertices)]
assert len(keys)==4
before=diagnostics(o)
q,r=mesh_edit.bevel_edges(o,keys,width_m=.002,segments=3,max_error_m=.004)
assert diagnostics(o)==before and r['after']['triangles']>before['triangles']
# Construct additional local-coordinate mask and a real concave cut.
from agentmesh.core import mat
from agentmesh.material_layers import apply_layers
m=mat('height layer',(.1,.1,.1))
apply_layers(m,[{'mask':{'kind':'height','axis':'Z','min_m':-.01,'max_m':.01,'invert':True},'roughness':.8}],obj=o)
assert m.node_tree.nodes.get('Layer 1 height') is not None
hole=primitives.build('drilled plate',{'kind':'box','dimensions':[.12,.06,.01],'cuts':[{'shape':{'kind':'cylinder','radius':.01,'depth':.03,'low_segments':32},'position':[.02,0,0]}]})
bpy.context.view_layer.update()
# A cylindrical aperture is concave along its axial faceting, with
# convex rims; lower angular threshold catches the interior faceting.
concave=surface_masks.edge_segments(hole,angle_deg=5.,side='concave')
assert len(concave)>0
negative=[]
for name,fn in [('bad edge',lambda:mesh_edit.bevel_edges(o,[(100,101)],width_m=.002)),('budget',lambda:surface_masks.edge_segments(o,max_edges=1))]:
    try:fn()
    except ValueError as e:negative.append(dict(test=name,reason=str(e)))
    else:raise AssertionError(name)
print('RESULT',json.dumps(dict(convex_edges=len(segments),concave_edges=0,drilled_concave_edges=len(concave),height_graph_constructed=True,curvature_range_per_m=[float(k.min()),float(k.max())],bevel=r,negative=negative)))
