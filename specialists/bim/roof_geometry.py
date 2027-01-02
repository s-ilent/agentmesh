"""Gable roofs with optional open interior, skylights and raised clerestories.

The same validated local plan drives the deck opening, sloping roof, glazing,
support contacts, and native light-path probes. All dimensions are metres.
"""
import math
import shapely as sh
from shapely.geometry import box, mapping
from shapely.affinity import affine_transform
from agentmesh.architectural_detail import StairFrame, gable_roof_section, gable_height, skylight_courses
from build import prism, pieces, union

FIELDS={"name","center","length","width","heading_deg","pitch_deg","eave_height",
        "skin_depth","wall_width","open_interior","room","skylights","clerestories","glazed_roof"}

def resolve(spec):
    name=spec["name"]
    if not name or set(spec)-FIELDS:
        raise ValueError("Invalid pitched roof options")
    length=spec["length"];width=spec["width"];wall=spec.get("wall_width",.16)
    if not all(math.isfinite(v) for v in (length,width,wall)) or length<1.5 or not .06<=wall<min(length,width)/4:
        raise ValueError(name+": invalid roof footprint/closure width")
    section=gable_roof_section(width,spec.get("pitch_deg",24),
                                spec.get("eave_height",.28),spec.get("skin_depth",.10))
    frame=StairFrame(tuple(spec["center"]),spec.get("heading_deg",0))
    L=length/2;W=width/2
    local=box(-L,-W,L,W)
    inner=box(-L+wall,-W+wall,L-wall,W-wall)
    # Keep a narrow deck bearing lip inside the full gable closure.
    opening=inner.buffer(-.035,join_style="mitre")
    def world(p):return sh.set_precision(affine_transform(p,frame.affine),1e-7)
    return section,frame,L,W,wall,local,inner,opening,world

def deck_openings(recipe,indoor,allroof,existing):
    """Cut only explicit open roofs, after resolved topology is available."""
    out=[]
    names=set()
    prior=[]
    for spec in recipe.get("pitched_roofs",[]):
        name=spec["name"]
        if name in names:raise ValueError("Duplicate pitched roof")
        names.add(name)
        section,frame,L,W,wall,local,inner,opening,world=resolve(spec)
        footprint=world(local)
        if any(footprint.intersection(p).area>1e-7 for p in prior):
            raise ValueError(name+": overlapping pitched roofs")
        prior.append(footprint)
        if not recipe.get("is_top_storey",False) or not allroof.buffer(1e-7).covers(footprint):
            raise ValueError(name+": roof requires supported top-storey deck")
        if not spec.get("open_interior",False):continue
        owner=spec.get("room")
        if owner not in indoor or not indoor[owner].buffer(-recipe["wall_thickness"]/2-.06).covers(footprint):
            raise ValueError(name+": exposed roof must fit one clear indoor cell")
        cut=world(opening)
        if cut.intersection(existing).area>1e-7:
            raise ValueError(name+": deck opening overlaps another ceiling void")
        out.append(dict(name=name,room=owner,vertices=list(cut.exterior.coords)))
    from compound_roof import deck_openings as compound_openings
    out.extend(compound_openings(recipe,indoor,allroof,existing,prior))
    return out

