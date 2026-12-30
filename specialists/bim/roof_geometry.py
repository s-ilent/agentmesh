"""Gable roof shell on a retained top-storey deck.

Split the exact local footprint and its perimeter closure ring along the
ridge. Generate closed meshes with a planar sloped top/bottom in each half,
using the existing prism triangulator. The underlying flat deck remains the
interior ceiling, so the result is a closed, raised roof/attic assembly.
"""
import math
import shapely as sh
from shapely.geometry import box, mapping
from shapely.affinity import affine_transform
from agentmesh.architectural_detail import StairFrame, gable_roof_section, gable_height
from build import prism, pieces

def receive_roofs(B,recipe,roof_support,z,h,contacts,generated):
    specs=recipe.get("pitched_roofs",[])
    if not specs:return
    if not recipe.get("is_top_storey",False):
        raise ValueError("Pitched roofs require an exposed top-storey deck")
    if recipe.get("roof_parapet"):
        raise ValueError("Pitched roofs and parapets require separate roof zones")
    datum=z+h+recipe["roof_depth"]
    prior=[]
    names=set()
    samples=recipe["pitched_roof_samples"]=[]
    for spec in specs:
        name=spec["name"]
        if not name or name in names or set(spec)-{"name","center","length","width","heading_deg",
                                                   "pitch_deg","eave_height","skin_depth","wall_width"}:
            raise ValueError("Invalid or duplicate pitched roof")
        names.add(name)
        length=spec["length"];width=spec["width"]
        wall=spec.get("wall_width",.16)
        if not all(math.isfinite(v) for v in (length,width,wall)) or length<1.5 or not .06<=wall<min(length,width)/4:
            raise ValueError(name+": invalid roof footprint/closure width")
        section=gable_roof_section(width,spec.get("pitch_deg",24),
                                    spec.get("eave_height",.28),spec.get("skin_depth",.10))
        frame=StairFrame(tuple(spec["center"]),spec.get("heading_deg",0))
        L=length/2;W=width/2
        local=box(-L,-W,L,W)
        world=sh.set_precision(affine_transform(local,frame.affine),1e-7)
        if not roof_support.buffer(1e-7).covers(world) or any(world.intersection(p).area>1e-7 for p in prior):
            raise ValueError(name+": pitched roof outside supported deck or overlaps roof")
        prior.append(world)
        ring=local.difference(box(-L+wall,-W+wall,L-wall,W-wall))
        c,s=frame.axes;ox,oy=frame.origin
        def shaped(g,skin):
            result=[]
            for p in pieces(g):
                mesh=prism(p,0,1)
                vertices=[]
                for v in mesh.vertices:
                    u,y,f=map(float,v)
                    hh=gable_height(section,y)
                    height=datum+hh+f*section["skin_depth"] if skin else datum+f*hh
                    vertices.append((ox+c*u-s*y,oy+s*u+c*y,height))
                # Replace tracked vertex data as a whole, invalidating cached
                # prism bounds, surface area and volume before IFC export.
                mesh.vertices=vertices
                if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0:
                    raise ValueError(name+": invalid sloped roof mesh")
                result.append(mesh)
            return result
        for i,half in enumerate((box(-L,-W,L,0),box(-L,0,L,W))):
            closure=ring.intersection(half)
            wall_obj=B.add(name+f" gable closure {i+1}","IfcWall",None,0,0,z,"pitched_roof",
                           "GableWall",meshes=shaped(closure,False))
            patch=sh.set_precision(affine_transform(closure,frame.affine),1e-7)
            contacts.append(dict(upper=wall_obj.GlobalId,lower=None,lower_prefix="Ceiling slab",
                                 level=z,z=datum,polygon=mapping(patch)))
            B.add(name+f" sloped skin {i+1}","IfcRoof",None,0,0,z,"pitched_roof",
                  "PitchedRoof",meshes=shaped(half,True))
        for u in (-L*.75,0,L*.75):
            for v in (-W*.8,-W*.35,W*.35,W*.8):
                samples.append(dict(xy=frame.xy(u,v),top=datum+gable_height(section,v)+section["skin_depth"],
                                    name=name))
        generated.append(dict(name=name,type="gable_roof",components=4,
                              ridge_elevation=datum+section["ridge_height"]+section["skin_depth"],
                              camera_target=list(frame.xy(0,0))))
