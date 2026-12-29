"""Blender 4.5 geometric ambient occlusion for opaque, rigid part groups.

AO rays see assembled high-poly neighbours, but only the matched donor
projects onto the receiver. No lighting, transparent objects or room mesh.
"""
from contextlib import contextmanager
from pathlib import Path
import math
import bpy
import numpy as np
from .core import select
from .assembly import part_offsets, assembled_positions

_RAYS = ("visible_diffuse", "visible_glossy", "visible_shadow",
         "visible_transmission", "visible_volume_scatter")

def _settings(distance_m, samples):
    if not math.isfinite(distance_m) or distance_m <= 0 or type(samples) is not int or not 1 <= samples <= 1024:
        raise ValueError("Expected positive AO distance in metres and 1..1024 samples")

def _groups(names, groups):
    names=list(names)
    if not groups or any(not isinstance(g,(tuple,list)) or not g for g in groups):
        raise ValueError("Expected nonempty rigid AO groups")
    flat=[n for g in groups for n in g]
    if len(flat)!=len(names) or set(flat)!=set(names):
        raise ValueError("AO groups must partition all paired part IDs")
    return groups

@contextmanager
def _ao_material(high, low, distance_m, samples):
    """Temporarily override donor shading without touching source artwork."""
    _settings(distance_m,samples)
    originals={o:list(o.data.materials) for o in high}
    if any(not m or any(x is None for x in m) for m in originals.values()):
        raise ValueError("Donors require material slots")
    flags={o:{f:getattr(o,f) for f in _RAYS} for o in low}
    m=bpy.data.materials.new("AgentMesh temporary geometric AO")
    m.use_nodes=True
    t=m.node_tree;t.nodes.clear()
    ao=t.nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value=distance_m;ao.samples=samples;ao.only_local=False
    rgb=t.nodes.new("ShaderNodeCombineColor")
    rgb.inputs["Green"].default_value=rgb.inputs["Blue"].default_value=1.
    t.links.new(ao.outputs["AO"],rgb.inputs["Red"])
    emit=t.nodes.new("ShaderNodeEmission")
    t.links.new(rgb.outputs["Color"],emit.inputs["Color"])
    t.links.new(emit.outputs[0],t.nodes.new("ShaderNodeOutputMaterial").inputs["Surface"])
    try:
        for o,slots in originals.items():
            for i in range(len(slots)):o.data.materials[i]=m
        for o in low:
            for f in _RAYS:setattr(o,f,False)
        yield
    finally:
        for o,slots in originals.items():
            for i,x in enumerate(slots):o.data.materials[i]=x
        for o,row in flags.items():
            for f,value in row.items():setattr(o,f,value)
        bpy.data.materials.remove(m)

@contextmanager
def _visibility(allowed):
    """Temporarily exclude all unrelated geometry, preserve selection/visibility."""
    scene=bpy.context.scene
    meshes=[o for o in scene.objects if o.type in {"MESH","CURVE","SURFACE","META","FONT","VOLUME","CURVES"}]
    before={o:(o.hide_render,o.hide_get()) for o in meshes}
    selected=list(bpy.context.selected_objects);active=bpy.context.view_layer.objects.active
    try:
        for o in meshes:
            o.hide_render=o not in allowed
            if o.name in bpy.context.view_layer.objects:o.hide_set(o not in allowed)
        bpy.context.view_layer.update()
        yield
    finally:
        bpy.ops.object.select_all(action="DESELECT")
        for o,(render,hidden) in before.items():
            o.hide_render=render
            if o.name in bpy.context.view_layer.objects:o.hide_set(hidden)
        for o in selected:
            if o.name in bpy.context.view_layer.objects and not o.hide_get():o.select_set(True)
        bpy.context.view_layer.objects.active=active

def _validate_pairs(high,low,uv_name):
    objs=[*high,*low]
    if len(set(objs))!=len(objs) or any(o.type!="MESH" or o.modifiers for o in objs):
        raise ValueError("Expected distinct explicit mesh pairs")
    if any(o.name not in bpy.context.view_layer.objects for o in objs):
        raise ValueError("Pairs must belong to active view layer")
    if len({o.data for o in objs})!=len(objs):
        raise ValueError("Pairs require independent mesh data")
    if any(len(o.data.materials)!=1 or o.data.materials[0] is None or not o.data.materials[0].use_nodes or uv_name not in o.data.uv_layers for o in low):
        raise ValueError("Receivers need one node material and existing atlas UVs")
    if any(not o.data.materials or any(m is None for m in o.data.materials) for o in high):
        raise ValueError("Donors need valid material slots")
    if set(m for o in high for m in o.data.materials)&set(o.data.materials[0] for o in low):
        raise ValueError("Donor and receiver materials must be distinct")

