"""Outline packing proxies for authored charts.

Retriangulate only the UV silhouette, not the runtime mesh. Use uvunwrap's
existing-UV path on that planar proxy and recover one similarity transform.
The original UV triangles, geometry and physical density are validated by the
caller. Requires Shapely 2.1. A tightly bounded optional conservative envelope changes only the packing\nsilhouette. Source UVs and their independent audit remain authoritative.
"""
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles

def outline_proxy(triangles,*,envelope_uv=0.):
    t=np.asarray(triangles,float)
    if t.ndim!=3 or t.shape[1:]!=(3,2) or not np.isfinite(t).all() or not len(t):
        raise ValueError("Invalid UV chart")
    area=np.linalg.det(t[:,1:]-t[:,:1])/2
    if np.any(area==0) or np.any(np.sign(area)!=np.sign(area[0])):
        raise ValueError("Mixed winding or degenerate authored chart")
    polygons=[Polygon(q) for q in t]
    region=unary_union(polygons)
    # Reject excess aggregate overlap beyond a small relative tolerance.\n    # The caller still runs the original per-pair UV audit before and after.\n    # Union rounding is not a repair of source UV triangles.
    tol=max(1e-16,abs(area).sum()*1e-8)
    overlap_area=float(abs(area).sum()-region.area)
    if region.geom_type!="Polygon" or not region.is_valid or abs(overlap_area)>tol:
        raise ValueError("Chart is disconnected or overlaps itself")
    # Remove only exactly redundant points. Holes and concavities survive.
    shape=region.simplify(0,preserve_topology=True)
    if shape.geom_type!="Polygon" or not shape.equals(region):
        raise ValueError("Proxy outline changed")
    if not np.isfinite(envelope_uv) or envelope_uv<0:raise ValueError("Invalid proxy envelope")
    if envelope_uv:
        shape=shape.buffer(3*envelope_uv,join_style="mitre",mitre_limit=2).simplify(envelope_uv,preserve_topology=True)
        if shape.geom_type!="Polygon" or not shape.covers(region) or shape.area-region.area>8*envelope_uv*region.length+64*envelope_uv**2:
            raise ValueError("Conservative proxy envelope failed")
    origin=np.array(shape.bounds[:2])
    index={};vertices=[];faces=[]
    for poly in constrained_delaunay_triangles(shape).geoms:
        q=np.asarray(poly.exterior.coords)[:3]
        if np.linalg.det(q[1:]-q[:1])<0:q=q[[0,2,1]]
        row=[]
        for v in q:
            key=tuple(v)
            if key not in index:index[key]=len(vertices);vertices.append(v)
            row.append(index[key])
        faces.append(row)
    uv=np.asarray(vertices,float)-origin
    ix=np.asarray(faces,np.int32)
    if not len(ix):raise ValueError("Empty proxy")
    actual=unary_union([Polygon(q+origin) for q in uv[ix]])
    if shape.symmetric_difference(actual).area>tol:
        raise ValueError("Proxy triangulation changed footprint")
    # f32 is the backend contract. Recenter first, then measure quantization.
    q=uv.astype(np.float32).astype(float)
    if len(np.unique(q,axis=0))!=len(q):raise ValueError("Proxy vertices collapse in float32")
    if np.any(np.linalg.det(q[ix[:,1:]]-q[ix[:,:1]])<=0):raise ValueError("Proxy face collapses in float32")
    drift=float(np.max(np.linalg.norm(q-uv,axis=1)))
    if drift>max(1e-12,np.ptp(uv,axis=0).max()*1e-6):raise ValueError("Proxy precision loss")
    # The outward envelope must survive float32 quantization.
    quantized=unary_union([Polygon(t+origin) for t in q[ix]])
    if envelope_uv and not quantized.covers(region):raise ValueError("Quantized proxy no longer encloses source")
    return q,ix,origin,dict(original_triangles=len(t),proxy_triangles=len(ix),
                           holes=len(shape.interiors),source_union_area_delta_uv2=overlap_area,max_coordinate_rounding_uv=drift, envelope_uv=float(envelope_uv), extra_area_uv2=float(shape.area-region.area))

def restore(triangles,proxy_uv,proxy_indices,origin,packed_corner_uvs,scale,size):
    """Fit and verify one orthogonal similarity, then restore source corners.
    A changed proxy partition or nonuniform transform is a hard failure.
    """
    q=np.asarray(proxy_uv,float)[proxy_indices].reshape(-1,2)
    y=np.asarray(packed_corner_uvs,float).reshape(-1,2)
    if q.shape!=y.shape or not np.isfinite(y).all():raise ValueError("Invalid proxy output")
    a=q-q.mean(0);b=y-y.mean(0)
    left,_,right=np.linalg.svd(a.T@b)
    rot=left@right
    # The requested scale is fixed, not fitted or allowed to drift.
    linear=rot*scale
    offset=y.mean(0)-q.mean(0)@linear
    error=float(np.max(np.linalg.norm(q@linear+offset-y,axis=1))*size)
    if error>0.002:raise ValueError("Backend changed proxy similarity")
    out=(np.asarray(triangles,float)-origin)@linear+offset
    return out,dict(proxy_similarity_residual_px=error,reflected=bool(np.linalg.det(rot)<0))
