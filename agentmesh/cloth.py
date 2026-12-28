"""Isolated native Blender cloth drape candidate for static modelling.

Uses Blender's CPU cloth/collision solver, explicit pins and finite frames.
No production rig, garment sewing, continuous collision or self-intersection
certification. Source objects and active scene are restored on all paths.
"""
import bpy,numpy as np
from mathutils import Vector
from .mesh_inspect import evaluated,overlaps
from .correspondence import _mesh

def drape(garment,colliders,*,pins=(),frames=24,quality=5,collision_distance_m=.003,max_move_m=.5,max_strain=.25,self_collision=True):
    if garment.type!="MESH" or garment.mode!="OBJECT" or garment.modifiers or garment.data.shape_keys or garment.data.has_custom_normals:
        raise ValueError("Expected explicit static garment mesh without custom normals")
    colliders=list(colliders)
    if garment in colliders or any(o.type!="MESH" or o.modifiers or o.data.shape_keys or o.mode!="OBJECT" for o in colliders):
        raise ValueError("Expected explicit static collision meshes")
    if type(frames) is not int or not 2<=frames<=240 or type(quality) is not int or not 1<=quality<=20:
        raise ValueError("Invalid cloth time budget")
    if not np.isfinite(collision_distance_m+max_move_m+max_strain) or min(collision_distance_m,max_move_m)<=0 or max_strain<0:
        raise ValueError("Invalid cloth tolerances")
    fixed=sorted(set(pins))
    if any(not isinstance(i,(int,np.integer)) or not 0<=i<len(garment.data.vertices) for i in fixed):raise ValueError("Invalid cloth pin")
    original_scene=bpy.context.window.scene
    src,faces=evaluated(garment);_mesh(src,faces)
    collision_arrays=[evaluated(o) for o in colliders]
    scene=bpy.data.scenes.new("AM temporary cloth")
    created=[];meshes=[];out=None
    def copy_world(obj):
        q=obj.copy();q.data=obj.data.copy();q.animation_data_clear();meshes.append(q.data);created.append(q)
        scene.collection.objects.link(q);q.parent=None;q.matrix_world=obj.matrix_world.copy()
        q.hide_viewport=False;q.hide_render=False
        return q
    try:
        bpy.context.window.scene=scene
        scene.frame_start=1;scene.frame_end=frames
        scene.render.fps=24;scene.render.fps_base=1.
        q=copy_world(garment)
        for o in colliders:
            c=copy_world(o);c.modifiers.new("AM body collision","COLLISION")
            c.collision.thickness_outer=collision_distance_m
        g=q.vertex_groups.new(name="AM cloth pins")
        if fixed:g.add(fixed,1.,"REPLACE")
        cloth=q.modifiers.new("AM drape","CLOTH")
        cloth.settings.quality=quality
        cloth.settings.vertex_group_mass=g.name
        cloth.collision_settings.use_collision=bool(colliders)
        cloth.collision_settings.distance_min=collision_distance_m
        cloth.collision_settings.use_self_collision=bool(self_collision)
        cloth.collision_settings.self_distance_min=collision_distance_m
        cloth.point_cache.frame_start=1;cloth.point_cache.frame_end=frames
        for frame in range(1,frames+1):
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            e=q.evaluated_get(bpy.context.evaluated_depsgraph_get())
            m=e.to_mesh()
            try:final=np.array([tuple(e.matrix_world@v.co) for v in m.vertices],float)
            finally:e.to_mesh_clear()
        if final.shape!=src.shape or not np.isfinite(final).all():raise ValueError("Cloth changed vertex correspondence")
        move=np.linalg.norm(final-src,axis=1)
        if move.max()>max_move_m:raise ValueError("Drape exceeds movement budget")
        pin_error=float(move[fixed].max()) if fixed else 0.
        if pin_error>1e-5:raise ValueError("Drape moved pinned vertices")
        edges=np.unique(np.sort(np.concatenate([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]]),axis=1),axis=0)
        old=np.linalg.norm(src[edges[:,0]]-src[edges[:,1]],axis=1)
        new=np.linalg.norm(final[edges[:,0]]-final[edges[:,1]],axis=1)
        strain=float(abs(new/old-1).max())
        if strain>max_strain:raise ValueError("Drape exceeds strain budget")
        _mesh(final,faces)
        pairs=sum(overlaps(final,faces,p,f)["pair_count"] for p,f in collision_arrays)
        if pairs:raise ValueError("Drape intersects collider surface")
        # Preserve original topology, UVs, vertex groups and assignments.
        bpy.context.window.scene=original_scene
        out=garment.copy();out.data=garment.data.copy()
        original_scene.collection.objects.link(out);out.name=garment.name+".drape"
        out.parent=None;out.matrix_world=garment.matrix_world.copy()
        inv=out.matrix_world.inverted()
        for v,x in zip(out.data.vertices,final):v.co=inv@Vector(x)
        out.data.update()
        return out,dict(status="drape_candidate",frames=frames,quality=quality,pinned_vertices=len(fixed),
             max_pin_error_m=pin_error,max_movement_m=float(move.max()),max_edge_strain=strain,
             final_collider_intersection_pairs=pairs,self_collision_enabled=bool(self_collision),
             self_intersection_certified=False,source_unchanged=True)
    except Exception:
        if out is not None:
            me=out.data;bpy.data.objects.remove(out,do_unlink=True)
            if me.users==0:bpy.data.meshes.remove(me)
        raise
    finally:
        bpy.context.window.scene=original_scene
        for o in created:bpy.data.objects.remove(o,do_unlink=True)
        bpy.data.scenes.remove(scene)
        for m in meshes:
            if m.users==0:bpy.data.meshes.remove(m)
