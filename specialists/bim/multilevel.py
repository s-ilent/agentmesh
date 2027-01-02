"""Multi-level extension of the existing Homemaker/IFC cell builder.

Per-level cells are resolved by the existing topology bridge; vertical
relationships are derived from intersections of the resolved footprints.
Metric assemblies use the existing prism and architectural_detail routines.
"""
import json, math, sys
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import Polygon, LineString, Point, box
from shapely.affinity import affine_transform
from build import Building, build, union, checked, pieces, cross_section, prism
import trimesh as tm
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from agentmesh.architectural_detail import ceiling_bays,jamb_frame,subtract_rect,StairFrame,switchback_layout,glazing_grid

def lines(g):
    for p in sh.get_parts(g):
        if p.geom_type=="LineString":
            for a,b in zip(p.coords,list(p.coords)[1:]):
                if math.dist(a,b)>1e-6:yield LineString([a,b])

def facade_dimensions(level):
    """Shared per-level defaults for automatic bays and their assemblies."""
    style=dict(window_sill=.32, head_clearance=.40, mullion_pitch=1.65,
               frame_width=.055, glass_depth=.025, frame_depth=.10)
    overrides=level.get("facade",{})
    special={"transoms","opaque_base"}
    if set(overrides)-set(style)-special:
        raise ValueError("Unknown facade dimensions: "+str(sorted(set(overrides)-set(style)-special)))
    style.update({k:v for k,v in overrides.items() if k not in special})
    if not all(math.isfinite(v) and v>0 for v in style.values()):
        raise ValueError("Facade dimensions must be positive finite metres")
    f=style["frame_width"]
    if (style["window_sill"]+style["head_clearance"]+2*f+.10>=level["clear_height"]
            or style["mullion_pitch"]<=2*f+.10
            or style["glass_depth"]>style["frame_depth"]
            or style["frame_depth"]>level["wall_thickness"]):
        raise ValueError("Facade section does not fit wall or glazing")
    style["transoms"]=overrides.get("transoms",[])
    style["opaque_base"]=overrides.get("opaque_base",False)
    if not isinstance(style["transoms"],(tuple,list)) or not isinstance(style["opaque_base"],bool):
        raise ValueError("Facade transoms must be a list and opaque_base a boolean")
    return style

def aperture_layout(level):
    rooms={r["name"]:Polygon(r["vertices"]) for r in level["rooms"]}
    indoors=[r["name"] for r in level["rooms"] if not r.get("outdoor")]
    exterior=union(rooms.values()).boundary
    t=level["wall_thickness"]; h=level["clear_height"]
    style=facade_dimensions(level)
    sill=style["window_sill"]; head=h-style["head_clearance"]
    apertures=[]
    from partitions import interfaces
    rules=interfaces(level,rooms,indoors)
    room_options={r["name"]:r for r in level["rooms"]}
    def add(edge,owners,lo,hi,width,position,kind,leaf="glass"):
        a=edge.interpolate(position-width/2); b=edge.interpolate(position+width/2)
        apertures.append(dict(name=f"{owners[0]}-{owners[1]}-{len(apertures):03}",rooms=owners,
            segment=[list(a.coords[0]),list(b.coords[0])],sill=lo,head=hi,assembly=kind,leaf_material=leaf))
    seen=set()
    for n in indoors:
        for m,p in rooms.items():
            if n==m or frozenset((n,m)) in seen:continue
            edges=list(lines(rooms[n].boundary.intersection(p.boundary)))
            if not edges:continue
            seen.add(frozenset((n,m)))
            edge=max(edges,key=lambda e:e.length)
            rule=rules.get(frozenset((n,m)))
            if rule:
                if rule["mode"]=="solid":continue
                width=rule["width"];center=edge.length*rule["position"];margin=max(.45,t*1.5)
                if center-width/2<margin or center+width/2>edge.length-margin:
                    raise ValueError(n+" / "+m+": partition door does not fit clear span")
                add(edge,[n,m],0,rule["head"],width,center,"door",rule["leaf"])
                if rule["mode"]=="glazed":
                    for start,end in ((margin,center-width/2-margin),
                                      (center+width/2+margin,edge.length-margin)):
                        if end-start>.65:add(edge,[n,m],sill,head,end-start,(start+end)/2,"glass")
                continue
            if edge.length>2.2:
                add(edge,[n,m],0,2.35,1.4,edge.length/2,"door")
            if m not in indoors or level.get("glazed_partitions",False):
                # Broad glazed bays beside the door, with an uncut pier.
                for e in edges:
                    margin=max(.45,t*1.5)
                    if e.equals(edge) and e.length>5:
                        span=(e.length-1.4)/2-2*margin
                        if span>1:
                            for c in (margin+span/2,e.length-margin-span/2):
                                add(e,[n,m],sill,head,span,c,"glass")
        for edge in lines(rooms[n].boundary.intersection(exterior)):
            margin=max(.48,t*2)
            if room_options[n].get("exterior_glazing",True) and edge.length>2.1:
                add(edge,[n,"exterior"],sill,head,edge.length-2*margin,edge.length/2,"glass")
    # Explicit authored aperture overrides: omit automatic windows which
    # overlap a requested entrance. The original builder validates ownership.
    for a in level.get("apertures",[]):
        e=LineString(a["segment"])
        replacements=[]
        for b in apertures:
            line=LineString(b["segment"])
            if not e.buffer(.05).intersects(line):
                replacements.append(b);continue
            if b["assembly"]=="glass":
                for seg in lines(line.difference(e.buffer(.35,cap_style="square"))):
                    if seg.length>1:replacements.append(dict(b,name=b["name"]+f"-{len(replacements)}",segment=list(seg.coords)))
        apertures=replacements
        apertures.append(dict(a,assembly=a.get("assembly","door" if a.get("sill",0)==0 else "glass")))
    return apertures

