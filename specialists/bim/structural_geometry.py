"""Explicit architectural post/beam, canopy and roof-edge assemblies.

Use actual resolved room, floor and roof footprints. IFC geometry is kept
separate from finishes. Contact checks qualify geometry, not structural loads.
"""
import math
import shapely as sh
from shapely.geometry import LineString, Polygon, box, mapping
from shapely.affinity import affine_transform
from agentmesh.architectural_detail import post_beam_layout, canopy_layout
from facade_geometry import wall_frame
from build import union

def receive(B,recipe,cells,indoor,wall,cuts,z,h,*,floor,roof_support,
            guard_keepout,leaf_keepouts):
    t=recipe["wall_thickness"]
    contact=recipe["assembly_contacts"]=[]
    generated=recipe["structural_assemblies_result"]=[]
    approach=recipe["canopy_approach_samples"]=[]
    overhead=[]
    occupied=[]
    names=set()
    def named(name):
        if not isinstance(name,str) or not name.strip() or name in names:
            raise ValueError("Duplicate or empty assembly name")
        names.add(name)
    def solid(name,cls,g,lo,hi,mat):
        if g.is_empty or g.area<1e-7 or hi-lo<.001:
            raise ValueError(name+": empty assembly solid")
        obj=B.add(name,cls,g,lo,hi,z,"architecture",mat)
        return obj.GlobalId,g,lo,hi
    def require(upper,patch,level,*,lower=None,prefix=None):
        # Patch is the actual required contact region, not an AABB.
        if patch.is_empty or patch.area<1e-7:
            raise ValueError("Empty support patch")
        contact.append(dict(upper=upper[0],lower=lower[0] if lower else None,
                            lower_prefix=prefix,level=z,z=level,polygon=mapping(patch)))
    def shape(part,transform):
        x,y,l,X,Y,H=part.bounds
        return sh.set_precision(affine_transform(box(x,y,X,Y),transform),1e-7),z+l,z+H

    # Explicit room-local columns, rather than automatically inventing a grid
    # that might interrupt circulation. Both posts and beam must fit.
    floor_voids=union(Polygon(p) for p in recipe.get("floor_voids",[]))
    ceiling_voids=union(Polygon(p) for p in recipe.get("ceiling_voids",[]))
    doorway_approaches=union(g.buffer(.80,join_style="mitre") for _,g,l,_ in cuts if l==0)
    # Include lower flight approach and intermediate landing; reserve actual
    # ceiling hole and all resolved floor openings.
    stair_space=union([floor_voids,ceiling_voids])
    forbidden=union([doorway_approaches,guard_keepout,stair_space,*leaf_keepouts])
    for spec in recipe.get("column_beams",[]):
        name=spec["name"];named(name)
        if set(spec)-{"name","room","centers","column_size","beam_width","beam_depth"}:
            raise ValueError(name+": unknown column/beam option")
        (x,y),(X,Y)=spec["centers"]
        length=math.hypot(X-x,Y-y)
        if length<=0:raise ValueError(name+": coincident column centers")
        u,v=(X-x)/length,(Y-y)/length
        parts=post_beam_layout(length,spec.get("column_size",.28),
                               spec.get("beam_width",.24),spec.get("beam_depth",.32),h)
        transform=(u,-v,v,u,x,y)
        clear=indoor[spec["room"]].buffer(-t/2-.06,join_style="mitre")
        rows=[(p,*shape(p,transform)) for p in parts]
        plan=union(g for _,g,_,_ in rows)
        if (not clear.buffer(1e-7).covers(plan) or
                plan.intersection(union([forbidden,*occupied])).area>1e-7):
            raise ValueError(name+": column/beam overlaps wall, stair or approach")
        posts=[]
        for p,g,lo,hi in rows:
            obj=solid(name+" "+p.name,"IfcColumn" if p.role=="column" else "IfcBeam",
                      g,lo,hi,"Column" if p.role=="column" else "Beam")
            if p.role=="column":
                if g.difference(floor).area>1e-7:raise ValueError(name+": column lacks floor")
                require(obj,g,z,prefix="Floor finish")
                posts.append(obj)
            else:
                for post in posts:require(obj,g.intersection(post[1]),lo,lower=post)
        overhead.append(plan)
        occupied.append(plan)
        generated.append(dict(name=name,type="post_beam",components=len(rows)))

    # Canopies are deliberately self-supporting and stand off the wall.
    # Explicitly ground-level only, with a new slab outside the existing floor.
    inside=union(indoor.values())
    envelope=union([*cells.values(),wall])
    facade=recipe.get("facade_articulation") or {}
    facade=facade if isinstance(facade,dict) else {}
    facade_reach=max(facade.get("sill_projection",.20),facade.get("band_projection",.16),
                     facade.get("pilaster_projection",.13)+facade.get("pilaster_flare",.035))
    for spec in recipe.get("entrance_canopies",[]):
        name=spec["name"];named(name)
        if not recipe.get("is_ground_storey",False):
            raise ValueError(name+": canopy requires ground storey")
        if set(spec)-{"name","aperture","width_margin","depth","setback","column_size",
                      "height","beam_depth","roof_depth"}:
            raise ValueError(name+": unknown canopy option")
        matches=[a for a in recipe["apertures"] if a["name"]==spec["aperture"]]
        if len(matches)!=1 or matches[0]["assembly"]!="door" or matches[0]["rooms"][1]!="exterior":
            raise ValueError(name+": canopy requires exterior entrance")
        edge=LineString(matches[0]["segment"])
        transform=wall_frame(edge,inside,t)
        opts={k:v for k,v in spec.items() if k not in ("name","aperture")}
        layout=canopy_layout(edge.length,**opts)
        if opts.get("setback",.30)<facade_reach+.02:
            raise ValueError(name+": canopy must clear facade projections")
        if opts.get("height",2.90)>h-.04:
            raise ValueError(name+": canopy exceeds storey")
        pad=sh.set_precision(affine_transform(box(*layout["apron"]),transform),1e-7)
        if pad.intersection(union([envelope,*occupied])).area>1e-6:
            raise ValueError(name+": apron overlaps existing footprint")
        if pad.intersection(envelope.buffer(.00005)).area<1e-6:
            raise ValueError(name+": apron not connected to entrance")
        slab=solid(name+" apron","IfcSlab",pad,z-recipe["slab_depth"],z,"Paving")
        posts=[];beams=[]
        rows=[(p,*shape(p,transform)) for p in layout["parts"]]
        for p,g,lo,hi in rows:
            obj=solid(name+" "+p.name,{"column":"IfcColumn","beam":"IfcBeam","roof":"IfcSlab"}[p.role],
                      g,lo,hi,{"column":"Column","beam":"Beam","roof":"CanopyRoof"}[p.role])
            if p.role=="column":
                require(obj,g,lo,lower=slab);posts.append(obj)
            elif p.role=="beam":
                supports=[post for post in posts if g.intersection(post[1]).area>1e-7]
                if len(supports)!=2:raise ValueError(name+": beam needs two posts")
                for post in supports:require(obj,g.intersection(post[1]),lo,lower=post)
                beams.append(obj)
            else:
                for beam in beams:require(obj,g.intersection(beam[1]),lo,lower=beam)
        occupied.append(pad)
        a,b,c,d,ox,oy=transform
        def xy(u,v):return [a*u+b*v+ox,c*u+d*v+oy]
        approach.extend(xy(*p) for p in layout["approach_samples"])
        generated.append(dict(name=name,type="canopy",components=len(rows)+1,
                              camera_eye=xy(edge.length/2+3.6,opts.get("depth",2.8)+4.5),
                              camera_target=xy(edge.length/2,.4)))

    # Only exposed top-storey roofs are supported by this receiver. The ring
    # follows the actual slab boundary, including courtyard holes and mitres.
    spec=recipe.get("roof_parapet")
    if spec and recipe.get("is_top_storey",False):
        spec={} if spec is True else spec
        if not isinstance(spec,dict) or set(spec)-{"width","height","cap_height","inset"}:
            raise ValueError("Invalid roof parapet settings")
        width=spec.get("width",.22);height=spec.get("height",.65)
        cap=spec.get("cap_height",.08);inset=spec.get("inset",.025)
        if not all(math.isfinite(v) for v in (width,height,cap,inset)) or not (0<2*inset<width and .02<cap<height-.12):
            raise ValueError("Invalid parapet section")
        datum=z+h+recipe["roof_depth"]
        # Base and cap are inside the supported roof edge; the shaft is
        # recessed for a real shadow line. Each ring includes all holes.
        base=sh.difference(roof_support,roof_support.buffer(-width,join_style="mitre"),grid_size=1e-7)
        body=sh.difference(roof_support.buffer(-inset,join_style="mitre"),
                           roof_support.buffer(-(width-inset),join_style="mitre"),grid_size=1e-7)
        if base.is_empty or body.is_empty or body.difference(base).area>1e-7:
            raise ValueError("Roof too narrow for parapet")
        foot=solid("Roof parapet base","IfcWall",base,datum,datum+.10,"Parapet")
        require(foot,base,datum,prefix="Ceiling slab")
        shaft=solid("Roof parapet shaft","IfcWall",body,datum+.10,datum+height-cap,"Parapet")
        require(shaft,body,datum+.10,lower=foot)
        coping=solid("Roof parapet coping","IfcCovering",base,datum+height-cap,datum+height,"ParapetCap")
        require(coping,body,datum+height-cap,lower=shaft)
        generated.append(dict(name="Roof parapet",type="parapet",components=3))
    from roof_geometry import receive_roofs
    receive_roofs(B,recipe,roof_support,z,h,contact,generated)
    from compound_roof import receive as receive_compound
    receive_compound(B,recipe,roof_support,z,h,contact,generated)
    return union(overhead)
