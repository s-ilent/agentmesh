"""Facade articulation receiver on resolved BIM wall footprints.

Geometry is real IFC prism geometry. Decorative pieces are attached to the
outside wall face; the structural envelope, aperture and IFC topology remain
unchanged. All dimensions are metres. No geometry is inferred from renders.
"""
import math
import shapely as sh
from shapely.geometry import Point, LineString, box
from shapely.affinity import affine_transform
from agentmesh.architectural_detail import facade_surround, pilaster_courses
from build import union, pieces

DEFAULTS=dict(surround_width=.09,surround_projection=.10,sill_projection=.20,
              band_height=.13,band_projection=.16,pilaster_width=.20,
              pilaster_projection=.13,pilaster_pitch=2.8,pilaster_flare=.035)

def settings(raw,height):
    if raw is None or raw is False:return None
    if raw is True:raw={}
    if not isinstance(raw,dict) or set(raw)-set(DEFAULTS):
        raise ValueError("Unknown facade articulation option")
    p={**DEFAULTS,**raw}
    if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and
               math.isfinite(v) and v>0 for v in p.values()):
        raise ValueError("Facade articulation dimensions must be positive finite metres")
    if (p["surround_width"]>.35 or p["sill_projection"]<p["surround_projection"]
            or max(p["sill_projection"],p["band_projection"],
                   p["pilaster_projection"]+p["pilaster_flare"])>.60
            or p["band_height"]*2+.4>=height
            or p["pilaster_pitch"]<p["pilaster_width"]+2*p["pilaster_flare"]+.1):
        raise ValueError("Facade articulation exceeds supported section dimensions")
    return p

def boundary_edges(poly):
    edges=[]
    for line in sh.get_parts(poly.boundary):
        for a,b in zip(line.coords,list(line.coords)[1:]):
            if math.dist(a,b)>1e-6:edges.append(LineString(sorted((a,b))))
    return sorted(edges,key=lambda e:tuple(e.coords))

def wall_frame(edge,inside,thickness):
    (x,y),(X,Y)=edge.coords
    L=edge.length
    u,v=(X-x)/L,(Y-y)/L
    mid=edge.interpolate(.5,normalized=True)
    # Determine exterior side from the actual resolved indoor union, not the
    # winding of the recipe or the order of room owners.
    sign=-1 if inside.covers(Point(mid.x-v*.015,mid.y+u*.015)) else 1
    nx,ny=-v*sign,u*sign
    return (u,nx,v,ny,x+nx*thickness/2,y+ny*thickness/2)

