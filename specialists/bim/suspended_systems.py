"""Fitted suspended ceiling systems using the BIM service receiver."""
from shapely.geometry import box, Point
from agentmesh.suspended_ceiling import grid_plan,baffle_plan,union,diff,clip


def receive(spec,inner,bottom,datum,pitch,grid,terminal_holes,occupied,mounts,emit,probe,recipe):
    name=spec["name"];system=spec["system"];count=0;supports=0
    def add(label,g,lo,hi,role,cls="IfcMember"):
        nonlocal count
        count+=emit(name+" "+label,cls,g,lo,hi,role)
    def hang(stations,start):
        nonlocal supports
        for i,(x,y) in enumerate(stations):
            rod=Point(x,y).buffer(.006,quad_segs=6)
            if rod.buffer(.025).intersects(mounts):continue
            if any(min(datum,u)>max(start,l) and rod.buffer(.025).intersects(p)
                   for _,p,l,u in occupied):continue
            add(f"hanger {i+1}",rod,start,datum,"ServiceSupport")
            supports+=1
        if not supports:raise ValueError(name+": no unobstructed ceiling hanger")
    if system=="baffle":
        if not terminal_holes.is_empty or not mounts.is_empty or spec.get("fixtures"):
            raise ValueError(name+": baffle fixture or mount requires a dedicated receiver")
        blades,carriers,stations=baffle_plan(inner,pitch,spec.get("blade_width",.045))
        depth=spec.get("blade_depth",.14)
        if not .05<=depth<=.25 or bottom+depth+.035>=datum:
            raise ValueError(name+": invalid baffle depth")
        for g,lo,hi in [(g,bottom,bottom+depth) for g in blades]+[(g,bottom+depth,bottom+depth+.035) for g in carriers]:
            if any(min(hi,u)>max(lo,l) and g.intersection(p).area>1e-8 for _,p,l,u in occupied):
                raise ValueError(name+": baffle conflicts with a reserved service")
        for i,g in enumerate(blades):
            add(f"baffle {i+1}",g,bottom,bottom+depth,"InteriorPanel","IfcCovering")
        for i,g in enumerate(carriers):
            add(f"carrier {i+1}",g,bottom+depth,bottom+depth+.035,"ServiceSupport")
        hang(stations,bottom+depth+.035)
        for g in blades[::max(1,len(blades)//6)]:
            p=g.representative_point()
            probe(name,(p.x,p.y),bottom-.10,bottom,"InteriorPanel")
        return dict(components=count,supports=supports,blade_count=len(blades))
    if system=="gypsum":
        from agentmesh.dropped_ceiling import plan
        fixtures=[];lighting=[]
        holes=[terminal_holes,mounts]
        for q in spec.get("fixtures",[]):
            if q.get("kind") in ("linear","cove","track"):
                from agentmesh.ceiling_lighting import plan as lighting_plan
                fixture=lighting_plan(q,bottom);g=fixture["outer"]
                if not inner.buffer(-.035).covers(g) or g.buffer(.025).intersects(union(holes)):
                    raise ValueError(name+": lighting crosses another opening or fascia")
                if fixture["top"]+.025>=datum:
                    raise ValueError(name+": lighting recess exceeds plenum")
                if any(min(hi,u)>max(lo,l) and g0.buffer(.01).intersection(p).area>1e-8
                       for _,g0,lo,hi,_ in fixture["layers"] for _,p,l,u in occupied):
                    raise ValueError(name+": lighting conflicts with service")
                lighting.append(fixture);holes.append(g)
                continue
            if q.get("kind") not in ("downlight","access"):raise ValueError(name+": unknown gypsum fixture")
            x,y=q["xy"];size=q.get("size",.10 if q["kind"]=="downlight" else .40)
            if not .06<=size<=.60:raise ValueError(name+": invalid fixture size")
            g=Point(x,y).buffer(size/2,quad_segs=16) if q["kind"]=="downlight" else box(x-size/2,y-size/2,x+size/2,y+size/2)
            if not inner.buffer(-.035).covers(g) or g.buffer(.025).intersects(union(holes)):
                raise ValueError(name+": fixture crosses another opening or fascia")
            if any(min(bottom+.065,u)>max(bottom,l) and g.intersection(p).area>1e-8 for _,p,l,u in occupied):
                raise ValueError(name+": fixture conflicts with service")
            fixtures.append((q["kind"],g));holes.append(g)
        board,rails,stations=plan(inner,pitch,union(holes))
        if any(min(bottom+.043,u)>max(bottom+.013,l) and rails.intersection(p).area>1e-8 for _,p,l,u in occupied):
            raise ValueError(name+": furring conflicts with service")
        add("continuous plasterboard",board,bottom,bottom+.013,"Ceiling","IfcCovering")
        add("joined furring rails",rails,bottom+.013,bottom+.043,"ServiceSupport")
        for i,(kind,g) in enumerate(fixtures):
            aperture=g.buffer(-.012,join_style="mitre")
            role="Light" if kind=="downlight" else "Ceiling"
            add(f"{kind} {i+1} trim",diff(g,aperture),bottom,bottom+.040,"CeilingGrid")
            add(f"{kind} {i+1} face",aperture,bottom,bottom+.008,role,"IfcLightFixture" if kind=="downlight" else "IfcCovering")
            add(f"{kind} {i+1} housing",aperture,bottom+.008,bottom+.040,"ServiceSupport")
            p=aperture.representative_point()
            probe(name,(p.x,p.y),bottom-.10,bottom,role)
        for i,fixture in enumerate(lighting):
            label=f'{fixture["kind"]} {i+1}'
            for part,g,lo,hi,role in fixture["layers"]:
                add(label+" "+part,g,lo,hi,role,"IfcLightFixture" if role=="Light" else "IfcMember")
            seated=0
            for j,p in enumerate(fixture["supports"]):
                rod=p.buffer(.006,quad_segs=6)
                if any(min(datum,u)>max(fixture["top"],l) and rod.buffer(.015).intersects(g)
                       for _,g,l,u in occupied):continue
                add(label+f" suspension {j+1}",rod,fixture["top"],datum,"ServiceSupport")
                seated+=1
            if not seated:raise ValueError(name+": no unobstructed lighting hanger")
            for x,y,target,role in fixture["probes"]:
                probe(name,(x,y),bottom-.20,target,role)
            for light in fixture["lights"]:
                recipe.setdefault("architectural_lights",[]).append(dict(light,id=name+"/"+label+"/"+light["id"]))
        for i,g in enumerate(mounts.geoms if hasattr(mounts,"geoms") else [mounts]):
            if not g.is_empty:
                add(f"track penetration collar {i+1}",diff(g,g.centroid.buffer(.011,quad_segs=8)),bottom,bottom+.013,"CeilingGrid")
        hang([(p.x,p.y) for p in stations],bottom+.043)
        p=board.representative_point()
        probe(name,(p.x,p.y),bottom-.10,bottom,"Ceiling")
        return dict(components=count,supports=supports,fixture_count=len(fixtures)+len(lighting),lighting_count=len(lighting),board_area_m2=board.area)
    flange,web,tiles,stations=grid_plan(inner,pitch,grid,terminal_holes,mounts)
    add("joined T flange",flange,bottom,bottom+.0025,"CeilingGrid")
    add("joined T web",web,bottom+.0025,bottom+.038,"CeilingGrid")
    # Fixture modules replace the tile, not an overlaid decorative face.
    fixtures={}
    for q in spec.get("fixtures",[]):
        key=tuple(q["bay"])
        if key in fixtures or key not in tiles or q["kind"] not in ("light","grille"):
            raise ValueError(name+": invalid or duplicate fixture bay")
        g=tiles[key]
        if g.envelope.symmetric_difference(g).area>1e-7 or min(g.bounds[2]-g.bounds[0],g.bounds[3]-g.bounds[1])<.25:
            raise ValueError(name+": fixture requires an unobstructed rectangular bay")
        fixtures[key]=q["kind"]
    for (i,j),g in tiles.items():
        label=f"{i+1}-{j+1}"
        kind=fixtures.get((i,j))
        if kind:
            inset=g.buffer(-.025,join_style="mitre")
            add("fixture rim "+label,diff(g,inset),bottom+.0025,bottom+.038,"CeilingGrid")
            if kind=="light":
                add("luminaire lens "+label,inset,bottom+.0025,bottom+.009,"Light","IfcLightFixture")
                add("luminaire back "+label,inset,bottom+.009,bottom+.038,"CeilingGrid")
            else:
                x,y,X,Y=inset.bounds
                bars=union(clip(inset,box(x+k*.035,y,x+k*.035+.012,Y))
                           for k in range(1,int((X-x)/.035)+1))
                add("grille louvres "+label,bars,bottom+.0025,bottom+.017,"ServiceGrille","IfcAirTerminal")
                add("grille dark backing "+label,inset,bottom+.036,bottom+.038,"CeilingBeam")
            p=inset.representative_point() if kind=="light" else bars.representative_point()
            probe(name,(p.x,p.y),bottom-.10,bottom+.0025,"Light" if kind=="light" else "ServiceGrille")
        else:
            add("acoustic tile "+label,g,bottom+.0025,bottom+.0225,"AcousticTile","IfcCovering")
            p=g.representative_point()
            probe(name,(p.x,p.y),bottom-.10,bottom+.0025,"AcousticTile")
    # The track rod is narrower than its structural ceiling seat. A
    # fitted collar conceals the tile penetration, without touching the rod.
    for i,g in enumerate(mounts.geoms if hasattr(mounts,"geoms") else [mounts]):
        if g.is_empty:continue
        collar=diff(g,g.centroid.buffer(.011,quad_segs=8))
        add(f"track penetration collar {i+1}",collar,bottom+.0025,bottom+.0225,"CeilingGrid")
    hang(stations,bottom+.038)
    return dict(components=count,supports=supports,tile_count=len(tiles)-len(fixtures),fixture_count=len(fixtures))
