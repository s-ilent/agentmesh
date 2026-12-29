"""Use Tissue PATCH to author a curved perforated screen from editable sources."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.environ["AGENTMESH_SRC"])
from agentmesh.toolkits import enable

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("--columns", type=int, default=8)
p.add_argument("--rows", type=int, default=5)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
assert 2 <= a.columns <= 20 and 2 <= a.rows <= 20
a.out = a.out.resolve()
a.out.mkdir(parents=True, exist_ok=False)
assert bpy.app.version[:2] == (4, 5), bpy.app.version_string
enable("tissue")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

def mesh_object(name, vertices, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    return ob

def select(*obs, active):
    for ob in bpy.context.view_layer.objects:
        ob.select_set(False)
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = active

def points(ob):
    return np.array([tuple(v.co) for v in ob.data.vertices], dtype=np.float64)

def fingerprint(ob):
    return hashlib.sha256(points(ob).tobytes()).hexdigest()

# A 0.8m x 0.5m screen carrier, with a shallow curved profile.
# The underlying quad grid and subdivision remain editable.
nx, ny = a.columns, a.rows
vertices = []
for y in range(ny+1):
    for x in range(nx+1):
        u, v = x/nx, y/ny
        vertices.append((.8*(u-.5), .5*(v-.5), .11*(1-(2*u-1)**2)))
faces = [(y*(nx+1)+x, y*(nx+1)+x+1, (y+1)*(nx+1)+x+1, (y+1)*(nx+1)+x)
         for y in range(ny) for x in range(nx)]
carrier = mesh_object("Screen carrier", vertices, faces)
sub = carrier.modifiers.new("Curved patches", "SUBSURF")
sub.levels = sub.render_levels = 2
sub.boundary_smooth = "PRESERVE_CORNERS"
carrier_hash = fingerprint(carrier)

# One closed ring motif in local 0..1 cell coordinates, 6mm deep in Z.
# An inset octagonal opening leaves a clear gap between adjacent rings.
def octagon(r, c):
    return [(-r+c,-r),(r-c,-r),(r,-r+c),(r,r-c),
            (r-c,r),(-r+c,r),(-r,r-c),(-r,-r+c)]

def motif_points(inner):
    outer = octagon(.44,.08)
    hole = octagon(inner,.055)
    return [(x+.5,y+.5,z) for z in (0.,.006) for loop in (outer,hole) for x,y in loop]

ring_faces = []
for i in range(8):
    j = (i+1)%8
    ring_faces.extend([(i,8+i,8+j,j),(16+i,16+j,24+j,24+i),
                       (i,j,16+j,16+i),(8+i,24+i,24+j,8+j)])
component = mesh_object("Editable aperture motif", motif_points(.28), ring_faces)
material = bpy.data.materials.new("Satin brass")
material.diffuse_color = (.55,.31,.09,1)
material.use_nodes = True
bsdf = material.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = material.diffuse_color
bsdf.inputs["Metallic"].default_value = .65
bsdf.inputs["Roughness"].default_value = .35
component.data.materials.append(material)

def inspect(ob):
    bm = bmesh.new()
    try:
        bm.from_mesh(ob.data)
        assert len(bm.faces) == nx*ny*len(ring_faces)
        assert all(e.is_manifold for e in bm.edges)
        assert all(f.calc_area() > 1e-12 for f in bm.faces)
        unseen = set(bm.verts)
        components = 0
        while unseen:
            components += 1
            stack = [unseen.pop()]
            while stack:
                for e in stack.pop().link_edges:
                    for v in e.verts:
                        if v in unseen:
                            unseen.remove(v)
                            stack.append(v)
        assert components == nx*ny
        volume = bm.calc_volume(signed=True)
        assert volume > 0
        return {"vertices": len(bm.verts), "faces": len(bm.faces),
                "closed_components": components, "volume_m3": volume}
    finally:
        bm.free()

select(component, carrier, active=carrier)
assert bpy.ops.object.tissue_tessellate(generator=carrier.name, component=component.name,
    fill_mode="PATCH", mode="LOCAL", scale_mode="CONSTANT", zscale=1.0,
    use_origin_offset=True, merge=False, bool_materials=True) == {"FINISHED"}
screen = bpy.context.object
assert screen not in (carrier, component)
assert screen.tissue.tissue_type == "TESSELLATE"
before = inspect(screen)
before_coords = points(screen)
assert len(screen.data.materials) and screen.data.materials[0] == material
screen.name = "Curved aperture screen"

def export(name):
    select(screen, active=screen)
    assert bpy.ops.export_scene.gltf(filepath=str(a.out / name), export_format="GLB",
                                   use_selection=True) == {"FINISHED"}

export("screen-original.glb")

# Open the aperture on the same source component and ask the original Tissue
# refresh operator to propagate it. The carrier and output object are retained.
for vert, co in zip(component.data.vertices, motif_points(.34)):
    vert.co = co
component.data.update()
select(screen, active=screen)
assert bpy.ops.object.tissue_update_tessellate() == {"FINISHED"}
after = inspect(screen)
assert fingerprint(carrier) == carrier_hash
assert before["vertices"] == after["vertices"] and before["faces"] == after["faces"]
assert after["volume_m3"] < before["volume_m3"] * .9
assert not np.allclose(before_coords, points(screen))
assert screen.tissue.tissue_type == "TESSELLATE"
export("screen-refined.glb")

# Preserve editable inputs in the blend; hide only from display/render.
carrier.hide_render = component.hide_render = True
carrier.hide_set(True)
component.hide_set(True)
select(screen, active=screen)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24
scene.render.resolution_x = 680
scene.render.resolution_y = 480
scene.render.resolution_percentage = 100
scene.world.color = (.25,.25,.25)
bpy.ops.object.camera_add(location=(.73,-.94,1.2))
camera = bpy.context.object
camera.rotation_euler = (Vector((0,0,.04))-camera.location).to_track_quat("-Z","Y").to_euler()
camera.data.type = "ORTHO"
camera.data.ortho_scale = 1.1
scene.camera = camera
for loc, power, size in [((-.5,-.4,1.2),100,.8),((.6,.3,.8),70,.6)]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    light = bpy.context.object
    light.rotation_euler = (Vector((0,0,.05))-light.location).to_track_quat("-Z","Y").to_euler()
    light.data.energy, light.data.shape, light.data.size = power,"DISK",size
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(a.out / "screen-refined.png")
select(screen, active=screen)
bpy.ops.wm.save_as_mainfile(filepath=str(a.out / "screen.blend"))
bpy.ops.render.render(write_still=True)
report = {"blender": bpy.app.version_string, "tissue_version": "0.3.76",
          "carrier_faces": nx*ny, "before": before, "after": after,
          "volume_reduction": 1-after["volume_m3"]/before["volume_m3"],
          "carrier_preserved": True, "editable_sources_retained": True}
(a.out / "report.json").write_text(json.dumps(report, indent=2)+"\n")
print(json.dumps(report, indent=2))
