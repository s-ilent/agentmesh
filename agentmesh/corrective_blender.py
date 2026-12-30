"""Apply host corrective shape bank to a verified copy with scalar drivers.
Requires no host SciPy inside Blender. The controller is independent of rig.
"""
import bpy, numpy as np, json, hashlib
from pathlib import Path
from mathutils import Vector
from .pose_fit_blender import _capture
from .mesh_inspect import evaluated, overlaps


def _weights(k, v):
    if not np.isfinite(v) or not k[0] <= v <= k[-1]:
        raise ValueError('Pose control outside captured range')
    i = min(int(np.searchsorted(k, v, side='right')-1), len(k)-2)
    a = (v-k[i])/(k[i+1]-k[i])
    w = np.zeros(len(k))
    w[i] = 1-a
    w[i+1] = a
    return w


def corrective_copy(garment, body, source_path, fit_directory):
    source_path = Path(source_path)
    folder = Path(fit_directory)
    s = json.loads(source_path.read_text())
    r = json.loads((folder/'corrective-report.json').read_text())
    bankpath = folder/'correctives.json'
    bank = json.loads(bankpath.read_text())
    if (
        hashlib.sha256(source_path.read_bytes()).hexdigest() != r['source_sha256']
        or hashlib.sha256(bankpath.read_bytes()).hexdigest() != r['bank_sha256']
        or not r.get('passes')
    ):
        raise ValueError('Corrective capture or bank identity mismatch')
    current, err = _capture(garment, body, s['frames'], s['bones'])
    if (
        not np.array_equal(current['faces'], s['faces'])
        or not np.array_equal(bank['faces'], s['faces'])
        or any(not np.allclose(current[k], s[k], atol=1e-8, rtol=0) for k in ('vertices', 'weights'))
    ):
        raise ValueError('Source geometry or weights changed')
    for a, b in zip(current['poses'], s['poses']):
        if (
            a['name'] != b['name']
            or not np.array_equal(a['body_faces'], b['body_faces'])
            or any(not np.allclose(a[k], b[k], atol=1e-7, rtol=0) for k in ('matrices', 'body_vertices'))
        ):
            raise ValueError('Captured poses or body changed')
    k = np.asarray(bank['knots'], float)
    shapes = np.asarray(bank['shapes_m'], float)
    base = bank['base_index']
    if (
        k.ndim != 1
        or not 2 <= len(k) <= 32
        or not np.isfinite(k).all()
        or np.any(np.diff(k) <= 0)
        or type(base) is not int
        or not 0 <= base < len(k)
        or shapes.shape != (len(k), len(s['vertices']), 3)
        or not np.isfinite(shapes).all()
        or set(bank['controls']) != {p['name'] for p in s['poses']}
    ):
        raise ValueError('Invalid corrective bank')
    for v in bank['controls'].values():
        _weights(k, v)
    scene = bpy.context.scene
    old = scene.frame_current
    sub = scene.frame_subframe
    out = None
    controller = None
    try:
        out = garment.copy()
        out.data = garment.data.copy()
        bpy.context.collection.objects.link(out)
        out.name = garment.name+'.correctives'
        inv = out.matrix_world.inverted()
        basis = out.shape_key_add(name='Basis', from_mix=False)
        for v, x in zip(basis.data, shapes[base]):
            v.co = inv@Vector(x)
        # Keep the mesh rest coordinates synchronized with Basis.
        for v, x in zip(out.data.vertices, shapes[base]):
            v.co = inv@Vector(x)
        controller = bpy.data.objects.new(out.name+'.control', None)
        bpy.context.collection.objects.link(controller)
        controller.empty_display_size = .02
        controller['pose_control'] = float(k[base])
        controller.id_properties_ui('pose_control').update(
            min=float(k[0]),
            max=float(k[-1]),
            description='Authored scalar pose coordinate; clamp outside training range'
        )
        for i in range(len(k)):
            if i == base:
                continue
            key = out.shape_key_add(name=f'Corrective_{i:02d}', from_mix=False)
            for v, x in zip(key.data, shapes[i]):
                v.co = inv@Vector(x)
            key.relative_key = basis
            key.slider_min = 0
            key.slider_max = 1
            d = key.driver_add('value').driver
            d.type = 'SCRIPTED'
            var = d.variables.new()
            var.name = 'x'
            var.type = 'SINGLE_PROP'
            var.targets[0].id = controller
            var.targets[0].data_path = '["pose_control"]'
            left = f'(x-({k[i-1]:.17g}))/({k[i]-k[i-1]:.17g})' if i else '1'
            right = f'(({k[i+1]:.17g})-x)/({k[i+1]-k[i]:.17g})' if i < len(k)-1 else '1'
            d.expression = f'max(0,min(1,{left},{right}))'
        out.data.update()
        results = []
        w = np.asarray(s['weights'])
        for frame, pose in zip(s['frames'], s['poses']):
            scene.frame_set(frame)
            v = bank['controls'][pose['name']]
            controller['pose_control'] = v
            controller.update_tag()
            bpy.context.view_layer.update()
            q, f = evaluated(out)
            bp, bf = evaluated(body)
            m = np.asarray(pose['matrices'])
            a = np.einsum('nb,bij->nij', w, m[:, :3, :3])
            b = w@m[:, :3, 3]
            rest = np.einsum('i,ijk->jk', _weights(k, v), shapes)
            pred = np.einsum('nij,nj->ni', a, rest)+b
            error = float(np.linalg.norm(q-pred, axis=1).max())
            pairs = overlaps(q, f, bp, bf)['pair_count']
            selfpairs = overlaps(q, f)['pair_count']
            if not np.array_equal(f, s['faces']) or error > 2e-6 or pairs or selfpairs:
                raise ValueError(f'Native corrective validation failed at {frame}: error {error}, pairs {pairs}/{selfpairs}')
            results.append(dict(
                frame=frame,
                control=v,
                native_error_m=error,
                body_intersection_pairs=pairs,
                self_intersection_pairs=selfpairs
            ))
        controller['pose_control'] = float(k[base])
        controller.update_tag()
        return out, controller, dict(poses=results, shape_keys=len(k)-1, source_unchanged=True, max_native_skin_error_m=err)
    except Exception:
        if out is not None:
            mesh = out.data
            bpy.data.objects.remove(out, do_unlink=True)
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)
        if controller is not None:
            bpy.data.objects.remove(controller, do_unlink=True)
        raise
    finally:
        scene.frame_set(old, subframe=sub)
        bpy.context.view_layer.update()
