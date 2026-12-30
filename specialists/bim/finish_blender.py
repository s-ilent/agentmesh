"""Build shared BIM role materials using the existing AgentMesh PBR recipes."""
import bpy
from agentmesh.materials import material

def make_finish(name,profile):
    p=dict(profile)
    recipe=p.pop("recipe")
    tiling=p.pop("tile",None)
    if recipe in ("glass","emitter"):
        mat=bpy.data.materials.new(name)
        mat.use_nodes=True
        bs=mat.node_tree.nodes.get("Principled BSDF")
        bs.inputs["Base Color"].default_value=(*p["color"],1)
        bs.inputs["Roughness"].default_value=sum(p["roughness"])/2
        if recipe=="glass":
            bs.inputs["Transmission Weight"].default_value=1
            bs.inputs["IOR"].default_value=p["ior"]
        else:
            bs.inputs["Emission Color"].default_value=(*p["emission"],1)
            bs.inputs["Emission Strength"].default_value=p["strength"]
    else:
        mat=material(name,recipe,**p)
        bs=mat.node_tree.nodes.get("Principled BSDF")
    mat.diffuse_color=(*p["color"],1)
    mat["bim_finish_role"]=name
    if tiling:
        nodes=mat.node_tree.nodes
        links=mat.node_tree.links
        uv=nodes.new("ShaderNodeUVMap");uv.uv_map="UVMap";uv.label="Continuous metric finish UV"
        brick=nodes.new("ShaderNodeTexBrick");brick.label="Metric panel joints"
        brick.offset=0
        brick.inputs["Scale"].default_value=1
        brick.inputs["Brick Width"].default_value=tiling["size_m"][0]
        brick.inputs["Row Height"].default_value=tiling["size_m"][1]
        brick.inputs["Mortar Size"].default_value=tiling["joint_m"]
        brick.inputs["Mortar Smooth"].default_value=min(.001,tiling["joint_m"]*.25)
        brick.inputs["Color1"].default_value=(.93,.93,.93,1)
        brick.inputs["Color2"].default_value=(1,1,1,1)
        brick.inputs["Mortar"].default_value=(1,1,1,1)
        links.new(uv.outputs["UV"],brick.inputs["Vector"])
        base=bs.inputs["Base Color"]
        prior=base.links[0].from_socket if base.is_linked else None
        tint=nodes.new("ShaderNodeMixRGB");tint.blend_type="MULTIPLY";tint.inputs[0].default_value=1
        tint.inputs[1].default_value=base.default_value
        if prior is not None:links.new(prior,tint.inputs[1])
        links.new(brick.outputs["Color"],tint.inputs[2])
        mix=nodes.new("ShaderNodeMixRGB")
        links.new(brick.outputs["Fac"],mix.inputs[0])
        links.new(tint.outputs["Color"],mix.inputs[1])
        mix.inputs[2].default_value=(*tiling["grout"],1)
        links.new(mix.outputs["Color"],base)
        if tiling["relief_m"]:
            bump=nodes.new("ShaderNodeBump");bump.invert=True
            bump.inputs["Distance"].default_value=tiling["relief_m"]
            bump.inputs["Strength"].default_value=1
            normal=bs.inputs["Normal"]
            if normal.is_linked:links.new(normal.links[0].from_socket,bump.inputs["Normal"])
            links.new(brick.outputs["Fac"],bump.inputs["Height"])
            links.new(bump.outputs["Normal"],normal)
        mat["bim_tile_size_m"]=list(tiling["size_m"])
        mat["bim_joint_m"]=tiling["joint_m"]
    return mat