def articulate(recipe,cells,indoor,wall,cuts,z,h,guard_keepout,leaf_keepouts,add,*,B=None,identity=None):
    p=settings(recipe.get("facade_articulation"),h)
    if p is None:return
    from agentmesh.exterior_wall import settings as exterior_settings
    exterior=exterior_settings(recipe.get("exterior_assembly"),recipe["wall_thickness"])
    joined=exterior and exterior["joined_surrounds"] and B is not None
    t=recipe["wall_thickness"]
    inside=union(indoor.values())
    envelope=union([inside,wall])
    max_depth=max(p["sill_projection"],p["band_projection"],
                  p["pilaster_projection"]+p["pilaster_flare"])
    # One continuous mitred outside shell handles chamfers, convex and
    # re-entrant corners, including the courtyard. No overlapping wall boxes.
    outer=envelope.buffer(max_depth,join_style="mitre",mitre_limit=3)
    shell=sh.difference(outer,envelope,grid_size=1e-7)
    keepout=union([guard_keepout,*leaf_keepouts])
    planned=[]
    skipped=[]
    emitted={}
    # Expand normal reach, not tangential opening width. An isotropic buffer
    # consumed the narrow solid piers between otherwise valid adjacent bays.
    portal_masks=[]
    for a in recipe["apertures"]:
        edge=LineString(a["segment"])
        (x,y),(X,Y)=edge.coords
        u,v=(X-x)/edge.length,(Y-y)/edge.length
        lateral=max(.075,recipe.get("facade",{}).get("frame_width",.055)+.02)
        reach=t/2+max_depth+.03
        g=affine_transform(box(-lateral,-reach,edge.length+lateral,reach),
                           (u,-v,v,u,x,y))
        portal_masks.append((a["name"],g,a.get("sill",0),a["head"]))
    def aperture_keepout(lo,hi,ignore=None):
        return union(g for name,g,l,u in portal_masks
                     if name!=ignore and z+l-.06<hi and z+u+.06>lo)
    def emit(name,g,lo,hi,material,ignore=None,strict=False):
        if hi<=lo:return
        block=union([keepout,aperture_keepout(lo,hi,ignore),
                     *(q for q,l,u in planned if lo<u-1e-7 and hi>l+1e-7)])
        g=sh.intersection(g,shell,grid_size=1e-7)
        candidate=sh.difference(g,block,grid_size=1e-7)
        if strict and g.symmetric_difference(candidate).area>1e-6:
            skipped.append(name+" (clearance)")
            return
        supported=[]
        for q in pieces(candidate):
            # Discard detached slivers caused by an opening or guard cut.
            # The subsequent IFC readback audit independently checks this.
            if q.area>1e-5 and q.intersection(envelope.buffer(.00005)).area>5e-7:
                supported.append(q)
        if not supported:
            skipped.append(name+" (no supported face)")
            return
        q=union(supported)
        add(name,q,lo,hi,material,"facade")
        planned.append((q,lo,hi))
        emitted[material]=emitted.get(material,0)+1

    for i,a in enumerate(recipe["apertures"]):
        if a["assembly"]!="glass" or a["rooms"][1] in indoor:continue
        edge=LineString(a["segment"])
        transform=wall_frame(edge,inside,t)
        lo=z+a.get("sill",0);hi=z+a["head"]
        width=p["surround_width"]
        if lo-width<z or hi+width>z+h:
            skipped.append(a["name"]+" (surround exceeds storey)")
            continue
        assembled=[]
        for part in facade_surround(edge.length,lo,hi,width,
                                    p["surround_projection"],p["sill_projection"]):
            u,v,l,U,V,H=part.bounds
            g=affine_transform(box(u,v,U,V),transform)
            block=union([keepout,aperture_keepout(l,H,a["name"]),
                         *(q for q,low,high in planned if l<high-1e-7 and H>low+1e-7)])
            if (g.difference(shell.buffer(1e-7)).area>1e-6 or
                    g.intersection(block).area>1e-6):
                assembled=[];break
            assembled.append((part,g,l,H))
        if not assembled:
            skipped.append(a["name"]+" (surround clearance)")
            continue
        if joined:
            import trimesh as tm
            from exterior_details import surround_mesh
            from profile_trim import emit as emit_profile
            from build import cross_section
            data=surround_mesh(a["segment"],lo,hi,width,p["surround_projection"],transform)
            mesh=tm.Trimesh(data["vertices"],data["faces"],process=False)
            # Compare the joined sweep to the prior exact butt-jointed
            # reservation at every height interval before accepting it.
            members=[(g,l,H) for part,g,l,H in assembled if part.name!="sill ledge"]
            heights=sorted({v for _,l,H in members for v in (l,H)})
            for l,H in zip(heights,heights[1:]):
                mid=(l+H)/2
                expected=union(q for q,a0,b0 in members if a0<mid<b0)
                if cross_section(mesh,mid).symmetric_difference(expected).area>1e-6:
                    raise ValueError("Joined surround disagrees with resolved opening")
            emit_profile(B,identity,f"Facade {i:03} joined surround",data,z,"FacadeTrim","facade")
            planned.extend(members)
            emitted["FacadeTrim"]=emitted.get("FacadeTrim",0)+1
            recipe.setdefault("exterior_detail_result",[]).append(dict(name=a["name"],type="surround",junctions=data["junctions"]))
            for part,g,l,H in assembled:
                if part.name=="sill ledge":emit(f"Facade {i:03} {part.name}",g,l,H,"FacadeTrim",ignore=a["name"],strict=True)
        else:
            for part,g,l,H in assembled:
                emit(f"Facade {i:03} {part.name}",g,l,H,"FacadeTrim",ignore=a["name"],strict=True)

    # Upper and lower continuous bands use exact polygon offsets. Clip around
    # windows, doors and prior surrounds; keep real backing under all pieces.
    band_ring=sh.difference(envelope.buffer(p["band_projection"],join_style="mitre",mitre_limit=3),
                            envelope,grid_size=1e-7)
    bh=p["band_height"]
    emit("Facade lower band",band_ring,z,z+bh,"FacadeBand")
    emit("Facade upper band",band_ring,z+h-bh,z+h,"FacadeBand")

    # Reserve all openings plus surrounds, and locate pilasters on remaining
    # straight solid runs. Do not bridge corners or place on glass.
    margin=p["pilaster_width"]/2+p["pilaster_flare"]+p["surround_width"]+.025
    forbidden=union(LineString(a["segment"]).buffer(margin,cap_style="square")
                    for a in recipe["apertures"])
    for i,edge in enumerate(boundary_edges(inside)):
        if edge.length<=2*margin+.10:continue
        safe=LineString([edge.interpolate(margin),edge.interpolate(edge.length-margin)])
        safe=sh.difference(safe,forbidden,grid_size=1e-7)
        transform=wall_frame(edge,inside,t)
        for j,run in enumerate(sh.get_parts(safe)):
            if run.geom_type!="LineString" or run.length<.14:continue
            n=max(1,math.ceil(run.length/p["pilaster_pitch"]))
            for k in range(n):
                center=run.interpolate((k+.5)/n,normalized=True)
                distance=edge.project(center)
                parts=pilaster_courses(p["pilaster_width"],p["pilaster_projection"],
                                       z+bh,z+h-bh,flare=p["pilaster_flare"])
                # All three pieces must fit as a unit, not leave partial bases.
                assembled=[]
                for part in parts:
                    u,v,l,U,V,H=part.bounds
                    g=affine_transform(box(u+distance,v,U+distance,V),transform)
                    block=union([keepout,aperture_keepout(l,H),
                                 *(q for q,low,high in planned if l<high-1e-7 and H>low+1e-7)])
                    if (g.difference(shell.buffer(1e-7)).area>1e-6 or
                            g.intersection(block).area>1e-6):
                        assembled=[];break
                    assembled.append((part,g,l,H))
                name=f"Facade pier {i:02}-{j:02}-{k:02}"
                if not assembled:
                    skipped.append(name+" (clearance)");continue
                for part,g,l,H in assembled:
                    emit(name+" "+part.name,g,l,H,"FacadePier",strict=True)
    if exterior and B is not None:
        from exterior_details import corner_flashing
        corner_flashing(B,identity,recipe,indoor,wall,z,h,union([keepout,*(g for _,g,_,_ in portal_masks)]),planned)
    recipe["facade_articulation_result"]={"generated":emitted,"omitted":skipped}
