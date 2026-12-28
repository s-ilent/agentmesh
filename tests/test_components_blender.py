import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from mathutils import Vector
from agentmesh.build_asset import build
from agentmesh.mesh_inspect import evaluated,bvh
from agentmesh.core import diagnostics
from agentmesh.normal_audit import audit
out=Path(sys.argv[sys.argv.index('--')+1]);spec=json.loads((out/'manifest.json').read_text());report=json.loads((out/'component-report.json').read_text())['components']
resolved,parts,collections,receipt=build(spec,out)
results={}
for role in ('LOW','HIGH'):
    objs=parts[role]
    for obj in objs.values():
        d=diagnostics(obj);assert d['nonmanifold_edges']==0 and d['degenerate_faces']==0 and d['volume_m3']>0
        # Exact planar normals on the flat-faceted profile solids.
        if obj.name.endswith('.section'):
            assert audit(obj,[f.index for f in obj.data.polygons],max_angle_deg=1.)['passes']
    bracket=objs['bracket.angle'];p,f=evaluated(bracket);tree=bvh(p,f)
    def hit(x,z):
        start=bracket.matrix_world@Vector((x,-.01,z));direction=bracket.matrix_world.to_3x3()@Vector((0,1,0));return tree.ray_cast(start,direction,.08)[2] is not None
    for x,z in [(.05,0),(.037,0),(.063,0),(.05,.0035),(.05,-.0035)]:assert not hit(x,z),(role,x,z)
    for x,z in [(.02,0),(.05,.006),(.08,0)]:assert hit(x,z),(role,x,z)
    expected=(.09*.004+.004*(.06-.004))*.05-report['bracket']['slot_area_'+role.lower()+'_m2']*.004
    err=abs(diagnostics(bracket)['volume_m3']-expected);assert err<1e-10,(role,err)
    # Sample projected physical opening by ray-casting the full frame and blades.
    frame=objs['vent.frame'];vent=[o for k,o in objs.items() if k.startswith('vent.')];trees=[bvh(*evaluated(o)) for o in vent]
    n=2048;open_count=0
    for y in (np.arange(n)+.5)/n*.214-.107:
        pt=frame.matrix_world@Vector((0,float(y),.05));d=frame.matrix_world.to_3x3()@Vector((0,0,-1))
        open_count+=not any(t.ray_cast(pt,d,.1)[2] is not None for t in trees)
    fraction=open_count/n;assert abs(fraction-report['vent']['frontal_open_fraction'])<.005,(role,fraction)
    results[role]=dict(triangles=sum(diagnostics(o)['triangles'] for o in objs.values()),slot_checks=8,bracket_volume_error_m3=err,vent_open_fraction=fraction,ray_samples=n)
# Save construction evidence externally.
bpy.ops.wm.save_as_mainfile(filepath=str(out/'editable.blend'))
print('RESULT',json.dumps(dict(parts=len(receipt['parts']),roles=results)))
