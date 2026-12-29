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
colors={"Concrete":(.54,.55,.57,1),"Floor":(.36,.26,.18,1),
        "Ceiling":(.75,.75,.73,1),"Wall":(.71,.64,.53,1)}
for record in records:
    role=record["kind"]
    if role not in collections:
        col=bpy.data.collections.new(role.title());scene.collection.children.link(col);collections[role]=col
    mesh=bpy.data.meshes.new(record["name"])
    mesh.from_pydata(record["vertices"],[],record["faces"]);mesh.update()
    obj=bpy.data.objects.new(record["name"],mesh);collections[role].objects.link(obj)
    for key in ("guid","ifc_class","kind","material"):obj["bim_"+key]=record[key]
    name=record["material"]
    if name not in materials:
        mat=bpy.data.materials.new(name);mat.diffuse_color=colors.get(name,(.5,.5,.5,1));mat.use_nodes=True
        mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=mat.diffuse_color
        materials[name]=mat
    mesh.materials.append(materials[name])
    uv=mesh.uv_layers.new(name="UVMap")
    for face in mesh.polygons:
        u,v=sorted(range(3),key=lambda i:abs(face.normal[i]))[:2]
        for i in face.loop_indices:
            co=mesh.vertices[mesh.loops[i].vertex_index].co;uv.data[i].uv=(co[u],co[v])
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
