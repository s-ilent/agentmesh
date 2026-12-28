"""Exercise the upstream CurioMesh agent API in background Blender."""
import json
import sys
from pathlib import Path

import bpy
import bmesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.toolkits import enable

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.mkdir(parents=True, exist_ok=False)
mod = enable("CurioMesh")
assert enable("CurioMesh") is mod
from CurioMesh import agentcmd

def call(name, args=None):
    reply = agentcmd.run(name, args)
    if not reply["ok"]:
        raise RuntimeError(f"{name}: {reply}")
    return reply["result"]

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=.1)
donor = bpy.context.object
donor.name = "Donor"
tri = donor.modifiers.new("Triangulated source", "TRIANGULATE")
bpy.ops.object.modifier_apply(modifier=tri.name)
source_faces = len(donor.data.polygons)
source_positions = [tuple(v.co) for v in donor.data.vertices]
info = call("session.info")
commands = call("commands.list")["commands"]
assert info["commands"] == len(commands)
assert {"auto.start", "job.wait", "result.numbers", "apply"} <= {c["name"] for c in commands}
bad = agentcmd.run("apply", {"mode": "NEW_OBJECT"})
assert not bad["ok"] and bad["error"]["code"] == "BAD_ARGS"
call("auto.start", {"use": "GAME", "detail": 6})
for _ in range(4):
    state = call("job.wait", {"seconds": 15})
    if not state["running"]:
        break
assert not state["running"] and state["has_result"], state
numbers = call("result.numbers")
assert 0 < numbers["faces"] < source_faces / 2
assert numbers["quads"] == numbers["faces"]
assert numbers["view_change_pct"] < 12, numbers
applied = call("apply", {"mode": "NEW", "bake": "OFF", "uvs": False})
receiver = bpy.data.objects[applied["object"]]
assert receiver != donor and len(donor.data.polygons) == source_faces
assert [tuple(v.co) for v in donor.data.vertices] == source_positions
bm = bmesh.new()
try:
    bm.from_mesh(receiver.data)
    nonmanifold = sum(not e.is_manifold for e in bm.edges)
    assert nonmanifold == 0 and all(len(f.verts) == 4 and f.calc_area() > 0 for f in bm.faces)
finally:
    bm.free()
report = {"session": info, "source_faces": source_faces, "result": numbers,
          "receiver_faces": len(receiver.data.polygons), "nonmanifold_edges": nonmanifold,
          "source_preserved": True, "invalid_argument_rejected": True}
(out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
bpy.ops.wm.save_as_mainfile(filepath=str(out / "retopology.blend"))
print(json.dumps(report), flush=True)
