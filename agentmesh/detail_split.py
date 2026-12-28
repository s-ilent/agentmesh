"""Pre-bake interior planar detail patches. No added surfaces or material slots.

Default: patches strictly inside an explicit connected coplanar receiver.
Opt-in clipped mode requires independent supported feature footprints and
propagates edge subdivisions into adjacent faces.
Clips the original triangle polygons, triangulates both regions and interpolates
source corner attributes. Shared source-edge vertices are keyed by topology,
not global position welding. Fails on any nonconforming edge or area mismatch.
"""
from dataclasses import dataclass
import numpy as np
from shapely.geometry import Polygon,box,Point,MultiPoint
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles
from collections import Counter
from .detail_budget import patch_budget
from .host import uv_audit
from .uv_backends import chart_ids
from .chartmesh import raster_charts

@dataclass(frozen=True)
class Patch:
    id:str
    center:tuple
    u:tuple
    v:tuple
    half_extent_m:tuple
    faces:tuple
    features:tuple
    cell_origin_px:tuple
    gutter_px:int=8
    # Opt-in boundary clipping; explicit actual feature support is required.
    support_radius_m:float|None=None
    support_rectangles_m:tuple=()

def _polys(g):
    if g.is_empty:return
    if g.geom_type=="Polygon":
        if g.area>1e-16:yield g
    elif hasattr(g,"geoms"):
        for q in g.geoms:yield from _polys(q)

def _incidence(f):
    return Counter(tuple(sorted((int(a),int(b)))) for t in f for a,b in zip(t,np.roll(t,-1)))

