"""Reconstruct a generated node graph without loading OmooNodes."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys, zipfile, tempfile, pathlib, json, importlib
import bpy
archive=pathlib.Path(sys.argv[sys.argv.index("--")+1])
with tempfile.TemporaryDirectory() as d:
    with zipfile.ZipFile(archive) as z: z.extractall(d)
    sys.path.insert(0,d)
    import AgentMeshRepeat.agentmesh_repeatline_v1 as generated
    g=generated.agentmesh_repeatline_v1_2_node_group({})
    bpy.ops.mesh.primitive_cube_add(size=.002)
    o=bpy.context.object
    mod=o.modifiers.new("Reconstructed","NODES");mod.node_group=g
    for s in g.interface.items_tree:
        if s.item_type=="SOCKET" and s.in_out=="INPUT":
            if s.name=="Count": mod[s.identifier]=7
            if s.name=="Step": mod[s.identifier]=(.005,0.,0.)
    o.update_tag()
    dg=bpy.context.evaluated_depsgraph_get()
    e=o.evaluated_get(dg)
    m=e.to_mesh()
    try:
        xs=[v.co.x for v in m.vertices]
        assert len(m.vertices)==56 and len(m.polygons)==42
        assert abs(max(xs)-min(xs)-.032)<1e-6
        expected=sorted(round(i*.005+s*.001,6) for i in range(7) for s in [-1,1] for _ in range(4))
        assert sorted(round(x,6) for x in xs)==expected
        assert "omoonodes" not in sys.modules
        print("PASS",json.dumps({"vertices":len(m.vertices),"faces":len(m.polygons),"width_m":max(xs)-min(xs),"omoonodes_loaded":False}))
    finally: e.to_mesh_clear()
