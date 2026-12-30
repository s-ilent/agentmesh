"""Multi-storey network receiver with derived architectural penetrations."""
import math
import shapely as sh
from shapely.geometry import Polygon, box, LineString, Point, mapping, shape
from agentmesh.duct_network import solve
from agentmesh.service_plan import stations,local_rect
from build import union,pieces

def diff(a,b):return sh.difference(a,b,grid_size=1e-7)
def intersect(a,b):return sh.intersection(a,b,grid_size=1e-7)
def polygon(g):return mapping(g)

def prepare(recipe,levels,polygons,floor_void,ceiling_void):
    specs=recipe.get("duct_networks",[])
    if not specs:return
    zs=[l["elevation"] for l in levels]
    tops=[z+l["clear_height"] for z,l in zip(zs,levels)]
    breaks=[*zs,*tops,*[z-l["slab_depth"] for z,l in zip(zs,levels)]]
    for l in levels:
        l["network_sections"]=[];l["network_crossings"]=[];l["network_sleeves"]=[]
        l["network_terminals"]=[];l["network_support_edges"]=[];l["network_air_rays"]=[]
        l["network_result"]=[]
    names=set()
    def owner(i,g):
        rooms=[r["name"] for r in levels[i]["rooms"] if not r.get("outdoor",False)]
        return next((n for n in rooms if polygons[i][n].buffer(-levels[i]["wall_thickness"]/2-.03).covers(g)),None)
    for spec in specs:
        name=spec["name"]
        if not name or name in names:raise ValueError("Duplicate network")
        names.add(name);plan=solve(spec,breaks);width=plan["width"];wall=plan["wall"]
        nodes=plan["nodes"]
        # Every layer is assigned to exactly one storey, including the
        # interstorey shaft from lower ceiling to upper finished floor.
        for row in plan["sections"]:
            a,b=row["lo"],row["hi"];mid=(a+b)/2
            i=next((i for i,z in reversed(list(enumerate(zs))) if z<=mid),None)
            if i is None or b>tops[-1]-.012:raise ValueError(name+": network exceeds building height")
            if any(row["outer"].intersection(shape(q["outer"])).area>1e-7 and
                   min(b,q["hi"])-max(a,q["lo"])>1e-7 for q in levels[i]["network_sections"]):
                raise ValueError(name+": network intersects another network")
            levels[i]["network_sections"].append(dict(name=name,lo=a,hi=b,
                outer=polygon(row["outer"]),inner=polygon(row["inner"]),shell=polygon(row["shell"])))
        for edge in plan["edges"]:
            a,b=edge["a"],edge["b"];axis=edge["axis"]
            length=math.dist(a,b);direction=[(v-u)/length for u,v in zip(a,b)]
            i=max(i for i,z in enumerate(zs) if z<=min(a[2],b[2]))
            # Actual native rays travel through the air path, including
            # wall/slab openings and all intermediate junctions.
            levels[i]["network_air_rays"].append(dict(name=name,
                origin=[u+.025*d for u,d in zip(a,direction)],direction=direction,distance=length-.05))
            if axis!=2:
                if a[2]-width/2<zs[i]+2.20 or a[2]+width/2>tops[i]-.012:
                    raise ValueError(name+": horizontal duct violates headroom")
                levels[i]["network_support_edges"].append(dict(name=name,a=a,b=b,width=width,
                    pitch=spec.get("support_pitch",1.45)))
                continue
            # An interstorey crossing has a constant square sleeve section.
            lo,hi=sorted((a[2],b[2]))
            for j in range(1,len(zs)):
                if lo>=tops[j-1] or hi<=zs[j]:continue
                if lo>tops[j-1]-.10 or hi<zs[j]+.10:
                    raise ValueError(name+": riser terminates in slab")
                x,y=a[:2];g=box(x-width/2,y-width/2,x+width/2,y+width/2)
                hole=sh.set_precision(g.buffer(.018,join_style="mitre"),1e-7)
                if not owner(j-1,hole) or not owner(j,hole):
                    raise ValueError(name+": riser outside clear indoor rooms")
                if hole.intersection(floor_void[j]).area>1e-7 or hole.intersection(ceiling_void[j-1]).area>1e-7:
                    raise ValueError(name+": riser intersects stair/atrium opening")
                floor_void[j]=union([floor_void[j],hole]);ceiling_void[j-1]=union([ceiling_void[j-1],hole])
                levels[j-1]["network_sleeves"].append(dict(name=name,lo=tops[j-1],hi=zs[j],
                    polygon=polygon(diff(hole,g))))
        for cross in spec.get("crossings",[]):
            if set(cross)!={"edge","level","rooms"}:raise ValueError("Invalid wall crossing")
            i=zs.index(cross["level"])
            edge=next((r for r in plan["edges"] if set(r["nodes"])==set(cross["edge"])),None)
            if edge is None or edge["axis"]==2 or not zs[i]<edge["a"][2]<tops[i]:
                raise ValueError(name+": wall crossing must name a horizontal edge")
            levels[i]["network_crossings"].append(dict(name=name,rooms=cross["rooms"],
                a=edge["a"],b=edge["b"],width=width))
        for term in spec.get("terminals",[]):
            i=zs.index(term["level"]);p=nodes[term["node"]]
            zone=next((q for q in levels[i].get("suspended_ceilings",[]) if q["name"]==term["zone"]),None)
            if zone is None:raise ValueError(name+": terminal requires named suspended ceiling")
            bottom=tops[i]-zone.get("drop",.65)
            if abs(p[2]-(bottom+.055))>1e-6:raise ValueError(name+": terminal endpoint must meet ceiling datum + 0.055")
            x,y=p[:2];size=term.get("size",.42)
            g=box(x-size/2,y-size/2,x+size/2,y+size/2)
            if not Polygon(zone["vertices"]).buffer(-.10).covers(g):
                raise ValueError(name+": terminal outside ceiling zone")
            levels[i]["network_terminals"].append(dict(name=name,zone=term["zone"],xy=[x,y],
                width=width,wall=wall,size=size,bottom=bottom))
        levels[0]["network_result"].append(dict(name=name,nodes=len(nodes),edges=len(plan["edges"]),
            junctions=plan["junctions"],vertical_edges=plan["risers"],wall_crossings=len(spec.get("crossings",[])),
            terminals=len(spec.get("terminals",[])),equipment_plenums=len(spec.get("plenums",[])),
            length_m=sum(math.dist(q["a"],q["b"]) for q in plan["edges"])))