def receive_roofs(B,recipe,roof_support,z,h,contacts,generated):
    specs=recipe.get("pitched_roofs",[])
    if not specs:return
    if not recipe.get("is_top_storey",False):
        raise ValueError("Pitched roofs require an exposed top-storey deck")
    if recipe.get("roof_parapet"):
        raise ValueError("Pitched roofs and parapets require separate roof zones")
    datum=z+h+recipe["roof_depth"]
    samples=recipe["pitched_roof_samples"]=[]
    interior_samples=recipe["open_roof_samples"]=[]
    glazing_samples=recipe["roof_glazing_samples"]=[]
    for spec in specs:
        name=spec["name"]
        section,frame,L,W,wall,local,inner,opening,world=resolve(spec)
        ring=local.difference(inner)
        exposed=spec.get("open_interior",False)
        required=world(ring if exposed else local)
        if not roof_support.buffer(1e-7).covers(required):
            raise ValueError(name+": pitched roof outside supported deck")
        c,s=frame.axes;ox,oy=frame.origin
        def shaped(g,lower,upper):
            result=[]
            for p in pieces(g):
                mesh=prism(p,0,1)
                vertices=[]
                for u,v,f in mesh.vertices:
                    low=lower(v);high=upper(v)
                    height=datum+low+f*(high-low)
                    vertices.append((ox+c*u-s*v,oy+s*u+c*v,height))
                mesh.vertices=vertices
                if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0:
                    raise ValueError(name+": invalid sloped roof mesh")
                result.append(mesh)
            return result
        zero=lambda v:0.
        underside=lambda v:gable_height(section,v)
        top=lambda v:underside(v)+section["skin_depth"]
        def add(label,cls,g,lower,upper,mat,kind="pitched_roof"):
            return B.add(name+" "+label,cls,None,0,0,z,kind,mat,meshes=shaped(g,lower,upper))
        def bearing(obj,g):
            contacts.append(dict(upper=obj.GlobalId,lower=None,lower_prefix="Ceiling slab",
                                 level=z,z=datum,polygon=mapping(world(g))))
        if "glazed_roof" in spec:
            shape=spec["glazed_roof"].get("shape","gable")
            if shape=="barrel":
                from vault_glazing import receive as receive_glazed_roof
            elif shape=="gable" and "shape" not in spec["glazed_roof"]:
                from glazed_roof import receive as receive_glazed_roof
            else:raise ValueError(name+": unknown glazed roof shape")
            receive_glazed_roof(B,spec,section,frame,L,W,wall,local,inner,opening,datum,z,h,
                                recipe,add,bearing,generated)
            continue
        # Prevalidate skylight openings against the slope and one another.
        lights=[]
        for i,sk in enumerate(spec.get("skylights",[])):
            if set(sk)-{"rect","frame_width","mullion_pitch"}:raise ValueError("Unknown skylight option")
            rect=sk["rect"]
            parts=skylight_courses(rect,sk.get("frame_width",.065),sk.get("mullion_pitch",1.1))
            footprint=box(*rect)
            x,y,X,Y=rect
            if not (y*Y>0 and min(abs(y),abs(Y))>.12 and inner.buffer(-.10).covers(footprint)):
                raise ValueError(name+": skylight crosses ridge, eave or gable")
            if exposed and not opening.buffer(-.05).covers(footprint):
                raise ValueError(name+": skylight outside open ceiling")
            if any(footprint.distance(p)<.08 for p,_,_ in lights):
                raise ValueError(name+": skylights overlap or lack separation")
            lights.append((footprint,parts,i))
        # Clerestory windows occupy the constant-height lower zone of the
        # eave walls. Sloped wall top remains continuous above the head.
        clerestories=[]
        for i,cl in enumerate(spec.get("clerestories",[])):
            if set(cl)-{"side","span","sill","head","frame_width","mullion_pitch"}:
                raise ValueError("Unknown clerestory option")
            side=cl["side"];a,b=cl["span"];lo=cl["sill"];hi=cl["head"]
            if side not in ("north","south") or not (-L+wall+.10<a<b<L-wall-.10):
                raise ValueError(name+": invalid clerestory span")
            if not 0.08<=lo<hi<=section["eave_height"]-.08:
                raise ValueError(name+": clerestory must fit beneath eave")
            y,Y=(W-wall,W) if side=="north" else (-W,-W+wall)
            footprint=box(a,y,b,Y)
            if any(footprint.distance(p)<.08 for p,*_ in clerestories):
                raise ValueError(name+": overlapping clerestories")
            parts=skylight_courses((a,lo,b,hi),cl.get("frame_width",.05),cl.get("mullion_pitch",1.25))
            clerestories.append((footprint,parts,i,lo,hi,y,Y,side))
        count=0
        for i,half in enumerate((box(-L,-W,L,0),box(-L,0,L,W))):
            closure=ring.intersection(half)
            windows=[v for v in clerestories if half.covers(v[0])]
            remaining=closure.difference(union(v[0] for v in windows))
            obj=add(f"gable closure {i+1}","IfcWall",remaining,zero,underside,"GableWall")
            bearing(obj,remaining);count+=1
            for footprint,parts,j,lo,hi,y,Y,side in windows:
                lower=add(f"clerestory {j+1} sill wall","IfcWall",footprint,zero,lambda v:lo,"GableWall")
                bearing(lower,footprint);count+=1
                add(f"clerestory {j+1} head wall","IfcWall",footprint,lambda v:hi,underside,"GableWall");count+=1
                for k,(role,(a,l,b,H)) in enumerate(parts):
                    # Full-depth frame, centered thin glass in the opening.
                    middle=(y+Y)/2;depth=min(.024,wall*.6)
                    shape=box(a,y,b,Y) if role=="frame" else box(a,middle-depth/2,b,middle+depth/2)
                    add(f"clerestory {j+1} {role} {k+1}","IfcMember" if role=="frame" else "IfcPlate",
                        shape,lambda v:l,lambda v:H,"Frame" if role=="frame" else "Glass");count+=1
                    if role=="glass":
                        u=(a+b)/2;v=(l+H)/2
                        outside=Y+.15 if side=="north" else y-.15
                        start=frame.xy(u,outside)
                        direction=(s,-c,0) if side=="north" else (-s,c,0)
                        glazing_samples.append(dict(name=name,origin=[*start,datum+v],direction=direction,
                                                    distance=wall+.20,expected="Glass"))
            holes=[v for v in lights if half.covers(v[0])]
            skin=half.difference(union(p for p,_,_ in holes))
            add(f"sloped skin {i+1}","IfcRoof",skin,underside,top,"PitchedRoof");count+=1
            for _,parts,j in holes:
                for k,(role,rect) in enumerate(parts):
                    shape=box(*rect)
                    # The outer frame is flush with the sloping roof.
                    # Glass is a thinner solid recessed by 15 mm.
                    glass_top=lambda v:top(v)-.015
                    glass_bottom=lambda v:glass_top(v)-min(.025,section["skin_depth"]*.5)
                    add(f"skylight {j+1} {role} {k+1}","IfcMember" if role=="frame" else "IfcPlate",
                        shape,underside if role=="frame" else glass_bottom,
                        top if role=="frame" else glass_top,"Frame" if role=="frame" else "Glass");count+=1
                    if role=="glass":
                        p=shape.centroid
                        xy=frame.xy(p.x,p.y)
                        glazing_samples.append(dict(name=name,origin=[*xy,datum+top(p.y)+.20],
                                                    direction=[0,0,-1],distance=.45,expected="Glass"))
                        if exposed:
                            interior_samples.append(dict(name=name,xy=xy,origin_z=z+h-.30,
                                                         target_z=datum+glass_bottom(p.y),expected="Glass"))
            if exposed:
                air=opening.intersection(half)
                # Model the new volume above the nominal room ceiling.
                add(f"exposed roof air {i+1}","IfcSpace",air,
                    lambda v:-recipe["roof_depth"],underside,None,"space")
        for u in (-L*.75,0,L*.75):
            for v in (-W*.8,-W*.35,W*.35,W*.8):
                from shapely.geometry import Point
                p=Point(u,v)
                if any(q.buffer(.02).covers(p) for q,_,_ in lights):continue
                samples.append(dict(xy=frame.xy(u,v),top=datum+top(v),name=name))
                if exposed and opening.buffer(-.10).covers(p):
                    interior_samples.append(dict(name=name,xy=frame.xy(u,v),origin_z=z+h-.30,
                                                 target_z=datum+underside(v),expected="PitchedRoof"))
        generated.append(dict(name=name,type="gable_roof",components=count,open_interior=exposed,
                              skylights=len(lights),clerestories=len(clerestories),
                              ridge_elevation=datum+section["ridge_height"]+section["skin_depth"],
                              camera_target=list(frame.xy(0,0))))
