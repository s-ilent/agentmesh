"""Composable procedural PBR layers for the existing material bake path.

All colors are linear RGB, periods and bump distance metres. Mask generators
are material-space patterns, not physically measured wear simulations.
"""
import math
import bpy
from .materials import _rgb,_finite_positive,_node
from .nodegraph import make

def mask_spec(kind,*,period_m=.005,stretch=(1,1,1),name=None):
    period=_finite_positive(period_m,"mask period")
    if len(stretch)!=3:raise ValueError("Expected three stretch factors")
    frequency=[_finite_positive(x,"stretch")/period for x in stretch]
    nodes=[dict(id="scale",type="ShaderNodeVectorMath",properties={"operation":"MULTIPLY"},defaults=[[1,frequency]])]
    links=[["in","Position","scale",0]]
    if kind=="noise":
        nodes.append(dict(id="pattern",type="ShaderNodeTexNoise",defaults={"Scale":1.,"Detail":2.}))
        links += [["scale","Vector","pattern","Vector"],["pattern","Fac","out","Mask"]]
    elif kind=="cells":
        nodes.append(dict(id="pattern",type="ShaderNodeTexVoronoi",defaults={"Scale":1.}))
        links += [["scale","Vector","pattern","Vector"],["pattern","Distance","out","Mask"]]
    elif kind=="weave":
        # Periodic crossing strands in the local XY plane. Directional
        # channels are combined as a height mask, not a physical fabric BSDF.
        nodes.append(dict(id="xy",type="ShaderNodeSeparateXYZ"))
        links.append(["scale","Vector","xy","Vector"])
        for axis in ("X","Y"):
            k=axis.lower()
            nodes.extend([dict(id=k+"phase",type="ShaderNodeMath",properties={"operation":"MULTIPLY"},defaults=[[1,math.tau]]),
                          dict(id=k+"wave",type="ShaderNodeMath",properties={"operation":"COSINE"}),
                          dict(id=k+"abs",type="ShaderNodeMath",properties={"operation":"ABSOLUTE"})])
            links.extend([["xy",axis,k+"phase",0],[k+"phase",0,k+"wave",0],[k+"wave",0,k+"abs",0]])
        nodes.append(dict(id="cross",type="ShaderNodeMath",properties={"operation":"MULTIPLY"}))
        links.extend([["xabs",0,"cross",0],["yabs",0,"cross",1],["cross",0,"out","Mask"]])
    elif kind=="brick":
        nodes.append(dict(id="pattern",type="ShaderNodeTexBrick",defaults={"Scale":1.,"Brick Width":1.,"Row Height":.5,"Mortar Size":.025}))
        links += [["scale","Vector","pattern","Vector"],["pattern","Fac","out","Mask"]]
    else:raise ValueError("Unknown pattern")
    return dict(kind="shader",name=name or "AM "+kind,
                inputs=[dict(name="Position",type="NodeSocketVector")],
                outputs=[dict(name="Mask",type="NodeSocketFloat")],nodes=nodes,links=links)

def apply_layers(material,layers,*,obj=None):
    """Layer color, roughness and metallic via a common clamped mask, with
    optional bump on top of existing normal. Each channel remains directly
    bakeable through the Principled input. Order matters."""
    t=material.node_tree;bs=t.nodes.get("Principled BSDF")
    if bs is None:raise ValueError("Expected Principled material")
    coord=t.nodes.get("Metric coordinates")
    if coord is None:coord=_node(t,"ShaderNodeTexCoord","Metric coordinates")
    for i,layer in enumerate(layers):
        prefix=f"Layer {i+1}"
        if layer["mask"]["kind"] in ("geometry_edge","curvature","height"):
            from .surface_masks import create
            raw=create(t,coord,obj,layer["mask"],prefix)
        else:
            spec=mask_spec(**layer["mask"],name=prefix+" pattern")
            g=_node(t,"ShaderNodeGroup",prefix+" mask");g.node_tree=make(spec)
            t.links.new(coord.outputs["Object"],g.inputs["Position"])
            raw=g.outputs["Mask"]
        lo,hi=layer.get("range",[0.,1.])
        if not math.isfinite(lo+hi) or not 0<=lo<hi<=1:raise ValueError("Invalid mask range")
        opacity=float(layer.get("opacity",1.))
        if not 0<=opacity<=1:raise ValueError("Invalid opacity")
        remap=_node(t,"ShaderNodeMapRange",prefix+" remap");remap.clamp=True
        remap.inputs["From Min"].default_value=lo;remap.inputs["From Max"].default_value=hi
        remap.inputs["To Min"].default_value=0.;remap.inputs["To Max"].default_value=opacity
        t.links.new(raw,remap.inputs["Value"]);mask=remap.outputs["Result"]
        for key,channel in (("color","Base Color"),("roughness","Roughness"),("metallic","Metallic")):
            if key not in layer:continue
            val=layer[key]
            if key=="color":val=(*_rgb(val),1.)
            elif not math.isfinite(val) or not 0<=val<=1:raise ValueError("Invalid PBR value")
            else:val=(val,val,val,1.)
            inp=bs.inputs[channel]
            prior=inp.links[0].from_socket if inp.is_linked else None
            old=inp.default_value
            mix=_node(t,"ShaderNodeMixRGB",prefix+" "+channel);mix.blend_type="MIX"
            mix.inputs[1].default_value=(old,old,old,1.) if isinstance(old,(float,int)) else tuple(old)
            mix.inputs[2].default_value=val
            if prior is not None:t.links.new(prior,mix.inputs[1])
            t.links.new(mask,mix.inputs[0]);t.links.new(mix.outputs["Color"],inp)
        if "relief_m" in layer:
            d=float(layer["relief_m"])
            if not math.isfinite(d) or d<0:raise ValueError("Invalid bump depth")
            if d:
                bump=_node(t,"ShaderNodeBump",prefix+" relief");bump.inputs["Distance"].default_value=d
                bump.inputs["Strength"].default_value=1.
                normal=bs.inputs["Normal"]
                if normal.is_linked:t.links.new(normal.links[0].from_socket,bump.inputs["Normal"])
                t.links.new(mask,bump.inputs["Height"]);t.links.new(bump.outputs["Normal"],normal)
    return material
