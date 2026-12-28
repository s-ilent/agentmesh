"""Fresh process attachment and export, including a mesh-mutation rejection control."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from agentmesh.atlas_pipeline import attach,export_glb
from agentmesh.core import uv_triangles
out=Path(sys.argv[sys.argv.index("--")+1]).resolve()
low=bpy.data.objects["LP"]
v=low.data.vertices[0];old=v.co.x;v.co.x+=.001
try:
    try:attach(low,out/"raw",out/"finished")
    except ValueError as e:
        assert "Mesh changed" in str(e),e
    else:raise AssertionError("Changed mesh accepted")
finally:v.co.x=old
attach(low,out/"raw",out/"finished")
export_glb([low],out/"finished.glb")
(out/"export-metrics.json").write_text(json.dumps(dict(mesh_mutation_rejected=True,uv1=uv_triangles(low,"UV1")),indent=2))
