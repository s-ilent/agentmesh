"""Deterministic, metre-based Blender material recipes and linked-channel baking.

Use on stable local coordinates, or provide an explicit reference object. Keep
real geometry for silhouette/relief, and surface graphics as textures.
"""
from pathlib import Path
import math
import bpy
from .core import select

def _finite_positive(x, name):
    if not math.isfinite(x) or x <= 0: raise ValueError(f"{name} must be finite and positive")
    return float(x)

def _rgb(c):
    if len(c)!=3 or any(not math.isfinite(v) or not 0 <= v <= 1 for v in c):
        raise ValueError("Expected linear RGB components in [0,1]")
    return tuple(c)

def _node(tree, kind, name):
    n=tree.nodes.new(kind); n.label=name; n.name=name
    return n

def _noise(tree, coord, period_m, name, stretch=(1,1,1)):
    period=_finite_positive(period_m,"feature period")
    scale=_node(tree,"ShaderNodeVectorMath",name+" metric scale");scale.operation="MULTIPLY"
    scale.inputs[1].default_value=tuple(_finite_positive(x,"stretch")/period for x in stretch)
    tree.links.new(coord,scale.inputs[0])
    noise=_node(tree,"ShaderNodeTexNoise",name);noise.noise_dimensions="3D"
    noise.inputs["Scale"].default_value=1
    noise.inputs["Detail"].default_value=2
    noise.inputs["Roughness"].default_value=.6
    tree.links.new(scale.outputs["Vector"],noise.inputs["Vector"])
    return noise.outputs["Fac"]

def _ramp(tree, fac, name, lo, hi):
    n=_node(tree,"ShaderNodeValToRGB",name)
    n.color_ramp.elements[0].color=(*lo,1)
    n.color_ramp.elements[1].color=(*hi,1)
    tree.links.new(fac,n.inputs["Fac"])
    return n.outputs["Color"]

def _scalar(tree, fac, name, lo, hi):
    n=_node(tree,"ShaderNodeMapRange",name)
    n.clamp=True;n.inputs["From Min"].default_value=0;n.inputs["From Max"].default_value=1
    n.inputs["To Min"].default_value=lo;n.inputs["To Max"].default_value=hi
    tree.links.new(fac,n.inputs["Value"])
    return n.outputs["Result"]

# Explicitly tunable defaults; not measured BRDFs of named products.
RECIPES={
    "abs":dict(color=(.105,.115,.12),roughness=(.40,.57),metallic=0.,
               feature_m=.00065,relief_m=.000018,stretch=(1,1,1),color_variation=.035),
    "brushed_metal":dict(color=(.57,.59,.61),roughness=(.25,.43),metallic=1.,
               feature_m=.00045,relief_m=.000009,stretch=(.10,1,1),color_variation=.035),
    "rubber":dict(color=(.033,.037,.04),roughness=(.66,.84),metallic=0.,
               feature_m=.0011,relief_m=.000025,stretch=(1,1,1),color_variation=.055),
    "powder_coat":dict(color=(.25,.28,.30),roughness=(.36,.54),metallic=0.,
               feature_m=.0008,relief_m=.000022,stretch=(1,1,1),color_variation=.025),
}

RECIPES.update({
    "painted_wood":dict(color=(.23,.12,.065),roughness=(.40,.62),metallic=0.,
               feature_m=.003,relief_m=.000035,stretch=(.045,1,1),color_variation=.14),
    "plaster":dict(color=(.64,.61,.55),roughness=(.78,.94),metallic=0.,
               feature_m=.004,relief_m=.00012,stretch=(1,1,1),color_variation=.05),
    "ceramic":dict(color=(.56,.58,.57),roughness=(.21,.30),metallic=0.,
               feature_m=.0008,relief_m=.000004,stretch=(1,1,1),color_variation=.015),
    "fabric":dict(color=(.18,.19,.21),roughness=(.78,.93),metallic=0.,
               feature_m=.0007,relief_m=.00003,stretch=(1,1,1),color_variation=.07),
})

