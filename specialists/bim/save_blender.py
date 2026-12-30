"""Build native Blender collections from validated IFC geometry and reopen."""
import json, sys
from pathlib import Path
import bpy
out=Path(sys.argv[sys.argv.index("--")+1])
records=json.loads((out/"meshes.json").read_text())
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system="METRIC"
collections={}
materials={}
colors={"Concrete":(.50,.52,.53,1),"Floor":(.54,.51,.43,1),
        "Ceiling":(.78,.78,.74,1),"Wall":(.79,.75,.68,1),
        "Inset":(.16,.24,.25,1),"Frame":(.055,.075,.085,1),"Spandrel":(.21,.32,.35,1),
        "Glass":(.80,.94,.97,1),"CeilingBeam":(.26,.31,.33,1),
        "Duct":(.47,.50,.54,1),"Light":(.95,.91,.78,1)}
multilevel="levels" in json.loads((out/"validation.json").read_text())
for record in records:
    role=record["kind"] if not multilevel else f"{record['level']:g} m | {record['kind']}"
    if role not in collections:
        col=bpy.data.collections.new(role.title());scene.collection.children.link(col);collections[role]=col
    mesh=bpy.data.meshes.new(record["name"])
    mesh.from_pydata(record["vertices"],[],record["faces"]);mesh.update()
    obj=bpy.data.objects.new(record["name"],mesh);collections[role].objects.link(obj)
    for key in ("guid","ifc_class","kind","material"):obj["bim_"+key]=record[key]
    if "component_id" in record:obj["component_id"]=record["component_id"]
    name=record["material"]
    if name not in materials:
        mat=bpy.data.materials.new(name);mat.diffuse_color=colors.get(name,(.5,.5,.5,1));mat.use_nodes=True
        mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=mat.diffuse_color
        bs=mat.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Roughness"].default_value=.32 if name in ("Frame","Duct") else .64
        if name in ("Frame","Duct"):bs.inputs["Metallic"].default_value=.7
        if name=="Glass":
            bs.inputs["Transmission Weight"].default_value=1
            bs.inputs["Roughness"].default_value=.06
            bs.inputs["IOR"].default_value=1.45
        if name=="Light":
            bs.inputs["Emission Color"].default_value=(1,.88,.66,1)
            bs.inputs["Emission Strength"].default_value=4
        if name in ("Floor","Inset"):
            nodes=mat.node_tree.nodes;links=mat.node_tree.links
            uv=nodes.new("ShaderNodeTexCoord")
            brick=nodes.new("ShaderNodeTexBrick")
            brick.offset=0;brick.inputs["Scale"].default_value=1
            brick.inputs["Brick Width"].default_value=.60
            brick.inputs["Row Height"].default_value=.60
            brick.inputs["Mortar Size"].default_value=.003
            brick.inputs["Mortar Smooth"].default_value=.001
            brick.inputs["Color1"].default_value=mat.diffuse_color
            brick.inputs["Color2"].default_value=tuple(c*.86 for c in mat.diffuse_color[:3])+(1,)
            brick.inputs["Mortar"].default_value=(.13,.14,.13,1)
            links.new(uv.outputs["UV"],brick.inputs["Vector"])
            links.new(brick.outputs["Color"],bs.inputs["Base Color"])
        materials[name]=mat
    mesh.materials.append(materials[name])
    uv=mesh.uv_layers.new(name="UVMap")
    for face in mesh.polygons:
        # XY across every horizontal surface, metric wall tangent and Z
        # across every vertical face (including irregular diagonal walls).
        from mathutils import Vector
        n=face.normal
        tangent=Vector((1,0,0)) if abs(n.z)>.9 else Vector((-n.y,n.x,0)).normalized()
        if tangent.x<-.00001 or (abs(tangent.x)<.00001 and tangent.y<0):tangent=-tangent
        axis=Vector((0,1,0)) if abs(n.z)>.9 else Vector((0,0,1))
        for i in face.loop_indices:
            co=mesh.vertices[mesh.loops[i].vertex_index].co;uv.data[i].uv=(co.dot(tangent),co.dot(axis))
path=out/"building.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
bpy.ops.wm.open_mainfile(filepath=str(path))
for record in records:
    obj=bpy.data.objects[record["name"]]
    if obj["bim_guid"]!=record["guid"] or len(obj.data.vertices)!=len(record["vertices"]) or len(obj.data.polygons)!=len(record["faces"]):
        raise ValueError("Native scene differs from validated IFC: "+obj.name)
    if any(max(abs(a-b) for a,b in zip(v.co,src))>2e-6 for v,src in zip(obj.data.vertices,record["vertices"])):
        raise ValueError("Native scene coordinates changed: "+obj.name)
    if any(list(p.vertices)!=src for p,src in zip(obj.data.polygons,record["faces"])):
        raise ValueError("Native scene topology changed: "+obj.name)
report=json.loads((out/"validation.json").read_text());report["native_reopen"]="passed"
(out/"validation.json").write_text(json.dumps(report,indent=2))
