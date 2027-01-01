"""Resolve full-width doors and attach reusable native pivot metadata."""
import math
import numpy as np
import trimesh as tm
from shapely.geometry import box,Point
from shapely import orient_polygons
from shapely.affinity import affine_transform,rotate
from agentmesh.assembly_hardware import operable_door_plan
from agentmesh.architectural_detail import door_pull_profile
from build import union,prism

def receive(B,identity,recipe,a,cells,wall,cuts,z,w,forbidden):
    (x,y),(X,Y)=a["segment"];length=math.hypot(X-x,Y-y)
    u,v=(X-x)/length,(Y-y)/length
    lo=z+a.get("sill",0);hi=z+a["head"];t=a["wall_thickness"]
    plan=operable_door_plan(length,hi-lo,w,t);face=plan["face"]
    opening=next(g for key,g,l,h in cuts if key==a["name"])
    other_wall=wall.difference(opening)
    preferred=1 if cells[a["rooms"][0]].covers(Point(x-v*.4,y+u*.4)) else -1
    def transform(hinge,side):
        return [-u if hinge else u,-v*side,-v if hinge else v,u*side,
                x+(u*length if hinge else 0),y+(v*length if hinge else 0)]
    choice=None
    for hinge,side in ((False,preferred),(False,-preferred),(True,preferred),(True,-preferred)):
        matrix=transform(hinge,side)
        point=affine_transform(Point(length*.5,face+.15),matrix)
        owner=next((n for n in a["rooms"] if n in cells and cells[n].covers(point)),None)
        if owner is None:continue
        sweep=affine_transform(plan["sweep"],matrix)
        keepout=union([sweep,affine_transform(plan["fixed"],matrix)])
        if not union([cells[owner],opening]).buffer(.002).covers(keepout):continue
        if keepout.intersection(forbidden).area>1e-7 or keepout.intersection(other_wall).area>1e-7:continue
        choice=(hinge,side,owner,matrix,keepout);break
    if choice is None:raise ValueError(a["name"]+": no collision-free full-width door swing")
    hinge,side,owner,matrix,keepout=choice
    pivot=affine_transform(Point(*plan["pivot"]),matrix)
    meta=dict(id=f"{z:g}/{a['name']}",pivot=[pivot.x,pivot.y,lo],
              close_delta_rad=-math.pi/2*side*(-1 if hinge else 1))
    def world(g,moving=False):
        return affine_transform(rotate(g,90,origin=plan["pivot"]) if moving else g,matrix)
    def add(label,g,L,H,material,moving=False,kind="door_hardware"):
        obj=B.add(identity(a["name"]+" "+label),"IfcBuildingElementProxy",
                  world(g,moving),L,H,z,kind,material)
        if moving:B.products[obj.GlobalId]["door_motion"]=meta
    def add_mesh(label,mesh,material,kind="detail"):
        obj=B.add(identity(a["name"]+" "+label),"IfcMember",None,0,0,z,kind,material,meshes=[mesh])
        B.products[obj.GlobalId]["door_motion"]=meta
    def transform_vertices(vertices):
        p,q=plan["pivot"];A,B0,C,D,xx,yy=matrix
        return [(A*(p-(Y-q))+B0*(q+(X-p))+xx,C*(p-(Y-q))+D*(q+(X-p))+yy,Z)
                for X,Y,Z in vertices]
    # Construct the closed panel once, then rotate every moving member
    # through the same exact hinge transform into the authored open pose.
    gap=plan["gap"];back=plan["back"]
    outer=box(gap,lo+.008,length-gap,hi-.004)
    inner=box(gap+.05,lo+.128,length-gap-.05,hi-.064)
    mesh=prism(orient_polygons(outer.difference(inner)),back,face)
    mesh.vertices=transform_vertices([(s,q,h) for s,h,q in mesh.vertices])
    if mesh.volume<0:mesh.invert()
    add_mesh("open leaf frame",mesh,"Frame","door_leaf_frame")
    leaf_role=a.get("leaf_material","glass")
    mesh=prism(inner,back+.010,face-.010)
    mesh.vertices=transform_vertices([(s,q,h) for s,h,q in mesh.vertices])
    if mesh.volume<0:mesh.invert()
    add_mesh("open leaf glazing" if leaf_role=="glass" else "open leaf solid panel",mesh,
             "Glass" if leaf_role=="glass" else "ScreenPanel")
    data=door_pull_profile(-face,length-.025,lo+.87,lo+1.06)
    mesh=tm.Trimesh(transform_vertices([(s,-q,h) for q,s,h in data["vertices"]]),data["faces"],process=False)
    if mesh.volume<0:mesh.invert()
    add_mesh("door pull",mesh,"CabinetHardware","profile_frame")
    # Stops are seated on the clear jamb faces and underside of the head.
    for i,g in enumerate(plan["stops"]):
        add(f"frame stop {i+1}",g,lo+.004,hi-.012,"Frame")
    add("head stop",box(0,back-.012,length,back),hi-.012,hi,"Frame")
    add("latch faceplate",plan["latch"],lo+.91,lo+.98,"CabinetHardware",True)
    add("strike faceplate",plan["strike"],lo+.91,lo+.98,"CabinetHardware")
    for i,f in enumerate((.14,.86)):
        h=lo+(hi-lo)*f
        for label,g,L,H,moving in (
                ("lower knuckle",plan["fixed"],h-.041,h-.0145,False),
                ("moving knuckle",plan["moving"],h-.0135,h+.0135,True),
                ("upper knuckle",plan["fixed"],h+.0145,h+.041,False),
                ("pin",plan["pin"],h-.042,h+.042,False)):
            add(f"hinge {i+1} "+label,g,L,H,"CabinetHardware",moving)
    a["resolved_leaf"]=dict(room=owner,hinge="end" if hinge else "start",operable=True)
    row=dict(name=a["name"],hinges=2,knuckles=6,pins=2,operable=True,
             leaf_width_m=length-2*gap,leaf_height_m=hi-lo-.012,
             poses_checked=plan["poses_checked"],**meta)
    recipe.setdefault("hardware_result",[]).append(row)
    eye=affine_transform(Point(length*.5,face+1.9),matrix)
    target=affine_transform(Point(length*.5,face),matrix)
    recipe.setdefault("operable_door_reviews",[]).append(dict(id=meta["id"],
                    eye=[eye.x,eye.y,z+1.45],target=[target.x,target.y,z+1.25],lens=24))
    return keepout
