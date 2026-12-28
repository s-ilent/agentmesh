"""Explicit shared mesh placement, not automatic deduplication."""
import numpy as np


def linked_copies(source, placements, *, uv_frame):
    """Place static linked mesh objects using absolute proper rigid matrices.

    Caller asserts UVs are part-local (or absent). World-space texture phase,
    unique lightmap charts and per-instance bake data are not supported.
    Editing shared geometry changes every copy; make single-user before edits.
    """
    import bpy
    from mathutils import Matrix
    if source.type!='MESH' or source.mode!='OBJECT' or source.modifiers or source.data.shape_keys or source.vertex_groups or source.constraints or source.animation_data or source.parent:
        raise ValueError('Expected unparented static mesh without per-object deformation')
    if uv_frame not in ('part','none') or uv_frame=='none' and source.data.uv_layers:raise ValueError('Explicit part-local UV or UV-free geometry required')
    if any(slot.link!='DATA' for slot in source.material_slots):raise ValueError('Expected shared data-linked materials')
    m=np.asarray(placements,float)
    if m.ndim!=3 or m.shape[1:]!=(4,4) or not 1<=len(m)<=512 or not np.isfinite(m).all():raise ValueError('Invalid placement matrices')
    for a in m:
        if not np.allclose(a[3],[0,0,0,1],atol=1e-8,rtol=0) or not np.allclose(a[:3,:3].T@a[:3,:3],np.eye(3),atol=1e-7,rtol=0) or abs(np.linalg.det(a[:3,:3])-1)>1e-7:raise ValueError('Expected proper rigid placement')
    out=[]
    try:
        for i,a in enumerate(m):
            q=bpy.data.objects.new(source.name+f'.instance{i:03d}',source.data);out.append(q)
            bpy.context.collection.objects.link(q);q.matrix_world=Matrix(a.tolist())
        bpy.context.view_layer.update()
        return out,dict(instances=len(out),unique_meshes=1,shared_mesh_users=source.data.users,uv_frame=uv_frame)
    except Exception:
        for q in out:bpy.data.objects.remove(q,do_unlink=True)
        raise