def wall_cuts(recipe,indoor,wall,cuts,z,h):
    """Verify declared edge crossings against actual shared room boundaries."""
    sections=recipe.get("network_sections",[])
    if not sections:return []
    t=recipe["wall_thickness"];result=[]
    for i,c in enumerate(recipe.get("network_crossings",[])):
        a,b=c["a"],c["b"];owners=c["rooms"]
        if len(owners)!=2 or owners[0]==owners[1] or any(n not in indoor for n in owners):
            raise ValueError(c["name"]+": crossing requires two indoor rooms")
        shared=indoor[owners[0]].boundary.intersection(indoor[owners[1]].boundary)
        edge=LineString([a[:2],b[:2]])
        point=edge.intersection(shared)
        if point.geom_type!="Point" or point.is_empty:
            raise ValueError(c["name"]+": edge must cross shared wall exactly once")
        dx,dy=b[0]-a[0],b[1]-a[1];length=math.hypot(dx,dy)
        u,v=dx/length,dy/length;w=c["width"]
        # Require a perpendicular crossing through the clear length of wall.
        segment=LineString([(point.x-v*w/2,point.y+u*w/2),
                            (point.x+v*w/2,point.y-u*w/2)])
        if segment.buffer(.000001).difference(shared.buffer(.000002)).area>1e-9 or segment.difference(shared.buffer(1e-6)).length>1e-6:
            raise ValueError(c["name"]+": oblique or corner wall penetration")
        cutter=segment.buffer(t*1.2,cap_style="flat")
        from agentmesh.wall_plan import aperture_thickness
        if abs(cutter.intersection(wall).area-w*aperture_thickness(recipe,owners))>1e-5:
            raise ValueError(c["name"]+": crossing spans wall junction")
        lo=a[2]-w/2-z;hi=a[2]+w/2-z
        if not 0<lo<hi<h or any(g.intersection(cutter).area>1e-8 and max(l,lo)<min(u,hi)-1e-7
                                for _,g,l,u in [*cuts,*result]):
            raise ValueError(c["name"]+": service penetration conflicts with aperture")
        result.append((c["name"]+f" wall penetration {i+1}",cutter,lo,hi))
    clear=union(indoor.values())
    for row in sections:
        mid=(row["lo"]+row["hi"])/2
        g=shape(row["outer"])
        if not clear.buffer(1e-7).covers(g):
            raise ValueError(row["name"]+": network extends outside indoor envelope")
        if z<mid<z+h:
            allowed=union(p for _,p,l,u in result if z+l<mid<z+u)
            if diff(intersect(g,wall),allowed).area>1e-7:
                raise ValueError(row["name"]+": network hits undeclared wall")
    return result

