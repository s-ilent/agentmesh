"""Export the staged fixture after successful external atlas finishing."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from agentmesh.atlas_pipeline import attach,export_glb
from agentmesh.core import diagnostics,uv_triangles
import bpy
out=Path(sys.argv[sys.argv.index("--")+1]).resolve()
low=bpy.data.objects["LP"];high=bpy.data.objects["HP"]
attach(low,out/"raw",out/"finished")
for obj in (high,low):
    for v in obj.data.vertices:
        names=[obj.vertex_groups[g.group].name for g in v.groups if obj.vertex_groups[g.group].name.startswith("PART_")]
        if len(names)!=1:raise ValueError("Missing part identity")
        v.co.x-=int(names[0].split("_")[1])*.35
    obj.data.update()
bpy.context.view_layer.update()
high.hide_render=True;high.hide_set(True)
export_glb([low],out/"finished.glb")
(out/"export-metrics.json").write_text(json.dumps(dict(high=diagnostics(high),low=diagnostics(low),uv1=uv_triangles(low,"UV1")),indent=2))
