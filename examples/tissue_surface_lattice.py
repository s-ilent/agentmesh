"""Non-destructively reshape an existing patterned surface with Tissue's original lattice operator."""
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

sys.path.insert(0, os.environ["AGENTMESH_SRC"])
from agentmesh.toolkits import enable

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("--object", default="Curved aperture screen")
a = p.parse_args(sys.argv[sys.argv.index("--")+1:])
out = a.out.resolve()
out.mkdir(parents=True, exist_ok=False)
enable("tissue")
source = bpy.data.objects[a.object]
assert source.type == "MESH"
carrier = source.tissue_tessellate.generator
assert carrier and carrier.type == "MESH"

def select(*objects,active):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objects:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = active

# Recover the planar patterned donor from the existing editable Tissue recipe.
# Do not modify the previous delivered blend; work on this loaded copy.
carrier.hide_set(False)
source.tissue_tessellate.component.hide_set(False)
for v in carrier.data.vertices:
    v.co.z = 0
carrier.data.update()
select(source,active=source)
assert bpy.ops.object.tissue_update_tessellate() == {"FINISHED"}
# Freeze only a separate editable mesh for the non-destructive lattice edit.
donor = bpy.data.objects.new("Planar patterned donor", source.data.copy())
bpy.context.collection.objects.link(donor)
donor.matrix_world = source.matrix_world.copy()
source.hide_render = True
source.hide_set(True)
carrier.hide_render = True
carrier.hide_set(True)
component = source.tissue_tessellate.component
component.hide_render = True
component.hide_set(True)

def data_signature(mesh):
    coords = np.array([tuple(v.co) for v in mesh.vertices],np.float64)
    faces = [tuple(p.vertices) for p in mesh.polygons]
    return coords, faces, [p.material_index for p in mesh.polygons]

def evaluated():
    bpy.context.view_layer.update()
    ob = donor.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ob.to_mesh()
    try:
        coords, faces, material_ids = data_signature(mesh)
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            assert all(e.is_manifold for e in bm.edges)
            assert all(f.calc_area()>1e-12 for f in bm.faces)
            volume = bm.calc_volume(signed=True)
            assert volume>0
        finally:
            bm.free()
        return coords,faces,material_ids,volume
    finally:
        ob.to_mesh_clear()

rest, faces, mats = data_signature(donor.data)
original = hashlib.sha256(rest.tobytes()).hexdigest()
assert np.ptp(rest[:,2]) < .015, np.ptp(rest[:,2])
# Surface is an editable rectangular grid, not a new deformation algorithm.
lo,hi = rest.min(axis=0),rest.max(axis=0)
nx,ny=9,7
vertices=[]
for y in range(ny):
    for x in range(nx):
        u,v=x/(nx-1),y/(ny-1)
        X=lo[0]+u*(hi[0]-lo[0]);Y=lo[1]+v*(hi[1]-lo[1])
        Z=.105*(1-(2*u-1)**2)+.055*(2*v-1)**2
        vertices.append((X,Y,Z))
quads=[(y*nx+x,y*nx+x+1,(y+1)*nx+x+1,(y+1)*nx+x)
       for y in range(ny-1) for x in range(nx-1)]
grid=bpy.data.meshes.new("Compound-curved target")
grid.from_pydata(vertices,[],quads)
grid.update()
target=bpy.data.objects.new("Compound-curved target",grid)
bpy.context.collection.objects.link(target)

# Render the same model before and after reshaping, with fixed scene lighting.
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=24
scene.render.resolution_x=680
scene.render.resolution_y=480
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
def render(name):
    scene.render.filepath=str(out/name)
    bpy.ops.render.render(write_still=True)
target.hide_render=True
render("planar.png")
select(donor,target,active=target)
assert bpy.ops.object.lattice_along_surface(set_parent=False,hide_lattice=False,
        high_quality_lattice=True,thickness=1.0)=={"FINISHED"}
mod=next(m for m in donor.modifiers if m.type=="LATTICE")
lattice=mod.object
assert lattice and lattice.type=="LATTICE"
target.hide_set(True)
lattice.hide_set(True)
coords, after_faces, after_mats, volume=evaluated()
assert after_faces==faces and after_mats==mats
assert hashlib.sha256(data_signature(donor.data)[0].tobytes()).hexdigest()==original
assert np.isfinite(coords).all()
# Grid can rotate/flip the donor depending on traversal direction; evaluate
# actual shape, not a presumed upstream parameterization.
assert np.ptp(coords[:,2])>.09
assert np.max(np.linalg.norm(coords-rest,axis=1))>.05
assert np.ptp(coords[:,0])>.5 and np.ptp(coords[:,1])>.3
render("deformed.png")
select(donor,active=donor)
assert bpy.ops.export_scene.gltf(filepath=str(out/"deformed.glb"),export_format="GLB",use_selection=True,export_apply=True)=={"FINISHED"}
# Inspect the actual exported POSITION accessor bounds in glTF Y-up coordinates.
import struct
with (out/"deformed.glb").open("rb") as f:
    magic, version, total = struct.unpack("<4sII", f.read(12))
    size, kind = struct.unpack("<I4s", f.read(8))
    assert magic == b"glTF" and version == 2 and kind == b"JSON"
    doc = json.loads(f.read(size))
positions = [doc["accessors"][p["attributes"]["POSITION"]] for mesh in doc["meshes"] for p in mesh["primitives"]]
assert positions
gltf_y_span = max(x["max"][1] for x in positions)-min(x["min"][1] for x in positions)
assert abs(gltf_y_span-float(np.ptp(coords[:,2])))<1e-6,(gltf_y_span,float(np.ptp(coords[:,2])))
# Keep the live modifier and lattice in the source file.
bpy.ops.wm.save_as_mainfile(filepath=str(out/"deformed.blend"))
report={"blender":bpy.app.version_string,"vertices":len(rest),"faces":len(faces),
        "rest_z_span_m":float(np.ptp(rest[:,2])),"deformed_z_span_m":float(np.ptp(coords[:,2])),
        "max_displacement_m":float(np.max(np.linalg.norm(coords-rest,axis=1))),
        "evaluated_volume_m3":volume,"lattice_dimensions":[lattice.data.points_u,lattice.data.points_v,lattice.data.points_w],
        "exported_y_span_m":gltf_y_span,"unchanged_rest_mesh":True,"unchanged_face_indices":True,"unchanged_material_indices":True}
(out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
