"""Build a parametric coil spring from OmooNodes' original O Screw asset.

Retain the editable node group and a one-vertex seed; export evaluated mesh.
This is a geometric spring, not an engineering force/deflection calculation.
"""
import argparse
import json
import math
from pathlib import Path
import sys
import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.toolkits import load, location
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("out",type=Path)
a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
out=a.out.resolve()
out.mkdir(parents=True,exist_ok=False)
load("OmooNodes")
root=location("OmooNodes")[0].parent
sys.path.insert(0,str(root))
from nodes.O.O_Base_Geometry.geometry.o_screw import OScrew
screw_group=OScrew.create_group()
assert Path(sys.modules[OScrew.__module__].__file__).resolve().is_relative_to(root)
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
mesh=bpy.data.meshes.new("Single editable spring seed")
mesh.from_pydata([(0,0,0)],[],[])
ob=bpy.data.objects.new("Adjustable coil spring",mesh)
bpy.context.collection.objects.link(ob)
bpy.context.view_layer.objects.active=ob
ob.select_set(True)
g=bpy.data.node_groups.new("Coil spring","GeometryNodeTree")
g.is_modifier=True
def socket(name,kind,direction,default=None,minimum=None,maximum=None):
    s=g.interface.new_socket(name=name,in_out=direction,socket_type=kind)
    if default is not None:s.default_value=default
    if minimum is not None:s.min_value=minimum
    if maximum is not None:s.max_value=maximum
    return s
socket("Geometry","NodeSocketGeometry","INPUT")
radius=socket("Coil radius","NodeSocketFloat","INPUT",.018,.001,.1)
pitch=socket("Pitch","NodeSocketFloat","INPUT",.008,.001,.1)
turns=socket("Turns","NodeSocketInt","INPUT",5,1,10)
wire=socket("Wire radius","NodeSocketFloat","INPUT",.0015,.0001,.01)
socket("Geometry","NodeSocketGeometry","OUTPUT")
n,l=g.nodes,g.links
inp=n.new("NodeGroupInput")
vec=n.new("ShaderNodeCombineXYZ")
l.new(inp.outputs["Coil radius"],vec.inputs["X"])
move=n.new("GeometryNodeSetPosition")
l.new(inp.outputs["Geometry"],move.inputs["Geometry"])
l.new(vec.outputs[0],move.inputs["Position"])
screw=n.new("GeometryNodeGroup")
screw.node_tree=screw_group
screw.inputs["Angle"].default_value=2*math.pi
screw.inputs["Steps"].default_value=32
l.new(move.outputs["Geometry"],screw.inputs["Mesh"])
l.new(inp.outputs["Pitch"],screw.inputs["Screw"])
l.new(inp.outputs["Turns"],screw.inputs["Iterations"])
curve=n.new("GeometryNodeMeshToCurve")
l.new(screw.outputs["Mesh"],curve.inputs["Mesh"])
circle=n.new("GeometryNodeCurvePrimitiveCircle")
circle.inputs["Resolution"].default_value=16
l.new(inp.outputs["Wire radius"],circle.inputs["Radius"])
sweep=n.new("GeometryNodeCurveToMesh")
sweep.inputs["Fill Caps"].default_value=True
l.new(curve.outputs["Curve"],sweep.inputs["Curve"])
l.new(circle.outputs["Curve"],sweep.inputs["Profile Curve"])
mat=bpy.data.materials.new("Spring steel")
mat.use_nodes=True
bsdf=mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value=(.23,.27,.31,1)
bsdf.inputs["Metallic"].default_value=1.
bsdf.inputs["Roughness"].default_value=.29
material=n.new("GeometryNodeSetMaterial")
material.inputs["Material"].default_value=mat
l.new(sweep.outputs["Mesh"],material.inputs["Geometry"])
smooth=n.new("GeometryNodeSetShadeSmooth")
l.new(material.outputs["Geometry"],smooth.inputs["Geometry"])
output=n.new("NodeGroupOutput")
l.new(smooth.outputs["Geometry"],output.inputs["Geometry"])
for i,node in enumerate((inp,vec,move,screw,curve,sweep,material,smooth,output)):node.location=(i*220,0)
circle.location=(4*220,-240)
mod=ob.modifiers.new("Parametric spring","NODES")
mod.node_group=g
def evaluate(turn_count,coil_pitch):
    mod[turns.identifier]=turn_count
    mod[pitch.identifier]=coil_pitch
    ob.update_tag(refresh={"DATA"})
    bpy.context.view_layer.update()
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me=ev.to_mesh()
    try:
        co=np.array([tuple(v.co) for v in me.vertices])
        assert len(co)>0 and np.isfinite(co).all()
        bm=bmesh.new()
        try:
            bm.from_mesh(me)
            assert all(e.is_manifold for e in bm.edges)
            assert all(f.calc_area()>1e-14 for f in bm.faces)
            volume=bm.calc_volume(signed=True)
            assert volume>0
            span=np.ptp(co,axis=0)
            assert abs(span[2]-turn_count*coil_pitch)<.0031,(span,turn_count,coil_pitch)
            assert abs(span[0]-.039)<.001 and abs(span[1]-.039)<.001,span
            # Confirm one connected solid, not disconnected rings.
            remaining=set(bm.verts)
            count=0
            while remaining:
                count+=1
                stack=[remaining.pop()]
                while stack:
                    for edge in stack.pop().link_edges:
                        for v in edge.verts:
                            if v in remaining:remaining.remove(v);stack.append(v)
            assert count==1
            me.calc_loop_triangles()
            return {"turns":turn_count,"pitch_m":coil_pitch,"vertices":len(me.vertices),"faces":len(me.polygons),
                    "triangles":len(me.loop_triangles),"span_m":span.tolist(),"volume_m3":volume,"components":count}
        finally:bm.free()
    finally:ev.to_mesh_clear()
