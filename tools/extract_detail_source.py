"""Read explicit triangulated Blender mesh and loop attributes for host split."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy,numpy as np
from agentmesh.chartmesh import mesh_charts,mesh_digest
from agentmesh.assembly import part_offsets
out=Path(sys.argv[sys.argv.index("--")+1])
ob=bpy.data.objects["LP"];me=ob.data
a=mesh_charts(ob,"UV0")
if len(me.polygons)!=len(me.loop_triangles):raise ValueError("Triangulate source")
uv1=np.array([[tuple(me.uv_layers["UV1"].data[i].uv) for i in t.loops] for t in me.loop_triangles])
n=np.array([[tuple(me.corner_normals[i].vector) for i in t.loops] for t in me.loop_triangles])
smooth=np.array([me.polygons[t.polygon_index].use_smooth for t in me.loop_triangles])
offset=part_offsets(ob,{f"PART_{i}":(-i*.35,0,0) for i in range(7)})
np.savez_compressed(out,positions=a[3],vertices=a[2],uv=a[0],uv1=uv1,corner_normals=n,smooth=smooth,assembly_offsets=offset)
