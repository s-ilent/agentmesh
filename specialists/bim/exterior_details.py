"""Fitted reveals, continuous surrounds and corner flashings.

All pieces share the existing wall/aperture datums. Meshes are emitted
through the same profile receiver as interior mouldings.
"""
import math
import numpy as np
import shapely as sh
import trimesh as tm
from shapely.geometry import Polygon,Point,LineString,box
from shapely.affinity import affine_transform
from agentmesh.curves import junction_sweep
from agentmesh.exterior_wall import settings
from agentmesh.architectural_detail import facade_dimensions
from build import union,cross_section
from profile_trim import emit

def ring(segment,lo,hi,width,depth,offset=0.):
    (x,y),(X,Y)=segment
    L=math.hypot(X-x,Y-y);u=(X-x)/L;v=(Y-y)/L
    def xyz(s,z):return (x+u*s-v*offset,y+v*s+u*offset,z)
    path=[xyz(width/2,lo+width/2),xyz(L-width/2,lo+width/2),
          xyz(L-width/2,hi-width/2),xyz(width/2,hi-width/2)]
    q=[(-width/2,-depth/2),(width/2,-depth/2),(width/2,depth/2),(-width/2,depth/2)]
    return junction_sweep(path,q,closed=True,up=(v,-u,0),join="mitre")

def reveals(B,identity,recipe,indoor,z):
    config=settings(recipe.get("exterior_assembly"),recipe["wall_thickness"])
    if not config:return
    style=facade_dimensions(recipe);t=recipe["wall_thickness"];w=config["reveal"]
    inside=union(indoor.values())
    rows=recipe.setdefault("exterior_detail_result",[])
    for a in recipe["apertures"]:
        if a["assembly"]!="glass" or a["rooms"][1] in indoor:continue
        (x,y),(X,Y)=a["segment"];L=math.hypot(X-x,Y-y);u=(X-x)/L;v=(Y-y)/L
        mid=Point((x+X)/2-v*.015,(y+Y)/2+u*.015)
        sign=-1 if inside.covers(mid) else 1
        depth=(t-min(t,style["frame_depth"]))/2
        if depth<.01:continue
        # The liner is entirely outside the frame depth and within the
        # opening, with a 1 mm frame clearance. It returns to the façade.
        D=depth-.001;offset=sign*(t/2-D/2)
        lo=z+a.get("sill",0);hi=z+a["head"]
        data=ring(a["segment"],lo,hi,w,D,offset)
        emit(B,identity,a["name"]+" exterior reveal liner",data,z,"WindowReveal","profile_frame")
        rows.append(dict(name=a["name"],type="reveal",depth_m=D,junctions=data["junctions"]))

def surround_mesh(segment,lo,hi,width,projection,transform):
    # U-shaped header and jambs; sill remains a separate deeper ledge.
    # Local plane has outward depth on Y. Mitred header corners share rings.
    L=LineString(segment).length
    u,n,v,m,x,y=transform
    def xyz(s,Z):return (x+u*s+n*projection/2,y+v*s+m*projection/2,Z)
    path=[xyz(-width/2,lo),xyz(-width/2,hi+width/2),
          xyz(L+width/2,hi+width/2),xyz(L+width/2,lo)]
    q=[(-width/2,-projection/2),(width/2,-projection/2),
       (width/2,projection/2),(-width/2,projection/2)]
    return junction_sweep(path,q,up=(n,m,0),join="mitre")

def corner_flashing(B,identity,recipe,indoor,wall,z,h,blocked,planned):
    config=settings(recipe.get("exterior_assembly"),recipe["wall_thickness"])
    if not config or not config["corner_flashing"]:return
    envelope=union([*indoor.values(),wall])
    rows=recipe.setdefault("exterior_detail_result",[])
    # Short folded metal angles, restricted to the clear mid-height band.
    # Keep both wings on their actual exterior wall faces.
    bh=recipe.get("facade_articulation",{}).get("band_height",.13) if isinstance(recipe.get("facade_articulation"),dict) else .13
    lo=z+bh+.015;hi=z+h-bh-.015
    for poly in sh.get_parts(sh.orient_polygons(envelope)):
        if poly.geom_type!="Polygon":continue
        for ring0 in (poly.exterior,*poly.interiors):
            coords=np.asarray(ring0.coords)[:-1]
            for i,p in enumerate(coords):
                a=p-coords[i-1];b=coords[(i+1)%len(coords)]-p
                A=np.linalg.norm(a);B0=np.linalg.norm(b)
                if min(A,B0)<.25:continue
                u=a/A;v=b/B0;turn=float(u[0]*v[1]-u[1]*v[0])
                if abs(turn)<.15 or float(u@v)<-.65:continue
                # Exterior is to the right of oriented envelope edges.
                path=[p-u*.085,p,p+v*.085]
                q=[(-.008,0),(0,0),(0,hi-lo),(-.008,hi-lo)]
                data=junction_sweep([(*xy,lo) for xy in path],q,upright=True,join="mitre",mitre_limit=3.)
                mesh=tm.Trimesh(data["vertices"],data["faces"],process=False)
                field=cross_section(mesh,(lo+hi)/2)
                if field.intersection(envelope).area>1e-7 or field.intersection(blocked).area>1e-7:continue
                if any(field.intersection(g).area>1e-7 and lo<H and hi>L for g,L,H in planned):continue
                emit(B,identity,"Facade corner flashing",data,z,"FacadeFlashing","facade")
                planned.append((field,lo,hi))
                rows.append(dict(name="corner flashing",type="flashing",junctions=data["junctions"],xy=p.tolist()))
