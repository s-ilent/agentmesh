"""Author an editable procedural finish, export it as Python, and reconstruct it.

Run each phase in a fresh Blender process on the same existing mesh scene.
The reconstructed phase does not import the exporter or use the original graph.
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
p.add_argument("out", type=Path)
p.add_argument("--object", default="Curved aperture screen")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
out = a.out.resolve()
ob = bpy.data.objects[a.object]
assert ob.type == "MESH"
assert bpy.context.scene.camera is not None, "Use a scene with a review camera"
ROOT = Path(os.environ["AGENTMESH_SRC"])
GROUP = "Brushed metal finish"
SUB = "Directional microtexture"

def geometry_hash():
    v = np.array([tuple(v.co) for v in ob.data.vertices], dtype=np.float32)
    f = np.array([i for p in ob.data.polygons for i in p.vertices], dtype=np.int32)
    return hashlib.sha256(v.tobytes()+f.tobytes()).hexdigest()

def socket(tree, name, kind, direction, default=None):
    s = tree.interface.new_socket(name=name, in_out=direction, socket_type=kind)
    if default is not None:
        s.default_value = default
    return s

def authored():
    # The inner group makes an anisotropically scaled noise field and maps
    # it to a narrow roughness variation; it can be reused in other finishes.
    sub = bpy.data.node_groups.new(SUB, "ShaderNodeTree")
    socket(sub, "Coordinates", "NodeSocketVector", "INPUT")
    socket(sub, "Texture scale", "NodeSocketFloat", "INPUT", 160.)
    socket(sub, "Grain", "NodeSocketFloat", "OUTPUT")
    n, l = sub.nodes, sub.links
    inp = n.new("NodeGroupInput")
    mul = n.new("ShaderNodeVectorMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = (1.,24.,24.)
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Detail"].default_value = 2.
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = .23
    ramp.color_ramp.elements[0].color = (.1,.1,.1,1.)
    ramp.color_ramp.elements[1].position = .79
    ramp.color_ramp.elements[1].color = (.9,.9,.9,1.)
    output = n.new("NodeGroupOutput")
    for src, dst in [(inp.outputs["Coordinates"],mul.inputs[0]),(mul.outputs["Vector"],noise.inputs["Vector"]),
                     (inp.outputs["Texture scale"],noise.inputs["Scale"]),(noise.outputs["Fac"],ramp.inputs["Fac"]),
                     (ramp.outputs["Color"],output.inputs["Grain"])]:
        l.new(src,dst)
    for i,node in enumerate((inp,mul,noise,ramp,output)):
        node.location = (i*220,0)

    g = bpy.data.node_groups.new(GROUP, "ShaderNodeTree")
    socket(g,"Tint","NodeSocketColor","INPUT",(.58,.32,.12,1.))
    socket(g,"Roughness","NodeSocketFloat","INPUT",.28)
    socket(g,"Texture scale","NodeSocketFloat","INPUT",160.)
    socket(g,"Relief","NodeSocketFloat","INPUT",.12)
    socket(g,"Surface","NodeSocketShader","OUTPUT")
    n,l = g.nodes,g.links
    inp = n.new("NodeGroupInput")
    tex = n.new("ShaderNodeTexCoord")
    grain = n.new("ShaderNodeGroup")
    grain.node_tree = sub
    rough = n.new("ShaderNodeMath")
    rough.operation = "MULTIPLY_ADD"
    rough.inputs[1].default_value = .2
    rough.use_clamp = True
    bump = n.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = .00015
    bsdf = n.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 1.
    outnode = n.new("NodeGroupOutput")
    for src,dst in [(tex.outputs["Object"],grain.inputs["Coordinates"]),(inp.outputs["Texture scale"],grain.inputs["Texture scale"]),
                    (grain.outputs["Grain"],rough.inputs[0]),(inp.outputs["Roughness"],rough.inputs[2]),
                    (grain.outputs["Grain"],bump.inputs["Height"]),(inp.outputs["Relief"],bump.inputs["Strength"]),
                    (inp.outputs["Tint"],bsdf.inputs["Base Color"]),(rough.outputs[0],bsdf.inputs["Roughness"]),
                    (bump.outputs["Normal"],bsdf.inputs["Normal"]),(bsdf.outputs["BSDF"],outnode.inputs["Surface"])]:
        l.new(src,dst)
    for i,node in enumerate((inp,tex,grain,rough,bump,bsdf,outnode)):
        node.location = (i*210,0)
    return g

def attach(g):
    mat = bpy.data.materials.new("Procedural finish review")
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    group = mat.node_tree.nodes.new("ShaderNodeGroup")
    group.node_tree = g
    output = mat.node_tree.nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(group.outputs["Surface"],output.inputs["Surface"])
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    return group

def render(name):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.seed = 42
    scene.cycles.use_animated_seed = False
    scene.render.resolution_x = 680
    scene.render.resolution_y = 480
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out / name)
    bpy.ops.render.render(write_still=True)

def signature(g):
    return {"nodes": sorted(n.bl_idname for n in g.nodes),
            "links": sorted((l.from_node.bl_idname,l.from_socket.name,l.to_node.bl_idname,l.to_socket.name) for l in g.links),
            "interface": [(s.name,s.in_out,s.socket_type) for s in g.interface.items_tree if s.item_type=="SOCKET"]}

def pixels(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    a = np.empty(len(image.pixels),np.float32)
    image.pixels.foreach_get(a)
    bpy.data.images.remove(image)
    return a.reshape(-1,4)[:,:3]

if a.phase == "export":
    out.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0,str(ROOT))
    from agentmesh.toolkits import enable
    enable("NodeToPython")
    g = authored()
    group = attach(g)
    scene = bpy.context.scene
    opt = scene.ntp_options
    opt.mode = "ADDON"
    opt.dir_path = str(out)
    opt.name = "AgentMeshFinish"
    opt.link_external_node_groups = False
    scene.ntp_shader_node_group_slots.clear()
    scene.ntp_shader_node_group_slots.add().node_tree = g
    assert bpy.ops.ntp.export() == {"FINISHED"}
    archives = list(out.rglob("*.zip"))
    assert len(archives)==1, archives
    archive = archives[0]
    render("original.png")
    (out/"original.json").write_text(json.dumps({"archive": str(archive.relative_to(out)),
        "geometry_hash": geometry_hash(),"group":signature(g),"nested":signature(bpy.data.node_groups[SUB])},indent=2)+"\n")
else:
    prior = json.loads((out/"original.json").read_text())
    assert GROUP not in bpy.data.node_groups and SUB not in bpy.data.node_groups
    extract = out/"generated"
    extract.mkdir(exist_ok=False)
    # Locally authored exporter output only; never execute an untrusted archive.
    with ZipFile(out/prior["archive"]) as z:
        z.extractall(extract)
    # Locate the public generated function by its original documented docstring,
    # rather than hardcoding a version-dependent generated identifier.
    found = []
    for path in extract.rglob("*.py"):
        for node in ast.parse(path.read_text()).body:
            if isinstance(node,ast.FunctionDef) and ast.get_docstring(node)==f"Initialize {GROUP} node group":
                found.append((path,node.name))
    assert len(found)==1, found
    path,func = found[0]
    sys.path.insert(0,str(path.parent.parent))
    mod = importlib.import_module(path.parent.name+"."+path.stem)
    # Match the generated operator: reconstruct dependencies first and pass
    # its function-to-datablock-name dictionary into the parent.
    nested_funcs = [node.name for node in ast.parse(path.read_text()).body
                    if isinstance(node,ast.FunctionDef) and ast.get_docstring(node)==f"Initialize {SUB} node group"]
    assert len(nested_funcs)==1, nested_funcs
    subfunc = getattr(mod,nested_funcs[0])
    names = {}
    names[subfunc] = subfunc(names).name
    g = getattr(mod,func)(names)
    assert "NodeToPython" not in sys.modules
    # Compare JSON-normalized structures (tuples serialize as lists).
    actual = json.loads(json.dumps({"group": signature(g), "nested": signature(bpy.data.node_groups[SUB])}))
    assert actual["group"] == prior["group"], actual["group"]
    assert actual["nested"] == prior["nested"], actual["nested"]
    assert geometry_hash() == prior["geometry_hash"]
    group = attach(g)
    render("rebuilt.png")
    original, rebuilt = pixels(out/"original.png"),pixels(out/"rebuilt.png")
    diff = np.abs(original-rebuilt)
    assert float(diff.mean()) < .002, float(diff.mean())
    group.inputs["Roughness"].default_value = .66
    render("refined.png")
    refined = pixels(out/"refined.png")
    change = float(np.abs(rebuilt-refined).mean())
    assert change > .005, change
    assert geometry_hash() == prior["geometry_hash"]
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"refined.blend"))
    report = {"blender":bpy.app.version_string,"geometry_preserved":True,
              "group_nodes":len(g.nodes),"nested_nodes":len(bpy.data.node_groups[SUB].nodes),
              "mean_absolute_render_error":float(diff.mean()),
              "max_absolute_render_error":float(diff.max()),
              "mean_absolute_refinement_change":change,"exporter_loaded_on_rebuild":False,
              "roughness_before":.28,"roughness_after":.66}
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
