
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from agentmesh.atlas_pipeline import stage
out=Path(sys.argv[sys.argv.index("--")+1]).resolve()
low=bpy.data.objects["LP"];high=bpy.data.objects["HP"]
from agentmesh.assembly import part_offsets
offsets=part_offsets(low,{f"PART_{i}":(-i*.35,0,0) for i in range(7)})
stage(low,high,out/"raw",size=512,assembly_offsets=offsets)
bpy.ops.wm.save_as_mainfile(filepath=str(out/"stage.blend"))
