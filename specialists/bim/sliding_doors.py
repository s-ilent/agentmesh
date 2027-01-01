"""Surface-mounted single and bi-parting doors with exportable translations."""
import math
import numpy as np
from shapely.geometry import box,Point,Polygon
from shapely.affinity import affine_transform
from shapely import orient_polygons
from agentmesh.assembly_hardware import sliding_door_plan
from build import prism,union

def receive(B,identity,recipe,a,cells,indoor,wall,cuts,z,w,forbidden,leaves):
    (x,y),(X,Y)=a["segment"];span=math.hypot(X-x,Y-y)
    u,v=(X-x)/span,(Y-y)/span
    lo=z+a.get("sill",0);hi=z+a["head"];t=a["wall_thickness"]
    if hi+.105>z+recipe["clear_height"]-.06:raise ValueError(a["name"]+": no headroom for sliding track")
    backing=wall.difference(union(g for _,g,l,h in cuts if z+l<hi+.095 and z+h>hi+.065))
    choice=None
    for side in (1,-1):
        matrix=[u,-v*side,v,u*side,x,y]
        owner=next((n for n in a["rooms"] if n in indoor and
                    indoor[n].covers(affine_transform(Point(span/2, t/2+.25),matrix))),None)
        if owner is None:continue
        for direction in (1,-1) if leaves==1 else (1,):
            p=sliding_door_plan(span,hi-lo,t,leaves=leaves,direction=direction)
            L,H=p["track"];mid=p["mid"];back=p["back"];front=p["front"]
            track=box(L,mid-.033,H,mid+.033)
            sweep=affine_transform(union([p["sweep"],track]),matrix)
            if not indoor[owner].buffer(-t/2,join_style="mitre").buffer(1e-7).covers(sweep):continue
            if sweep.intersection(forbidden).area>1e-7 or sweep.intersection(wall).area>1e-7:continue
            # Mounting plates must seat against the wall ABOVE the rough
            # opening, not against the glass in the neighboring apertures.
            candidates=[]
            for station in np.linspace(L+.06,H-.06,max(2,math.ceil((H-L)/.05)+1)):
                contact=affine_transform(box(station-.025,t/2-.001,station+.025,t/2-.00002),matrix)
                if backing.buffer(1e-7).covers(contact):candidates.append(float(station))
            if not candidates or candidates[0]-L>1.1 or H-candidates[-1]>1.1:continue
            supports=[candidates[0]]
            while supports[-1]<candidates[-1]-.10:
                nxt=max(s for s in candidates if s<=supports[-1]+1.25)
                if nxt-supports[-1]<.10:break
                supports.append(nxt)
            if len(supports)<2 or H-supports[-1]>1.1:continue
            choice=(p,side,matrix,owner,sweep,supports);break
        if choice:break
    if choice is None:raise ValueError(a["name"]+": no unobstructed sliding door run")
    p,side,matrix,owner,sweep,supports=choice
    back,front,mid=p["back"],p["front"],p["mid"];L,H=p["track"]
    group=f"{z:g}/{a['name']}"
    def xyz(s,q,h):return (x+u*s-v*side*q,y+v*s+u*side*q,h)
    def add_mesh(label,mesh,role,kind="door_hardware",meta=None):
        if mesh.volume<0:mesh.invert()
        obj=B.add(identity(a["name"]+" "+label),"IfcMember",None,0,0,z,kind,role,meshes=[mesh])
        if meta:B.products[obj.GlobalId]["door_motion"]=meta
        return obj
    def solid(label,g,L0,H0,role,meta=None):
        obj=B.add(identity(a["name"]+" "+label),"IfcBuildingElementProxy",
                  orient_polygons(affine_transform(g,matrix)),L0,H0,z,"door_hardware",role)
        if meta:B.products[obj.GlobalId]["door_motion"]=meta
    # One slotted rail, both ends open to accept carriage assembly.
    # Section coords are room-side distance and elevation.
    section=Polygon([(mid-.033,hi+.035),(mid-.012,hi+.035),(mid-.012,hi+.045),
                     (mid-.023,hi+.045),(mid-.023,hi+.095),(mid+.023,hi+.095),
                     (mid+.023,hi+.045),(mid+.012,hi+.045),(mid+.012,hi+.035),
                     (mid+.033,hi+.035),(mid+.033,hi+.105),(mid-.033,hi+.105)])
    mesh=prism(orient_polygons(section),L,H)
    mesh.vertices=[xyz(s,q,h) for q,h,s in mesh.vertices]
    add_mesh("sliding track",mesh,"Frame")
    for i,station in enumerate(supports):
        solid(f"track bracket {i+1}",box(station-.025,t/2,station+.025,mid-.033),
              hi+.065,hi+.095,"CabinetHardware")
    ids=[]
    for i,row in enumerate(p["leaves"]):
        A,C=row["closed"];travel=row["travel"];A+=travel;C+=travel
        meta=dict(id=group+f"/leaf-{i+1}",group=group,kind="translate",
                  pivot=list(xyz((A+C)/2,mid,lo)),close_delta_m=[-travel*u,-travel*v,0.])
        ids.append(meta["id"]);label=f"sliding leaf {i+1} "
        outer=box(A,lo+.008,C,hi-.008)
        inner=box(A+.05,lo+.12,C-.05,hi-.065)
        frame=prism(orient_polygons(outer.difference(inner)),back,front)
        frame.vertices=[xyz(s,q,h) for s,h,q in frame.vertices]
        add_mesh(label+"frame",frame,"Frame","door_leaf_frame",meta)
        pane=prism(inner,back+.008,front-.008)
        pane.vertices=[xyz(s,q,h) for s,h,q in pane.vertices]
        add_mesh(label+"panel",pane,"Glass" if a.get("leaf_material","glass")=="glass" else "ScreenPanel","detail",meta)
        # Pull stands off the leading stile, entirely inside the leaf span.
        grip=C-.025 if travel<0 else A+.025
        for k,height in enumerate((lo+.88,lo+1.07)):
            solid(label+f"pull mount {k+1}",box(grip-.006,front,grip+.006,front+.018),
                  height-.006,height+.006,"CabinetHardware",meta)
        solid(label+"pull grip",box(grip-.006,front+.018,grip+.006,front+.024),
              lo+.874,lo+1.076,"CabinetHardware",meta)
        for j,station in enumerate((A+.13,C-.13)):
            solid(label+f"hanger {j+1}",box(station-.009,mid-.006,station+.009,mid+.006),
                  hi-.008,hi+.045,"CabinetHardware",meta)
            solid(label+f"carriage {j+1}",box(station-.026,mid-.020,station+.026,mid+.020),
                  hi+.045,hi+.088,"CabinetHardware",meta)
    a["resolved_leaf"]=dict(room=owner,operable=True,mechanism="sliding",leaves=leaves)
    recipe.setdefault("hardware_result",[]).append(dict(name=a["name"],mechanism="sliding",leaves=leaves,
               travel_m=[abs(q["travel"]) for q in p["leaves"]],track_length_m=H-L,group=group))
    eye=xyz(span/2,front+2.0,z+1.52);target=xyz(span/2,mid,z+1.3)
    recipe.setdefault("operable_door_reviews",[]).append(dict(id=ids[0],ids=ids,
                          label="sliding-"+a["name"],eye=eye,target=target,lens=25))
    return sweep