def bake_grouped_ao(high,low,groups,path,*,size,distance_m,extrusion,ray,samples=64,uv_name="UV0"):
    """Direct assembled pairs, name->object mappings, shared nonoverlapping UV atlas.

    Save raw PNG red=AO, green/blue=projection hit, zero margin. Caller
    validates coverage and pads it. Exclude glass, isolate movable groups.
    """
    _settings(distance_m,samples)
    if set(high)!=set(low):raise ValueError("Expected identical pair IDs")
    _groups(high,groups);_validate_pairs(high.values(),low.values(),uv_name)
    if type(size) is not int or size<16 or not math.isfinite(extrusion+ray) or extrusion<0 or ray<=0:
        raise ValueError("Invalid bake settings")
    sc=bpy.context.scene
    prior=(sc.render.engine,sc.cycles.device,sc.cycles.samples)
    im=bpy.data.images.new("AgentMesh AO raw",size,size,alpha=True)
    im.colorspace_settings.name="Non-Color";im.generated_color=(0,0,0,0)
    try:
        sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=1
        first=True
        with _ao_material(high.values(),low.values(),distance_m,samples):
            for group in groups:
                for n in group:
                    h,l=high[n],low[n]
                    tree=l.data.materials[0].node_tree;active=tree.nodes.active
                    node=tree.nodes.new("ShaderNodeTexImage");node.image=im;tree.nodes.active=node
                    uv=l.data.uv_layers.active_index
                    try:
                        l.data.uv_layers.active=l.data.uv_layers[uv_name]
                        with _visibility([*(high[k] for k in group),l]):
                            select(l,[h])
                            result=bpy.ops.object.bake(type="EMIT",use_selected_to_active=True,
                                cage_extrusion=extrusion,max_ray_distance=ray,margin=0,use_clear=first,uv_layer=uv_name)
                            if result!={"FINISHED"}:raise RuntimeError("AO bake did not finish")
                            first=False
                    finally:
                        tree.nodes.remove(node);tree.nodes.active=active;l.data.uv_layers.active_index=uv
        im.filepath_raw=str(Path(path).resolve());im.file_format="PNG";im.save()
        a=np.empty(size*size*4,np.float32);im.pixels.foreach_get(a)
        return a.reshape(size,size,4)[::-1].copy()
    finally:
        sc.cycles.samples=prior[2];sc.cycles.device=prior[1];sc.render.engine=prior[0]
        bpy.data.images.remove(im)

@contextmanager
def exploded_neighbours(high,low,names,translations,groups,distance_m):
    """Linked ray-only meshes restore neighbours in each isolated cell.
    Preserve exact HP/LP coordinates, normals, UVs and material projection.
    """
    _groups(names,groups)
    if not high.matrix_world.is_identity or not low.matrix_world.is_identity:
        raise ValueError("Exploded pair requires identity transforms")
    me=high.data;me.calc_loop_triangles()
    p=np.array([tuple(v.co) for v in me.vertices],dtype=np.float64)
    f=np.array([tuple(t.vertices) for t in me.loop_triangles],dtype=np.int32)
    offsets=part_offsets(high,translations)
    assembled=assembled_positions(p,f,offsets)
    delta={n:np.asarray(translations[f"PART_{i}"]) for i,n in enumerate(names)}
    if len({tuple(v) for v in delta.values()})!=len(names):
        raise ValueError("Distinct projection translations required")
    records={}
    for n in names:
        ids=np.flatnonzero(np.all(offsets==delta[n],axis=1))
        lookup=np.full(len(p),-1,np.int32);lookup[ids]=np.arange(len(ids))
        faces=lookup[f];faces=faces[np.all(faces>=0,axis=1)]
        if not len(faces):raise ValueError("Empty donor part: "+n)
        records[n]=(assembled[ids],faces)
    cells=[]
    for group in groups:
        pts=np.concatenate([records[n][0] for n in group])
        for n in group:cells.append((n,pts.min(0)-delta[n],pts.max(0)-delta[n]))
    for i,(n,lo,hi) in enumerate(cells):
        for m,a,b in cells[:i]:
            if np.linalg.norm(np.maximum(0,np.maximum(lo-b,a-hi)))<=distance_m:
                raise ValueError(f"AO distance crosses projection cells {n} and {m}")
    meshes={};copies=[]
    try:
        for group in groups:
            if len(group)==1:continue
            for n in group:
                verts,tris=records[n];mesh=bpy.data.meshes.new("AO neighbour "+n);meshes[n]=mesh
                mesh.from_pydata(verts.tolist(),[],tris.tolist());mesh.update()
            for n in group:
                for m in group:
                    if n==m:continue
                    o=bpy.data.objects.new(f"AO {n} <- {m}",meshes[m])
                    bpy.context.scene.collection.objects.link(o);copies.append(o);o.location=-delta[n]
        with _visibility([high,low,*copies]):
            yield len(copies)
    finally:
        for o in copies:bpy.data.objects.remove(o,do_unlink=True)
        for mesh in meshes.values():bpy.data.meshes.remove(mesh)

def bake_exploded_ao(low,high,path,*,names,translations,groups,distance_m,samples,size,extrusion,ray,uv_name="UV0",use_cage=False):
    """Raw AO for existing exploded atlas; matched projection stays intact."""
    _validate_pairs([high],[low],uv_name);_settings(distance_m,samples)
    from .atlas_pipeline import _raw
    with exploded_neighbours(high,low,names,translations,groups,distance_m) as count:
        with _ao_material([high],[low],distance_m,samples):
            a=_raw(low,high,"EMIT",path,uv_name,size,extrusion,ray,use_cage=use_cage)
    return a,{"groups":groups,"distance_m":distance_m,"samples":samples,"ray_only_instances":count}

def connect_packed_occlusion(tree,red_socket):
    """Connect existing linear ORM red to the Blender glTF exporter."""
    group=bpy.data.node_groups.get("glTF Material Output")
    if group is None:
        group=bpy.data.node_groups.new("glTF Material Output","ShaderNodeTree")
        group.interface.new_socket(name="Occlusion",in_out="INPUT",socket_type="NodeSocketFloat")
        group.nodes.new("NodeGroupInput");group.nodes.new("NodeGroupOutput")
    node=tree.nodes.new("ShaderNodeGroup");node.node_tree=group
    if not node.inputs.get("Occlusion"):raise ValueError("Invalid glTF Material Output group")
    tree.links.new(red_socket,node.inputs["Occlusion"])
    return node

def persist_generated_image(image):
    """Explicitly persist edited generated pixels before saving a review scene."""
    image.update();image.pack()
    if not image.packed_file:raise RuntimeError("Image packing failed: "+image.name)
    return image