def split(positions,faces,uv0,uv1,corner_normals,smooth,offsets,patches,*,size=512,base_px=400,guard_px=16,clip_boundary=False,require_seeded=True,blockers=None):
    p=np.asarray(positions,float);f=np.asarray(faces);u0=np.asarray(uv0,float);u1=np.asarray(uv1,float)
    n=np.asarray(corner_normals,float);smooth=np.asarray(smooth);d=np.asarray(offsets,float)
    if f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or p.ndim!=2 or p.shape[1]!=3 or np.any(f<0) or np.any(f>=len(p)) or u0.shape!=(len(f),3,2) or u1.shape!=u0.shape or n.shape!=(len(f),3,3) or d.shape!=p.shape or smooth.shape!=(len(f),):
        raise ValueError("Invalid source arrays")
    if not all(np.isfinite(x).all() for x in (p,u0,u1,n,d)) or not (0<base_px<size) or guard_px<0:raise ValueError("Invalid inputs")
    if any(k!=2 for k in _incidence(f).values()):raise ValueError("Expected closed manifold source")
    if not np.array_equal(d[f],np.broadcast_to(d[f][:,:1],(len(f),3,3))):raise ValueError("Source face crosses assembly offsets")
    for uv in (u0,u1):
        if any(uv_audit(uv.tolist())[k] for k in ("overlap_pairs","outside","degenerate")):raise ValueError("Invalid source UVs")
    a=p+d;tri=a[f];spec=[];seen=set();cells=[]
    extra=np.zeros((0,3,3)) if blockers is None else np.asarray(blockers,float)
    if extra.ndim!=3 or extra.shape[1:]!=(3,3) or not np.isfinite(extra).all():raise ValueError("Invalid external blockers")
    if not isinstance(clip_boundary,bool) or not isinstance(require_seeded,bool):raise ValueError("Explicit boolean gates required")
    for s in patches:
        if not s.id or s.id in seen:raise ValueError("Duplicate patch ID")
        seen.add(s.id)
        c=np.asarray(s.center,float);u=np.asarray(s.u,float);v=np.asarray(s.v,float);ext=np.asarray(s.half_extent_m,float)
        if c.shape!=(3,) or u.shape!=(3,) or v.shape!=(3,) or ext.shape!=(2,) or not np.isfinite(np.r_[c,u,v,ext]).all() or np.any(ext<=0) or abs(u@u-1)>1e-8 or abs(v@v-1)>1e-8 or abs(u@v)>1e-8:raise ValueError("Invalid patch frame")
        ids=tuple(s.faces)
        if not ids or len(set(ids))!=len(ids) or min(ids)<0 or max(ids)>=len(f):raise ValueError("Invalid patch faces")
        normal=np.cross(u,v);local=(tri-c)@np.stack((u,v,normal),axis=1)
        polygons={i:Polygon(local[i,:,:2]) for i in ids}
        if any(np.max(abs(local[i,:,2]))>2e-6 or np.dot(np.cross(tri[i,1]-tri[i,0],tri[i,2]-tri[i,0]),normal)<=0 for i in ids):raise ValueError("Nonplanar or back-facing receiver")
        surface=unary_union(list(polygons.values()));rect=box(*(-ext),*ext)
        if surface.geom_type!="Polygon":raise ValueError("Expected connected planar receiver")
        if clip_boundary:
            if s.support_radius_m is None and not s.support_rectangles_m:raise ValueError("Clipped patch requires explicit feature support")
            if s.support_radius_m is not None:
                radius=float(s.support_radius_m)
                if not np.isfinite(radius) or not 0<radius<=min(ext) or not surface.covers(Point(0,0)) or surface.boundary.distance(Point(0,0))<radius:
                    raise ValueError("Circular feature extends beyond receiver")
            for e in s.support_rectangles_m:
                e=np.asarray(e,float)
                if e.shape!=(2,) or not np.isfinite(e).all() or np.any(e<=0) or np.any(e>ext) or not surface.covers(box(*(-e),*e)):
                    raise ValueError("Rectangular feature extends beyond receiver")
            if surface.intersection(rect).geom_type!="Polygon":raise ValueError("Disconnected clipped patch")
            # Validate the actual circular/rectangular support, not the
            # unused corners of a clipped allocation. Use the existing
            # conservative front-triangle clipping rule from surface_stamps.
            from .surface_stamps import _clip_front
            supports=[box(*(-np.asarray(e)),*np.asarray(e)) for e in s.support_rectangles_m]
            frame=np.stack((u,v,normal),axis=1)
            blocked=set(ids)
            for i,t in enumerate(np.concatenate((local,(extra-c)@frame),axis=0)):
                if i in blocked:continue
                front=_clip_front(t,2e-6)
                if not len(front):continue
                footprint=MultiPoint(front[:,:2]).convex_hull
                if ((s.support_radius_m is not None and footprint.distance(Point(0,0))<=s.support_radius_m)
                        or any(footprint.intersects(q) for q in supports)):
                    raise ValueError("Feature support blocked by face "+str(i))
        elif not surface.contains(rect) or surface.boundary.distance(rect)<1e-7:raise ValueError("Patch must lie strictly inside connected receiver")
        for prev in spec:
            if set(ids)&set(prev["faces"]):
                # Compare patch footprints in shared physical plane via source-triangle intersections.
                for i in set(ids)&set(prev["faces"]):
                    poly=polygons[i].intersection(rect)
                    if poly.is_empty:continue
                    xy=np.asarray(poly.convex_hull.exterior.coords) if poly.area>1e-16 else np.empty((0,2))
                    if len(xy):
                        xyz=c+xy@np.stack((u,v))
                        other=(xyz-prev["center"])@prev["frame"][:,:2]
                        if Polygon(other).intersection(prev["rect"]).area>1e-16:raise ValueError("Overlapping physical patches")
        budget=patch_budget(2*ext,s.features,gutter_px=s.gutter_px,alignment=4)
        core=np.asarray(budget["core_px"]);origin=np.asarray(s.cell_origin_px)
        if origin.shape!=(2,) or origin.dtype.kind not in "iu":raise ValueError("Integer cell origin required")
        end=origin+budget["allocation_px"]
        if np.any(origin<0) or np.any(end>size) or (origin[0]<base_px+guard_px and origin[1]<base_px+guard_px):raise ValueError("Patch cell overlaps base reservation or outside atlas")
        cell=box(*origin,*end)
        if any(cell.intersection(q).area>0 for q in cells):raise ValueError("Overlapping patch allocations")
        cells.append(cell)
        spec.append(dict(id=s.id,faces=ids,center=c,frame=np.stack((u,v,normal),axis=1),local=local,rect=rect,extent=ext,budget=budget,origin=origin,core=core,pad=s.gutter_px))
    # Generate triangles in each original face plane. Keep exact old positions
    # for old vertices, deduplicate only new vertices on the same source edge/face.
    verts=list(p.copy());offs=list(d.copy());keys={};out=[];parents=[];weights=[];uvs=[];lights=[];normals=[];sm=[];tags=[]
    def vertex(i,b):
        j=int(np.argmax(b))
        if b[j]>1-1e-9:return int(f[i,j])
        zero=np.flatnonzero(abs(b)<1e-9)
        if len(zero):
            ij=[j for j in range(3) if j!=zero[0]]
            aa,bb=map(int,f[i,ij]);t=float(b[ij[1]]/(b[ij[0]]+b[ij[1]]))
            if aa>bb:aa,bb,t=bb,aa,1-t
            key=("edge",aa,bb,round(t,11))
            point=p[aa]*(1-t)+p[bb]*t
        else:
            key=("face",i,*np.round(b,11));point=b@p[f[i]]
        if key not in keys:
            keys[key]=len(verts);verts.append(point);offs.append(d[f[i,0]].copy())
        return keys[key]
    def emit(i,b,s=None):
        b=np.asarray(b,float)
        if np.linalg.det(b)<0:b=b[[0,2,1]]
        ids=[vertex(i,x) for x in b]
        if len(set(ids))!=3:raise ValueError("Collapsed generated triangle")
        out.append(ids);parents.append(i);weights.append(b)
        if s is None:uvs.append((b@u0[i])*base_px/size);tags.append("")
        else:
            xy=b@s["local"][i,:,:2]
            uvs.append((s["origin"]+s["pad"]+(xy/s["extent"]+1)*s["core"]/2)/size);tags.append(s["id"])
        lights.append(b@u1[i]);nn=b@n[i];normals.append(nn/np.linalg.norm(nn,axis=1,keepdims=True));sm.append(smooth[i])
    for i in range(len(f)):
        active=[s for s in spec if i in s["faces"] and Polygon(s["local"][i,:,:2]).intersection(s["rect"]).area>1e-16]
        if not active:emit(i,np.eye(3));continue
        basis=active[0]["local"][i,:,:2];inv=np.linalg.inv(basis[1:]-basis[0]);region=Polygon(basis)
        for s in active:
            # Convert rectangle into this face's chosen planar coordinates.
            xy=np.array(s["rect"].exterior.coords)[:-1]
            xyz=s["center"]+xy@s["frame"][:,:2].T
            cut=Polygon((xyz-active[0]["center"])@active[0]["frame"][:,:2])
            inside=region.intersection(cut);region=region.difference(cut)
            for piece in _polys(inside):
                for t in constrained_delaunay_triangles(piece).geoms:
                    if t.area>1e-16:
                        q=np.asarray(t.exterior.coords)[:3];b=(q-basis[0])@inv
                        emit(i,np.column_stack((1-b.sum(1),b)),s)
        for piece in _polys(region):
            for t in constrained_delaunay_triangles(piece).geoms:
                if t.area>1e-16:
                    q=np.asarray(t.exterior.coords)[:3];b=(q-basis[0])@inv
                    emit(i,np.column_stack((1-b.sum(1),b)))
    repaired=0
    if clip_boundary:
        # A patch may end on a receiver boundary. Propagate all introduced
        # vertices along each original mesh edge, including adjacent bevels.
        # The generated triangle's UVs/normals are interpolated in its own
        # parent face, not averaged across seams.
        edge_points={}
        for k,vi in keys.items():
            if k[0]=="edge":edge_points.setdefault(k[1:3],[]).append((k[3],vi))
        records=list(zip(out,parents,weights,tags))
        out.clear();parents.clear();weights.clear();uvs.clear();lights.clear();normals.clear();sm.clear();tags.clear()
        by_tag={s["id"]:s for s in spec}
        for face,i,B,tag in records:
            ring=[];changed=False
            for j in range(3):
                a,b=B[j],B[(j+1)%3];ring.append(a)
                zeros=np.flatnonzero((abs(a)<1e-9)&(abs(b)<1e-9))
                if len(zeros)!=1:continue
                ij=[k for k in range(3) if k!=zeros[0]]
                if f[i,ij[0]]>f[i,ij[1]]:ij=ij[::-1]
                edge=tuple(map(int,f[i,ij]))
                t0,t1=float(a[ij[1]]),float(b[ij[1]])
                middle=[(t,vi) for t,vi in edge_points.get(edge,[]) if min(t0,t1)+1e-9<t<max(t0,t1)-1e-9]
                for t,vi in sorted(middle,reverse=t0>t1):
                    x=np.zeros(3);x[ij[0]]=1-t;x[ij[1]]=t
                    ring.append(x);changed=True
            s=by_tag.get(tag)
            if not changed:emit(i,B,s);continue
            repaired+=1
            center=B.mean(0)
            for j in range(len(ring)):emit(i,np.array([ring[j],ring[(j+1)%len(ring)],center]),s)
    P=np.asarray(verts);F=np.asarray(out,np.int32);U=np.asarray(uvs,np.float32).astype(float);L=np.asarray(lights,np.float32).astype(float)
    if any(k!=2 for k in _incidence(F).values()):raise ValueError("Nonconforming split; no candidate")
    def area(p,f):
        t=p[f];return np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)/2
    aa=area(p,f);bb=area(P,F);parents=np.asarray(parents,np.int32);sums=np.bincount(parents,weights=bb,minlength=len(f))
    if np.any(bb<=1e-14) or not np.allclose(sums,aa,atol=1e-12,rtol=1e-8):raise ValueError("Source face area changed")
    for uv in (U,L):
        audit=uv_audit(uv.tolist())
        if any(audit[k] for k in ("overlap_pairs","outside","degenerate")):raise ValueError("Split UV audit failed: "+str(audit))
    ids=chart_ids(F,U);labels=raster_charts(U,ids,size,size,require_all=require_seeded)
    report=dict(source_triangles=len(f),triangles=len(F),source_vertices=len(p),vertices=len(P),surface_area_delta=float(bb.sum()-aa.sum()),
                max_parent_area_error=float(np.max(abs(sums-aa))),charts=len(np.unique(ids)),occupied=int((labels>0).sum()),base_px=base_px,clipped_boundary=clip_boundary,conformed_triangles=repaired,unseeded_charts=np.setdiff1d(np.unique(ids),np.unique(labels)).tolist(),
                patches=[dict(id=s["id"],budget=s["budget"],origin_px=s["origin"].tolist(),triangles=tags.count(s["id"])) for s in spec])
    return dict(positions=P,vertices=F,uv=U,uv1=L,corner_normals=np.asarray(normals),smooth=np.asarray(sm),assembly_offsets=np.asarray(offs),
                parent=parents,barycentric=np.asarray(weights),patch=np.asarray(tags),chart=ids),report
