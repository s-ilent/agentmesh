"""Export an editable Geometry Nodes assembly recipe and rebuild independently.

Use a single geometry-only CAD part (e.g. the capped sectioning example).
No private asset, generated model, or generated addon belongs in source control.
"""
import argparse
import ast
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

import bpy
import numpy as np

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("phase", choices=("export", "rebuild"))
p.add_argument("part", type=Path)
p.add_argument("out", type=Path)
a = p.parse_args(sys.argv[sys.argv.index("--")+1:])
out = a.out.resolve()
GROUP = "Adjustable component rail"
SUB = "Rail spacing"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(a.part.resolve()))
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
assert len(meshes) == 1, "Use a single closed component mesh"
ob = meshes[0]
bpy.context.view_layer.objects.active = ob
bpy.ops.object.select_all(action="DESELECT")
ob.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

def geometry(mesh):
    mesh.calc_loop_triangles()
    v = np.array([tuple(v.co) for v in mesh.vertices], dtype=np.float32)
    f = np.array([tuple(t.vertices) for t in mesh.loop_triangles], dtype=np.int32)
    return {"vertices": len(v), "triangles": len(f),
            "span": np.ptp(v, axis=0).tolist(),
            "sha256": hashlib.sha256(v.tobytes()+f.tobytes()).hexdigest()}

rest = geometry(ob.data)
pitch = float(rest["span"][0]) + .01

def socket(g, name, kind, direction, default=None):
    s = g.interface.new_socket(name=name, socket_type=kind, in_out=direction)
    if default is not None:
        s.default_value = default
    return s

def authored():
    # Separate editable pitch-to-offset field, so the rail can be reused
    # with different components without hardcoding an object dependency.
    sub = bpy.data.node_groups.new(SUB,"GeometryNodeTree")
    socket(sub,"Pitch","NodeSocketFloat","INPUT",pitch)
    socket(sub,"Offset","NodeSocketVector","OUTPUT")
    inp = sub.nodes.new("NodeGroupInput")
    vec = sub.nodes.new("ShaderNodeCombineXYZ")
    output = sub.nodes.new("NodeGroupOutput")
    sub.links.new(inp.outputs["Pitch"],vec.inputs["X"])
    sub.links.new(vec.outputs["Vector"],output.inputs["Offset"])
    g = bpy.data.node_groups.new(GROUP,"GeometryNodeTree")
    g.is_modifier = True
    socket(g,"Geometry","NodeSocketGeometry","INPUT")
    count = socket(g,"Count","NodeSocketInt","INPUT",3)
    count.min_value = 1
    count.max_value = 100
    spacing = socket(g,"Pitch","NodeSocketFloat","INPUT",pitch)
    spacing.min_value = .001
    socket(g,"Geometry","NodeSocketGeometry","OUTPUT")
    inp = g.nodes.new("NodeGroupInput")
    offset = g.nodes.new("GeometryNodeGroup")
    offset.node_tree = sub
    line = g.nodes.new("GeometryNodeMeshLine")
    line.mode = "OFFSET"
    instances = g.nodes.new("GeometryNodeInstanceOnPoints")
    realize = g.nodes.new("GeometryNodeRealizeInstances")
    output = g.nodes.new("NodeGroupOutput")
    for src,dst in [(inp.outputs["Pitch"],offset.inputs["Pitch"]),
                    (offset.outputs["Offset"],line.inputs["Offset"]),
                    (inp.outputs["Count"],line.inputs["Count"]),
                    (line.outputs["Mesh"],instances.inputs["Points"]),
                    (inp.outputs["Geometry"],instances.inputs["Instance"]),
                    (instances.outputs["Instances"],realize.inputs["Geometry"]),
                    (realize.outputs["Geometry"],output.inputs["Geometry"])]:
        g.links.new(src,dst)
    for i,node in enumerate(g.nodes):
        node.location = (i*210,0)
    return g

def signature(g):
    return {"nodes": sorted(n.bl_idname for n in g.nodes),
            "links": sorted((l.from_node.bl_idname,l.from_socket.name,l.to_node.bl_idname,l.to_socket.name) for l in g.links),
            "interface": [(s.name,s.in_out,s.socket_type) for s in g.interface.items_tree if s.item_type=="SOCKET"]}

