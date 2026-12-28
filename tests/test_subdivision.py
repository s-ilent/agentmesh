import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh import subdivision,primitives
from agentmesh.core import diagnostics
from agentmesh.mesh_inspect import evaluated,overlaps
bpy.ops.wm.read_factory_settings(use_empty=True)
spec=json.loads((Path(__file__).resolve().parents[1]/"examples/smooth-surface-study.json").read_text())
s=spec["parts"][2]["shape"];v=np.array(s["vertices"])*.001
o=subdivision.cage("editable",v,s["faces"],levels=2,creases=s["creases"])
before=diagnostics(o)
lo,l=subdivision.freeze(o,levels=1);hi,h=subdivision.freeze(o,levels=3)
assert l["faces"]==24 and h["faces"]==384 and diagnostics(o)==before
assert o.modifiers[0].levels==2 and len(o.data.vertices)==8
assert np.count_nonzero([x.value for x in o.data.attributes["crease_edge"].data])==4
# Compare a real crease effect against an identical uncreased cage.
plain=subdivision.cage("plain",v,s["faces"],levels=3)
p,d=subdivision.freeze(plain)
a,_=evaluated(hi);b,_=evaluated(p)
assert abs(a[:,2].max()-b[:,2].max())>1e-4
parts={}
for part in (spec["parts"][0],spec["parts"][1],spec["parts"][3]):
    row={}
    for role in (False,True):
        q=primitives.build(part["id"]+str(role),part["shape"],factor=.001,high=role)
        p,f=evaluated(q);assert not overlaps(p,f)["pair_count"]
        row["high" if role else "low"]=diagnostics(q)
    assert row["high"]["triangles"]>row["low"]["triangles"]
    parts[part["id"]]=row
from agentmesh.sculpt import sculpt_copy
bpy.ops.mesh.primitive_grid_add(x_subdivisions=17,y_subdivisions=17,size=.16)
sc=bpy.context.object;sc.name="sculpt source"
bpy.context.view_layer.update()
src,ft=evaluated(sc);uv0=[tuple(x.uv) for x in sc.data.uv_layers.active.data]
pins=np.flatnonzero(np.max(abs(src[:,:2]),axis=1)>.079).tolist()
dest,sculpt=sculpt_copy(sc,[dict(center_m=[0,0,0],radius_m=.06,amount_m=.008)],pins=pins,max_move_m=.009)
assert np.array_equal(evaluated(sc)[0],src)
assert np.array_equal(evaluated(dest)[0][pins],src[pins])
assert [tuple(x.uv) for x in dest.data.uv_layers.active.data]==uv0
print("RESULT",json.dumps(dict(sculpt=sculpt,cage_faces=before["faces"],low_faces=l["faces"],high_faces=h["faces"],crease_height_delta_m=float(a[:,2].max()-b[:,2].max()),source_unchanged=True,parts=parts)))
