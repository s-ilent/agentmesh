"""Non-destructive local surface displacement on static Blender meshes."""
import bpy,numpy as np
from mathutils import Vector
from .surfacing import sculpt_displacement
from .mesh_inspect import evaluated,overlaps

def sculpt_copy(obj,strokes,*,pins=(),max_move_m=.03,min_normal_dot=.1,distance_model="euclidean",barriers=()):
    """World-space strokes, unchanged topology/UVs/groups/material slots.
    Does not support shape keys or custom normals; does not certify all
    self-intersections (adjacent triangle overlaps are not checked).
    """
    if obj.type!="MESH" or obj.mode!="OBJECT" or obj.modifiers or obj.data.shape_keys or obj.data.has_custom_normals or obj.matrix_world.to_3x3().determinant()<=0:
        raise ValueError("Expected static positively oriented mesh without custom normals")
    p,f=evaluated(obj)
    if distance_model=="edge_graph":
        from .surface_deform import brush
        q,report=brush(p,f,strokes,pins=pins,barriers=barriers,max_move_m=max_move_m,min_normal_dot=min_normal_dot)
    elif distance_model=="euclidean":
        if barriers:raise ValueError("Barriers require edge_graph distance")
        q,report=sculpt_displacement(p,f,strokes,pins=pins,max_move_m=max_move_m,min_normal_dot=min_normal_dot)
    else:raise ValueError("Unknown distance model")
    if overlaps(q,f)["pair_count"]:raise ValueError("Sculpt candidate has nonadjacent triangle intersections")
    out=obj.copy();out.data=obj.data.copy();bpy.context.collection.objects.link(out)
    out.parent=None;out.matrix_world=obj.matrix_world.copy();out.name=obj.name+".sculpt"
    inv=out.matrix_world.inverted()
    for v,x in zip(out.data.vertices,q):v.co=inv@Vector(x)
    out.data.update()
    report.update(nonadjacent_intersection_pairs=0,source_unchanged=True)
    return out,report
