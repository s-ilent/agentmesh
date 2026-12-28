"""Render calibrated binary silhouettes from a disposable Blender session.

Load a .blend before invoking this script. Scene changes are not saved.
Each named group renders alone, with optional explicit occluders in black.
The manifest stores camera conventions and image dimensions.
"""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh.reference_camera import create

def render(spec,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    cameras=spec["cameras"];groups=spec["groups"]
    if not cameras or not groups or len(cameras)*len(groups)>128:raise ValueError("Invalid view/group budget")
    scene=bpy.context.scene
    objects={o.name:o for o in scene.objects if o.type=="MESH"}
    if any(o.type not in ("MESH","EMPTY","LIGHT","CAMERA") and not o.hide_render for o in scene.objects):raise ValueError("Unsupported visible nonmesh object")
    if any(o.instance_type!="NONE" for o in scene.objects):raise ValueError("Explicitly realize scene instances before mask review")
    # Use a fresh review scene with evaluated mesh copies to avoid hidden
    # source collections, material slot overrides and source lighting.
    review=bpy.data.scenes.new("AgentMesh mask review")
    old=bpy.context.window.scene
    copies={};deps=bpy.context.evaluated_depsgraph_get()
    def emission(name,c):
        m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes;n.clear()
        e=n.new("ShaderNodeEmission");e.inputs["Color"].default_value=(c,c,c,1)
        o=n.new("ShaderNodeOutputMaterial");m.node_tree.links.new(e.outputs[0],o.inputs["Surface"]);return m
    white=emission("Mask foreground",1);black=emission("Mask occluder",0)
    required=set()
    for name,g in groups.items():
        fg=g["objects"];oc=g.get("occluders",[])
        if not fg or set(fg)&set(oc) or not set(fg+oc)<=set(objects):raise ValueError("Invalid explicit mask object selection: "+name)
        required.update(fg+oc)
    for name in sorted(required):
        e=objects[name].evaluated_get(deps);mesh=bpy.data.meshes.new_from_object(e,depsgraph=deps)
        if not len(mesh.polygons):raise ValueError("Empty evaluated mesh")
        mesh.materials.clear();mesh.materials.append(white)
        for p in mesh.polygons:p.material_index=0
        o=bpy.data.objects.new("Review "+name,mesh);review.collection.objects.link(o);o.matrix_world=e.matrix_world.copy();copies[name]=o
    bpy.context.window.scene=review
    review.render.engine="CYCLES";review.cycles.device="CPU";review.cycles.samples=64;review.cycles.use_denoising=False;review.cycles.max_bounces=0
    review.render.film_transparent=False;review.world=bpy.data.worlds.new("Black mask world")
    review.world.use_nodes=True;review.world.node_tree.nodes["Background"].inputs["Strength"].default_value=0
    review.view_settings.view_transform="Standard";review.view_settings.look="None";review.view_settings.exposure=0;review.view_settings.gamma=1
    review.render.image_settings.file_format="PNG";review.render.image_settings.color_mode="BW";review.render.image_settings.color_depth="8"
    records=[]
    try:
        for vi,(key,c) in enumerate(cameras.items()):
            w,h=c["image_size"]
            if type(w) is not int or type(h) is not int or not 16<=w<=4096 or not 16<=h<=4096:raise ValueError("Invalid image size")
            cam=create(c,name="Mask camera",scene=review)
            cam.data.clip_start=float(spec.get("clip_start_m",.0001));cam.data.clip_end=float(spec.get("clip_end_m",1000))
            if not 0<cam.data.clip_start<cam.data.clip_end:raise ValueError("Invalid clip range")
            for gi,(name,g) in enumerate(groups.items()):
                fg=set(g["objects"]);oc=set(g.get("occluders",[]))
                for k,o in copies.items():
                    o.hide_render=k not in fg|oc;o.data.materials[0]=black if k in oc else white
                path=out/f"view-{vi:03d}-group-{gi:03d}.png";review.render.filepath=str(path)
                bpy.ops.render.render(write_still=True)
                records.append(dict(view=key,group=name,file=path.name,image_size=[w,h]))
            bpy.data.objects.remove(cam,do_unlink=True)
    finally:bpy.context.window.scene=old
    result=dict(cameras=cameras,groups=groups,images=records,mask_threshold=188,
                geometry_only=True,transparent_materials_ignored=True)
    (out/"masks.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result
if __name__=="__main__":
    a=sys.argv[sys.argv.index("--")+1:]
    render(json.loads(Path(a[0]).read_text()),a[1])