def evaluate(mod, count, distance):
    sockets = {s.name:s for s in mod.node_group.interface.items_tree if s.item_type=="SOCKET" and s.in_out=="INPUT"}
    mod[sockets["Count"].identifier] = count
    mod[sockets["Pitch"].identifier] = distance
    ob.update_tag()
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    evaluated = ob.evaluated_get(deps)
    mesh = evaluated.to_mesh()
    try:
        r = geometry(mesh)
    finally:
        evaluated.to_mesh_clear()
    assert r["vertices"] == rest["vertices"]*count, r
    assert r["triangles"] == rest["triangles"]*count, r
    assert abs(r["span"][0] - rest["span"][0] - (count-1)*distance) < 1e-6, r
    assert geometry(ob.data) == rest
    return r

def attach(g):
    mod = ob.modifiers.new("Editable component rail","NODES")
    mod.node_group = g
    return mod

if a.phase=="export":
    out.mkdir(parents=True,exist_ok=False)
    sys.path.insert(0,os.environ["AGENTMESH_SRC"])
    from agentmesh.toolkits import enable
    enable("NodeToPython")
    g = authored()
    mod = attach(g)
    base = evaluate(mod,3,pitch)
    scene = bpy.context.scene
    opt = scene.ntp_options
    opt.mode = "ADDON"
    opt.dir_path = str(out)
    opt.name = "AgentMeshRail"
    opt.link_external_node_groups = False
    scene.ntp_geometry_node_group_slots.clear()
    scene.ntp_geometry_node_group_slots.add().node_tree = g
    assert bpy.ops.ntp.export() == {"FINISHED"}
    archives = list(out.rglob("*.zip"))
    assert len(archives)==1,archives
    (out/"original.json").write_text(json.dumps({"archive":str(archives[0].relative_to(out)),
        "rest":rest,"base":base,"pitch":pitch,"group":signature(g),"nested":signature(bpy.data.node_groups[SUB])},indent=2)+"\n")
else:
    prior = json.loads((out/"original.json").read_text())
    assert GROUP not in bpy.data.node_groups and SUB not in bpy.data.node_groups
    assert prior["rest"] == rest
    extract = out/"generated"
    extract.mkdir(exist_ok=False)
    # Execute only the trusted locally generated source from the previous phase.
    with ZipFile(out/prior["archive"]) as z:
        z.extractall(extract)
    found = {}
    for path in extract.rglob("*.py"):
        for node in ast.parse(path.read_text()).body:
            if isinstance(node,ast.FunctionDef):
                for name in (GROUP,SUB):
                    if ast.get_docstring(node)==f"Initialize {name} node group":
                        found[name]=(path,node.name)
    assert set(found)=={GROUP,SUB},found
    names={}
    def create(name):
        path,func=found[name]
        sys.path.insert(0,str(path.parent.parent))
        mod=importlib.import_module(path.parent.name+"."+path.stem)
        fn=getattr(mod,func)
        group=fn(names)
        names[fn]=group.name
        return group
    sub=create(SUB)
    g=create(GROUP)
    assert "NodeToPython" not in sys.modules
    assert g.is_modifier
    assert json.loads(json.dumps(signature(g)))==prior["group"]
    assert json.loads(json.dumps(signature(sub)))==prior["nested"]
    mod=attach(g)
    rebuilt=evaluate(mod,3,pitch)
    assert rebuilt==prior["base"],(rebuilt,prior["base"])
    refined=evaluate(mod,5,pitch+.005)
    # Editable source retains its modifier. GLB contains realized geometry.
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"rail.blend"))
    dst=out/"rail.glb"
    bpy.ops.export_scene.gltf(filepath=str(dst),export_format="GLB",use_selection=True,export_apply=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(dst))
    imported=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    assert len(imported)==1
    r=geometry(imported[0].data)
    # glTF may split vertices for normals; triangle count and evaluated
    # world bounds must survive, rather than assuming the exporter applies GN.
    coords=np.array([tuple(imported[0].matrix_world@v.co) for v in imported[0].data.vertices])
    assert r["triangles"]==refined["triangles"]
    assert np.allclose(np.ptp(coords,axis=0),refined["span"],rtol=0,atol=1e-6)
    report={"blender":bpy.app.version_string,"source_sha256":hashlib.sha256(a.part.read_bytes()).hexdigest(),
            "rest":rest,"original":prior["base"],"rebuilt":rebuilt,"refined":refined,
            "pitch_before_m":pitch,"pitch_after_m":pitch+.005,
            "exported_triangles":r["triangles"],"exported_world_span_m":np.ptp(coords,axis=0).tolist(),
            "exporter_loaded_on_rebuild":False}
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