original=evaluate(5,.008)
refined=evaluate(6,.006)
assert refined["vertices"]>original["vertices"]
assert len(ob.data.vertices)==1 and tuple(ob.data.vertices[0].co)==(0,0,0)
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=32
scene.render.resolution_x=720
scene.render.resolution_y=540
scene.render.resolution_percentage=100
scene.world.color=(.2,.2,.2)
center=Vector((0,0,.018))
bpy.ops.object.camera_add(location=center+Vector((.08,-.11,.065)))
cam=bpy.context.object
cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
cam.data.type="ORTHO"
cam.data.ortho_scale=.071
scene.camera=cam
for delta,power in [((-.05,-.065,.07),2.5),((.06,.035,.06),2.0),((0,.07,-.015),1.5)]:
    bpy.ops.object.light_add(type="AREA",location=center+Vector(delta))
    light=bpy.context.object
    light.rotation_euler=(center-light.location).to_track_quat("-Z","Y").to_euler()
    light.data.energy=power
    light.data.shape="RECTANGLE"
    light.data.size=.06
    light.data.size_y=.025
scene.render.image_settings.file_format="PNG"
scene.render.filepath=str(out/"spring.png")
bpy.ops.render.render(write_still=True)
for o in bpy.context.selected_objects:o.select_set(False)
ob.select_set(True)
bpy.context.view_layer.objects.active=ob
bpy.ops.wm.save_as_mainfile(filepath=str(out/"spring.blend"))
assert bpy.ops.export_scene.gltf(filepath=str(out/"spring.glb"),export_format="GLB",use_selection=True,export_apply=True)=={"FINISHED"}
# Check the actual GLB, including evaluated geometry rather than seed mesh.
bpy.ops.wm.read_factory_settings(use_empty=True)
assert bpy.ops.import_scene.gltf(filepath=str(out/"spring.glb"))=={"FINISHED"}
meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
assert len(meshes)==1
obj=meshes[0]
obj.data.calc_loop_triangles()
co=np.array([tuple(obj.matrix_world@v.co) for v in obj.data.vertices])
assert len(obj.data.loop_triangles)==refined["triangles"]
assert np.allclose(np.ptp(co,axis=0),refined["span_m"],atol=1e-6,rtol=0)
assert len(obj.data.materials)==1
report={"blender":bpy.app.version_string,"original":original,"refined":refined,"seed_preserved":True,
        "exported_triangles":len(obj.data.loop_triangles),"exported_span_m":np.ptp(co,axis=0).tolist(),
        "upstream_group":"O Screw","original_repeat_zone":True}
(out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(report,indent=2))
