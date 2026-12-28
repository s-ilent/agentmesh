import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh import primitives
from agentmesh.sculpt import sculpt_copy
from agentmesh.mesh_inspect import evaluated,overlaps
from agentmesh.core import diagnostics
bpy.ops.wm.read_factory_settings(use_empty=True)
spec=json.loads((Path(__file__).resolve().parents[1]/"examples/stitched-panel.json").read_text())
shape=spec["parts"][0]["shape"];r={}
for high in (False,True):
    o=primitives.build("stitched",shape,factor=.001,high=high)
    p,f=evaluated(o)
    assert not overlaps(p,f)["pair_count"]
    d=diagnostics(o);assert not d["nonmanifold_edges"] and d["volume_m3"]>0
    r["high" if high else "low"]=d
bpy.ops.mesh.primitive_grid_add(x_subdivisions=9,y_subdivisions=9,size=.08)
o=bpy.context.object;bpy.context.view_layer.update()
p,f=evaluated(o);uv=[tuple(x.uv) for x in o.data.uv_layers.active.data]
q,br=sculpt_copy(o,[dict(seed=int(np.argmin(np.linalg.norm(p,axis=1))),radius_m=.025,amount_m=.003)],distance_model="edge_graph",max_move_m=.004)
assert np.array_equal(evaluated(o)[0],p)
assert uv==[tuple(x.uv) for x in q.data.uv_layers.active.data]
print("RESULT",json.dumps(dict(shells=r,brush=br,uv_exact=True)))
