"""Disposable Blender session: capture the selected geometry and review render."""
import bpy,numpy as np,json
from pathlib import Path
from mathutils import Vector
from .mesh_inspect import evaluated
from .reference_camera import create

def selected(config):
    scene=bpy.context.scene
    if "objects" in config:
        names=config["objects"]
        if not names or len(set(names))!=len(names):raise ValueError("Expected unique object names")
        objects=[scene.objects.get(n) for n in names]
        if any(o is None or o.type!="MESH" for o in objects):raise ValueError("Unknown/nonmesh review object")
    else:objects=[o for o in scene.objects if o.type=="MESH" and not o.hide_render and o.visible_get()]
    if not objects:raise ValueError("No visible review meshes")
    return objects

def capture(config,path):
    p=[];f=[];offset=0
    for o in selected(config):
        v,t=evaluated(o);p.extend(v.tolist());f.extend((t+offset).tolist());offset+=len(v)
    Path(path).write_text(json.dumps(dict(schema=1,units="m",vertices=p,faces=f),separators=(",",":"),allow_nan=False))

def render(config,camera,path):
    objects=selected(config);deps=bpy.context.evaluated_depsgraph_get()
    scene=bpy.data.scenes.new("Photo review");old=bpy.context.window.scene
    points=[]
    for src in objects:
        e=src.evaluated_get(deps);mesh=bpy.data.meshes.new_from_object(e,depsgraph=deps)
        ob=bpy.data.objects.new(src.name,mesh);scene.collection.objects.link(ob);ob.matrix_world=e.matrix_world.copy()
        points.extend(tuple(e.matrix_world@v.co) for v in mesh.vertices)
    bpy.context.window.scene=scene
    try:
        cam=create(camera,scene=scene)
        p=np.asarray(points);center=Vector((p.min(0)+p.max(0))/2);diag=float(np.linalg.norm(np.ptp(p,axis=0)))
        if "render_frame" in config:
            frame=config["render_frame"];center=Vector(frame["center_m"]);diag=float(frame["diagonal_m"])
            if len(center)!=3 or not np.isfinite(list(center)+[diag]).all() or diag<=0:raise ValueError("Invalid locked lighting frame")
        cam.data.clip_start=max(diag*1e-4,1e-6);cam.data.clip_end=max(diag*20,(cam.location-center).length+diag*4)
        # Lighting is intentionally standardized, not fitted to the photo.
        for name,direction,energy,size in [("Key",(1,-2,3),450,1.2),("Fill",(-2,-1,1),180,1.5),("Rim",(1,2,2),250,1.)]:
            ld=bpy.data.lights.new(name,"AREA");ob=bpy.data.objects.new(name,ld);scene.collection.objects.link(ob)
            ob.location=center+Vector(direction).normalized()*diag*1.6
            ob.rotation_euler=(center-ob.location).to_track_quat("-Z","Y").to_euler()
            ld.energy=energy*diag**2;ld.size=size*diag
        world=bpy.data.worlds.new("Review world");world.use_nodes=True
        world.node_tree.nodes["Background"].inputs["Color"].default_value=(.12,.12,.12,1)
        world.node_tree.nodes["Background"].inputs["Strength"].default_value=.5;scene.world=world
        if config.get("clay",False):
            mat=bpy.data.materials.new("Neutral review clay");mat.diffuse_color=(.48,.48,.48,1)
            mat.use_nodes=True;bs=mat.node_tree.nodes.get("Principled BSDF")
            bs.inputs["Base Color"].default_value=(.48,.48,.48,1);bs.inputs["Roughness"].default_value=.55
            for ob in scene.objects:
                if ob.type=="MESH":
                    ob.data.materials.clear();ob.data.materials.append(mat)
                    for poly in ob.data.polygons:poly.material_index=0
        scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=24;scene.cycles.use_denoising=True
        scene.view_settings.view_transform="AgX";scene.render.film_transparent=False
        scene.render.image_settings.file_format="PNG";scene.render.image_settings.color_mode="RGB"
        scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
    finally:bpy.context.window.scene=old
