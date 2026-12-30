"""Room-local architectural fitouts, using the shared metric geometry receiver."""
import math
import shapely as sh
import trimesh as tm
from shapely.geometry import box,Polygon,Point,LineString,mapping
from shapely.affinity import affine_transform
from agentmesh.architectural_detail import StairFrame
from agentmesh.fitout_plan import casework,panel_courses,basin_profile,furniture_parts
from build import union,pieces

GRID=1e-7
def diff(a,b):return sh.difference(a,b,grid_size=GRID)

def receive(B,recipe,indoor,z,h,floor,cuts,guard_keepout,leaf_keepouts,overhead):
    specs=recipe.get("fitouts",[])
    if not specs:return Polygon()
    t=recipe["wall_thickness"]
    names=set();occupied=[];access=[];trim=[];reports=[];probes=[]
    recipe["fitout_result"]=reports;recipe["fitout_samples"]=probes
    # Treat circulation openings and actual open leaves as forbidden volumes.
    approach=union(g.buffer(.85,join_style="mitre") for _,g,lo,_ in cuts if lo==0)
    forbidden=union([approach,guard_keepout,*leaf_keepouts,overhead,
                     *(Polygon(p) for p in recipe.get("floor_voids",[])),
                     *(Polygon(p) for p in recipe.get("ceiling_voids",[]))])
    for spec in specs:
        name=spec["name"];kind=spec["kind"];room=spec["room"]
        if not name or name in names or room not in indoor:
            raise ValueError("Invalid or duplicate fitout identity")
        names.add(name)
        common={"name","kind","room","origin","heading_deg","width","height","access"}
        extra={"casework":{"depth","bays","shelves","board","plinth","front","worktop"},
               "vanity":{"depth","bays","board","plinth","front","worktop","basin_width","basin_depth","bowl_depth","mirror","light"},
               "kitchen":{"depth","bays","board","plinth","front","worktop","shelves","cooktop","backsplash","light"},
               "toilet":{"depth"},"table":{"depth"},"bench":{"depth"},
               "panelling":{"pitch","joint","thickness","bottom"},
               "display":{"depth","bays","shelves","board","plinth","worktop"}}
        if kind not in extra or set(spec)-common-extra[kind]:
            raise ValueError(name+": unknown fitout kind/options")
        frame=StairFrame(tuple(spec["origin"]),spec.get("heading_deg",0))
        width=spec["width"];height=spec["height"];clear=indoor[room].buffer(-t/2,join_style="mitre")
        def world(g):return sh.set_precision(affine_transform(g,frame.affine),GRID)
        def xy(u,v):return frame.xy(u,v)
        if not all(math.isfinite(v) for v in (width,height)) or not .25<=width<=8 or not .25<=height<=h-.12:
            raise ValueError(name+": fitout height or width outside room")
        bottom=spec.get("bottom",.12) if kind=="panelling" else 0.
        extra_height=(spec.get("mirror",0)+.06 if kind=="vanity" and spec.get("mirror") else
                      spec.get("backsplash",0)+.05 if kind=="kitchen" and spec.get("backsplash") else 0)
        if not math.isfinite(bottom+extra_height) or bottom<0 or bottom+height+extra_height>h-.10:
            raise ValueError(name+": invalid fitout bottom")
        depth=spec.get("thickness",.025) if kind=="panelling" else spec.get("depth",.55)
        footprint=world(box(0,0,width,depth)) if kind=="panelling" else world(box(-.012,-.012,width+.012,depth+.060))
        aisle=spec.get("access",0.85 if kind!="panelling" else .35)
        if not math.isfinite(aisle) or aisle<.30 or aisle>2:
            raise ValueError(name+": invalid access depth")
        front=world(box(0,depth+.065,width,depth+.065+aisle))
        if not clear.buffer(1e-7).covers(footprint) or not clear.covers(front):
            raise ValueError(name+": fitout or access outside clear room")
        if footprint.intersection(forbidden).area>1e-7 or front.intersection(forbidden).area>1e-7:
            raise ValueError(name+": fitout conflicts with door, structure or void")
        if any(footprint.intersection(g).area>1e-7 for g in [*occupied,*access]) or any(front.intersection(g).area>1e-7 for g in occupied):
            raise ValueError(name+": fitout blocks another unit or access")
        if kind=="panelling":
            # Only solid wall-backed cladding. Do not panel over glass or doors.
            back=world(box(0,-.005,width,0))
            if back.intersection(clear).area>1e-7 or back.difference(indoor[room]).area>1e-7:
                raise ValueError(name+": wall panel back must meet clear wall face")
            if any(max(lo,bottom)<min(hi,bottom+height) and g.intersection(footprint.buffer(.07)).area>1e-7 for _,g,lo,hi in cuts):
                raise ValueError(name+": panelling overlaps wall opening")
        elif footprint.difference(floor).area>1e-7:
            raise ValueError(name+": unit lacks finished floor support")
        occupied.append(footprint);access.append(front)
        if bottom<.10:trim.append(footprint.buffer(.005))
        count=0
        def emit(label,g,lo,hi,role,cls="IfcFurniture",meshes=None):
            nonlocal count
            if hi-lo<.0001:return
            if meshes is not None:
                B.add(name+" "+label,cls,None,0,0,z,"fitout_curved",role,meshes=meshes);count+=1;return
            for i,p in enumerate(pieces(g)):
                B.add(name+" "+label+(f" piece {i+1}" if i else ""),cls,p,z+lo,z+hi,z,"fitout",role);count+=1
        def block(part,role,cls="IfcFurniture"):
            x,y,l,X,Y,H=part.bounds
            emit(part.name,world(box(x,y,X,Y)),bottom+l,bottom+H,role,cls)
        def probe(label,u,v,origin,target,role):
            x,y=xy(u,v)
            probes.append(dict(name=name+" "+label,origin=[x,y,z+origin],target=z+target,
                               direction=[0,0,1 if target>origin else -1],expected=role))
        if kind=="panelling":
            for part in panel_courses(width,height,spec.get("pitch",.45),joint=spec.get("joint",.006),thickness=depth):
                block(part,"InteriorPanel","IfcCovering")
        elif kind in ("table","bench"):
            for part in furniture_parts(kind,width,depth,height):
                block(part,"CabinetWood" if part.role=="top" else "CabinetHardware")
            probe("top",width*.5,depth*.5,height+.12,height,"CabinetWood")
        elif kind=="toilet":
            if not .38<=width<=.55 or not .65<=depth<=.85 or not .73<=height<=.92:
                raise ValueError(name+": invalid toilet dimensions")
            # Rounded pedestal, open ceramic bowl, separate seat and cistern.
            # Bowl cross-sections taper to a smaller inner bottom.
            from shapely.geometry import Point
            def rounded(x,y,X,Y,radius):
                return box(x+radius,y+radius,X-radius,Y-radius).buffer(radius,quad_segs=8)
            cx=width/2;cy=depth*.64;top=.425;bottom_bowl=.24
            pedestal=rounded(width*.23,depth*.30,width*.77,depth*.87,.055)
            emit("pedestal",world(pedestal),0,bottom_bowl,"SanitaryCeramic","IfcSanitaryTerminal")
            n=32;verts=[];faces=[]
            def ring(rx,ry,zz):
                for k in range(n):
                    a=2*math.pi*k/n
                    verts.append((*xy(cx+rx*math.cos(a),cy+ry*math.sin(a)),z+zz))
            # Closed solid bowl wall with a floor and a continuous rim.
            for rx,ry,zz in ((width*.13,depth*.11,bottom_bowl),(width*.31,depth*.21,.30),
                             (width*.48,depth*.30,top),(width*.40,depth*.25,top),
                             (width*.25,depth*.16,.31),(width*.10,depth*.08,.277),
                             (width*.10,depth*.08,bottom_bowl)):
                ring(rx,ry,zz)
            rings=len(verts)//n
            for i in range(rings):
                for k in range(n):
                    a=i*n+k;b=i*n+(k+1)%n;c=((i+1)%rings)*n+(k+1)%n;d=((i+1)%rings)*n+k
                    faces.extend([(a,b,c),(a,c,d)])
            mesh=tm.Trimesh(verts,faces,process=False)
            if mesh.volume<0:mesh.invert()
            if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0:
                raise ValueError(name+": invalid toilet bowl")
            emit("bowl",None,bottom_bowl,top,"SanitaryCeramic","IfcSanitaryTerminal",meshes=[mesh])
            from shapely.affinity import scale
            outer=scale(Point(cx,cy).buffer(1,quad_segs=8),width*.475,depth*.295)
            inner=scale(Point(cx,cy).buffer(1,quad_segs=8),width*.39,depth*.24)
            emit("seat",world(diff(outer,inner)),top,top+.025,"SanitarySeat","IfcSanitaryTerminal")
            tank=rounded(.025,.015,width-.025,depth*.285,.035)
            emit("cistern support",world(tank),0,top,"SanitaryCeramic","IfcSanitaryTerminal")
            emit("cistern",world(tank),top,height-.025,"SanitaryCeramic","IfcSanitaryTerminal")
            emit("cistern lid",world(tank),height-.025,height,"SanitaryCeramic","IfcSanitaryTerminal")
            emit("flush button",world(Point(cx,depth*.14).buffer(.027,quad_segs=8)),height,height+.008,"CabinetHardware","IfcSanitaryTerminal")
            probe("seat",cx+width*.43,cy,top+.10,top+.025,"SanitarySeat")
        else:
            options={k:spec[k] for k in ("bays","shelves","board","plinth","front","worktop") if k in spec}
            if kind=="vanity":options.update(shelves=0);options.setdefault("front","doors")
            if kind=="display":options["front"]="open"
            if kind=="kitchen":options.setdefault("front","doors")
            parts=casework(width,depth,height,**options)
            colors={"kick":"CabinetKick","carcass":"CabinetWood","back":"CabinetBack","front":"CabinetFront",
                    "hardware":"CabinetHardware","top":"Countertop"}
            if kind=="vanity":
                bw=spec.get("basin_width",.48);bd=spec.get("basin_depth",.37);bh=spec.get("bowl_depth",.14)
                rim=.035;profile=basin_profile(bw,bd,bh,rim=rim)
                cx=width/2;cy=depth/2
                # Sink occupies one clear bay; the central partition is
                # intentionally forbidden rather than silently cut.
                bays=options.get("bays",3);board=options.get("board",.022)
                if bays%2==0 or (width-(bays+1)*board)/bays<bw+.045 or bd>depth-.08:
                    raise ValueError(name+": basin requires sufficiently wide central bay")
                # Continuous rounded rectangular bowl with real drain.
                # Rings share vertices, top rim and bottom return are
                # triangulated as annular bands.
                n=32;vertices=[];faces=[]
                def loop(w,d,zz,power):
                    for k in range(n):
                        a=2*math.pi*k/n;co=math.cos(a);si=math.sin(a)
                        u=cx+w/2*math.copysign(abs(co)**power,co)
                        v=cy+d/2*math.copysign(abs(si)**power,si)
                        x,y=xy(u,v);vertices.append((x,y,z+zz))
                # inner bowl, top rim, outer bowl, bottom drain return
                for q,zz,ww,dd in profile:loop(ww,dd,height+zz,.55+.45*(1-q))
                loop(bw,bd,height,.55)
                loop(bw,bd,height-.022,.55)
                for q,zz,ww,dd in reversed(profile):loop(ww+.016,dd+.016,height+zz-.012,.55+.45*(1-q))
                rings=len(vertices)//n
                for i in range(rings):
                    for k in range(n):
                        a=i*n+k;b=i*n+(k+1)%n;c=((i+1)%rings)*n+(k+1)%n;d=((i+1)%rings)*n+k
                        faces.extend([(a,b,c),(a,c,d)])
                mesh=tm.Trimesh(vertices,faces,process=False)
                if mesh.volume<0:mesh.invert()
                if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0:
                    raise ValueError(name+": invalid basin shell")
                # The top cut is an exact projected outer rim loop. Sink
                # and counter butt at the rim without coincident volume.
                idx=len(profile)*n
                hole=sh.set_precision(Polygon([(v[0],v[1]) for v in vertices[idx:idx+n]]),GRID)
                for part in parts:
                    if part.role=="top":
                        x,y,l,X,Y,H=part.bounds
                        emit(part.name,diff(world(box(x,y,X,Y)),hole),l,H,"Countertop")
                    else:block(part,colors[part.role])
                emit("ceramic basin",None,0,height,"SanitaryCeramic","IfcSanitaryTerminal",meshes=[mesh])
                # Compact mixer, square base and over-basin spout.
                tap_y=cy-bd/2-.038
                emit("mixer base",world(box(cx-.028,tap_y-.025,cx+.028,tap_y+.025)),height,height+.018,"CabinetHardware","IfcSanitaryTerminal")
                emit("mixer stem",world(box(cx-.015,tap_y-.015,cx+.015,tap_y+.015)),height+.018,height+.17,"CabinetHardware","IfcSanitaryTerminal")
                emit("mixer spout",world(box(cx-.014,tap_y+.015,cx+.014,cy-.035)),height+.145,height+.17,"CabinetHardware","IfcSanitaryTerminal")
                probe("counter",width*.15,depth*.5,height+.12,height,"Countertop")
                # A clear vertical drain path distinguishes a real bowl
                # from a surface depression with a blocked drain.
                x,y=xy(cx,cy)
                probes.append(dict(name=name+" open basin drain",origin=[x,y,z+height+.03],
                                   direction=[0,0,-1],distance=bh+.06,expected=None,check_floor=False))
                q0,zz0,w0,_=profile[3];q1,zz1,w1,_=profile[4]
                probe("inner bowl",cx+(w0+w1)/4,cy,height+.05,
                      height+(zz0+zz1)/2,"SanitaryCeramic")
                mirror=spec.get("mirror",0)
                if mirror:
                    if not .35<=mirror<=1.20 or depth<.45:raise ValueError(name+": invalid vanity mirror")
                    # Mirror assembly stands on the countertop; rear panel
                    # and glazing share faces, not overlapping volumes.
                    emit("mirror backing",world(box(.04,.003,width-.04,.031)),height,height+mirror,"CabinetWood")
                    emit("mirror glass",world(box(.075,.031,width-.075,.037)),height+.035,height+mirror-.035,"Mirror")
                    if spec.get("light",False):
                        emit("mirror light housing",world(box(.08,.003,width-.08,.048)),height+mirror,height+mirror+.045,"CabinetHardware")
                        emit("mirror light diffuser",world(box(.10,.048,width-.10,.056)),height+mirror+.008,height+mirror+.037,"Light")
            else:
                for part in parts:block(part,colors[part.role])
                probe("worktop",width*.15,depth*.5,height+.12,height,"Countertop")
                if kind=="kitchen":
                    splash=spec.get("backsplash",0)
                    if splash:
                        if not .15<=splash<=.65:raise ValueError(name+": invalid backsplash")
                        # Physically joined upstand on the counter rear edge.
                        emit("backsplash",world(box(0,0,width,.026)),height,height+splash,"WetTile")
                        if spec.get("light",False):
                            emit("task light housing",world(box(.08,0,width-.08,.060)),height+splash,height+splash+.035,"CabinetHardware")
                            emit("task light diffuser",world(box(.10,.026,width-.10,.060)),height+splash-.012,height+splash,"Light")
                    if spec.get("cooktop",False):
                        if width<1.55 or depth<.5:raise ValueError(name+": cooktop requires wider counter")
                        center=width*.72;d=depth*.51
                        hob=box(center-.30,d-.225,center+.30,d+.225)
                        emit("cooktop glass",world(hob),height,height+.012,"Cooktop")
                        for i,dx in enumerate((-.15,.15)):
                            for j,dy in enumerate((-.105,.105)):
                                outer=Point(center+dx,d+dy).buffer(.081,quad_segs=12)
                                inner=Point(center+dx,d+dy).buffer(.077,quad_segs=12)
                                emit(f"hob ring {i+1}-{j+1}",world(diff(outer,inner)),height+.012,height+.013,"CabinetHardware")
                        probe("cooktop",center,d,height+.10,height+.012,"Cooktop")
        # Native floor/clearance sample at the standing location.
        p=front.representative_point()
        probes.append(dict(name=name+" standing access",origin=[p.x,p.y,z+.02],direction=[0,0,1],distance=min(2.05,h-.12),expected=None))
        # Prefer an oblique review from a point in clear room space, with
        # enough distance to show the unit instead of cropping its front.
        target=xy(width*.5,depth*.35)
        camera=xy(width*.5,depth+.065+aisle*.92)
        for u,v in ((width*1.10,depth+1.65),(-width*.10,depth+1.65),
                    (width*.95,depth+1.10),(width*.10,depth+1.10)):
            pt=Point(*xy(u,v))
            if clear.buffer(-.16).covers(pt) and not forbidden.buffer(.08).covers(pt) and not any(q.buffer(.08).covers(pt) for q in occupied):
                camera=(pt.x,pt.y);break
        reports.append(dict(name=name,type=kind,room=room,components=count,
                            footprint=mapping(footprint),access=mapping(front),
                            camera_eye=[*camera,z+1.52],
                            camera_target=[*target,z+bottom+height*.54]))
    return union(trim)
