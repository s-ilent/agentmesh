"""Blender-only pre-bake candidate application. Explicit opt-in, source mesh
fingerprint, float32 readback and unchanged other UV layers. No material or
normal-map conversion: all dependent maps must be rebaked after this step.
"""
import json,hashlib
from pathlib import Path
import numpy as np
import bpy
from .chartmesh import mesh_charts,mesh_digest,raster_charts
from .uv_backends import chart_ids


def apply_prebake(obj,candidate,*,pre_bake=False,uv_name='UV0'):
    if pre_bake is not True:raise ValueError('Explicit pre_bake=True and rebake required')
    if obj.type!='MESH' or obj.mode!='OBJECT' or obj.modifiers or obj.data.shape_keys:raise ValueError('Expected explicit static object-mode mesh')
    path=Path(candidate);r=json.loads(path.with_suffix('.json').read_text())
    if r.get('status')!='pre_bake_candidate' or r.get('backend')!='uvunwrap 0.3.0' or hashlib.sha256(path.read_bytes()).hexdigest()!=r.get('candidate_sha256'):raise ValueError('Invalid candidate receipt')
    old=obj.data;a=mesh_charts(obj,uv_name)
    if mesh_digest(a)!=r['source_mesh_sha256']:raise ValueError('Source UVs or geometry changed')
    with np.load(path,allow_pickle=False) as g:
        uv,ids,v,p=[g[k] for k in ('uv','chart','vertices','positions')]
    if not np.array_equal(a[2],v) or not np.array_equal(a[3],p) or uv.shape!=a[0].shape or not np.array_equal(uv.astype(np.float32).astype(float),uv):raise ValueError('Invalid candidate geometry or UVs')
    if not np.array_equal(chart_ids(v,uv),ids):raise ValueError('Candidate chart mismatch')
    if len(np.unique(ids))!=len(np.unique(a[1])) or any(len(np.unique(ids[a[1]==k]))!=1 for k in np.unique(a[1])):raise ValueError('Authored charts changed')
    raster_charts(uv,ids,r['size'],r['size'])
    old.calc_loop_triangles();values=np.full((len(old.loops),2),np.nan,np.float32)
    for tri,t in zip(old.loop_triangles,uv):
        for j,x in zip(tri.loops,t):
            if np.isfinite(values[j]).all() and not np.array_equal(values[j],x):raise ValueError('Conflicting loop assignment')
            values[j]=x
    if not np.isfinite(values).all():raise ValueError('Unassigned loop')
    def read(me,name):
        v=np.empty(len(me.loops)*2,np.float32);me.uv_layers[name].data.foreach_get('uv',v);return v
    others={u.name:read(old,u.name) for u in old.uv_layers if u.name!=uv_name}
    copy=old.copy()
    try:
        copy.uv_layers[uv_name].data.foreach_set('uv',values.ravel());copy.update();copy.calc_loop_triangles()
        stored=np.array([[tuple(copy.uv_layers[uv_name].data[j].uv) for j in t.loops] for t in copy.loop_triangles])
        if not np.array_equal(stored,uv) or any(not np.array_equal(read(copy,k),x) for k,x in others.items()):raise ValueError('UV readback failed')
        copy.uv_layers.active=copy.uv_layers[uv_name];copy.uv_layers[uv_name].active_render=True
        obj.data=copy
    except Exception:
        bpy.data.meshes.remove(copy);raise
    return dict(backend=r['backend'],requires_rebake=True,charts=len(np.unique(ids)),other_uv_layers_preserved=list(others),original_mesh_retained=True)
