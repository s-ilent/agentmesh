"""Headless procedural material + linked-channel qualification."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys, json, math, hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy, numpy as np
from mathutils import Vector
from agentmesh import materials as m
from agentmesh.core import mat, select, bake_image
out=Path(sys.argv[sys.argv.index("--")+1]).resolve();out.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action="SELECT");bpy.ops.object.delete(use_global=False)
sc=bpy.context.scene;sc.render.threads_mode="FIXED";sc.render.threads=4
def plane(name,material,x,z):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata([(-.02,-.015,0),(.02,-.015,0),(.02,.015,0),(-.02,.015,0)],[],[(0,1,2,3)])
    mesh.update();obj=bpy.data.objects.new(name,mesh);sc.collection.objects.link(obj);obj.location=(x,0,z)
    uv=mesh.uv_layers.new(name="Surface")
    for i,xy in enumerate(((.0625,.0625),(.9375,.0625),(.9375,.9375),(.0625,.9375))):uv.data[i].uv=xy
    other=mesh.uv_layers.new(name="Other")
    for i,xy in enumerate(((0,0),(1,0),(1,1),(0,1))):other.data[i].uv=xy
    mesh.uv_layers.active=other
    mesh.materials.append(material)
    return obj
def pixels(img):
    a=np.empty(img.size[0]*img.size[1]*4,np.float32);img.pixels.foreach_get(a)
    return a.reshape(img.size[1],img.size[0],4)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
report={"fixture":"40 x 30 mm swatches, stable local metre coordinates","recipes":{}}
reviews=[]
for i,recipe in enumerate(m.RECIPES):
    donor=m.material(recipe,recipe)
    high=plane("Donor_"+recipe,donor,(i-1.5)*.049,.00015)
    target=mat("Baked_"+recipe,(.5,.5,.5));low=plane("Runtime_"+recipe,target,(i-1.5)*.049,0)
    p=target.node_tree.nodes.get("Principled BSDF")
    if recipe=="abs":
        image=bpy.data.images.new("Supplied graphic fixture",width=32,height=32,alpha=True)
        a=np.zeros((32,32,4),np.float32);a[10:22,10:22,:]=(.82,.12,.04,1)
        image.pixels.foreach_set(a.ravel());image.update()
        m.add_surface_graphic(donor,image,"Surface")
    r={}
    for channel in ("Base Color","Roughness","Metallic"):
        f=out/(recipe+"_"+channel.replace(" ","_")+".png")
        img=m.bake_channel(low,high,channel,f,uv_name="Surface",size=128,margin=3)
        arr=pixels(img)[12:116,12:116,:3]
        assert np.isfinite(arr).all()
        stats=dict(min=float(arr.min()),max=float(arr.max()),mean=float(arr.mean()),std=float(arr[:,:,0].std()),sha256=sha(f))
        if channel=="Roughness":
            lo,hi=m.RECIPES[recipe]["roughness"]
            assert stats["min"]>=lo-.01 and stats["max"]<=hi+.01 and stats["std"]>.005,stats
        if channel=="Metallic":
            assert abs(stats["mean"]-m.RECIPES[recipe]["metallic"])<.01,stats
        if channel=="Base Color" and recipe=="abs":
            a=pixels(img); red=a[55:72,55:72,0].mean();outside=a[15:25,15:25,0].mean()
            stats["graphic_center_red"]=float(red);stats["background_red"]=float(outside)
            assert red>outside+.2,stats
        if recipe=="abs" and channel=="Roughness": baseline_roughness=pixels(img).copy()
        r[channel]=stats
        assert high.data.materials[0]==donor and low.data.uv_layers.active.name=="Other"
        assert donor.node_tree.nodes.get("Output").inputs["Surface"].links[0].from_node.type=="BSDF_PRINCIPLED"
        tex=target.node_tree.nodes.new("ShaderNodeTexImage");tex.image=img
        uv=target.node_tree.nodes.new("ShaderNodeUVMap");uv.uv_map="Surface"
        target.node_tree.links.new(uv.outputs["UV"],tex.inputs["Vector"])
        target.node_tree.links.new(tex.outputs["Color"],p.inputs[channel])
    # normal bake on the designated UV layer; test whether linked bump is represented.
    low.data.uv_layers.active=low.data.uv_layers["Surface"]
    img,tex=bake_image(low,high,"NORMAL",out/(recipe+"_normal.png"),size=128,margin=3,extrusion=.001,ray=.002)
    arr=pixels(img)[12:116,12:116,:3]
    assert np.isfinite(arr).all()
    r["Normal"]={"xy_std":float(arr[:,:,:2].std()),"z_mean":float(arr[:,:,2].mean()),"sha256":sha(out/(recipe+"_normal.png"))}
    # record evidence, do not claim a flat bake contains bump
    r["Normal"]["xy_channel_std"]=[float(arr[:,:,j].std()) for j in (0,1)]
    r["Normal"]["microdetail_detected"]=max(r["Normal"]["xy_channel_std"])>.003
    uv=target.node_tree.nodes.new("ShaderNodeUVMap");uv.uv_map="Surface"
    target.node_tree.links.new(uv.outputs["UV"],tex.inputs["Vector"])
    n=target.node_tree.nodes.new("ShaderNodeNormalMap");n.uv_map="Surface"
    target.node_tree.links.new(tex.outputs["Color"],n.inputs["Color"]);target.node_tree.links.new(n.outputs["Normal"],p.inputs["Normal"])
    high.hide_render=True;high.hide_set(True);reviews.append(low)
    report["recipes"][recipe]=r
    print("SWATCH",recipe,json.dumps(r),flush=True)
# repeat linked roughness bake; compare same bytes, do not require platform-wide determinism
high=bpy.data.objects["Donor_abs"];high.hide_set(False);high.hide_render=False
low=bpy.data.objects["Runtime_abs"]
repeat=out/"abs_roughness_repeat.png"
repeat_img=m.bake_channel(low,high,"Roughness",repeat,uv_name="Surface",size=128,margin=3)
delta=np.abs(pixels(repeat_img)-baseline_roughness)
report["repeat_interior_max_abs_error"]=float(delta[8:120,8:120].max())
report["repeat_full_image_max_abs_error"]=float(delta.max())
report["repeat_identical_png"]=sha(repeat)==report["recipes"]["abs"]["Roughness"]["sha256"]
assert report["repeat_interior_max_abs_error"]<=1/255+1e-6
high.hide_render=True;high.hide_set(True)
# Force late failure on invalid material after first valid slot: verifies transactional restore
high=bpy.data.objects["Donor_abs"];original=high.data.materials[0]
invalid=bpy.data.materials.new("Invalid");high.data.materials.append(invalid)
try:
    try:m.bake_channel(low,high,"Roughness",out/"invalid.png",uv_name="Surface",size=128)
    except ValueError:pass
    else:raise AssertionError("Invalid material accepted")
    assert high.data.materials[0]==original and high.data.materials[1]==invalid
finally:high.data.materials.pop(index=1);bpy.data.materials.remove(invalid)
report["failure_restores_slots"]=True
(out/"materials-qualification.json").write_text(json.dumps(report,indent=2))
# Direct review of baked swatches under angled area illumination, no source donor visible.
sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=24;sc.cycles.use_denoising=True
sc.view_settings.exposure=-3.0
sc.render.resolution_x=1000;sc.render.resolution_y=340;sc.render.resolution_percentage=100
sc.world.use_nodes=True;sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.18
cam=bpy.data.objects.new("Review camera",bpy.data.cameras.new("Review camera"));sc.collection.objects.link(cam)
cam.location=(0,-.14,.22);cam.rotation_euler=(-cam.location).to_track_quat("-Z","Y").to_euler()
cam.data.type="ORTHO";cam.data.ortho_scale=.22;sc.camera=cam
for name,loc,power,sx,sy in [("Key",(.025,-.04,.09),4,.16,.025),("Fill",(-.05,.04,.09),2,.12,.06)]:
    d=bpy.data.lights.new(name,"AREA");d.energy=power;d.shape="RECTANGLE";d.size=sx;d.size_y=sy
    o=bpy.data.objects.new(name,d);sc.collection.objects.link(o);o.location=loc;o.rotation_euler=(-o.location).to_track_quat("-Z","Y").to_euler()
sc.render.filepath=str(out/"preview.png");bpy.ops.render.render(write_still=True)
