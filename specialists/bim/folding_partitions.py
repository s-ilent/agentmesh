"""Fit accordion partitions to the existing BIM door receiver."""
import math
from shapely.geometry import box,Point
from shapely.affinity import affine_transform
from shapely import orient_polygons
from build import prism,union
from agentmesh.folding_partition import folding_plan,folding_parts,slotted_track_section
from agentmesh.articulation import folding_link


def receive(B,identity,recipe,a,cells,wall,cuts,z,forbidden,leaves):
    start,end=a["segment"];span=math.dist(start,end);head=a["head"]
    if a.get("sill",0)!=0 or not set(a["rooms"])<=set(cells):
        raise ValueError(a["name"]+": folding partition requires an interior floor-level opening")
    p=folding_plan(span,head,leaves)
    opening=next(g for key,g,l,h in cuts if key==a["name"])
    other_wall=wall.difference(opening)
    choice=None
    for flip in (False,True):
        (x,y),(X,Y)=(end,start) if flip else (start,end)
        u,v=(X-x)/span,(Y-y)/span
        for side in (1,-1):
            matrix=[u,-v*side,v,u*side,x,y]
            field=affine_transform(p["sweep"],matrix)
            owner=next((n for n in a["rooms"] if cells[n].covers(
                affine_transform(Point(span/2,p["pitch"]*.65),matrix))),None)
            if owner is None or not union([cells[owner],opening]).buffer(1e-6).covers(field):
                continue
            if field.intersection(other_wall).area>1e-7 or field.intersection(forbidden).area>1e-7:
                continue
            choice=(matrix,side,flip,owner,field);break
        if choice:break
    if choice is None:raise ValueError(a["name"]+": no unobstructed folding sweep")
    matrix,side,flip,owner,field=choice
    u,C,v,D,x,y=matrix
    group=f"{z:g}/{a['name']}"
    def world(s,q,h):
        return [x+u*s+C*q,y+v*s+D*q,z+h]
    def add(label,mesh,role,kind="door_hardware",meta=None):
        if mesh.volume<0:mesh.invert()
        obj=B.add(identity(a["name"]+" "+label),"IfcMember",None,0,0,z,kind,role,meshes=[mesh])
        if meta:B.products[obj.GlobalId]["door_motion"]=meta
    def solid(label,g,L,H,role):
        mesh=prism(orient_polygons(g),L,H)
        mesh.vertices=[world(*co) for co in mesh.vertices]
        add(label,mesh,role)
    d=p["depth"];s=p["start"];L=p["pitch"];angle=p["angle"]
    # A continuous slotted rail sits against the already seated header.
    rail=prism(orient_polygons(slotted_track_section(head)),s-.020,span-.003)
    rail.vertices=[world(t,q+d/2,h) for q,h,t in rail.vertices]
    add("folding overhead track",rail,"Frame")
    # Fixed jamb adapter and terminal strike seat on the joined jambs.
    solid("parking jamb adapter",box(0,-d/2,s-.006,d/2),.010,head-.082,"Frame")
    solid("terminal strike",box(span-.020,-d/2,span,d/2),.010,head-.082,"Frame")
    solid("parking jamb seal",box(s-.006,-.006,s-.002,.006),.010,head-.082,"GlazingSeal")
    solid("terminal strike seal",box(span-.024,-.006,span-.020,.006),.010,head-.082,"GlazingSeal")
    for j,f in enumerate((.17,.50,.83)):
        h=head*f
        barrel=Point(s,d/2).buffer(.0055,quad_segs=8)
        bore=Point(s,d/2).buffer(.0028,quad_segs=8)
        hinge=union([barrel,box(s-.006,d/2-.002,s,d/2)]).difference(bore)
        for k,(low,high) in enumerate(((h-.032,h-.011),(h+.011,h+.032))):
            solid(f"jamb hinge {j+1} knuckle {k+1}",hinge,low,high,"CabinetHardware")
    ids=set()
    for label,region,plane,low,high,role,i,turn in folding_parts(p,a.get("leaf_material","solid")=="glass"):
        xx,yy,aa=folding_link(L,d,angle,i)
        center=(s+xx,yy+d/2)
        meta=dict(id=group+f"/{'panel' if turn else 'guide'}-{i+1}",group=group,kind="fold",
                  pivot=world(*center,0.),fold=dict(pitch=L,depth=d,angle=angle,index=i,axis=[u,v],side=side,rotate=turn))
        ids.add(meta["id"])
        mesh=prism(orient_polygons(region),low,high)
        c,ss=(math.cos(aa),math.sin(aa)) if turn else (1.,0.)
        vertices=[]
        for X,Y,Z in mesh.vertices:
            q,h=(Y,Z) if plane=="xy" else (Z,Y)
            vertices.append(world(center[0]+c*X-ss*q,center[1]+ss*X+c*q,h))
        mesh.vertices=vertices
        add(label,mesh,role,"door_leaf_frame" if label.endswith(" frame") else "door_hardware",meta)
    a["resolved_leaf"]=dict(room=owner,operable=True,mechanism="folding",leaves=leaves)
    # Native walkability samples use the unoccupied portion, not the stack.
    strike=.024
    a["open_passage_fraction"]=[strike/span,1-p["parking"]/span] if flip else [p["parking"]/span,1-strike/span]
    recipe.setdefault("hardware_result",[]).append(dict(name=a["name"],mechanism="folding",leaves=leaves,
        panel_pitch_m=L,parking_width_m=p["parking"],clear_open_width_m=span-p["parking"]-strike,clear_open_head_m=head-.075,group=group))
    # Choose the furthest supported camera on the swing side. Short
    # rooms use a wider lens rather than hiding the parked stack.
    distance=next((dist for dist in (3.5,3.0,2.5,2.0,1.5)
                   if cells[owner].buffer(-.18).covers(
                       affine_transform(Point(span*.5,dist),matrix))),1.5)
    lens=min(28.,35.*distance/max(span*1.28,head*1.8))
    recipe.setdefault("operable_door_reviews",[]).append(dict(id=sorted(ids)[0],ids=sorted(ids),
        label="folding-"+a["name"],eye=world(span*.5,distance,1.55),
        target=world(span*.5,0,head*.52),lens=lens,intermediate=True,fill=True))
    return field
