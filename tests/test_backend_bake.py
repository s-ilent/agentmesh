"""Apply a pre-bake UV candidate to a fresh Blender fixture; preserve UV1 and geometry."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh.chartmesh import mesh_charts
from agentmesh.atlas_pipeline import stage
from agentmesh.assembly import part_offsets
from agentmesh.repacked_attach import _uv
p,out=map(Path,sys.argv[sys.argv.index('--')+1:]);out.mkdir(parents=True,exist_ok=True)
low=bpy.data.objects['LP'];high=bpy.data.objects['HP'];me=low.data
uv1=_uv(me,me.uv_layers['UV1']).copy();a=mesh_charts(low,'UV0')
with np.load(p,allow_pickle=False) as g:
    assert np.array_equal(g['vertices'],a[2]) and np.array_equal(g['positions'],a[3])
    uv=g['uv'];ids=g['chart']
me.calc_loop_triangles();vals=np.full((len(me.loops),2),np.nan,np.float32)
for tri,t in zip(me.loop_triangles,uv):
    for i,v in zip(tri.loops,t):
        if np.isfinite(vals[i]).all() and not np.array_equal(vals[i],v):raise ValueError('Loop UV conflict')
        vals[i]=v
assert np.isfinite(vals).all();me.uv_layers['UV0'].data.foreach_set('uv',vals.ravel());me.update()
b=mesh_charts(low,'UV0');assert np.array_equal(b[0],uv) and np.array_equal(a[2],b[2]) and np.array_equal(a[3],b[3]);assert np.array_equal(uv1,_uv(me,me.uv_layers['UV1']))
# Chart ID labels need not match, but partition must.
assert len(np.unique(ids))==len(np.unique(b[1])) and all(len(np.unique(b[1][ids==k]))==1 for k in np.unique(ids))
offsets=part_offsets(low,{f'PART_{i}':(-i*.35,0,0) for i in range(7)})
stage(low,high,out/'raw',size=512,assembly_offsets=offsets)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'stage.blend'))
