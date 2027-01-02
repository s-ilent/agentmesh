"""Flush access flooring on a locally recessed slab; no raised threshold."""
from shapely.geometry import Polygon, box
from agentmesh.access_floor import plan
from agentmesh.suspended_ceiling import union,diff

def prepare(recipe,indoor,floor,ff,slab):
    rows=[];names=set()
    for q in recipe.get("access_floors",[]):
        name=q["name"];room=q["room"];g=Polygon(q["vertices"])
        depth=q.get("recess",.10);pitch=q.get("pitch",.60)
        if name in names or room not in indoor or not g.is_valid or g.area<1 or g.interiors:
            raise ValueError("Invalid access floor zone")
        if not floor.buffer(-.045).covers(g) or not indoor[room].covers(g):
            raise ValueError(name+": access floor crosses unsupported floor or wall")
        if not .06<=depth<=slab-ff-.10:
            raise ValueError(name+": recess leaves insufficient nominal slab thickness")
        if any(g.intersects(r[1]) for r in rows):
            raise ValueError(name+": overlapping access floor zones")
        holes=[]
        for f in q.get("boxes",[]):
            x,y=f["xy"];w,h=f.get("size",[.20,.16])
            if not .10<=w<=.35 or not .10<=h<=.35:raise ValueError(name+": invalid service box")
            field=box(x-w/2,y-h/2,x+w/2,y+h/2)
            if not g.buffer(-.05).covers(field) or any(field.buffer(.05).intersects(p) for p in holes):
                raise ValueError(name+": service box conflicts with edge or box")
            holes.append(field)
        tiles,seams,stations=plan(g,pitch,union(holes))
        rows.append((name,g,depth,tiles,seams,stations,holes))
        names.add(name)
    return rows

def receive(B,recipe,rows,z,ff):
    reports=[]
    for name,g,depth,tiles,seams,stations,holes in rows:
        bottom=z-ff-depth
        def add(label,field,lo,hi,mat,kind="finish",cls="IfcCovering"):
            from build import pieces
            for i,p in enumerate(pieces(field)):
                B.add(name+" "+label+f" {i+1}",cls,p,lo,hi,z,kind,mat)
        for (i,j),tile in tiles.items():
            add(f"panel {i+1}-{j+1}",tile,z-ff,z,"AccessFloorPanel")
        add("panel joints",seams,z-ff,z,"GlazingSeal")
        for i,p in enumerate(stations):
            base=p.buffer(.042,quad_segs=4); stem=p.buffer(.011,quad_segs=6);head=p.buffer(.038,quad_segs=4)
            add(f"pedestal {i+1} base",base,bottom,bottom+.005,"ServiceSupport","service","IfcMember")
            add(f"pedestal {i+1} stem",stem,bottom+.005,z-ff-.005,"ServiceSupport","service","IfcMember")
            add(f"pedestal {i+1} head",head,z-ff-.005,z-ff,"ServiceSupport","service","IfcMember")
        for i,field in enumerate(holes):
            inner=field.buffer(-.012,join_style="mitre")
            add(f"box {i+1} casing",diff(field,inner),bottom,z,"Frame","service","IfcMember")
            add(f"box {i+1} bottom",inner,bottom,bottom+.004,"Frame","service","IfcMember")
            add(f"box {i+1} lid",inner,z-.008,z,"Frame")
        for tile in list(tiles.values())[::max(1,len(tiles)//6)]:
            p=tile.representative_point()
            recipe.setdefault("access_floor_samples",[]).append(dict(xy=[p.x,p.y],target=z,expected="AccessFloorPanel"))
        for field in holes:
            p=field.centroid
            recipe.setdefault("access_floor_samples",[]).append(dict(xy=[p.x,p.y],target=z,expected="Frame"))
        x,y,X,Y=g.bounds
        reports.append(dict(name=name,panel_count=len(tiles),pedestals=len(stations),boxes=len(holes),recess_m=depth,
                            camera_eye=[(x+X)/2,y+.12,z+1.65],camera_target=[(x+X)/2,(y+Y)/2,z]))
    recipe["access_floor_result"]=reports
