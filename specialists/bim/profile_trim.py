"""BIM receiver for wall-backed mouldings and continuous window frames."""
import math
import numpy as np
import trimesh as tm
import shapely as sh
from shapely.geometry import Point,Polygon,LineString,mapping
from agentmesh.architectural_profiles import settings,backed_sweep,perimeter_frame
from build import union,cross_section

def emit(B,identity,name,data,z,role,kind="profile_trim"):
    mesh=tm.Trimesh(data["vertices"],data["faces"],process=False)
    obj=B.add(identity(name),"IfcCovering" if kind=="profile_trim" else "IfcMember",
              None,0,0,z,kind,role,meshes=[mesh])
    B.products[obj.GlobalId]["profile_uv"]={k:data[k] for k in
                 ("vertices","uv","ring_size","closed","end_u","perimeter","contours")}
    return obj,mesh

def glazing(B,identity,a,z,lo,hi,width,depth,config,recipe):
    name=a["name"]
    data=perimeter_frame(a["segment"],lo,hi,width,depth,
                         min(config["frame_chamfer"],width/5,depth/5))
    obj,mesh=emit(B,identity,name+" joined perimeter",data,z,"Frame","profile_frame")
    (x,y),(X,Y)=a["segment"];length=math.hypot(X-x,Y-y);u,v=(X-x)/length,(Y-y)/length
    # Readback audit uses this exact rectangular aperture envelope. The
    # swept frame has chamfered edges and is contained in the opening.
    plan=Polygon([(x-v*depth/2,y+u*depth/2),(X-v*depth/2,Y+u*depth/2),
                  (X+v*depth/2,Y-u*depth/2),(x+v*depth/2,y-u*depth/2)])
    for h in np.linspace(lo+.0002,hi-.0002,9):
        if cross_section(mesh,float(h)).difference(plan.buffer(2e-6)).area>1e-6:
            raise ValueError(name+": frame outside aperture")
    recipe.setdefault("profile_trim_result",[]).append(dict(name=name,type="window_frame",
        components=1,junctions=data["junctions"],length_m=2*(length+hi-lo-2*width)))
    return obj

def wall_trim(B,identity,recipe,name,clear,blocked,z,base,kind,depth,height,role):
    rows=recipe.setdefault("profile_trim_result",[])
    views=recipe.setdefault("profile_trim_reviews",[])
    report=dict(name=name,type=kind,components=0,junctions=0,closed_runs=0,length_m=0.,
                section_checks=0)
    for i,data in enumerate(backed_sweep(clear,blocked,kind,depth,height,base)):
        mesh=tm.Trimesh(data["vertices"],data["faces"],process=False)
        heights=sorted(set(round(float(v),8) for v in mesh.vertices[:,2]))
        for a,b in zip(heights,heights[1:]):
            if b-a<1e-6:continue
            for f in (.15,.5,.85):
                q=cross_section(mesh,a+(b-a)*f)
                if q.difference(clear.buffer(2e-6)).area>1e-6 or q.intersection(blocked).area>1e-6:
                    raise ValueError(name+": swept "+kind+" leaves reserved clear footprint")
                # A wall-backed moulding must touch its actual wall face.
                if q.intersection(clear.boundary.buffer(.00005)).area<1e-7:
                    raise ValueError(name+": moulding lost its wall backing")
                report["section_checks"]+=1
        emit(B,identity,name+" "+kind+" run "+str(i+1),data,z,role)
        p=np.asarray(data["path"])
        length=float(np.linalg.norm(np.diff(np.r_[p,p[:1]] if data["closed"] else p,axis=0),axis=1).sum())
        report["components"]+=1;report["junctions"]+=data["junctions"]
        report["closed_runs"]+=int(data["closed"]);report["length_m"]+=length
        # Select a genuine corner, viewed from the clear room side.
        if len(views)<3 and len(p)>2 and data["junctions"] and not any(v["kind"]==kind for v in views):
            for j in range(1,len(p)-1):
                a,b,c=p[j-1],p[j],p[j+1]
                u=(b-a)/np.linalg.norm(b-a);v=(c-b)/np.linalg.norm(c-b)
                if abs(float(u@v))>.96:continue
                n=np.array([-u[1]-v[1],u[0]+v[0]])
                if np.linalg.norm(n)<.1:continue
                n/=np.linalg.norm(n)
                eye=b[:2]+n*.80
                if not clear.buffer(-.10).covers(Point(*eye)) or blocked.buffer(.05).covers(Point(*eye)):continue
                views.append(dict(kind=kind,eye=[*eye,base+height*.55+(.35 if kind!="cove" else -.35)],
                                  target=[*b[:2],base+height*.55],lens=43))
                break
    rows.append(report)


