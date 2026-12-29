"""Static rest-surface attribute correspondence using Blender's own geometry APIs.

Use explicit aligned source/receiver parts, not the nearest object in a scene.
The caller owns receiver geometry and rig parenting; this transfers only
relative shape displacements and normalized deform weights onto a copy.
"""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform


def coordinates(data):
    a = np.empty(len(data)*3, np.float32)
    data.foreach_get("co", a)
    return a.reshape(-1, 3).astype(np.float64)


def correspondence(source, receiver, max_distance):
    """Map each receiver vertex to one original donor triangle in world rest space.

    Native BVH nearest-point search and native barycentric transformation.
    The returned indices and weights are shared by all transferred attributes.
    """
    mesh = source.data
    mesh.calc_loop_triangles()
    xyz = [source.matrix_world @ v.co for v in mesh.vertices]
    triangles = [tuple(t.vertices) for t in mesh.loop_triangles]
    if not triangles or not len(receiver.data.vertices):
        raise ValueError("Empty donor or receiver")
    tree = BVHTree.FromPolygons(xyz, triangles, all_triangles=True)
    index = []
    weights = []
    distances = []
    axes = [Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))]
    for vertex in receiver.data.vertices:
        point = receiver.matrix_world @ vertex.co
        nearest, _, face, distance = tree.find_nearest(point)
        if nearest is None or distance > max_distance:
            raise ValueError(f"Receiver vertex {vertex.index} outside transfer distance: {distance}")
        tri = triangles[face]
        p, q, r = [xyz[i] for i in tri]
        if (q-p).cross(r-p).length_squared <= 1e-24:
            raise ValueError("Degenerate donor triangle")
        b = np.array(barycentric_transform(nearest,p,q,r,*axes),np.float64)
        if not np.isfinite(b).all() or b.min() < -1e-4 or abs(b.sum()-1)>1e-4:
            raise ValueError(f"Invalid barycentric weights: {b}")
        b = np.maximum(b,0)
        b /= b.sum()
        index.append(tri)
        weights.append(b)
        distances.append(distance)
    return np.asarray(index),np.asarray(weights),np.asarray(distances)


def transfer(source, receiver, *, max_distance, max_influences=None):
    """Transfer onto an existing independent rest mesh; mutate receiver only.

    Run with the rig in REST and all source shape values zero. Use distinct
    mesh datablocks, no receiver modifiers or shape keys, and aligned worlds.
    Existing non-deform receiver groups, material slots, UVs and geometry stay
    untouched. Source must have basis-relative unmasked shapes. No animation
    drivers or shape-key animation curves are copied.
    """
    if source.type != "MESH" or receiver.type != "MESH" or source==receiver or source.data==receiver.data:
        raise ValueError("Use separate source and receiver meshes")
    if receiver.data.shape_keys or receiver.modifiers:
        raise ValueError("Receiver must have no shape keys or modifiers")
    mods = list(source.modifiers)
    if len(mods)>1 or any(m.type!="ARMATURE" for m in mods):
        raise ValueError("Only a single armature modifier is supported")
    if mods and (not mods[0].object or mods[0].object.data.pose_position!="REST"):
        raise ValueError("Use the armature in rest position")
    keys = list(source.data.shape_keys.key_blocks) if source.data.shape_keys else []
    if keys and (not source.data.shape_keys.use_relative or any(k.relative_key!=keys[0] or k.vertex_group or abs(k.value)>1e-7 for k in keys[1:])):
        raise ValueError("Use unmasked Basis-relative shapes at zero")
    if max_distance <= 0 or (max_influences is not None and max_influences < 1):
        raise ValueError("Invalid distance or influence limit")
    indices,bary,dist = correspondence(source,receiver,max_distance)
    rest = coordinates(receiver.data.vertices)
    basis = coordinates(keys[0].data) if keys else coordinates(source.data.vertices)
    if keys and not np.allclose(basis,coordinates(source.data.vertices),atol=1e-7,rtol=0):
        raise ValueError("Source mesh does not represent its Basis")
    def sample(values):
        return np.einsum("ij,ijk->ik",bary,values[indices])
    result={"correspondence":{"rms_world":float(np.sqrt(np.mean(dist**2))),"p95_world":float(np.quantile(dist,.95)),"max_world":float(dist.max())},"shapes":[]}
    # Convert vector displacements between coordinate frames, not absolute
    # shape positions: this preserves the receiver's own neutral geometry.
    transform=np.asarray(receiver.matrix_world.inverted().to_3x3() @ source.matrix_world.to_3x3(),np.float64)
    if keys:
        receiver.shape_key_add(name=keys[0].name,from_mix=False)
        for key in keys[1:]:
            delta=sample(coordinates(key.data)-basis) @ transform.T
            target=receiver.shape_key_add(name=key.name,from_mix=False)
            target.data.foreach_set("co",(rest+delta).astype(np.float32).ravel())
            target.slider_min=key.slider_min
            target.slider_max=key.slider_max
            target.interpolation=key.interpolation
            target.value=0
            result["shapes"].append({"name":key.name,"moving_vertices":int(np.count_nonzero(np.linalg.norm(delta,axis=1)>1e-8)),"max_delta_local":float(np.linalg.norm(delta,axis=1).max())})
    if mods:
        rig=mods[0].object
        deform={b.name for b in rig.data.bones if b.use_deform}
        groups=[g for g in source.vertex_groups if g.name in deform]
        if not groups:raise ValueError("No source deform groups")
        lookup={g.index:i for i,g in enumerate(groups)}
        dense=np.zeros((len(source.data.vertices),len(groups)),np.float64)
        for v in source.data.vertices:
            for g in v.groups:
                if g.group in lookup:dense[v.index,lookup[g.group]]=g.weight
        if np.any(dense.sum(axis=1)<=1e-8):raise ValueError("Unweighted donor vertex")
        dense/=dense.sum(axis=1,keepdims=True)
        weights=sample(dense)
        lost=np.zeros(len(weights))
        if max_influences is not None and max_influences<len(groups):
            order=np.argsort(-weights,axis=1,kind="stable")
            rows=np.arange(len(weights))[:,None]
            discard=order[:,max_influences:]
            lost=weights[rows,discard].sum(axis=1)
            weights[rows,discard]=0
        weights[weights<1e-8]=0
        total=weights.sum(axis=1)
        if np.any(total<=1e-8):raise ValueError("Unweighted receiver vertex")
        weights/=total[:,None]
        for g in list(receiver.vertex_groups):
            if g.name in deform:receiver.vertex_groups.remove(g)
        for i,group in enumerate(groups):
            dest=receiver.vertex_groups.new(name=group.name)
            for v in np.flatnonzero(weights[:,i]):dest.add([int(v)],float(weights[v,i]),"REPLACE")
        arm=receiver.modifiers.new(mods[0].name,"ARMATURE")
        arm.object=rig
        arm.use_vertex_groups=mods[0].use_vertex_groups
        arm.use_bone_envelopes=mods[0].use_bone_envelopes
        arm.use_deform_preserve_volume=mods[0].use_deform_preserve_volume
        result["weights"]={"min_sum":float(weights.sum(axis=1).min()),"max_sum":float(weights.sum(axis=1).max()),"max_influences":int(np.count_nonzero(weights,axis=1).max()),"max_discarded_weight":float(lost.max()),"mean_discarded_weight":float(lost.mean())}
    return result
