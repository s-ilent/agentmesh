"""Construct seam-aligned target triangles in a shared planar parameter domain.

A constrained overlay of source and target triangles, not nearest projection.
Preserves the target piecewise-linear geometry and transfers source corner
attributes without averaging across seams. Both maps must have identical,
non-overlapping, connected planar domains. No automatic chart registration.
"""
from collections import defaultdict
import numpy as np
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely import constrained_delaunay_triangles

def _domain(uv,faces):
    u,f=np.asarray(uv,float),np.asarray(faces)
    if u.ndim!=2 or u.shape[1]!=2 or not np.isfinite(u).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(u)) or len(np.unique(u,axis=0))!=len(u):
        raise ValueError("Expected continuous triangulated parameter domain")
    t=u[f];a=np.linalg.det(t[:,1:]-t[:,:1])/2
    if np.any(a<=1e-14):raise ValueError("Invalid parameter winding")
    polys=[Polygon(x) for x in t];reg=unary_union(polys)
    if reg.geom_type!="Polygon" or not reg.is_valid or abs(a.sum()-reg.area)>max(1e-14,reg.area*1e-10):raise ValueError("Overlapping or disconnected parameter domain")
    return u,f,t,polys,reg,a

def split(source_uv,source_faces,source_charts,source_values,target_uv,target_faces,target_positions,*,max_triangles=250000,precision_grid=None):
    su,sf,st,sp,sreg,sa=_domain(source_uv,source_faces)
    tu,tf,tt,tp,treg,ta=_domain(target_uv,target_faces)
    if type(max_triangles) is not int or max_triangles<1:raise ValueError("Invalid triangle budget")
    c=np.asarray(source_charts);v=np.asarray(source_values,float);p=np.asarray(target_positions,float)
    if c.shape!=(len(sf),) or c.dtype.kind not in "iu" or v.ndim!=3 or v.shape[:2]!=(len(sf),3) or not np.isfinite(v).all() or p.shape!=(len(tu),3) or not np.isfinite(p).all():raise ValueError("Invalid attributes/target positions")
    eps=max(1e-12,np.ptp(np.r_[su,tu],axis=0).max()*1e-10)
    if precision_grid is not None and (not np.isfinite(precision_grid) or not 0<precision_grid<=eps):
        raise ValueError("Invalid overlay precision grid")
    tol=max(eps**2,sreg.area*1e-10)
    if sreg.symmetric_difference(treg).area>tol:raise ValueError("Source/target domain differs")
    tree=STRtree(sp);pts=[];param=[];idx={};out=[];values=[];labels=[];parents=[];srcparents=[];target_weights=[]
    covered_s=np.zeros(len(sf));covered_t=np.zeros(len(tf))
    def weights(x,t):
        a=np.linalg.solve((t[1:]-t[:1]).T,x-t[0]);w=np.r_[1-a.sum(),a]
        if w.min()<-1e-7 or w.max()>1+1e-7:raise ValueError("Invalid overlay barycentric")
        return w
    def components(g):
        if g.geom_type=="Polygon":return [g]
        if hasattr(g,"geoms"):return [p for x in g.geoms for p in components(x)]
        return []
    for j,poly in enumerate(tp):
        for i in sorted(map(int,tree.query(poly,predicate="intersects"))):
            if precision_grid is None:overlap=poly.intersection(sp[i])
            else:
                from shapely import intersection
                overlap=intersection(poly,sp[i],grid_size=precision_grid)
            for piece in components(overlap):
                if piece.area<=eps**2:continue
                for tri in constrained_delaunay_triangles(piece).geoms:
                    xy=np.asarray(tri.exterior.coords)[:3]
                    area=float(np.linalg.det(xy[1:]-xy[:1])/2)
                    if abs(area)<=eps**2:raise ValueError("Degenerate overlay fragment")
                    if area<0:xy=xy[::-1];area=-area
                    if len(out)>=max_triangles:raise ValueError("Overlay triangle budget exceeded")
                    row=[];attr=[];barys=[]
                    for x in xy:
                        a=weights(x,tt[j]);b=weights(x,st[i]);q=a@p[tf[j]]
                        key=tuple(np.rint(x/eps).astype(np.int64))
                        if key not in idx:
                            idx[key]=len(pts);pts.append(q);param.append(x)
                        k=idx[key]
                        if np.linalg.norm(q-pts[k])>1e-8:raise ValueError("Discontinuous target mapping")
                        row.append(k);attr.append(b@v[i]);barys.append(a)
                    out.append(row);values.append(attr);labels.append(c[i]);parents.append(j);srcparents.append(i);target_weights.append(barys)
                    covered_s[i]+=area;covered_t[j]+=area
    if not out or np.any(abs(covered_s-sa)>np.maximum(eps**2,sa*1e-8)) or np.any(abs(covered_t-ta)>np.maximum(eps**2,ta*1e-8)):raise ValueError("Overlay coverage mismatch")
    pts=np.asarray(pts);param=np.asarray(param);out=np.asarray(out,int);parents=np.asarray(parents,int)
    # Audit all shared edges, including target triangle subdivision and
    # seams. No internal hanging nodes or newly duplicated geometry.
    edges=defaultdict(list)
    for t in out:
        for a,b in zip(t,np.roll(t,-1)):edges[tuple(sorted((int(a),int(b))))].append((int(a),int(b)))
    band=treg.boundary.buffer(eps*8)
    for e,items in edges.items():
        if len(items)==1:
            if not band.covers(LineString(param[list(e)])):raise ValueError("Internal hanging overlay edge")
        elif len(items)!=2 or items[0]!=items[1][::-1]:raise ValueError("Invalid overlay incidence")
    old=p[tf];new=pts[out]
    a=np.cross(old[:,1]-old[:,0],old[:,2]-old[:,0])
    b=np.cross(new[:,1]-new[:,0],new[:,2]-new[:,0])
    if np.any(np.linalg.norm(a,axis=1)<=1e-15) or np.any(np.linalg.norm(b,axis=1)<=1e-15) or np.any(np.einsum("ij,ij->i",a[parents],b)<=0):raise ValueError("Collapsed or reversed target fragment")
    area_old=np.linalg.norm(a,axis=1)/2;area_new=np.bincount(parents,weights=np.linalg.norm(b,axis=1)/2,minlength=len(tf))
    if not np.allclose(area_old,area_new,rtol=1e-8,atol=1e-13):raise ValueError("Target physical area changed")
    return dict(vertices=pts,faces=out,parameter_uv=param,chart=np.asarray(labels),corner_values=np.asarray(values),
                target_parent=parents,source_parent=np.asarray(srcparents),target_barycentric=np.asarray(target_weights)),dict(
                source_triangles=len(sf),target_triangles=len(tf),output_triangles=len(out),vertices=len(pts),
                max_target_area_error_m2=float(abs(area_old-area_new).max()),max_parameter_area_error=float(max(abs(sa-covered_s).max(),abs(ta-covered_t).max())),
                internal_edge_incidence_checked=True,global_3d_intersection_certified=False)