def welded_glazing(B,identity,a,z,lo,hi,depth,bevel,schedule,recipe,indoor,*,seat_depth=0.,rebate=0.):
    """One manufactured grid from the same schedule that fits the panes."""
    from agentmesh.architectural_detail import welded_glazing_grid
    from wall_geometry import clear_room
    data,field=welded_glazing_grid(schedule,depth,bevel,seat_depth=seat_depth,rebate=rebate)
    (x,y),(X,Y)=a["segment"];length=math.hypot(X-x,Y-y);u,v=(X-x)/length,(Y-y)/length
    # Local grid plane is (station, world elevation); its extrusion is
    # perpendicular to the aperture plane. Correct handedness explicitly.
    vertices=[(x+u*s+v*q,y+v*s-u*q,h) for s,h,q in data["vertices"]]
    mesh=tm.Trimesh(vertices,data["faces"],process=False)
    if mesh.volume<0:mesh.invert()
    obj=B.add(identity(a["name"]+" welded glazing grid"),"IfcMember",
              None,0,0,z,"profile_frame","Frame",meshes=[mesh])
    B.products[obj.GlobalId]["grid_section"]=dict(origin=[x,y],tangent=[u,v],depth=depth,
                                                   bevel=bevel,region=mapping(field),seat_depth=seat_depth,rebate=rebate)
    rows=recipe.setdefault("welded_glazing_result",[])
    rows.append(dict(name=a["name"],panels=len(field.interiors),components=1,
                     previous_components=sum(role not in ("pane","spandrel") for role,_ in schedule),
                     bevel_m=bevel,rebate_m=rebate,seat_depth_m=seat_depth,triangles=len(mesh.faces)))
    if rebate:
        from agentmesh.assembly_hardware import pane_seal
        from build import prism
        seal_count=0
        for role,rect in schedule:
            if role not in ("pane","spandrel"):continue
            if min(rect[2]-rect[0],rect[3]-rect[1])<=.018:continue
            meshes=[]
            for region,L,H in pane_seal(rect,seat_depth):
                gasket=prism(region,L,H)
                gasket.vertices=[(x+u*s+v*q,y+v*s-u*q,h) for s,h,q in gasket.vertices]
                if gasket.volume<0:gasket.invert()
                meshes.append(gasket)
            B.add(identity(a["name"]+" glazing seal pair"),"IfcBuildingElementProxy",
                  None,0,0,z,"glazing_seal","GlazingSeal",meshes=meshes)
            seal_count+=len(meshes)
        rows[-1]["seals"]=seal_count
    samples=recipe.setdefault("window_grid_samples",[])
    for role,(l,b,R,T) in schedule:
        if role in ("pane","spandrel"):continue
        s=(l+R)/2;h=(b+T)/2;px,py=x+u*s,y+v*s
        # Direct rays at the physical frame web from just beyond each
        # face. The center of each original member survives welding.
        for sign in (-1,1):
            nx,ny=-v*sign,u*sign
            samples.append(dict(name=a["name"]+" "+role,origin=[px+nx*(depth/2+.012),py+ny*(depth/2+.012),h],
                                direction=[-nx,-ny,0],distance=.022,
                                target=[px+nx*depth/2,py+ny*depth/2,h]))
    if not recipe.get("window_grid_review"):
        for name in a["rooms"]:
            if name not in indoor:continue
            for sign in (-1,1):
                p=Point(x+u*length*.5-v*sign*1.8,y+v*length*.5+u*sign*1.8)
                if clear_room(recipe,name,indoor[name]).buffer(-.12).covers(p):
                    recipe["window_grid_review"]=dict(eye=[p.x,p.y,min(hi-.10,lo+1.45)],
                              target=[x+u*length*.5,y+v*length*.5,(lo+hi)/2],lens=32)
                    break
            if recipe.get("window_grid_review"):break
    return obj

def audit_grid_section(mesh,meta):
    """Actual evaluated IFC solid, sliced along aperture depth."""
    from agentmesh.profiles import indexed_mesh_section,grid_offsets
    from shapely.geometry import shape,box
    x,y=meta["origin"];u,v=meta["tangent"]
    local=np.asarray(mesh.vertices).copy();dx=local[:,0]-x;dy=local[:,1]-y
    coords=np.c_[dx*u+dy*v,local[:,2],dx*v-dy*u]
    local_mesh=tm.Trimesh(coords,mesh.faces,process=False)
    field=shape(meta["region"]);depth=meta["depth"];bevel=meta["bevel"]
    count=0
    rebate=meta.get("rebate",0.);seat=meta.get("seat_depth",0.)
    stations={depth/2*f for f in (-.97,-.75,-.33,0.,.33,.75,.97)}
    if rebate:
        stations.update(sign*(seat/2+d) for sign in (-1,1) for d in (.0005,.002,.0035))
    for station in sorted(stations):
        outer,inner=grid_offsets(station,depth,bevel,seat,rebate)
        x,y,X,Y=field.bounds
        expected=box(x+outer,y+outer,X-outer,Y-outer)
        openings=[]
        for ring in field.interiors:
            x,y,X,Y=ring.bounds
            openings.append(box(x-inner,y-inner,X+inner,Y+inner))
        expected=expected.difference(sh.union_all(openings))
        actual=indexed_mesh_section(local_mesh,station)
        if actual is None or actual.symmetric_difference(expected).area>1e-5:
            raise ValueError("Evaluated welded grid lost its section or glazing apertures")
        count+=1
    return count