def receive(B,recipe,indoor,z,h,overhead):
    sections=recipe.get("network_sections",[])
    if not sections:return Polygon(),[],set()
    datum=z+h;occupied=[];reserved=[];rooms=set()
    # Physical shells are separate watertight components per exact Z interval.
    # Cross-section readback later checks the common lumen and solid coverage.
    def emit(name,cls,g,lo,hi,role,kind="service_network"):
        for i,p in enumerate(pieces(g)):
            B.add(name+f" {i+1}",cls,p,lo,hi,z,kind,role)
    for i,row in enumerate(sections):
        g=shape(row["outer"]);lo=row["lo"];hi=row["hi"]
        if intersect(g,overhead).area>1e-7:raise ValueError(row["name"]+": network conflicts with beam")
        emit(row["name"]+f" section {i+1}","IfcDuctSegment",shape(row["shell"]),lo,hi,"Duct")
        occupied.append((row["name"],g,lo,hi));reserved.append(g.buffer(.035))
        rooms.update(n for n,p in indoor.items() if p.intersection(g).area>1e-7)
    for i,row in enumerate(recipe.get("network_sleeves",[])):
        g=shape(row["polygon"]);emit(row["name"]+f" slab sleeve {i+1}","IfcBuildingElementProxy",
                                    g,row["lo"],row["hi"],"Frame","service")
        occupied.append((row["name"]+" sleeve",g,row["lo"],row["hi"]));reserved.append(g)
    zones=[Polygon(q["vertices"]) for q in recipe.get("suspended_ceilings",[])]
    voids=union(Polygon(p) for p in recipe.get("ceiling_voids",[]))
    supports=0
    for edge in recipe.get("network_support_edges",[]):
        width=edge["width"];pitch=edge["pitch"];a,b=edge["a"],edge["b"];lo=a[2]-width/2
        for station in stations([a[:2],b[:2]],pitch,margin=max(.35,width/2+.20)):
            bar=local_rect(station,(-.025,-width/2-.065,.025,width/2+.065))
            rods=[local_rect(station,(-.010,side*(width/2+.045)-.010,.010,side*(width/2+.045)+.010))
                  for side in (-1,1)]
            g=union([bar,*rods])
            if not any(p.buffer(-recipe["wall_thickness"]/2-.06).covers(g) for p in indoor.values()):continue
            if g.intersection(union([overhead,voids])).area>1e-7:continue
            if any(g.intersects(q) and not q.buffer(-.06).covers(g) for q in zones):continue
            if any((min(lo,hi)-max(lo-.025,l)>1e-7 and bar.intersection(p).area>1e-7) or
                   (min(datum,hi)-max(lo,l)>1e-7 and any(rod.intersection(p).area>1e-7 for rod in rods))
                   for _,p,l,hi in occupied):continue
            supports+=1
            emit(edge["name"]+f" network hanger {supports}","IfcMember",bar,lo-.025,lo,"ServiceSupport","service")
            for j,rod in enumerate(rods):
                emit(edge["name"]+f" network rod {supports}-{j+1}","IfcMember",rod,lo,datum,"ServiceSupport","service")
            occupied.append((edge["name"]+" support",g,lo-.025,datum));reserved.append(g.buffer(.02))
    recipe["network_support_count"]=supports
    probes=recipe.setdefault("network_surface_samples",[])
    for i,term in enumerate(recipe.get("network_terminals",[])):
        x,y=term["xy"];size=term["size"];width=term["width"];wall=term["wall"];lo=term["bottom"]
        g=box(x-size/2,y-size/2,x+size/2,y+size/2)
        inner=g.buffer(-.025,join_style="mitre")
        throat=box(x-width/2+wall,y-width/2+wall,x+width/2-wall,y+width/2-wall)
        emit(term["name"]+f" ceiling terminal {i+1} rim","IfcAirTerminal",diff(g,inner),lo,lo+.055,"ServiceGrille","service")
        emit(term["name"]+f" ceiling terminal {i+1} throat","IfcAirTerminal",diff(inner,throat),lo+.040,lo+.055,"Duct","service")
        # Louver bars butt into the rim. Center slot stays open to the throat.
        bars=union(intersect(inner,box(x+u-.006,y-size/2,x+u+.006,y+size/2))
                   for u in (-.135,-.09,-.045,.045,.09,.135) if abs(u)<size/2-.03)
        emit(term["name"]+f" ceiling terminal {i+1} louvres","IfcAirTerminal",bars,lo,lo+.012,"ServiceGrille","service")
        occupied.append((term["name"]+" terminal",g,lo,lo+.055));reserved.append(g.buffer(.025))
        probes.append(dict(name=term["name"],origin=[x+.045,y,lo-.10],direction=[0,0,1],
                           target=lo,expected="ServiceGrille"))
        recipe["network_air_rays"].append(dict(name=term["name"]+" open grille",
            origin=[x,y,lo-.04],direction=[0,0,1],distance=.14))
    return union(reserved),occupied,rooms

def audit_sections(records,levels):
    """Compare IFC-evaluated network shell to each resolved plan section."""
    import trimesh as tm
    from build import cross_section
    rows=[(r,tm.Trimesh(r["vertices"],r["faces"],process=False))
          for r in records if r["kind"]=="service_network"]
    failures=[];checked=0
    for l in levels:
        for section in l.get("network_sections",[]):
            z=(section["lo"]+section["hi"])/2
            if section["hi"]-section["lo"]<1e-6:continue
            expected=shape(section["shell"])
            actual=union(cross_section(m,z) for r,m in rows if r["level"]==l["elevation"] and
                         r["name"].split(" | ",1)[-1].startswith(section["name"]+" section ") and m.bounds[0,2]<z<m.bounds[1,2])
            error=actual.symmetric_difference(expected).area
            checked+=1
            if error>1e-5:failures.append(dict(name=section["name"],z=z,error_m2=error))
    return dict(checked=checked,failed=failures)
