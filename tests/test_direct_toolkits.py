"""Headless direct upstream toolkit smoke tests and UV packer negative control."""
import json
import math
import os
from pathlib import Path
import sys
import bpy
import bmesh
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.toolkits import load, enable, status
from agentmesh.core import diagnostics
from agentmesh.construction import enclosing_sphere

import argparse
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("--only", choices=("BoltFactory", "OmooNodes", "tissue", "simple_collider", "NodeToPython", "uv-toolkit"))
args = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
out = args.out
out.mkdir(parents=True, exist_ok=False)
required = ("OmooNodes", "BoltFactory", "tissue", "simple_collider", "NodeToPython", "uv-toolkit")
if args.only:
    required = (args.only,)
assert all(status()[name]["files_present"] for name in required), status()
report = {"blender": bpy.app.version_string, "toolkits": {}}
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

if "BoltFactory" in required:
    # Direct upstream BoltFactory, including alternative head profiles.
    bolt = enable("BoltFactory")
    assert enable("BoltFactory") is bolt
    head_types = bpy.ops.mesh.bolt_add.get_rna_type().properties["bf_Head_Type"].enum_items.keys()
    for head in ("bf_Head_Hex", "bf_Head_Cap", "bf_Head_Pan"):
        assert head in head_types
        assert bpy.ops.mesh.bolt_add(bf_Model_Type="bf_Model_Bolt", bf_Head_Type=head) == {"FINISHED"}
        o = bpy.context.object
        assert len(o.data.polygons) > 0
        o.name = head
        report["toolkits"].setdefault("BoltFactory", {})[head] = diagnostics(o)

if "OmooNodes" in required:
    # Use original OmooNodes group API, not a new wrapper.
    load("OmooNodes")
    from omoonodes.builder import CustomGeometryGroup
    from omoonodes.nodes.geometry import MeshLine, InstanceOnPoints, RealizeInstances
    class Repeat(CustomGeometryGroup):
        _name = "Direct upstream test"
        def _build_group(self, tree):
            inp = tree.inputs.geometry("Geometry")
            line = MeshLine.offset(count=5, offset=(.2, 0, 0))
            RealizeInstances(geometry=InstanceOnPoints(points=line, instance=inp)) >> tree.outputs.geometry("Geometry")
    group = Repeat.create_group()
    bpy.ops.mesh.primitive_cube_add(size=.1)
    o = bpy.context.object
    mod = o.modifiers.new("Array", "NODES")
    mod.node_group = group
    bpy.context.view_layer.update()
    evaluated = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    assert len(mesh.vertices) == 40 and len(mesh.polygons) == 30
    report["toolkits"]["OmooNodes"] = {"vertices": len(mesh.vertices), "faces": len(mesh.polygons)}
    evaluated.to_mesh_clear()

if "tissue" in required:
    # Direct Tissue operator.
    enable("tissue")
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.1)
    o = bpy.context.object
    before = diagnostics(o)
    assert bpy.ops.object.dual_mesh() == {"FINISHED"}
    after = diagnostics(bpy.context.object)
    assert after["faces"] != before["faces"] and after["nonmanifold_edges"] == 0
    report["toolkits"]["tissue"] = {"input_faces": before["faces"], "output_faces": after["faces"]}

if "simple_collider" in required:
    # Existing qualified direct collider routine, not invoke-dependent operators.
    load("simple_collider")
    if args.only:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=.1)
    center, radius = enclosing_sphere([bpy.context.object])
    assert all((bpy.context.object.matrix_world @ v.co - center).length <= radius + 1e-8 for v in bpy.context.object.data.vertices)
    report["toolkits"]["simple_collider"] = {"sphere_radius_m": radius}

if "NodeToPython" in required:
    # Expose general node export by registering the original addon.
    enable("NodeToPython")
    assert bpy.ops.ntp.export.get_rna_type()
    report["toolkits"]["NodeToPython"] = {"operator_registered": True, "export_roundtrip": "covered by existing test_node_roundtrip.py"}

if "uv-toolkit" in required:
    # UV Toolkit: real BMesh seam, island, density and transform functions.
    uv = enable("uv-toolkit")
    from uv_toolkit.core import seam, island, density, overlap, packer
    bpy.ops.mesh.primitive_cube_add(size=.1)
    o = bpy.context.object
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    layer = bm.loops.layers.uv.active
    seam.mark_seams_by_angle(bm, 66, True, False)
    assert sum(e.seam for e in bm.edges) == 12
    islands = island.get_islands(bm, layer)
    assert len(islands) == 6
    old_td = density.compute_texel_density(islands[0], 512)
    target = old_td * .25
    density.set_texel_density(islands[0], target, 512, layer)
    new_td = density.compute_texel_density(islands[0], 512)
    assert math.isclose(target, new_td, rel_tol=1e-6)
    assert all(math.isclose(density.compute_texel_density(x, 512), old_td, rel_tol=1e-6) for x in islands[1:])
    # Move one island exactly onto another and verify overlap detection.
    x, y = islands[1].bbox[:2]
    u, v = islands[2].bbox[:2]
    island.apply_island_transform(islands[2], np.array([[1.,0.,x-u],[0.,1.,y-v]]), layer)
    detected = overlap.find_overlapping_islands(islands)
    assert 1 in detected and 2 in detected
    # Packer negative control: two oversized charts cannot fit, upstream reports
    # coincident origin placements instead of an explicit rejection.
    from types import SimpleNamespace
    big = [SimpleNamespace(bbox=(0.,0.,.8,.8)) for _ in range(2)]
    placements = packer.MaxRectsPacker(margin=.01).pack(big, rotate_step=90)
    assert placements[0] == placements[1], placements
    report["toolkits"]["uv-toolkit"] = {"seam_edges": 12, "islands": 6,
        "density_ratio": new_td / old_td, "overlap_detected": detected,
        "oversized_pack_coincident_placements": placements,
        "pack_qualification": "rejected; use existing validated packers"}
    bm.free()

(out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report), flush=True)
