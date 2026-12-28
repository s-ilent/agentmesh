"""Derive protected planar patches from authored stamp footprints and feature requirements.

No arbitrary evaluator introspection: callers supply physical feature widths and
target mip samples. Grouping is optional, bounded, and conservative. It merges
only identical receiver/frame sets when the combined rectangular reservation
is cheaper and its full footprint passes the existing visibility gate.
Temporary cells are staging allocations, not the final shape-aware pack.
"""
from dataclasses import dataclass
import numpy as np
from .surface_stamps import Stamp,_footprint
from .detail_split import Patch
from .detail_budget import patch_budget

@dataclass(frozen=True)
class DetailRequest:
    stamp: Stamp
    features: tuple
    border_m: float = .001

def screw_slot_requirement(radius_m,*,mip=3,min_texels=1.):
    # Analytic screw() half-response groove width (.10 to .24 of radius).
    # This is a sampling target, not measured visibility.
    if not np.isfinite(radius_m) or radius_m<=0:raise ValueError("Invalid screw radius")
    return dict(id="slot_half_response",width_m=float(.34*radius_m),mip=mip,min_texels=min_texels)

def plan(triangles,requests,*,size=512,base_px=400,guard_px=16,gutter_px=8,
         alignment=4,max_gap_m=.003,group=True,blockers=None):
    tri=np.asarray(triangles,float)
    extra=np.zeros((0,3,3)) if blockers is None else np.asarray(blockers,float)
    if tri.ndim!=3 or tri.shape[1:]!=(3,3) or extra.ndim!=3 or extra.shape[1:]!=(3,3) or not np.isfinite(tri).all() or not np.isfinite(extra).all():raise ValueError("Invalid receiver triangles")
    if type(size) is not int or type(base_px) is not int or type(guard_px) is not int or not 0<base_px<size or not 0<=guard_px<size-base_px or not np.isfinite(max_gap_m) or max_gap_m<0:raise ValueError("Invalid planning settings")
    if alignment!=4:raise ValueError("detail_split currently requires 4px alignment")
    req=sorted(requests,key=lambda r:r.stamp.id)
    if not req or len({r.stamp.id for r in req})!=len(req):raise ValueError("Explicit unique detail requests required")
    # Use one origin per group: world-coordinate projection into an identical
    # orthonormal frame. No merging of differently oriented stamp frames.
    def build(members):
        s=members[0].stamp
        frame=np.stack((s.u,s.v,np.cross(s.u,s.v)),axis=1).astype(float)
        if not np.allclose(frame.T@frame,np.eye(3),atol=1e-8,rtol=0):raise ValueError("Expected orthonormal frame")
        lo=[];hi=[];features=[]
        for r in members:
            t=r.stamp
            if tuple(sorted(t.faces))!=tuple(sorted(s.faces)) or not np.array_equal(t.u,s.u) or not np.array_equal(t.v,s.v) or abs((np.array(t.center)-s.center)@frame[:,2])>1e-8:raise ValueError("Different receiver/frame")
            if not np.isfinite(r.border_m) or r.border_m<0 or not r.features:raise ValueError("Invalid feature request")
            c=np.asarray(t.center)@frame[:,:2];e=np.asarray(t.half_extent_m)+r.border_m
            lo.append(c-e);hi.append(c+e)
            for f in r.features:
                features.append({**f,"id":t.id+"/"+f["id"]})
        lo=np.min(lo,axis=0);hi=np.max(hi,axis=0);ext=(hi-lo)/2
        center=frame@np.r_[(lo+hi)/2,np.asarray(s.center)@frame[:,2]]
        # Validate entire merged region, including intervening space.
        dummy=Stamp("allocation",tuple(center),s.u,s.v,tuple(ext),tuple(sorted(s.faces)),s.evaluate)
        _footprint(dummy,tri,extra)
        from shapely.geometry import Polygon,box
        from shapely.ops import unary_union
        xy=(tri[list(s.faces)]-center)@frame[:,:2]
        surface=unary_union([Polygon(q) for q in xy])
        rect=box(*(-ext),*ext)
        if not surface.contains(rect) or surface.boundary.distance(rect)<1e-7:raise ValueError("Allocation must lie strictly inside receiver")
        b=patch_budget(2*ext,features,gutter_px=gutter_px,alignment=alignment)
        return dict(members=members,center=center,extent=ext,features=features,budget=b,lo=lo,hi=hi,frame=frame)
    groups=[]
    for r in req:
        _footprint(r.stamp,tri,extra)
        groups.append(build([r]))
    def compatible(a,b):
        s=a["members"][0].stamp;t=b["members"][0].stamp
        return tuple(sorted(s.faces))==tuple(sorted(t.faces)) and np.array_equal(s.u,t.u) and np.array_equal(s.v,t.v) and abs((np.array(t.center)-s.center)@a["frame"][:,2])<=1e-8
    # Reject truly overlapping stamp footprints even if allocation grouping
    # would make one chart. Overlapping borders alone are permitted and must merge.
    for j,a in enumerate(groups):
        for b in groups[j+1:]:
            if not compatible(a,b):continue
            x=a["members"][0].stamp;y=b["members"][0].stamp
            delta=np.abs((np.asarray(x.center)-y.center)@a["frame"][:,:2])
            if np.all(delta<np.asarray(x.half_extent_m)+y.half_extent_m-1e-12):raise ValueError("Overlapping stamp footprints")
    history=[]
    while group:
        options=[]
        for j,a in enumerate(groups):
            for k,b in enumerate(groups[j+1:],j+1):
                if not compatible(a,b):continue
                gap=np.maximum(0,np.maximum(a["lo"],b["lo"])-np.minimum(a["hi"],b["hi"]))
                if np.linalg.norm(gap)>max_gap_m:continue
                try:c=build(sorted(a["members"]+b["members"],key=lambda r:r.stamp.id))
                except ValueError:continue
                saving=a["budget"]["reserved_pixels"]+b["budget"]["reserved_pixels"]-c["budget"]["reserved_pixels"]
                overlap=bool(np.all(np.minimum(a["hi"],b["hi"])>np.maximum(a["lo"],b["lo"])+1e-12))
                if saving>0 or overlap:options.append((-int(overlap),-saving,tuple(r.stamp.id for r in c["members"]),j,k,c))
        if not options:break
        _,cost,ids,j,k,c=min(options,key=lambda x:x[:5])
        history.append(dict(stamps=list(ids),saved_pixels=-cost))
        groups=[x for i,x in enumerate(groups) if i not in (j,k)]+[c]
    for j,a in enumerate(groups):
        for b in groups[j+1:]:
            if compatible(a,b) and np.all(np.minimum(a["hi"],b["hi"])>np.maximum(a["lo"],b["lo"])+1e-12):
                raise ValueError("Overlapping patch borders require a shared patch")
    # Allocate a staging cell in free top/right strips. Stable bottom-left
    # corner search, no rotations/rescaling. Final density_pack does shape packing.
    occupied=[(0,0,base_px+guard_px,base_px+guard_px)]
    patches=[];rows=[]
    for idx,g in enumerate(sorted(groups,key=lambda g:(-g["budget"]["reserved_pixels"],tuple(r.stamp.id for r in g["members"])))):
        w,h=g["budget"]["allocation_px"];possible=[]
        xs=sorted({0,*[x+W for x,y,W,H in occupied]});ys=sorted({0,*[y+H for x,y,W,H in occupied]})
        for y in ys:
            for x in xs:
                if x+w>size or y+h>size:continue
                if any(x<X+W and X<x+w and y<Y+H and Y<y+h for X,Y,W,H in occupied):continue
                possible.append((y,x))
        if not possible:raise ValueError("No staging cell fit; reduce base or use a larger staging atlas")
        y,x=min(possible);occupied.append((x,y,w,h))
        s=g["members"][0].stamp;pid=f"detail_{idx+1:03d}"
        patches.append(Patch(pid,tuple(g["center"]),s.u,s.v,tuple(g["extent"]),tuple(sorted(s.faces)),tuple(g["features"]),(x,y),gutter_px))
        rows.append(dict(id=pid,stamps=[r.stamp.id for r in g["members"]],origin_px=[x,y],budget=g["budget"]))
    return patches,dict(request_count=len(req),patch_count=len(patches),reserved_pixels=sum(r["budget"]["reserved_pixels"] for r in rows),merges=history,patches=rows,staging_only=True)