def detail_assemblies(B,recipe,cells,indoor,wall,cuts,z,h,*,floor,roof_support):
    t=recipe["wall_thickness"]
    style=facade_dimensions(recipe)
    counts={}
    door_trim_cuts=[]
    leaf_keepouts=[]
    partition_pairs={frozenset(q["rooms"]) for q in recipe.get("partition_interfaces",[]) if q.get("mode","glazed")=="glazed"}
    partition_samples=recipe["partition_glass_samples"]=[]
    # Resolve doors against the same projected guards and floor voids that
    # the receiver actually builds. Never suppress an intersection warning.
    guard_keepout=union(LineString(edge).buffer(.065,cap_style="flat")
                        for edge in recipe.get("guards",[]))
    floor_keepout=union(Polygon(p) for p in recipe.get("floor_voids",[]))
    def identity(name):
        counts[name]=counts.get(name,0)+1
        return f'{name} {counts[name]:03}'
    def add(name,g,lo,hi,mat,kind="detail"):
        return B.add(identity(name), "IfcBuildingElementProxy",g,lo,hi,z,kind,mat)
    def rect(name,r,lo,hi,mat,kind="detail"):
        return add(name,box(*r),lo,hi,mat,kind)
    from wall_geometry import clear_room
    from profile_trim import settings as profile_settings,welded_glazing,wall_trim
    profile_config=profile_settings(recipe.get("architectural_profiles"))
    from agentmesh.assembly_hardware import door_mechanisms
    mechanisms=door_mechanisms(recipe)
    if not set(mechanisms)<={a["name"] for a in recipe["apertures"] if a["assembly"]=="door"}:
        raise ValueError("Door mechanisms must name actual door apertures")
    for a in recipe["apertures"]:
        local_t=a.get("wall_thickness",t)
        (x,y),(X,Y)=a["segment"]; length=math.hypot(X-x,Y-y)
        u,v=(X-x)/length,(Y-y)/length
        lo=z+a.get("sill",0);hi=z+a["head"];w=style["frame_width"]
        def framed(name,r,depth,mat,offset=0):
            l,b,R,T=r
            g=affine_transform(box(l,offset-depth/2,R,offset+depth/2),[u,-v,v,u,x,y])
            if a["assembly"]=="door" and b<z+.10 and T>z:
                door_trim_cuts.append(g)
            return add(name,g,b,T,mat)
        if a["assembly"]=="door":
            if mechanisms.get(a["name"],{}).get("kind")=="pocket":
                from pocket_doors import receive as receive_pocket
                forbidden=union([guard_keepout,floor_keepout,*leaf_keepouts])
                keepout=receive_pocket(B,identity,recipe,a,z,w,forbidden)
                from shapely.geometry import shape
                leaf_keepouts.append(keepout);door_trim_cuts.append(shape(a["pocket_frame_keepout"]))
                continue
            # The rough opening is reserved in every wall layer. One
            # continuous frame replaces the three overlapping wall overlays.
            from agentmesh.architectural_detail import seated_door_frame
            from profile_trim import emit as emit_profile
            data=seated_door_frame(a["segment"],lo,hi,w,local_t+.035)
            emit_profile(B,identity,a["name"]+" seated frame",data,z,"Frame","profile_frame")
            for role,r in jamb_frame((0,length),lo,hi,w):
                l,b,R,T=r
                if b<z+.10 and T>z:
                    door_trim_cuts.append(affine_transform(box(l,-(local_t+.035)/2,R,(local_t+.035)/2),[u,-v,v,u,x,y]))
            # Check the exposed face of each jamb from both sides.
            samples=recipe.setdefault("door_frame_samples",[])
            for station in (-w/2,length+w/2):
                for side in (-1,1):
                    reach=(local_t+.035)/2
                    # A sliding leaf parks in front of the jamb. Probe
                    # from within its actual 25 mm frame clearance, not
                    # through the parked leaf. The assembly audit still
                    # checks every door/frame intersection independently.
                    approach=.008 if mechanisms.get(a["name"],{}).get("kind")=="sliding" else .06
                    pos=[x+u*station-v*side*(reach+approach),y+v*station+u*side*(reach+approach),lo+(hi-lo)*.6]
                    samples.append(dict(name=a["name"],origin=pos,direction=[v*side,-u*side,0],distance=approach+.02,
                        target=[x+u*station-v*side*reach,y+v*station+u*side*reach,pos[2]]))
            if a["name"] in mechanisms:
                mechanism=mechanisms[a["name"]]
                from operable_doors import receive as receive_operable
                forbidden=union([guard_keepout,floor_keepout,*leaf_keepouts,
                                 *(g for key,g,l,h in cuts if key!=a["name"] and l==0)])
                if mechanism["kind"]=="sliding":
                    from sliding_doors import receive as receive_sliding
                    keepout=receive_sliding(B,identity,recipe,a,cells,indoor,wall,cuts,z,w,forbidden,mechanism["leaves"])
                elif mechanism["kind"]=="movable":
                    from movable_partitions import receive as receive_movable
                    keepout=receive_movable(B,identity,recipe,a,indoor,wall,cuts,z,forbidden,mechanism["leaves"])
                elif mechanism["kind"]=="folding":
                    from folding_partitions import receive as receive_folding
                    keepout=receive_folding(B,identity,recipe,a,indoor,wall,cuts,z,forbidden,mechanism["leaves"])
                else:
                    keepout=receive_operable(B,identity,recipe,a,cells,wall,cuts,z,w,forbidden,
                                              leaves=mechanism["leaves"],split=mechanism["split"])
                leaf_keepouts.append(keepout);door_trim_cuts.append(keepout)
                continue
            # Fixed open leaves are resolved against available room-side
            # space. Prefer the original hinge and owner, then flip side or
            # hinge if the generated leaf/handle would hit a void or guard.
            preferred=1 if cells[a["rooms"][0]].covers(Point(x-v*.4,y+u*.4)) else -1
            d=local_t/2+.005
            end=d+min(length*.7,.95)
            hinge_offset=max(.055,w)
            def project(l,r,depth0,depth1,side,hinge):
                if hinge: l,r=length-r,length-l
                if side<0: depth0,depth1=-depth1,-depth0
                return affine_transform(box(l,depth0,r,depth1),[u,-v,v,u,x,y])
            from agentmesh.assembly_hardware import hinge_plan,hinge_courses
            hinge_fields=hinge_plan(w,-hinge_offset,(local_t+.035)/2)
            hinge_envelope=union(hinge_fields)
            def hinge_world(g,side,hinge):
                return affine_transform(g,[-u if hinge else u,-v*side,
                                           -v if hinge else v,u*side,
                                           x+(u*length if hinge else 0),y+(v*length if hinge else 0)])
            choice=None
            forbidden=union([guard_keepout,floor_keepout,*leaf_keepouts,
                             *(g for key,g,l,h in cuts if key!=a["name"] and l==0)])
            for hinge,side in ((False,preferred),(False,-preferred),
                               (True,preferred),(True,-preferred)):
                sample=Point(x+u*length/2-v*side*(local_t/2+.12),y+v*length/2+u*side*(local_t/2+.12))
                owner=next((n for n in a["rooms"] if n in cells and cells[n].covers(sample)),None)
                if owner is None:continue
                leaf_box=union([project(-hinge_offset-.07,-hinge_offset,d,end,side,hinge),
                                hinge_world(hinge_envelope,side,hinge)])
                available=clear_room(recipe,owner,cells[owner])
                if not available.buffer(1e-7).covers(leaf_box):continue
                if leaf_box.intersection(forbidden).area>1e-8:continue
                choice=(side,hinge,owner,leaf_box);break
            if choice is None:
                raise ValueError(a["name"]+": no clear open door-leaf position")
            sign,hinge,owner,keepout=choice
            leaf_keepouts.append(keepout)
            a["resolved_leaf"]={"room":owner,"hinge":"end" if hinge else "start"}
            for i,fraction in enumerate((.14,.86)):
                for label,field,L,H in hinge_courses(w,-hinge_offset,(local_t+.035)/2,lo+(hi-lo)*fraction):
                    add(a["name"]+f" hinge {i+1} "+label,hinge_world(field,sign,hinge),L,H,
                        "CabinetHardware","door_hardware")
            recipe.setdefault("hardware_result",[]).append(dict(name=a["name"],hinges=2,knuckles=6,pins=2))
            def leaf(n,l,r,b,T,mat):
                g=project(-hinge_offset-.045,-hinge_offset,l,r,sign,hinge)
                if b<z+.10 and T>z:door_trim_cuts.append(g)
                add(a["name"]+" "+n,g,b,T,mat)
            # A single welded leaf ring, retaining the unequal sill/header
            # widths. The existing open-leaf placement is unchanged.
            outer=box(d,lo+.04,end,hi-.04)
            inner=box(d+.05,lo+.16,end-.05,hi-.10)
            mesh=prism(sh.orient_polygons(outer.difference(inner)),0,.045)
            verts=[]
            for along,Z,depth in mesh.vertices:
                station=-hinge_offset-depth
                if hinge:station=length-station
                side=along*sign
                verts.append((x+u*station-v*side,y+v*station+u*side,Z))
            mesh.vertices=verts
            if mesh.volume<0:mesh.invert()
            B.add(identity(a["name"]+" open leaf frame"),"IfcMember",None,0,0,z,"door_leaf_frame","Frame",meshes=[mesh])
            door_trim_cuts.append(project(-hinge_offset-.045,-hinge_offset,d,end,sign,hinge))
            # A doorway-focused camera in an actual owning indoor room.
            if not recipe.get("door_detail_review"):
                for n in a["rooms"]:
                    if n not in indoor:continue
                    for S in (-1,1):
                        eye=Point(x+u*length*.48-v*S*1.7,y+v*length*.48+u*S*1.7)
                        if clear_room(recipe,n,indoor[n]).buffer(-.1).covers(eye):
                            recipe["door_detail_review"]=dict(eye=[eye.x,eye.y,z+1.48],
                                target=[x+u*length*.40,y+v*length*.40,z+1.34],lens=24)
                            break
                    if recipe.get("door_detail_review"):break
            leaf_role=a.get("leaf_material","glass")
            if leaf_role not in ("glass","solid"):raise ValueError(a["name"]+": invalid door leaf material")
            leaf("open leaf glazing" if leaf_role=="glass" else "open leaf solid panel",
                 d+.05,end-.05,lo+.16,hi-.10,"Glass" if leaf_role=="glass" else "ScreenPanel")
            # Real stand-off grip seated on the metal latch stile, within
            # the same previously reserved leaf/hardware envelope.
            from agentmesh.architectural_detail import door_pull_profile
            data=door_pull_profile(-hinge_offset-.045,end-.025,lo+.87,lo+1.06)
            vertices=[]
            for station,along,Z in data["vertices"]:
                if hinge:station=length-station
                side=along*sign
                vertices.append((x+u*station-v*side,y+v*station+u*side,Z))
            mesh=tm.Trimesh(vertices,data["faces"],process=False)
            if mesh.volume<0:mesh.invert()
            data["vertices"]=mesh.vertices.tolist();data["faces"]=mesh.faces.tolist()
            emit_profile(B,identity,a["name"]+" door pull",data,z,"CabinetHardware","profile_frame")
        else:
            sampled=False
            if "curtain_wall" in a:
                if a["rooms"][1] in indoor:raise ValueError("Curtain wall requires exterior aperture")
                from agentmesh.curtain_wall import curtain_schedule
                schedule=curtain_schedule(length,lo,hi,w,style,a["curtain_wall"])
                recipe.setdefault("curtain_wall_result",[]).append(dict(name=a["name"],
                    panes=sum(role=="pane" for role,_ in schedule),
                    spandrels=sum(role=="spandrel" for role,_ in schedule)))
            else:
                schedule=glazing_grid(length,lo,hi,w,style["mullion_pitch"],
                                      transoms=style["transoms"],opaque_base=style["opaque_base"])
            depth=min(local_t,style["frame_depth"])
            # A small continuous face bevel is fitted to the actual
            # frame depth; retain a full-depth seat at the glazing plane.
            bevel=min(profile_config["frame_chamfer"] if profile_config and profile_config["window_frames"] else .002,
                      w/5,depth/5,max(0.,(depth-min(local_t,style["glass_depth"]))/2-.001))
            seat=min(local_t,style["glass_depth"])
            rebate=min(.006,w/6) if depth-seat>.010 else 0.
            welded_glazing(B,identity,a,z,lo,hi,depth,bevel,schedule,recipe,indoor,
                            seat_depth=seat,rebate=rebate)
            for role,r in schedule:
                if role not in ("pane","spandrel"):continue
                mat={"pane":"Glass","spandrel":"Spandrel"}.get(role,"Frame")
                depth=min(local_t,style["glass_depth"] if role in ("pane","spandrel") else style["frame_depth"])
                framed(a["name"]+" "+role,r,depth,mat)
                if role=="pane" and not sampled and frozenset(a["rooms"]) in partition_pairs:
                    A,b,C,T=r;mid=(A+C)/2
                    px,py=x+u*mid,y+v*mid
                    reach=local_t/2+.16
                    partition_samples.append(dict(name=a["name"],origin=[px-v*reach,py+u*reach,(b+T)/2],
                                                  direction=[v,-u,0],distance=2*reach))
                    sampled=True
    from corner_curtains import receive as receive_corner_curtains
    receive_corner_curtains(B,identity,recipe,indoor,wall,cuts,z,h)
    from facade_geometry import articulate
    from exterior_details import reveals
    reveals(B,identity,recipe,indoor,z,style)
    articulate(recipe,cells,indoor,wall,cuts,z,h,guard_keepout,leaf_keepouts,add,B=B,identity=identity)
    from solar_shades import receive as receive_shades
    receive_shades(B,identity,recipe,indoor,wall,cuts,z,h,guard_keepout,leaf_keepouts)
    from structural_geometry import receive
    overhead=receive(B,recipe,cells,indoor,wall,cuts,z,h,floor=floor,roof_support=roof_support,
                     guard_keepout=guard_keepout,leaf_keepouts=leaf_keepouts)
    from network_geometry import receive as receive_network
    network_keepout,network_occupied,network_rooms=receive_network(B,recipe,indoor,z,h,overhead)
    from services import receive as receive_services
    service_keepout,service_rooms=receive_services(B,recipe,indoor,z,h,overhead,
                                                   network_occupied=network_occupied)
    service_keepout=union([service_keepout,network_keepout])
    service_rooms.update(network_rooms)
    from shapely.geometry import shape
    mounts=union(shape(q) for q in recipe.get("movable_ceiling_mounts",[]))
    if not mounts.is_empty:
        voids=union(Polygon(hole) for hole in recipe.get("ceiling_voids",[]))
        fitted=union(shape(q) for q in recipe.get("fitted_ceiling_mounts",[]))
        if mounts.intersection(union([voids,overhead,service_keepout.difference(fitted)])).area>1e-8:
            raise ValueError("Movable track ceiling mount conflicts with overhead service or void")
        if not roof_support.buffer(1e-7).covers(mounts):
            raise ValueError("Movable track ceiling mount lacks overhead backing")
    from partitions import receive_screens
    screens=receive_screens(B,recipe,indoor,z,h,floor,cuts,guard_keepout,leaf_keepouts,overhead)
    from fitouts import receive as receive_fitouts
    fitout_trim=receive_fitouts(B,recipe,indoor,z,h,floor,cuts,guard_keepout,leaf_keepouts,union([overhead,screens]))
    # Clip the trim against the actual generated door-frame/leaf footprints,
    # not only the nominal aperture. A leaf parked beside the clear opening
    # can intersect the skirting even though every doorway ray is clear.
    door_keepout=union([fitout_trim,*(g.buffer(.005,join_style="mitre") for g in door_trim_cuts)])
    # Base trims follow the actual resolved clear walls, not cell centre lines.
    for n,p in indoor.items():
        clear=clear_room(recipe,n,p)
        if clear.is_empty:continue
        trim=clear.difference(clear.buffer(-.035,join_style="mitre"))
        trim=trim.difference(union(g.buffer(.055,join_style="mitre") for _,g,l,_ in cuts if l==0))
        trim=sh.difference(trim,door_keepout,grid_size=1e-7)
        if profile_config and profile_config["skirting"]:
            blocked=union([door_keepout,*(g.buffer(.055,join_style="mitre") for _,g,l,_ in cuts if l==0),
                           clear.difference(floor),screens])
            wall_trim(B,identity,recipe,n,clear,blocked,z,z,"skirting",
                      profile_config["skirting_depth"],profile_config["skirting_height"],"Skirting")
        else:add(n+" skirting",trim,z,z+.10,"Frame")
        if profile_config and profile_config["chair_rail"]:
            lo=profile_config["chair_elevation"];hi=lo+profile_config["chair_height"]
            blocked=union([guard_keepout,fitout_trim,screens,*leaf_keepouts,
                           *(g.buffer(.055,join_style="mitre") for _,g,l,u in cuts if l<hi and u>lo),
                           floor_keepout])
            wall_trim(B,identity,recipe,n,clear,blocked,z,z+lo,"chair",
                      profile_config["chair_depth"],profile_config["chair_height"],"InteriorMoulding")
        if profile_config and profile_config["cove"]:
            height=profile_config["cove_height"]
            blocked=union([overhead,service_keepout,*(Polygon(hole) for hole in recipe.get("ceiling_voids",[])),
                           *(g.buffer(.055,join_style="mitre") for _,g,l,u in cuts if u>h-height)])
            wall_trim(B,identity,recipe,n,clear,blocked,z,z+h-height,"cove",
                      profile_config["cove_depth"],height,"CeilingCove")
        # Schedule the existing coffer grid in a stable metric bounding frame,
        # then clip the actual pieces to the supported polygon. Unlike choosing
        # only its largest rectangle, this also covers chamfers and L-shaped
        # wings. Keep the small perimeter reveal and real circulation void.
        covered=clear.buffer(-.06,join_style="mitre")
        if covered.is_empty:continue
        x,y,X,Y=covered.bounds
        r=(x,y,X,Y)
        voids=union(Polygon(hole) for hole in recipe.get("ceiling_voids",[]))
        supported=sh.difference(covered,union([voids,overhead,service_keepout]),grid_size=1e-7)
        if supported.is_empty:continue
        # Reserve a service strip only when the entire duct fits. A diagonal
        # corner or stair opening must not be spanned by an exposed duct.
        if n not in service_rooms and Y-y>2 and X-x>1:
            duct=(x+.25,y+.12,X-.25,y+.42)
            if supported.covers(box(*duct)):
                if mounts.intersection(box(*duct)).area>1e-8:
                    raise ValueError("Movable track ceiling mount conflicts with exposed supply duct")
                rect(n+" exposed supply duct",duct,z+h-.28,z+h-.06,"Duct")
                for i in range(1,max(2,int((duct[2]-duct[0])/2))):
                    xx=duct[0]+(duct[2]-duct[0])*i/max(2,int((duct[2]-duct[0])/2))
                    rect(n+" duct collar",(xx-.015,duct[1]-.01,xx+.015,duct[3]+.01),z+h-.29,z+h-.28,"Frame")
                r=(x,y+.58,X,Y)
                supported=sh.intersection(supported,box(*r),grid_size=1e-7)
        regions=[r]
        for hole in recipe.get("ceiling_voids",[]):
            opening=Polygon(hole)
            # Keep rectangular split grids for axis-aligned holes; rotated
            # holes clip exact geometry below, never their oversized AABB.
            if opening.envelope.difference(opening).area<1e-6:
                regions=[s for q in regions for s in subtract_rect(q,opening.bounds)]
        for q in regions:
            if min(q[2]-q[0],q[3]-q[1])<.8:continue
            cover=sh.intersection(supported,box(*q),grid_size=1e-7)
            if cover.is_empty:continue
            detail,bays=ceiling_bays(q,z+h,pitch=(1.6,1.5))
            # Place a service grille only in a fully supported bay.
            service=next((b["index"] for b in bays if cover.covers(box(*b["rect"]))),None)
            if service is not None:
                detail,bays=ceiling_bays(q,z+h,pitch=(1.6,1.5),services=[service])
            for p in detail:
                x0,y0,z0,x1,y1,z1=p.bounds
                g=sh.intersection(box(x0,y0,x1,y1),cover,grid_size=1e-7)
                if not mounts.is_empty:
                    if p.role=="metal" and g.intersection(mounts).area>1e-8:
                        raise ValueError("Movable track ceiling mount conflicts with grille")
                    g=sh.difference(g,mounts,grid_size=1e-7)
                add(n+" "+p.name,g,z0,z1,
                    {"beam":"CeilingBeam","panel":"Ceiling","backing":"Ceiling","metal":"Frame"}[p.role])
            for bay in bays:
                cx,cy,cz=bay["center"]
                light=(cx-.30,cy-.05,cx+.30,cy+.05)
                if not bay["service"] and box(*bay["rect"]).covers(box(*light)) and cover.covers(box(*light)):
                    if mounts.intersection(box(*light)).area>1e-8:
                        raise ValueError("Movable track ceiling mount conflicts with luminaire")
                    rect(n+" recessed luminaire",light,cz-.012,cz,"Light")

    # Stair components are authored once by the lower level, with the opening
    # derived from their run and upper landing in build_multilevel.
    for s in recipe.get("stairs",[]):
        frame=StairFrame(tuple(s["origin"]),s.get("heading_deg",0))
        x,y=0.,0.
        width=s["width"]; run=s["run"]; rise=s["rise"]; count=s["steps"]
        going=run/count; riser=rise/count
        base=z+s.get("base_offset",0.)
        c,si=frame.axes
        ox,oy=frame.origin
        world=np.array([[c,-si,0,ox],[si,c,0,oy],[0,0,1,0],[0,0,0,1]],dtype=float)
        def stair_rect(name,r,lo,hi,mat,kind):
            g=sh.set_precision(affine_transform(box(*r),frame.affine),1e-7)
            return add(name,g,lo,hi,mat,kind)
        # One closed stepped waist with a sloping soffit. Reuse the prism
        # triangulator on the XZ section and rotate into world coordinates.
        def side_solid(name,profile,side0,side1,mat,kind):
            mesh=prism(sh.orient_polygons(Polygon(profile)),side0,side1)
            matrix=np.array([[1,0,0,0],[0,0,1,0],[0,1,0,0],[0,0,0,1]],dtype=float)
            mesh.apply_transform(world@matrix)
            B.add(identity(name),"IfcBuildingElementProxy",None,0,0,z,kind,mat,meshes=[mesh])
        section=[(x,base)]
        for i in range(count):
            top=base+(i+1)*riser-.025
            section.extend([(x+i*going,top),(x+(i+1)*going,top)])
        section.extend([(x+run,base+rise-.34),(x+2*going,base)])
        side_solid(s["name"]+" stepped waist",section,y,y+width,"Concrete","stair")
        for i in range(count):
            top=base+(i+1)*riser
            stair_rect(s["name"]+" tread finish",(x+i*going,y,x+(i+1)*going,y+width),top-.025,top,"Inset","stair")
    for landing in recipe.get("stair_landings",[]):
        g=Polygon(landing["polygon"])
        top=z+landing["base_offset"]
        add(landing["name"]+" support",g,top-.20,top-.025,"Concrete","stair")
        add(landing["name"]+" finish",g,top-.025,top,"Inset","stair")
    from joined_guards import receive as receive_guards
    receive_guards(B,recipe,z,identity)

