"""Blender 4.5 APIs. All dimensions in metres; upstream path is explicit."""
import os, sys, math, json
from pathlib import Path
import bpy, bmesh
from mathutils import Vector

def upstream():
    p = Path(os.environ["AGENTMESH_PIPELINE_SRC"]).resolve()
    if not (p/"pipeline"/"build.py").is_file():
        raise RuntimeError("Expected pinned blender-asset-pipeline src directory")
    sys.path.insert(0, str(p))
    from pipeline import build, export
    return build, export

def select(active, others=()):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in (*others, active):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = active

def mat(name, color, rough=.5, metallic=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=rough
    p.inputs["Metallic"].default_value=metallic
    return m

def boolean(obj, cutter, op='DIFFERENCE'):
    select(obj)
    m=obj.modifiers.new("ExactBoolean","BOOLEAN")
    m.operation=op; m.solver='EXACT'; m.object=cutter
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return obj

def triangulate(obj):
    select(obj)
    m=obj.modifiers.new("Triangulate", "TRIANGULATE")
    m.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=m.name)
    return obj

def diagnostics(obj):
    bm=bmesh.new();bm.from_mesh(obj.data)
    r=dict(vertices=len(bm.verts),edges=len(bm.edges),faces=len(bm.faces),
           nonmanifold_edges=sum(not e.is_manifold for e in bm.edges),
           degenerate_faces=sum(f.calc_area()<1e-14 for f in bm.faces),
           volume_m3=bm.calc_volume(signed=True),
           triangles=sum(len(f.verts)-2 for f in bm.faces),
           dimensions_m=list(obj.dimensions))
    bm.free();return r

def uv_unique(obj,name,angle=66,margin=.025):
    """Conservative unique charts; no deduplication, no post-bake rotation."""
    build,_=upstream()
    layer=obj.data.uv_layers.new(name=name)
    obj.data.uv_layers.active=layer
    build.uv_unwrap(obj,angle=angle,margin=margin)
    return obj.data.uv_layers[name]

def uv_triangles(obj, layer):
    mesh=obj.data;mesh.calc_loop_triangles()
    uv=mesh.uv_layers[layer].data
    return [[[float(a) for a in uv[i].uv] for i in t.loops] for t in mesh.loop_triangles]

def lod(obj, ratio, name):
    if not 0 < ratio <= 1: raise ValueError("LOD ratio must be in (0,1]")
    cp=obj.copy();cp.data=obj.data.copy();cp.name=name
    bpy.context.collection.objects.link(cp);select(cp)
    m=cp.modifiers.new("Decimate candidate","DECIMATE");m.ratio=ratio
    bpy.ops.object.modifier_apply(modifier=m.name)
    return cp

def export_glb(objs,path):
    select(objs[0],objs[1:])
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_apply=True,export_yup=True,export_tangents=True)
    return str(path)

def bake_image(low,high,kind,path,size=512,margin=8,extrusion=.004,ray=.008):
    """Selected-to-active CPU bake, one explicit target material.
    DIFFUSE is colour-only; NORMAL is tangent space; EMIT caller supplies emission.
    """
    scene=bpy.context.scene
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=4
    image=bpy.data.images.new(Path(path).stem,width=size,height=size,alpha=True)
    image.generated_color=(0,0,0,0)
    if kind in ("NORMAL","EMIT"): image.colorspace_settings.name="Non-Color"
    if len(low.data.materials)!=1: raise ValueError("One target material required")
    nodes=low.data.materials[0].node_tree.nodes
    tex=nodes.new("ShaderNodeTexImage");tex.image=image;nodes.active=tex
    select(low,[high])
    kw=dict(type=kind,use_selected_to_active=True, cage_extrusion=extrusion,
            max_ray_distance=ray, margin=margin, use_clear=True)
    if kind=="DIFFUSE": kw["pass_filter"]={'COLOR'}
    if kind=="NORMAL": kw["normal_space"]="TANGENT"
    bpy.ops.object.bake(**kw)
    image.filepath_raw=str(path);image.file_format="PNG";image.save()
    return image,tex

def emission_override(obj, channel):
    """Create temporary emission materials from constant Principled values."""
    old=list(obj.data.materials)
    for i,m in enumerate(old):
        p=m.node_tree.nodes.get("Principled BSDF")
        val=1.0 if channel=="coverage" else p.inputs[channel].default_value
        rgba=(val,val,val,1) if isinstance(val,(int,float)) else tuple(val)
        new=bpy.data.materials.new("Bake_"+channel+"_"+str(i));new.use_nodes=True
        tree=new.node_tree;tree.nodes.clear()
        n=tree.nodes.new("ShaderNodeEmission");n.inputs[0].default_value=rgba
        out=tree.nodes.new("ShaderNodeOutputMaterial");tree.links.new(n.outputs[0],out.inputs["Surface"])
        obj.data.materials[i]=new
    return old

def restore_materials(obj, old):
    for i,m in enumerate(old): obj.data.materials[i]=m

def pixel_coverage(image, triangles):
    """Pixel-centre raster mask vs actual white selected-to-active emission bake."""
    import numpy as np
    w,h=image.size[:]; mask=np.zeros((h,w),bool)
    for tri in triangles:
        a,b,c=np.asarray(tri,float)*[w,h]
        x0=max(0,int(np.floor(min(a[0],b[0],c[0]))));x1=min(w,int(np.ceil(max(a[0],b[0],c[0]))))
        y0=max(0,int(np.floor(min(a[1],b[1],c[1]))));y1=min(h,int(np.ceil(max(a[1],b[1],c[1]))))
        if x1<=x0 or y1<=y0: continue
        x,y=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5)
        def edge(p,q): return (q[0]-p[0])*(y-p[1])-(q[1]-p[1])*(x-p[0])
        e=[edge(a,b),edge(b,c),edge(c,a)]
        mask[y0:y1,x0:x1] |= ((e[0]>=0)&(e[1]>=0)&(e[2]>=0))|((e[0]<=0)&(e[1]<=0)&(e[2]<=0))
    arr=np.empty(w*h*4,np.float32);image.pixels.foreach_get(arr)
    covered=arr.reshape(h,w,4)[:,:,0]>.5
    count=int(mask.sum());hits=int((mask&covered).sum())
    return {"expected_pixel_centres":count,"projected_pixels":hits,"coverage":hits/max(1,count)}
