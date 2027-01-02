"""Room-local architectural services and suspended ceilings.

Real hollow ducts, open cable trays and round pipework are supported by
independent suspension geometry. All services reserve their actual
clearance volumes against ceiling voids, beams and other services.
"""
import math
import shapely as sh
import trimesh as tm
from shapely.geometry import Polygon, box, Point, shape
from agentmesh.service_plan import route_frame,strip,pipe_mesh,stations,local_rect
from agentmesh.curves import junction_sweep
from build import union,pieces

def diff(a,b):return sh.difference(a,b,grid_size=1e-7)
def intersect(a,b):return sh.intersection(a,b,grid_size=1e-7)

def receive(B,recipe,indoor,z,h,overhead,*,network_occupied=()):
    zones=recipe.get("suspended_ceilings",[])
    routes=recipe.get("service_routes",[])
    if not zones and not routes:return Polygon(),set()
    datum=z+h;t=recipe["wall_thickness"]
    forbidden=union([overhead,*(Polygon(p) for p in recipe.get("ceiling_voids",[]))])
    reserved=[];names=set();reports=[];probes=[]
    recipe["service_assemblies_result"]=reports
    recipe["service_samples"]=probes
    zone_rows=[]
    occupied=list(network_occupied)
    rooms=set()
    def unique(spec):
        name=spec["name"]
        if not isinstance(name,str) or not name.strip() or name in names:raise ValueError("Duplicate service assembly")
        names.add(name);rooms.add(spec["room"])
        return name
    def bounds(spec,g):
        if spec["room"] not in indoor or not indoor[spec["room"]].buffer(-t/2-.07).covers(g):
            raise ValueError(spec["name"]+": outside clear room")
        if intersect(g,forbidden).area>1e-7:
            raise ValueError(spec["name"]+": intersects beam or ceiling void")
    def emit(name,cls,g,lo,hi,mat,kind="service",meshes=None):
        if hi-lo<.001:raise ValueError(name+": invalid height")
        if meshes is not None:
            return B.add(name,cls,None,0,0,z,kind,mat,meshes=meshes)
        count=0
        for i,p in enumerate(pieces(g)):
            B.add(name+(f" piece {i+1}" if i else ""),cls,p,lo,hi,z,kind,mat)
            count+=1
        return count
    def reserve(name,g,lo,hi,margin=.02,join=None):
        for other,p,l,u in occupied:
            if other!=join and min(hi,u)-max(lo,l)>-margin and g.buffer(margin).intersection(p).area>1e-7:
                raise ValueError(name+": clearance conflicts with "+other)
        occupied.append((name,g,lo,hi))
    def probe(name,xy,origin,target,role):
        probes.append(dict(name=name,xy=list(xy),origin_z=origin,target_z=target,
                          direction=[0,0,1 if target>origin else -1],expected=role))
    # Resolve lowered ceiling footprints first. The suspended panels are
    # deliberately omitted until service hanger positions are known.
    for spec in zones:
        name=unique(spec)
        if set(spec)-{"name","room","vertices","drop","tile_pitch","grid_width","system","fixtures","blade_width","blade_depth"}:
            raise ValueError(name+": unknown suspended ceiling option")
        if spec.get("system","legacy") not in ("legacy","t_grid","baffle","gypsum"):
            raise ValueError(name+": unknown ceiling system")
        g=sh.set_precision(Polygon(spec["vertices"]),1e-7)
        drop=spec.get("drop",.65);pitch=spec.get("tile_pitch",.60);grid=spec.get("grid_width",.024)
        if not g.is_valid or g.is_empty or g.area<.75 or g.interiors:
            raise ValueError(name+": invalid suspended ceiling polygon")
        if not all(math.isfinite(v) for v in (drop,pitch,grid)) or not (.15 if spec.get("system")=="gypsum" else .28)<=drop<=h-2.20 or not (.12 if spec.get("system")=="baffle" else .3)<=pitch<=1.5 or not .012<=grid<=.055:
            raise ValueError(name+": invalid suspended ceiling dimensions")
        bounds(spec,g.buffer(.03))
        if any(g.intersection(p).area>1e-7 for _,p,*_ in zone_rows):
            raise ValueError(name+": ceiling zones overlap")
        inner=sh.set_precision(g.buffer(-.035,join_style="mitre"),1e-7)
        if inner.is_empty:raise ValueError(name+": suspended zone too narrow")
        zone_rows.append((spec,g,inner,datum-drop,pitch,grid))
        reserved.append(g.buffer(.025))
    for spec in routes:
        name=unique(spec)
        if set(spec)-{"name","room","kind","points","width","depth","diameter","wall",
                      "offset","support_pitch","terminal","clearance"}:
            raise ValueError(name+": unknown service route option")
        kind=spec["kind"]
        if kind not in ("duct","tray","pipe"):raise ValueError(name+": invalid route kind")
        pts=spec["points"];route_frame(pts)
        width=spec.get("diameter",.10) if kind=="pipe" else spec.get("width",.32 if kind=="duct" else .22)
        depth=width if kind=="pipe" else spec.get("depth",.20 if kind=="duct" else .07)
        wall=spec.get("wall",.006 if kind=="pipe" else .012)
        offset=spec.get("offset",.18);pitch=spec.get("support_pitch",1.6)
        clearance=spec.get("clearance",.04)
        if not all(math.isfinite(v) for v in (width,depth,wall,offset,pitch,clearance)) or not (
            .035<=width<=1.2 and .035<=depth<=.70 and .001<=wall<min(width,depth)/3
            and .04<=offset<=h-2.20-depth/2 and .30<=pitch<=3 and .015<=clearance<=.20):
            raise ValueError(name+": invalid service dimensions")
        center=datum-offset;lo=center-depth/2;hi=center+depth/2
        if hi>datum-.015 or lo<z+2.20:raise ValueError(name+": service violates ceiling or headroom")
        g=strip(pts,width);buffer=g.buffer(clearance,join_style="mitre")
        bounds(spec,buffer)
        owner=[row for row in zone_rows if row[1].intersects(buffer)]
        if owner:
            if len(owner)!=1 or not owner[0][2].buffer(-.025).covers(buffer) or lo<owner[0][3]+.07:
                raise ValueError(name+": service does not fit concealed plenum")
        reserve(name,buffer,lo,hi)
        reserved.append(buffer)
        count=0
        profile_result=None
        if kind in ("duct","tray"):
            # Same solved route envelope as the existing service planner,
            # but one manufactured shell instead of independent extrusions.
            W=width/2;D=depth/2
            outer=[(-W,-D),(W,-D),(W,D),(-W,D)]
            holes=[]
            if kind=="duct":
                holes=[[(-W+wall,-D+wall),(-W+wall,D-wall),
                         (W-wall,D-wall),(W-wall,-D+wall)]]
            else:
                outer=[(-W,-D),(W,-D),(W,D),(W-wall,D),
                       (W-wall,-D+wall),(-W+wall,-D+wall),(-W+wall,D),(-W,D)]
            data=junction_sweep([[x,y,center] for x,y in pts],outer,holes=holes,
                                upright=True,join="mitre")
            mesh=tm.Trimesh(data["vertices"],data["faces"],process=False)
            # Validate the shell against the independently reserved
            # rectangular strip volumes, including the actual lumen.
            interior=strip(pts,width-2*wall)
            expected=g.area*depth-interior.area*(depth-(2 if kind=="duct" else 1)*wall)
            if abs(mesh.volume-expected)>max(1e-7,expected*1e-6):
                raise ValueError(name+": joined shell disagrees with reserved route")
            obj=emit(name+" joined "+kind,"IfcDuctSegment" if kind=="duct" else "IfcCableCarrierSegment",
                     g,lo,hi,"Duct" if kind=="duct" else "CableTray",meshes=[mesh])
            B.products[obj.GlobalId]["profile_uv"]={k:data[k] for k in
                ("vertices","uv","ring_size","closed","end_u","perimeter","contours")}
            count+=1
            profile_result=dict(junctions=data["junctions"],max_mitre=data["max_mitre"],
                                volume_m3=mesh.volume)
        else:
            verts,faces=pipe_mesh(pts,width/2,wall,center)
            mesh=tm.Trimesh(verts,faces,process=False)
            if mesh.volume<0:mesh.invert()
            if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0:
                raise ValueError(name+": invalid swept pipe")
            emit(name+" pipe","IfcPipeSegment",g,lo,hi,"ServicePipe","service_pipe",[mesh]);count+=1
        # Independent trapeze bar and paired suspension rods. The bars meet
        # the bottom of the service; rods meet the original ceiling datum.
        # Skip stations where a different service occupies the hanger shaft.
        supports=0
        bar_depth=.025;bar_width=.045;rod=.022
        for station in stations(pts,pitch,margin=max(.18,width/2+.08)):
            bar=local_rect(station,(-bar_width/2,-width/2-.07,bar_width/2,width/2+.07))
            rods=[local_rect(station,(-rod/2,side*(width/2+.045)-rod/2,
                                     rod/2,side*(width/2+.045)+rod/2)) for side in (-1,1)]
            plan=union([bar,*rods])
            if not indoor[spec["room"]].buffer(-t/2-.06).covers(plan) or plan.intersection(forbidden).area>1e-7:continue
            if owner and lo-bar_depth<owner[0][3]+.04:continue
            if any(other!=name and min(datum,u)-max(lo-bar_depth,l)>-clearance and
                   plan.buffer(.015).intersection(p).area>1e-7 for other,p,l,u in occupied):continue
            if owner and not owner[0][2].covers(plan):continue
            count+=emit(name+f" hanger {supports+1} crossbar","IfcMember",bar,lo-bar_depth,lo,"ServiceSupport")
            for j,g0 in enumerate(rods):
                count+=emit(name+f" hanger {supports+1} rod {j+1}","IfcMember",g0,lo,datum,"ServiceSupport")
            occupied.append((name+" hanger",plan,lo-bar_depth,datum))
            reserved.append(plan.buffer(.015))
            supports+=1
        if not supports:raise ValueError(name+": no clear suspension station")
        # A supply terminal connects to an exposed duct end, with grille
        # bars and open slots rather than an opaque decorative rectangle.
        terminal=spec.get("terminal")
        if terminal:
            if kind!="duct" or owner or terminal is not True:
                raise ValueError(name+": terminal requires exposed duct")
            points,tangents,_=route_frame(pts)
            x,y=points[-1];u,v=tangents[-1];station=(x,y,u,v)
            length=.24;end=local_rect(station,(0,-width/2,length,width/2))
            if not indoor[spec["room"]].buffer(-t/2-.06).covers(end.buffer(clearance)) or end.intersection(forbidden).area>1e-7:
                raise ValueError(name+": terminal outside clear room")
            reserve(name+" terminal",end,lo,hi,clearance,join=name)
            reserved.append(end.buffer(clearance))
            edge=diff(end,local_rect(station,(0,-width/2+wall,length-wall,width/2-wall)))
            count+=emit(name+" terminal rim","IfcAirTerminal",edge,lo,hi,"Duct")
            count+=emit(name+" terminal cap","IfcAirTerminal",diff(end,edge),hi-wall,hi,"Duct")
            grille=union(local_rect(station,(q,-width/2+wall,q+.012,width/2-wall))
                         for q in (.038,.088,.138,.188))
            count+=emit(name+" terminal grille","IfcAirTerminal",grille,lo,lo+.018,"ServiceGrille")
            p=local_rect(station,(.041,-.005,.047,.005)).centroid
            probe(name+" terminal",(p.x,p.y),lo-.10,lo,"ServiceGrille")
        if not owner:
            # Choose unobstructed route midspan, not a support crossbar.
            mid=g.representative_point()
            for a,b in zip(pts,pts[1:]):
                p=Point((a[0]+b[0])/2,(a[1]+b[1])/2)
                if all(not g0.buffer(.04).covers(p) for other,g0,l,u in occupied if other==name+" hanger"):
                    mid=p;break
            if all(not p.buffer(.035).covers(mid) for other,p,l,u in occupied if other==name+" hanger"):
                probe(name,(mid.x,mid.y),lo-.10,lo,
                      {"duct":"Duct","tray":"CableTray","pipe":"ServicePipe"}[kind])
        reports.append(dict(name=name,type=kind,components=count,supports=supports,
                            concealed=bool(owner),length_m=sum(math.dist(a,b) for a,b in zip(pts,pts[1:])),
                            joined_profile=profile_result))
    # Suspended tiles and grid occupy disjoint XY regions. The perimeter
    # fascia closes the vertical transition to the original ceiling.
    for spec,g,inner,bottom,pitch,grid in zone_rows:
        name=spec["name"];count=0
        system=spec.get("system","legacy")
        mounts=union(shape(q) for q in recipe.get("movable_ceiling_mounts",[]))
        local_mounts=intersect(g,mounts)
        if not local_mounts.is_empty and system in ("t_grid","gypsum"):
            if not inner.covers(local_mounts) or any(local_mounts.intersection(p).area>1e-8 for _,p,_,_ in occupied):
                raise ValueError(name+": track mounting conflicts with service or ceiling perimeter")
            recipe.setdefault("fitted_ceiling_mounts",[]).extend(q for q in recipe.get("movable_ceiling_mounts",[]) if inner.covers(shape(q)))
        rim=diff(g,inner)
        # Where a declared network crosses the transition, cut its exact
        # outer envelope through the fascia rather than burying the duct.
        network=[q for q in recipe.get("network_sections",[]) if q["hi"]>bottom and q["lo"]<datum]
        heights=sorted({bottom,datum,*[max(bottom,q["lo"]) for q in network],
                        *[min(datum,q["hi"]) for q in network]})
        for k,(lo,hi) in enumerate(zip(heights,heights[1:])):
            cut=union(shape(q["outer"]) for q in network if q["lo"]<(lo+hi)/2<q["hi"])
            if system=="baffle":continue
            count+=emit(name+f" perimeter transition {k+1}","IfcCovering",diff(rim,cut),lo,hi,"Ceiling")
        terminal_holes=union(box(q["xy"][0]-q["size"]/2,q["xy"][1]-q["size"]/2,
                                 q["xy"][0]+q["size"]/2,q["xy"][1]+q["size"]/2)
                             for q in recipe.get("network_terminals",[]) if q["zone"]==name)
        if system!="legacy":
            from suspended_systems import receive as receive_system
            result=receive_system(spec,inner,bottom,datum,pitch,grid,terminal_holes,occupied,local_mounts,emit,probe,recipe)
            eye=inner.representative_point()
            target=inner.centroid
            x,y,X,Y=inner.bounds
            recipe.setdefault("suspended_ceiling_reviews",[]).append(dict(
                name=name,eye=[eye.x, y+.22,bottom-1.35],
                target=[target.x,target.y,bottom-.10],lens=20,lighting=bool(result.get("lighting_count"))))
            result["components"]+=count
            reports.append(dict(name=name,type="suspended_ceiling",system=system,clear_height_m=bottom-z,**result))
            continue
        x,y,X,Y=inner.bounds
        nx=max(1,math.ceil((X-x)/pitch));ny=max(1,math.ceil((Y-y)/pitch))
        panels=[]
        for i in range(nx):
            for j in range(ny):
                a=x+(X-x)*i/nx;b=y+(Y-y)*j/ny
                A=x+(X-x)*(i+1)/nx;B0=y+(Y-y)*(j+1)/ny
                if min(A-a,B0-b)<=grid:continue
                tile=diff(intersect(inner,box(a+grid/2,b+grid/2,A-grid/2,B0-grid/2)),terminal_holes)
                if tile.area<1e-5:continue
                panels.append(tile)
                count+=emit(name+f" acoustic tile {i+1}-{j+1}","IfcCovering",tile,bottom+.008,bottom+.028,"AcousticTile")
        rails=diff(inner,union([*panels,terminal_holes]))
        count+=emit(name+" exposed grid","IfcMember",rails,bottom,bottom+.035,"ServiceSupport")
        # Vertical hangers rise from tile grid intersections. Avoid all
        # reserved services and their maintenance clearance envelopes.
        supports=0
        for i in range(1,nx):
            for j in range(1,ny):
                px=x+(X-x)*i/nx;py=y+(Y-y)*j/ny
                rod=box(px-.008,py-.008,px+.008,py+.008)
                if not rails.buffer(1e-7).covers(rod):continue
                if any(rod.buffer(.04).intersects(p) for _,p,_,_ in occupied):continue
                count+=emit(name+f" ceiling hanger {supports+1}","IfcMember",rod,bottom+.035,datum,"ServiceSupport")
                supports+=1
        if not supports:raise ValueError(name+": no unobstructed grid hanger")
        for g0 in panels[::max(1,len(panels)//8)]:
            p=g0.representative_point()
            probe(name,(p.x,p.y),bottom-.10,bottom+.008,"AcousticTile")
        reports.append(dict(name=name,type="suspended_ceiling",components=count,supports=supports,
                            tile_count=len(panels),clear_height_m=bottom-z))
    return union(reserved),rooms