def build_multilevel(recipe,out,homemaker):
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):raise ValueError("Use an empty output directory")
    defaults={k:v for k,v in recipe.items() if k not in ("levels","stairs","atria","duct_networks")}
    levels=[dict(defaults,**l) for l in recipe["levels"]]
    levels.sort(key=lambda l:l["elevation"])
    from partitions import subdivide
    for level in levels:subdivide(level)
    if len(levels)<2:raise ValueError("Provide multiple levels")
    zs=[l["elevation"] for l in levels]
    if len(set(zs))!=len(zs):raise ValueError("Duplicate elevations")
    B=Building(recipe["name"],zs)
    polygons=[{r["name"]:Polygon(r["vertices"]) for r in l["rooms"]} for l in levels]
    floor_void=[Polygon() for _ in levels]
    ceiling_void=[Polygon() for _ in levels]
    relationships=[]
    atrium_relationships=[]
    for l in levels:
        l["atrium_floor_voids"]=[]
        l["atrium_ceiling_voids"]=[]
        l["atrium_space_extensions"]=[]
        l["atrium_clearance_samples"]=[]
    for i in range(len(levels)-1):
        lower,upper=levels[i:i+2]
        expected=lower["clear_height"]+lower["ceiling_finish"]+upper["slab_depth"]
        if abs(zs[i+1]-zs[i]-expected)>1e-6:
            raise ValueError("Storey pitch must meet lower ceiling and upper slab")
        for n,p in polygons[i].items():
            for m,q in polygons[i+1].items():
                if p.intersection(q).area>1e-6:
                    relationships.append(dict(lower=n,upper=m,area_m2=p.intersection(q).area,elevation=zs[i+1]))
    # An atrium is a deliberate vertical void wholly inside corresponding
    # resolved cells. Keep a walkable perimeter at the upper storey, retain
    # walls and the upper roof, and share the same opening receivers as stairs.
    names=set()
    for spec in recipe.get("atria",[]):
        name=spec["name"]
        if name in names or not name or set(spec)-{"name","from","to","rooms","vertices","perimeter_width"}:
            raise ValueError("Invalid or duplicate atrium")
        names.add(name)
        i=zs.index(spec["from"]);j=zs.index(spec["to"])
        if j!=i+1:raise ValueError(name+": atrium must connect adjacent storeys")
        raw=Polygon(spec["vertices"])
        if not raw.is_valid or raw.is_empty or raw.area<2 or raw.interiors:
            raise ValueError(name+": invalid atrium opening")
        hole=sh.set_precision(raw,1e-7)
        perimeter=spec.get("perimeter_width",1.1)
        if not math.isfinite(perimeter) or perimeter<1.0:
            raise ValueError(name+": insufficient upper perimeter")
        for k in (i,j):
            owner=spec["rooms"][k-i]
            if not any(r["name"]==owner and not r.get("outdoor",False) for r in levels[k]["rooms"]):
                raise ValueError(name+": atrium must join indoor cells")
            room=polygons[k][owner].buffer(-levels[k]["wall_thickness"]/2,join_style="mitre")
            # Retain a usable walkway around the entire opening, not just
            # sufficient area somewhere in the upper cell.
            margin=perimeter+.06 if k==j else .15
            if not room.covers(hole.buffer(margin,join_style="mitre")):
                raise ValueError(name+": atrium exceeds room or perimeter clearance")
        if hole.intersection(floor_void[j]).area>1e-7 or hole.intersection(ceiling_void[i]).area>1e-7:
            raise ValueError(name+": overlapping atrium")
        floor_void[j]=union([floor_void[j],hole]);ceiling_void[i]=union([ceiling_void[i],hole])
        vertices=list(hole.exterior.coords)
        levels[i]["atrium_ceiling_voids"].append(dict(name=name,room=spec["rooms"][0],vertices=vertices))
        levels[j]["atrium_floor_voids"].append(dict(name=name,room=spec["rooms"][1],vertices=vertices))
        # Nominal cell topology remains closed for Homemaker. IFC room space
        # is split above the void, and an explicit air-space bridges the
        # floor/ceiling layer between levels.
        levels[i]["atrium_space_extensions"].append(dict(name=name,vertices=vertices,
             bottom=zs[i]+levels[i]["clear_height"],top=zs[j]))
        for edge in lines(hole.boundary):
            if edge.length>.10:
                levels[j].setdefault("guards",[]).append(list(edge.coords))
        # Sample points across the aperture, strictly inside its edge.
        x,y,X,Y=hole.bounds
        interior=hole.buffer(-.18)
        samples=[]
        for fx in (.2,.5,.8):
            for fy in (.2,.5,.8):
                p=Point(x+(X-x)*fx,y+(Y-y)*fy)
                if interior.covers(p):samples.append(list(p.coords[0]))
        if not samples:
            p=interior.representative_point()
            if p.is_empty:raise ValueError(name+": atrium has no clear interior")
            samples=[list(p.coords[0])]
        levels[i]["atrium_clearance_samples"].append(dict(name=name,xy=samples,
            clear_to=zs[j]+levels[j]["clear_height"]-.25))
        atrium_relationships.append(dict(name=name,lower=spec["rooms"][0],upper=spec["rooms"][1],
            from_elevation=zs[i],to_elevation=zs[j],area_m2=hole.area,
            clear_height_m=zs[j]+levels[j]["clear_height"]-zs[i],vertices=vertices))
    for s0 in recipe.get("stairs",[]):
        s=dict(s0)
        i=zs.index(s["from"]);j=zs.index(s["to"])
        if j!=i+1:raise ValueError("Stairs must connect adjacent elevations")
        s["rise"]=zs[j]-zs[i]
        frame=StairFrame(tuple(s["origin"]),s.get("heading_deg",0))
        run=s["run"];width=s["width"]
        if not all(math.isfinite(v) for v in (run,width,s["rise"])) or min(run,width,s["rise"])<=0:
            raise ValueError("Invalid stair dimensions")
        def footprint(rect):
            return sh.set_precision(affine_transform(box(*rect),frame.affine),1e-7)
        def edges(local):
            return [[frame.xy(*a),frame.xy(*b)] for a,b in local]
        kind=s.get("layout","straight")
        if kind=="switchback":
            plan=switchback_layout(frame,run,width,s["rise"],
                                   gap=s.get("gap",.24),landing_depth=s.get("landing_depth"))
            hole=footprint(plan["hole"])
            clearance=footprint(plan["clearance"])
            flights=[dict(s,**flight,name=s["name"]+f" flight {n+1}") for n,flight in enumerate(plan["flights"])]
            landing=dict(name=s["name"]+" intermediate landing",
                         polygon=list(footprint(plan["landing"]).exterior.coords),
                         base_offset=s["rise"]/2,guards=edges(plan["landing_guards"]),
                         samples=[frame.xy(*p) for p in plan["turn_samples"]])
            guards=edges(plan["upper_guards"])
        elif kind=="straight":
            s["steps"]=math.ceil(s["rise"]/.18)
            if run/s["steps"]<.25 or width<1.1:raise ValueError("Stair tread/width insufficient")
            hole=footprint((-.10,-.09,run,width+.09))
            clearance=footprint((-.15,-.12,run+1.1,width+.12))
            flights=[s];landing=None
            guards=edges([((-.1,-.09),(run,-.09)),
                          ((-.1,width+.09),(run,width+.09)),
                          ((-.1,-.09),(-.1,width+.09))])
        else:
            raise ValueError("Unknown stair layout: "+str(kind))
        for k in (i,j):
            p=polygons[k][s["rooms"][k-i]].buffer(-levels[k]["wall_thickness"]/2)
            if not p.covers(clearance):
                raise ValueError(s["name"]+": stair/landing outside clear room")
        if hole.intersection(floor_void[j]).area>1e-7 or hole.intersection(ceiling_void[i]).area>1e-7:
            raise ValueError(s["name"]+": stair opening overlaps another flight")
        floor_void[j]=union([floor_void[j],hole]);ceiling_void[i]=union([ceiling_void[i],hole])
        levels[i].setdefault("stairs",[]).extend(flights)
        if landing:levels[i].setdefault("stair_landings",[]).append(landing)
        # Reserve the entire upper guard for door and fitout coordination,
        # but emit it once as part of the lower storey's stair assembly.
        from agentmesh.architectural_detail import stair_exit_guard
        exit=stair_exit_guard(frame,run,width,layout=kind,gap=s.get("gap",.24),
                              landing_depth=s.get("landing_depth"))
        flights[0]["exit_guard"]=exit
        joined_edges=list(zip(exit["path"],exit["path"][1:]))
        levels[j].setdefault("guards",[]).extend(joined_edges)
        levels[j].setdefault("joined_exit_edges",[]).extend(joined_edges)
    from network_geometry import prepare as prepare_networks
    prepare_networks(recipe,levels,polygons,floor_void,ceiling_void)
    records=[];reports=[];topologies=[]
    for i,l in enumerate(levels):
        l["is_ground_storey"]=i==0
        l["is_top_storey"]=i==len(levels)-1
        l["apertures"]=aperture_layout(l)
        l["ceiling_voids"]=[list(p.exterior.coords) for p in pieces(ceiling_void[i])]
        l["floor_voids"]=[list(p.exterior.coords) for p in pieces(floor_void[i])]
        footprint=union(polygons[i].values())
        # Upper outdoor terrace edges at exposed perimeter only.
        if i>0:
            for r in l["rooms"]:
                if r.get("outdoor"):
                    for e in lines(polygons[i][r["name"]].boundary.intersection(footprint.boundary)):
                        # Shorten end points so cap joins don't clash.
                        if e.length>.5:
                            l.setdefault("guards",[]).append([list(e.interpolate(.18).coords[0]),list(e.interpolate(e.length-.18).coords[0])])
        omit=Polygon()
        if i+1<len(levels):
            up=levels[i+1];p=polygons[i+1]
            omit=union([*p.values(),*(p[r["name"]].boundary.buffer(up["wall_thickness"]/2,join_style="mitre") for r in up["rooms"] if not r.get("outdoor"))])
        folder=out/f"level-{i:02}"
        rows,report,topo=build(l,folder,homemaker,building=B,floor_void=floor_void[i],
                              ceiling_void=ceiling_void[i],roof_omit=omit,decorate=detail_assemblies)
        for r in rows:
            r["name"]=f"L{i:02} | "+r["name"]
            r["component_id"]=r["name"]
        records.extend(rows);reports.append(report);topologies.append(topo)
    B.file.write(str(out/"building.ifc"))
    from agentmesh.architectural_finish import resolve_profiles
    (out/"material_profiles.json").write_text(json.dumps(resolve_profiles(recipe.get("material_profiles",{})),indent=2))
    (out/"meshes.json").write_text(json.dumps(records))
    # Portable, engine-independent motion metadata. Coordinates are the
    # building's metre-scale Z-up basis; export adapters convert axes.
    mechanisms={}
    for row in records:
        meta=row.get("door_motion")
        if not meta:continue
        key=meta["id"]
        node=mechanisms.setdefault(key,dict(meta,kind=meta.get("kind","rotate"),members=[]))
        node["members"].append(dict(name=row["name"],guid=row["guid"]))
    (out/"door_motion.json").write_text(json.dumps(dict(schema=1,units="m",up="Z",initial_pose="open",controllers=list(mechanisms.values())),indent=2))
    (out/"topology.json").write_text(json.dumps({"levels":topologies,"vertical_relationships":relationships,"atria":atrium_relationships},indent=2))
    (out/"resolved_recipe.json").write_text(json.dumps(levels,indent=2))
    lights=[dict(q,id=f'{l["elevation"]:g}/'+q["id"]) for l in levels for q in l.get("architectural_lights",[])]
    (out/"architectural_lights.json").write_text(json.dumps(dict(schema=1,units="m",up="Z",lights=lights),indent=2))
    report={"architectural_lights":len(lights),"status":"passed","levels":reports,"vertical_relationships":relationships,
            "solids":len(records),"triangles":sum(len(r["faces"]) for r in records),
            "atria":atrium_relationships}
    # The intersection audit is part of a normal multi-level build, not an
    # optional CI-only diagnostic. Persist the evidence even on failure.
    from audit_assembly import audit, facade_attachment, assembly_contacts,audit_door_motion
    intersections=audit(records)
    motion_audit=audit_door_motion(records)
    report["door_motion_audit"]=motion_audit
    attachment=facade_attachment(records)
    report["facade_attachment"]=attachment
    support=assembly_contacts(records,[c for l in levels for c in l.get("assembly_contacts",[])])
    report["assembly_contacts"]=support
    from network_geometry import audit_sections
    network_audit=audit_sections(records,levels)
    report["network_sections"]=network_audit
    report["duct_networks"]=[q for l in levels for q in l.get("network_result",[])]
    report["access_floors"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("access_floor_result",[])]
    report["fitouts"]=[q for l in levels for q in l.get("fitout_result",[])]
    report["room_subdivisions"]=[q for l in levels for q in l.get("subdivision_result",[])]
    report["privacy_screens"]=[q for l in levels for q in l.get("screen_result",[])]
    report["wall_sections"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("wall_section_result",[])]
    report["joined_guards"]=[q for l in levels for q in l.get("joined_guard_result",[])]
    report["curtain_walls"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("curtain_wall_result",[])]
    report["solar_shades"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("solar_shade_result",[])]
    report["corner_curtains"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("corner_curtain_result",[])]
    report["welded_glazing"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("welded_glazing_result",[])]
    report["door_hardware"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("hardware_result",[])]
    report["architectural_profiles"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("profile_trim_result",[])]
    report["exterior_layers"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("exterior_assembly_result",[])]
    report["exterior_details"]=[dict(q,elevation=l["elevation"]) for l in levels for q in l.get("exterior_detail_result",[])]
    (out/"intersections.json").write_text(json.dumps(intersections,indent=2))
    report["intersection_audit"]=intersections["counts"]
    report["intersection_scope"]=intersections["scope"]
    if intersections["counts"].get("unexpected",0) or attachment["unsupported"] or support["failed"] or network_audit["failed"] or motion_audit["failed"]:
        report["status"]="failed"
    (out/"validation.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    if report["status"]!="passed":
        raise ValueError("Assembly intersection or support/attachment failure; see validation.json and intersections.json")
