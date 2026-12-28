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
uv_unique(low,"UV0",margin=.025);print("uv0 ready",flush=True);uv_unique(low,"UV1",margin=.035);print("uv1 ready",flush=True)
low.data.uv_layers.active=low.data.uv_layers["UV0"];low.data.uv_layers["UV0"].active_render=True
tris0=uv_triangles(low,"UV0");tris1=uv_triangles(low,"UV1")
report={"fixture":"synthetic 180mm desktop control module","uv0":tris0,"uv1":tris1,"bakes":{}}
if "--atlas-stage" in sys.argv:
    from agentmesh.atlas_pipeline import stage
    size=int(os.environ.get("AGENTMESH_ATLAS_SIZE","512"))
    stage(low,high,out/"raw",size=size)
    # Preserve the exact exploded mesh for stage fingerprint verification.
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"stage.blend"))
    print("ATLAS_STAGE_COMPLETE",flush=True)
    raise SystemExit(0)
old=emission_override(high,"coverage")
print("coverage start",flush=True)
im,tex=bake_image(low,high,"EMIT",out/"coverage.png",margin=0)
report["coverage"]=pixel_coverage(im,tris0)
restore_materials(high,old)
target.node_tree.nodes.remove(tex)
im,tex=bake_image(low,high,"NORMAL",out/"normal.png")
normal=target.node_tree.nodes.new("ShaderNodeNormalMap")
target.node_tree.links.new(tex.outputs["Color"],normal.inputs["Color"])
bsdf=target.node_tree.nodes.get("Principled BSDF")
target.node_tree.links.new(normal.outputs["Normal"],bsdf.inputs["Normal"])
im,tex=bake_image(low,high,"DIFFUSE",out/"albedo.png")
target.node_tree.links.new(tex.outputs["Color"],bsdf.inputs["Base Color"])
for channel in ["Roughness","Metallic"]:
    old=emission_override(high,channel)
    im,tex=bake_image(low,high,"EMIT",out/(channel.lower()+".png"))
    restore_materials(high,old)
    target.node_tree.links.new(tex.outputs["Color"],bsdf.inputs[channel])
report["bakes"]={k:str(out/(k+".png")) for k in ("coverage","normal","albedo","roughness","metallic")}
unexplode(high);unexplode(low)
report["high"]=diagnostics(high);report["low"]=diagnostics(low)
high.hide_render=True;high.hide_set(True)
export_glb([low],out/"fixture.glb")
if os.environ.get("AGENTMESH_MESHOPT"):
    from agentmesh.blender_native import lod_mesh
    candidate,native_report=lod_mesh(low,.5,.0001,.0002,name="LP_LOD1_candidate")
    native_report["uv0"]=uv_triangles(candidate,"UV0")
    native_report["uv1"]=uv_triangles(candidate,"UV1")
    report["native_lod"]=native_report
else:
    candidate=lod(low,.5,"LP_LOD1_candidate")
report["lod_candidate"]=diagnostics(candidate);candidate.hide_render=True;candidate.hide_set(True)
(out/"blender_metrics.json").write_text(json.dumps(report,indent=2))
# CPU review render. Low mesh + baked textures only.
sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=24
sc.cycles.use_denoising=True
sc.world.use_nodes=True;sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.25
sc.view_settings.exposure=-1.3
sc.render.resolution_x=800;sc.render.resolution_y=600;sc.render.resolution_percentage=100
cam=bpy.data.objects.new("Camera",bpy.data.cameras.new("Camera"));sc.collection.objects.link(cam)
cam.location=(.29,-.34,.30);cam.rotation_euler=(Vector((0,0,.012))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.type="ORTHO";cam.data.ortho_scale=.29;sc.camera=cam
for name,pos,power,size in [("Key",(.1,-.15,.25),8,.18),("Fill",(-.18,-.04,.13),4,.18),("Rim",(.06,.18,.21),10,.14)]:
    d=bpy.data.lights.new(name,"AREA");d.energy=power;d.shape='DISK';d.size=size
    o=bpy.data.objects.new(name,d);sc.collection.objects.link(o);o.location=pos
    o.rotation_euler=(Vector((0,0,.015))-o.location).to_track_quat('-Z','Y').to_euler()
floor=build.box("Review floor",(2,2,.02),(0,0,-.012),mat=mat("Floor",(.12,.13,.14),.65))
sc.render.filepath=str(out/"preview.png")
bpy.ops.render.render(write_still=True)
