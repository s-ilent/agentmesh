"""Receive independent movable panels into the existing seated opening."""
import math
from shapely.geometry import box,Point
from shapely.affinity import affine_transform
from shapely import orient_polygons
from build import prism,union,pieces
from agentmesh.movable_partition import movable_plan,track_layers,panel_parts


def receive(B,identity,recipe,a,cells,wall,cuts,z,forbidden,leaves):
    start,end=a["segment"];span=math.dist(start,end);head=a["head"]
    if a.get("sill",0)!=0 or not set(a["rooms"])<=set(cells):
        raise ValueError(a["name"]+": movable partition requires an interior floor-level opening")
    p=movable_plan(span,head,leaves)
    opening=next(g for key,g,l,h in cuts if key==a["name"])
    other_wall=wall.difference(opening)
    envelope=union([p["sweep"],p["track"].buffer(.04)])
    choice=None
    for flip in (False,True):
        (x,y),(X,Y)=(end,start) if flip else (start,end)
        u,v=(X-x)/span,(Y-y)/span
        for side in (1,-1):
            matrix=[u,-v*side,v,u*side,x,y]
            field=affine_transform(envelope,matrix)
            owner=next((n for n in a["rooms"] if cells[n].covers(
                affine_transform(Point(p["junction"],p["bay_y"]),matrix))),None)
            if owner is None or not union([cells[owner],opening]).buffer(1e-6).covers(field):continue
            if field.intersection(other_wall).area>1e-7 or field.intersection(forbidden).area>1e-7:continue
            choice=(matrix,side,flip,owner,field);break
        if choice:break
    if not choice:raise ValueError(a["name"]+": no clear operable-wall track and parking bay")
    matrix,side,flip,owner,field=choice
    u,C,v,D,x,y=matrix
    group=f"{z:g}/{a['name']}"
    def world(s,q,h):
        return [x+u*s+C*q,y+v*s+D*q,z+h]
    def add(label,mesh,role,meta=None,kind="door_hardware"):
        if mesh.volume<0:mesh.invert()
        obj=B.add(identity(a["name"]+" "+label),"IfcMember",None,0,0,z,kind,role,meshes=[mesh])
        if meta:B.products[obj.GlobalId]["door_motion"]=meta
    def solid(label,g,L,H,role):
        for i,r in enumerate(pieces(g)):
            mesh=prism(r,L,H);mesh.vertices=[world(*co) for co in mesh.vertices]
            add(label+f" {i+1}",mesh,role)
    for label,region,low,high in track_layers(p["track"],head):
        solid(label,region,low,high,"Frame")
    # Main track seats on the header. Room-side track is suspended from
    # the overhead backing. No fictional internal trolley mechanisms.
    ceiling=recipe["clear_height"]
    if ceiling<head+.015:raise ValueError("Movable track requires overhead backing")
    for i,(s,q) in enumerate(((p["junction"],p["bay_y"]*.5),
                               (p["junction"],p["bay_y"]),
                               (p["stations"][0],p["bay_y"]))):
        from shapely.geometry import mapping
        recipe.setdefault("movable_ceiling_mounts",[]).append(mapping(affine_transform(
            box(s-.027,q-.027,s+.027,q+.027),matrix)))
        solid(f"track suspension {i+1}",Point(s,q).buffer(.009,quad_segs=8),
              head,ceiling-.012,"CabinetHardware")
        solid(f"track ceiling seat {i+1}",box(s-.027,q-.027,s+.027,q+.027),
              ceiling-.012,ceiling,"Frame")
    for label,l,r in (("start",0,.024),("end",span-.024,span)):
        solid(label+" jamb adapter",box(l,-.036,r,.036),.012,head-.083,"Frame")
    ids=[]
    for i,keys in enumerate(p["paths"]):
        park=keys[0]
        pivot=world(park[1],park[2],0)
        meta=dict(id=group+f"/panel-{i+1}",group=group,kind="path",pivot=pivot,
                  keys=[[f,*world(s,q,0)[:2],side*angle] for f,s,q,angle in keys])
        ids.append(meta["id"])
        for label,region,plane,low,high,role in panel_parts(p,a.get("leaf_material","solid")=="glass"):
            mesh=prism(orient_polygons(region),low,high)
            vertices=[]
            for X,Y,Z in mesh.vertices:
                q,h=(Y,Z) if plane=="xy" else (Z,Y)
                vertices.append(world(park[1]-q,park[2]+X,h))
            mesh.vertices=vertices
            add(f"panel {i+1} "+label,mesh,role,meta,
                "door_leaf_frame" if label=="frame" else "door_hardware")
    a["resolved_leaf"]=dict(room=owner,operable=True,mechanism="movable",leaves=leaves)
    a["open_passage_fraction"]=[.024/span,1-.024/span]
    recipe.setdefault("hardware_result",[]).append(dict(name=a["name"],mechanism="movable",leaves=leaves,
        panel_pitch_m=p["pitch"],parking_bounds_m=list(p["parking_bounds"]),
        clear_open_width_m=span-.048,clear_open_head_m=head-.075,group=group))
    distance=next((dist for dist in (3.5,3.,2.5,2.,1.5)
                   if cells[owner].buffer(-.18).covers(
                       affine_transform(Point(span*.65,dist),matrix))),1.5)
    lens=min(27.,35.*distance/max(span*1.35,head*1.9))
    recipe.setdefault("operable_door_reviews",[]).append(dict(id=ids[0],ids=ids,
        label="movable-"+a["name"],eye=world(span*.65,distance,1.65),
        target=world(span*.48,.22,head*.53),lens=lens,intermediate=True,intermediate_fraction=5.5/(4*leaves),fill=True))
    return field
