"""Capture explicit linear-skinning poses and validate rest corrections in Blender."""
import bpy, numpy as np, json, hashlib
from pathlib import Path
from mathutils import Vector
from .mesh_inspect import evaluated, overlaps


def _capture(garment, body, frames, bones):
    if (
        garment.type != 'MESH'
        or garment.mode != 'OBJECT'
        or garment.data.shape_keys
        or garment.data.has_custom_normals
        or garment.animation_data
        or garment.constraints
        or len(garment.modifiers) != 1
        or garment.modifiers[0].type != 'ARMATURE'
    ):
        raise ValueError('Expected garment with one linear Armature modifier')
    mod = garment.modifiers[0]
    rig = mod.object
    if (
        rig is None
        or mod.use_deform_preserve_volume
        or mod.use_bone_envelopes
        or not mod.use_vertex_groups
        or mod.vertex_group
    ):
        raise ValueError('Only unmasked linear vertex-group skinning supported')
    if (
        not bones
        or len(set(bones)) != len(bones)
        or any(rig.data.bones.get(k) is None or not rig.data.bones[k].use_deform for k in bones)
    ):
        raise ValueError('Explicit deform bone names required')
    if any(garment.vertex_groups.get(k) is None for k in bones):
        raise ValueError('Missing garment deform group')
    indices = {garment.vertex_groups[k].index:i for i, k in enumerate(bones)}
    w = np.zeros((len(garment.data.vertices), len(bones)))
    for v in garment.data.vertices:
        for g in v.groups:
            if g.group in indices:
                w[v.index, indices[g.group]] = g.weight
            elif (
                g.weight > 1e-7
                and rig.data.bones.get(garment.vertex_groups[g.group].name) is not None
                and rig.data.bones[garment.vertex_groups[g.group].name].use_deform
            ):
                raise ValueError('Unlisted deform group')
    if not np.allclose(w.sum(1), 1, atol=1e-6, rtol=0):
        raise ValueError('Expected normalized explicit skin weights')
    w /= w.sum(1)[:, None]
    scene = bpy.context.scene
    old = scene.frame_current
    sub = scene.frame_subframe
    world = garment.matrix_world.copy()
    rigworld = rig.matrix_world.copy()
    garment.data.calc_loop_triangles()
    f = np.array([tuple(t.vertices) for t in garment.data.loop_triangles])
    p = np.array([tuple(world@v.co) for v in garment.data.vertices])
    poses = []
    errors = []
    try:
        for frame in frames:
            scene.frame_set(int(frame))
            bpy.context.view_layer.update()
            if (
                not np.allclose(np.array(garment.matrix_world), np.array(world), atol=1e-7, rtol=0)
                or not np.allclose(np.array(rig.matrix_world), np.array(rigworld), atol=1e-7, rtol=0)
            ):
                raise ValueError('Object or rig world transform changes across frames')
            m = np.array([np.array(rigworld@rig.pose.bones[k].matrix@rig.data.bones[k].matrix_local.inverted()@rigworld.inverted()) for k in bones])
            a = np.einsum('nb,bij->nij', w, m[:, :3, :3])
            b = w@m[:, :3, 3]
            native, nf = evaluated(garment)
            pred = np.einsum('nij,nj->ni', a, p)+b
            err = float(np.linalg.norm(native-pred, axis=1).max())
            if not np.array_equal(f, nf) or err > 2e-6:
                raise ValueError('Native Armature result differs from explicit linear skinning')
            bp, bf = evaluated(body)
            if overlaps(bp, bf)['pair_count']:
                raise ValueError('Body has nonadjacent triangle intersections')
            poses.append(dict(name=str(frame), matrices=m.tolist(), body_vertices=bp.tolist(), body_faces=bf.tolist()))
            errors.append(err)
    finally:
        scene.frame_set(old, subframe=sub)
        bpy.context.view_layer.update()
    return dict(
        schema=1,
        units='m',
        vertices=p.tolist(),
        faces=f.tolist(),
        weights=w.tolist(),
        bones=list(bones),
        frames=list(frames),
        poses=poses
    ), max(errors)


def capture(garment, body, frames, bones, path):
    frames = list(frames)
    if not frames or len(frames) > 32 or any(type(k) is not int for k in frames) or len(set(frames)) != len(frames):
        raise ValueError('Expected unique integer pose frames')
    s, err = _capture(garment, body, frames, bones)
    with Path(path).open('x') as stream:
        json.dump(s, stream, separators=(',', ':'), allow_nan=False)
    return dict(max_native_skin_error_m=err, poses=len(frames))


def fitted_copy(garment, body, source_path, fit_directory):
    source_path = Path(source_path)
    folder = Path(fit_directory)
    s = json.loads(source_path.read_text())
    r = json.loads((folder/'pose-fit-report.json').read_text())
    d = json.loads((folder/'fitted.json').read_text())
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != r['source_sha256']:
        raise ValueError('Source identity mismatch')
    if hashlib.sha256((folder/'fitted.json').read_bytes()).hexdigest() != r.get('fitted_sha256'):
        raise ValueError('Fitted file identity mismatch')
    current, err = _capture(garment, body, s['frames'], s['bones'])
    if (
        not np.array_equal(current['faces'], s['faces'])
        or not np.array_equal(d['faces'], s['faces'])
        or not np.allclose(current['vertices'], s['vertices'], atol=1e-8, rtol=0)
        or not np.allclose(current['weights'], s['weights'], atol=1e-7, rtol=0)
    ):
        raise ValueError('Source geometry or weights changed')
    for a, b in zip(current['poses'], s['poses']):
        if (
            not np.array_equal(a['body_faces'], b['body_faces'])
            or any(not np.allclose(a[k], b[k], atol=1e-7, rtol=0) for k in ('matrices', 'body_vertices'))
        ):
            raise ValueError('Captured poses or body changed')
    q = np.asarray(d['vertices'], float)
    if q.shape != np.asarray(s['vertices']).shape or not np.isfinite(q).all():
        raise ValueError('Invalid fitted mesh')
    out = garment.copy()
    out.data = garment.data.copy()
    bpy.context.collection.objects.link(out)
    out.name = garment.name+'.posefit'
    inv = out.matrix_world.inverted()
    for v, x in zip(out.data.vertices, q):
        v.co = inv@Vector(x)
    out.data.update()
    scene = bpy.context.scene
    old = scene.frame_current
    sub = scene.frame_subframe
    results = []
    try:
        for frame in s['frames']:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            p, f = evaluated(out)
            bp, bf = evaluated(body)
            pairs = overlaps(p, f, bp, bf)['pair_count']
            selfpairs = overlaps(p, f)['pair_count']
            if pairs or selfpairs:
                raise ValueError('Posed fitted garment intersection detected')
            results.append(dict(frame=frame, body_intersection_pairs=pairs, self_intersection_pairs=selfpairs))
        return out, dict(poses=results, source_unchanged=True, max_native_skin_error_m=err)
    except Exception:
        me = out.data
        bpy.data.objects.remove(out, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
        raise
    finally:
        scene.frame_set(old, subframe=sub)
        bpy.context.view_layer.update()
