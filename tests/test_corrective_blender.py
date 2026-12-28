import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
import bpy,numpy as np
from test_pose_fit_blender import build
from agentmesh.pose_fit_blender import capture
from agentmesh.corrective_blender import corrective_copy

a=sys.argv[sys.argv.index('--')+1:];out=Path(a[1]);gar,body=build()
if a[0]=='capture':
    out.mkdir(exist_ok=False,parents=True);capture(gar,body,list(range(1,8)),['root','bend'],out/'source.json')
    (out/'settings.json').write_text(json.dumps(dict(controls={str(i):v for i,v in enumerate([0,35,-35,55,20,-20,45],1)},training=['1','2','3','4'],pins=list(range(12))+list(range(72,84)),max_move_m=.012,max_edge_strain=.25)))
else:
    orig=[tuple(v.co) for v in gar.data.vertices];uv=[tuple(x.uv) for x in gar.data.uv_layers.active.data];weights=[[(g.group,g.weight) for g in v.groups] for v in gar.data.vertices]
    fit,controller,r=corrective_copy(gar,body,out/'source.json',out/'fit')
    assert gar.data.shape_keys is None and orig==[tuple(v.co) for v in gar.data.vertices]
    assert uv==[tuple(x.uv) for x in fit.data.uv_layers.active.data] and weights==[[(g.group,g.weight) for g in v.groups] for v in fit.data.vertices]
    assert fit.modifiers[0].object==gar.modifiers[0].object and fit.data.materials[0]==gar.data.materials[0] and bpy.context.scene.frame_current==1
    r.update(uv_exact=True,weights_exact=True,rig_retained=True,frame_restored=True)
    print('RESULT',json.dumps(r))
