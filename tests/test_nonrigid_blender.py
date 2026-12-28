"""Two-stage Blender test driven by test_nonrigid_bridge.py."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from agentmesh.registration_blender import export_mesh
from agentmesh.nonrigid_blender import fitted_copy
from agentmesh.mesh_inspect import evaluated
bpy.ops.wm.read_factory_settings(use_empty=True)
mode,folder=sys.argv[sys.argv.index('--')+1:];folder=Path(folder)
n=9
p=[[i*.01,j*.01,0] for j in range(n) for i in range(n)]
f=[tri for j in range(n-1) for i in range(n-1) for k in [j*n+i] for tri in [[k,k+1,k+n+1],[k,k+n+1,k+n]]]
m=bpy.data.meshes.new('panel');m.from_pydata(p,[],f);m.update();o=bpy.data.objects.new('source',m);bpy.context.collection.objects.link(o)
o.location=(.01,.02,.03)
uv=m.uv_layers.new(name='UVMap')
for l in m.loops:uv.data[l.index].uv=tuple(np.array(p[l.vertex_index][:2])*12.5)
mat=bpy.data.materials.new('fabric');m.materials.append(mat)
g=o.vertex_groups.new(name='Anchor');g.add([0,8,72,80],1.,'REPLACE')
bpy.context.view_layer.update()
if mode=='export':
    export_mesh(o,folder/'source.json')
else:
    before,faces=evaluated(o);expected=json.loads((folder/'fit/fitted.json').read_text())['vertices'];uv0=[tuple(x.uv) for x in uv.data]
    fitted,r=fitted_copy(o,folder/'source.json',folder/'fit');after,ft=evaluated(fitted)
    err=float(np.max(abs(after-expected)))
    assert err<1e-7 and np.array_equal(ft,faces) and np.array_equal(evaluated(o)[0],before)
    assert uv0==[tuple(x.uv) for x in fitted.data.uv_layers.active.data] and fitted.data.materials[0]==mat
    assert fitted.vertex_groups['Anchor'].weight(0)==1.
    o.location.x+=.001;bpy.context.view_layer.update()
    try:fitted_copy(o,folder/'source.json',folder/'fit')
    except ValueError:pass
    else:raise AssertionError('Changed source accepted')
    print('RESULT',json.dumps(dict(**r,max_position_error_m=err,uv_exact=True,material_preserved=True,group_preserved=True,changed_source_rejected=True)))
