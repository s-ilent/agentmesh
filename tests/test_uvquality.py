"""Synthetic hardware validation fixture; not a replica or production asset."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys, json, os, math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from agentmesh.core import *
from mathutils import Vector

out=Path(sys.argv[sys.argv.index("--")+1]).resolve();out.mkdir(parents=True,exist_ok=True)
build,_=upstream(); bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False);sc=bpy.context.scene;sc.unit_settings.system="METRIC"
print("scene ready",flush=True)
sc.render.threads_mode='FIXED';sc.render.threads=4
plastic=mat("Charcoal ABS",(.11,.13,.14),.49)
aluminum=mat("Painted aluminum",(.29,.33,.35),.34,.55)
rubber=mat("Rubber",(.025,.028,.03),.75)
steel=mat("Steel",(.42,.45,.48),.26,.8)
def weighted(obj):
    select(obj)
    m=obj.modifiers.new("Weighted normals","WEIGHTED_NORMAL");m.keep_sharp=True;m.weight=50
    bpy.ops.object.modifier_apply(modifier=m.name)

def assembly(high):
    p=[];prefix="HP" if high else "LP"
    # physically separate parts with small air gaps, avoids intersecting shells.
    body=build.box(prefix+"_housing",(.180,.100,.025),(0,0,.013),p,plastic)
    build.bevel(body,.0017,4 if high else 1)
    panel=build.box(prefix+"_panel",(.170,.090,.003),(0,0,.0273),p,aluminum)
    build.bevel(panel,.0007,3 if high else 1)
    if high:
        # 8 shallow stamped ventilation depressions, low carries their normal map.
        for i in range(8):
            cutter=build.box("vent_cutter",(.003,.028,.002),( -.059+i*.006,.007,.0286))
            build.bevel(cutter,.0005,3)
            boolean(panel,cutter)
        for x in [-.073,.073]:
            for y in [-.034,.034]:
                cutter=build.cyl("recess",.0024,.0016,(x,y,.02865),verts=32)
                boolean(panel,cutter)
    knob=build.cyl(prefix+"_knob",.010,.007,(.052,.005,.0324),p,plastic,verts=64 if high else 20)
    build.bevel(knob,.0008,4 if high else 1)
    if high:
        for i in range(24):
            a=2*math.pi*i/24
            cut=build.cyl("flute",.00065,.005,(.052+.010*math.cos(a),.005+.010*math.sin(a),.0324),verts=12)
            boolean(knob,cut)
    # bottom feet are separate physical shells
    for x in [-.070,.070]:
        for y in [-.036,.036]:
            foot=build.cyl(prefix+"_foot",.006,.002,(x,y,-.0007),p,rubber,verts=32 if high else 12)
            build.bevel(foot,.00035,3 if high else 1)
    # Bake explode paired shells to prevent cross-part projection.
    for i,obj in enumerate(p):
        weighted(obj)
        vg=obj.vertex_groups.new(name=f"PART_{i}");vg.add(list(range(len(obj.data.vertices))),1,"REPLACE")
        obj.location.x += i*.35
    return build.join(p,prefix)

def unexplode(obj):
    for v in obj.data.vertices:
        groups=[obj.vertex_groups[g.group].name for g in v.groups if obj.vertex_groups[g.group].name.startswith("PART_")]
        if len(groups)!=1: raise RuntimeError("Lost part identity")
        v.co.x -= int(groups[0].split("_")[1])*.35
    obj.data.update();bpy.context.view_layer.update()

high=assembly(True);print("high ready",flush=True);low=assembly(False);print("low ready",flush=True)
triangulate(low)
while low.data.uv_layers: low.data.uv_layers.remove(low.data.uv_layers[0])
low.data.materials.clear();target=mat("Baked fixture",(.5,.5,.5));low.data.materials.append(target)
for p in low.data.polygons:p.material_index=0

from agentmesh.chartmesh import mesh_charts,raster_charts
import numpy as np
from agentmesh.core import select
from agentmesh.uvquality import quality, seam_unwrap
results={}
for method in ["smart66","smart89","seams"]:
    if "UV0" in low.data.uv_layers:low.data.uv_layers.remove(low.data.uv_layers["UV0"])
    if method=="seams":seam_unwrap(low,"UV0",{f"PART_{i}":"box" if i<2 else "cylinder" for i in range(7)},margin=.015)
    else:uv_unique(low,"UV0",angle=int(method[5:]),margin=.015 if method=="smart89" else .025)
    arr=mesh_charts(low,"UV0")
    results[method]=quality(*arr,512)
    np.savez_compressed(out/(method+".npz"),uv=arr[0],chart=arr[1],vertices=arr[2],positions=arr[3])
    print(method,results[method],flush=True)
    if method=="seams":
        uv_unique(low,"UV1",margin=.035)
        low.data.uv_layers.active=low.data.uv_layers["UV0"]
        low.data.uv_layers["UV0"].active_render=True
        bpy.ops.wm.save_as_mainfile(filepath=str(out/"candidate.blend"))
(out/"quality.json").write_text(json.dumps(results,indent=2))
