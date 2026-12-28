"""Apply preferred host candidate to existing hardware in Blender; rebake."""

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
from agentmesh.uv_apply import apply_prebake
from agentmesh.assembly import part_offsets
from agentmesh.atlas_pipeline import stage
from agentmesh.chartmesh import mesh_charts,mesh_digest
candidate,out=map(Path,sys.argv[sys.argv.index('--')+1:]);out.mkdir(exist_ok=True,parents=True)
low=bpy.data.objects['LP'];high=bpy.data.objects['HP'];old=low.data
before=mesh_digest(mesh_charts(low,'UV0'));neg=[]
try:apply_prebake(low,candidate)
except ValueError:neg.append('explicit_pre_bake')
else:raise AssertionError('Missing explicit pre-bake gate')
v=old.vertices[0];co=v.co.copy();v.co.x+=.001
try:apply_prebake(low,candidate,pre_bake=True)
except ValueError:neg.append('changed_geometry')
else:raise AssertionError('Changed geometry accepted')
v.co=co;old.update();assert low.data==old and mesh_digest(mesh_charts(low,'UV0'))==before
r=apply_prebake(low,candidate,pre_bake=True);assert low.data!=old
r['negative_controls']=neg
stage(low,high,out/'raw',size=512,assembly_offsets=part_offsets(low,{f'PART_{i}':(-i*.35,0,0) for i in range(7)}))
r['coverage']=json.loads((out/'raw/coverage.json').read_text())
(out/'apply-report.json').write_text(json.dumps(r,indent=2))
bpy.ops.wm.save_as_mainfile(filepath=str(out/'stage.blend'))
