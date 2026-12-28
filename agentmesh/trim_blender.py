"""Explicit trim UV assignment in object-local metres."""
import numpy as np
from .trim import planar_uv

def assign(obj,face_ids,band,origin,u,v,*,layer_name="TrimUV",phase=0.):
    if obj.type!="MESH" or obj.mode!="OBJECT":raise ValueError("Expected object-mode mesh")
    m=obj.data;ids=list(face_ids)
    if not ids or len(set(ids))!=len(ids) or any(type(i) is not int or not 0<=i<len(m.polygons) for i in ids):raise ValueError("Invalid face selection")
    n=np.cross(u,v);records=[]
    for i in ids:
        f=m.polygons[i]
        if np.dot(n,f.normal)<.999:raise ValueError("Trim frame does not match face normal")
        li=list(f.loop_indices)
        p=[tuple(m.vertices[m.loops[j].vertex_index].co) for j in li]
        records.append((li,planar_uv(p,band,origin,u,v,phase=phase)))
    layer=m.uv_layers.get(layer_name) or m.uv_layers.new(name=layer_name)
    for ids,uv in records:
        for j,x in zip(ids,uv):layer.data[j].uv=tuple(x)
    return layer

def material(name,folder,*,layer_name="TrimUV",metadata="trim.json"):
    """Shared opaque trim material with repeating U and explicit UV layer.
    Requires composed albedo, optional normal and packed metallic-roughness.
    V padding mitigates bleeding, but the smallest mips still mix bands.
    """
    import bpy,json
    from pathlib import Path
    folder=Path(folder)
    spec=json.loads((folder/metadata).read_text())
    m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree
    bs=t.nodes.get("Principled BSDF")
    uv=t.nodes.new("ShaderNodeUVMap");uv.uv_map=layer_name
    def texture(key,space):
        im=bpy.data.images.load(str((folder/(key+".png")).resolve()),check_existing=False)
        if tuple(im.size)!=(spec["width"],spec["height"]):raise ValueError("Trim image dimensions differ")
        im.colorspace_settings.name=space;im.pack()
        tex=t.nodes.new("ShaderNodeTexImage");tex.image=im;tex.extension="REPEAT"
        t.links.new(uv.outputs["UV"],tex.inputs["Vector"])
        return tex
    try:
        color=texture("albedo","sRGB")
        t.links.new(color.outputs["Color"],bs.inputs["Base Color"])
        if (folder/"normal.png").exists():
            n=texture("normal","Non-Color");nm=t.nodes.new("ShaderNodeNormalMap");nm.uv_map=layer_name
            t.links.new(n.outputs["Color"],nm.inputs["Color"]);t.links.new(nm.outputs["Normal"],bs.inputs["Normal"])
        if (folder/"metallic_roughness.png").exists():
            mr=texture("metallic_roughness","Non-Color")
            sep=t.nodes.new("ShaderNodeSeparateColor")
            t.links.new(mr.outputs["Color"],sep.inputs["Color"])
            t.links.new(sep.outputs["Green"],bs.inputs["Roughness"])
            t.links.new(sep.outputs["Blue"],bs.inputs["Metallic"])
        m["agentmesh_shared_trim"]=metadata=="trim.json"
        return m
    except Exception:
        bpy.data.materials.remove(m)
        raise
