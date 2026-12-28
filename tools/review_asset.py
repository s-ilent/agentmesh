"""Render editable HIGH and baked runtime with identical orthographic framing.
Run with Blender in background mode; output stays in the local build folder.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json,math
from pathlib import Path
import bpy
from mathutils import Vector

def review(folder,role,view="iso",resolution=384,reference=None):
    folder=Path(folder).resolve()
    if role not in ("high","runtime"):raise ValueError("Expected high or runtime")
    receipt=json.loads((folder/"construction.json").read_text())
    lo,hi=map(Vector,receipt["bounds_m"])
    center=(lo+hi)/2;diag=(hi-lo).length
    if not diag>0:raise ValueError("Invalid assembly bounds")
    scene=bpy.context.scene
    for o in scene.objects:
        if o.type=="MESH":
            visible=(role=="runtime" and o.name=="LP") or (role=="high" and o.name.startswith("HIGH."))
            o.hide_render=not visible
    for c in bpy.data.collections:
        if c.name in ("HIGH","LOW"):
            c.hide_render=not(role=="high" and c.name=="HIGH")
            c.hide_viewport=c.hide_render
    for o in list(scene.objects):
        if o.type in ("CAMERA","LIGHT"):bpy.data.objects.remove(o,do_unlink=True)
    if reference is not None:
        from agentmesh.reference_camera import create
        cam=create(reference,name="Calibrated review",scene=scene)
        camdata=cam.data
        camdata.clip_start=max(diag*.0001,1e-6);camdata.clip_end=max(diag*20,(cam.location-center).length+diag*5)
    else:
        direction=Vector({"iso":(1,-1.5,1.3),"front":(0,-1,0),"top":(0,0,1)}[view]).normalized()
        camdata=bpy.data.cameras.new("Review");cam=bpy.data.objects.new("Review",camdata);scene.collection.objects.link(cam)
        cam.location=center+direction*diag*2.5
        cam.rotation_euler=(-direction).to_track_quat("-Z","Y").to_euler()
        camdata.type="ORTHO";camdata.ortho_scale=diag*1.08;camdata.clip_end=diag*20;camdata.clip_start=max(diag*.0001,1e-6)
    scene.camera=cam
    for name,direction,power,size in [
        ("Key",(1,-2,3),450,1.2),("Fill",(-2,-1,1),220,1.5),("Rim",(1,2,2),300,1.0)]:
        ld=bpy.data.lights.new(name,"AREA");ob=bpy.data.objects.new(name,ld);scene.collection.objects.link(ob)
        ob.location=center+Vector(direction).normalized()*diag*1.5
        ob.rotation_euler=(center-ob.location).to_track_quat("-Z","Y").to_euler()
        ld.energy=power*diag**2;ld.shape="DISK";ld.size=size*diag
    world=bpy.data.worlds.new("Review world");world.use_nodes=True
    world.node_tree.nodes["Background"].inputs["Color"].default_value=(.18,.18,.18,1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value=.5
    scene.world=world;scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=16
    scene.cycles.use_denoising=True
    if reference is None:
        scene.render.resolution_x=scene.render.resolution_y=resolution
        scene.render.pixel_aspect_x=scene.render.pixel_aspect_y=1.
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.film_transparent=False
    scene.view_settings.view_transform="AgX"
    dest=folder/"review";dest.mkdir(exist_ok=True)
    scene.render.filepath=str(dest/(role+"-"+view+".png"))
    bpy.ops.render.render(write_still=True)

if __name__=="__main__":
    a=sys.argv[sys.argv.index("--")+1:]
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    if len(a)>3 and a[2]=="reference":
        report=json.loads(Path(a[3]).read_text());key=a[4]
        index=list(report["cameras"]).index(key)
        review(a[0],a[1],f"reference-{index:03d}",reference=report["cameras"][key])
    else:review(a[0],a[1],a[2] if len(a)>2 else "iso",int(a[3]) if len(a)>3 else 384)