def material(name, recipe, *, reference=None, **overrides):
    """Create explicit shader graph. Local X is brushing direction by default.
    Assumes object coordinates in metres (applied scale); reference is optional
    stable mapping object, especially when parts will be joined/exploded."""
    p=dict(RECIPES[recipe])
    unknown=set(overrides)-set(p)
    if unknown: raise ValueError(f"Unknown material parameters: {sorted(unknown)}")
    p.update(overrides)
    c=_rgb(p["color"])
    lo,hi=p["roughness"]
    if not 0<=lo<=hi<=1 or not 0<=p["metallic"]<=1: raise ValueError("Invalid PBR range")
    if not 0<=p["color_variation"]<=1: raise ValueError("Invalid color variation")
    if not math.isfinite(p["relief_m"]) or p["relief_m"]<0: raise ValueError("Invalid relief")
    if len(p["stretch"])!=3: raise ValueError("Stretch must have three components")
    m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree;t.nodes.clear()
    out=_node(t,"ShaderNodeOutputMaterial","Output")
    bsdf=_node(t,"ShaderNodeBsdfPrincipled","Principled BSDF")
    t.links.new(bsdf.outputs["BSDF"],out.inputs["Surface"])
    uv=_node(t,"ShaderNodeTexCoord","Metric coordinates")
    if reference is not None: uv.object=reference
    fac=_noise(t,uv.outputs["Object"],p["feature_m"],"Surface grain",p["stretch"])
    v=p["color_variation"]
    base=_ramp(t,fac,"Subtle color variation",tuple(x*(1-v) for x in c),tuple(min(1,x*(1+v)) for x in c))
    t.links.new(base,bsdf.inputs["Base Color"])
    rough=_scalar(t,fac,"Roughness range",lo,hi);t.links.new(rough,bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value=p["metallic"]
    if p["relief_m"]>0:
        bump=_node(t,"ShaderNodeBump","Micro relief");bump.inputs["Strength"].default_value=1
        bump.inputs["Distance"].default_value=p["relief_m"]
        t.links.new(fac,bump.inputs["Height"]);t.links.new(bump.outputs["Normal"],bsdf.inputs["Normal"])
    m["agentmesh_recipe"]=recipe
    m["agentmesh_feature_m"]=p["feature_m"]
    return m

def add_surface_graphic(mat,image,uv_name="UVMap",opacity=1.0):
    """Alpha-composite a supplied image over existing base color; no geometry.
    Caller owns image/UV orientation and color space. Alpha treated as straight."""
    if not 0<=opacity<=1: raise ValueError("Invalid opacity")
    tree=mat.node_tree; bsdf=tree.nodes.get("Principled BSDF")
    if bsdf is None: raise ValueError("Expected named Principled BSDF")
    inp=bsdf.inputs["Base Color"]
    orig=inp.links[0].from_socket if inp.is_linked else None
    uv=_node(tree,"ShaderNodeUVMap","Graphic UV");uv.uv_map=uv_name
    tex=_node(tree,"ShaderNodeTexImage","Surface graphic");tex.image=image
    tree.links.new(uv.outputs["UV"],tex.inputs["Vector"])
    alpha=_node(tree,"ShaderNodeMath","Graphic opacity");alpha.operation="MULTIPLY"
    alpha.inputs[1].default_value=opacity;tree.links.new(tex.outputs["Alpha"],alpha.inputs[0])
    mix=_node(tree,"ShaderNodeMixRGB","Graphic composite")
    mix.blend_type="MIX";mix.inputs[1].default_value=inp.default_value
    if orig is not None: tree.links.new(orig,mix.inputs[1])
    tree.links.new(alpha.outputs[0],mix.inputs[0]);tree.links.new(tex.outputs["Color"],mix.inputs[2])
    tree.links.new(mix.outputs["Color"],inp)
    return mix

def _emission_material(original, channel):
    """Copy donor material; evaluate real linked Principled input via emission."""
    if not original or not original.use_nodes: raise ValueError("Expected node material")
    m=original.copy()
    try:
        tree=m.node_tree
        outputs=[n for n in tree.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output]
        if len(outputs)!=1: raise ValueError("Expected one active Material Output")
        surface=outputs[0].inputs["Surface"]
        if not surface.is_linked or surface.links[0].from_node.type!="BSDF_PRINCIPLED":
            raise ValueError("Expected directly connected Principled BSDF")
        inp=surface.links[0].from_node.inputs[channel]
        emit=_node(tree,"ShaderNodeEmission","AgentMesh channel bake")
        emit.inputs["Strength"].default_value=1
        if inp.is_linked: tree.links.new(inp.links[0].from_socket,emit.inputs["Color"])
        else:
            val=inp.default_value
            emit.inputs["Color"].default_value=(val,val,val,1) if isinstance(val,(int,float)) else tuple(val)
        tree.links.new(emit.outputs[0],surface)
        return m
    except Exception:
        bpy.data.materials.remove(m)
        raise

def bake_channel(low,high,channel,path,*,uv_name,size=512,margin=8,extrusion=.001,ray=.002,use_cage=False):
    """Selected-to-active bake of linked color/scalar Principled inputs.
    Copies donors and restores slots, active UV, scene settings on failure.
    Both meshes must be distinct, and target must have its own material.
    Selection/active object intentionally change. No automatic texture wiring."""
    if channel not in {"Base Color","Roughness","Metallic"}: raise ValueError("Unsupported channel")
    if low==high or low.data==high.data: raise ValueError("Distinct meshes required")
    if low.type!="MESH" or high.type!="MESH" or len(low.data.materials)!=1:
        raise ValueError("Expected mesh pair and one target material")
    target=low.data.materials[0]
    originals=list(high.data.materials)
    if target is None or not target.use_nodes or target in originals:
        raise ValueError("Target needs distinct node material")
    if not originals or any(m is None for m in originals): raise ValueError("Missing donor materials")
    if uv_name not in low.data.uv_layers: raise ValueError("Target UV not found")
    if size<16 or margin<0: raise ValueError("Invalid bake dimensions")
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    sc=bpy.context.scene;old_engine=sc.render.engine
    old_uv=low.data.uv_layers.active_index
    old_device=sc.cycles.device; old_samples=sc.cycles.samples
    tree=target.node_tree;old_active=tree.nodes.active
    copied=[]; image=None;tex=None; success=False
    try:
        for i,m in enumerate(originals):
            cp=_emission_material(m,channel);copied.append(cp);high.data.materials[i]=cp
        image=bpy.data.images.new(path.stem,width=size,height=size,alpha=True)
        image.generated_color=(0,0,0,0)
        image.colorspace_settings.name="sRGB" if channel=="Base Color" else "Non-Color"
        tex=tree.nodes.new("ShaderNodeTexImage");tex.image=image;tree.nodes.active=tex
        low.data.uv_layers.active=low.data.uv_layers[uv_name]
        sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=4
        select(low,[high])
        bpy.ops.object.bake(type="EMIT",use_selected_to_active=True,use_cage=use_cage,
            cage_extrusion=extrusion,max_ray_distance=ray,margin=margin,use_clear=True,uv_layer=uv_name)
        image.filepath_raw=str(path);image.file_format="PNG";image.save()
        success=True
        return image
    finally:
        if tex is not None: tree.nodes.remove(tex)
        if not success and image is not None and image.users==0: bpy.data.images.remove(image)
        tree.nodes.active=old_active
        for i,m in enumerate(originals): high.data.materials[i]=m
        for m in copied: bpy.data.materials.remove(m)
        low.data.uv_layers.active_index=old_uv
        sc.cycles.device=old_device;sc.cycles.samples=old_samples;sc.render.engine=old_engine
