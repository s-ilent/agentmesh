"""Planar footprint/packing preflight for narrow bands and irregular receivers.

Caller provides explicit receiving triangles in one physical coordinate frame.
Does not inspect occluders, split surfaces, or certify UVs. Circle containment
is analytic via centre-to-boundary clearance, not a polygon approximation.
Rectangle search samples the supplied angles, not a continuous optimum.
"""
import numpy as np
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
from shapely.affinity import rotate

def inspect_support(triangles,center,u,v,half_extent_m,*,support_radius_m=None,
                    angles_deg=(0.,),plane_tol_m=2e-6,edge_clearance_m=1e-7):
    t=np.asarray(triangles,float);c=np.asarray(center,float)
    u=np.asarray(u,float);v=np.asarray(v,float);e=np.asarray(half_extent_m,float)
    if (t.ndim!=3 or t.shape[1:]!=(3,3) or not len(t) or c.shape!=(3,) or
        u.shape!=(3,) or v.shape!=(3,) or e.shape!=(2,) or np.any(e<=0) or
        not all(np.isfinite(a).all() for a in (t,c,u,v,e))):
        raise ValueError("Invalid receiver or footprint")
    normal=np.cross(u,v);frame=np.stack((u,v,normal),axis=1)
    if not np.allclose(frame.T@frame,np.eye(3),rtol=0,atol=1e-8):
        raise ValueError("Expected orthonormal frame")
    if not np.isfinite([plane_tol_m,edge_clearance_m]).all() or plane_tol_m<=0 or edge_clearance_m<0:
        raise ValueError("Invalid tolerances")
    q=(t-c)@frame
    g=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    if np.max(np.abs(q[:,:,2]))>plane_tol_m or np.any(g@normal<=0):
        raise ValueError("Nonplanar or back-facing receiver")
    poly=[Polygon(x[:,:2]) for x in q]
    if any(not p.is_valid or p.area<=0 for p in poly):
        raise ValueError("Degenerate receiver")
    surface=unary_union(poly)
    origin=Point(0,0)
    components=[surface] if surface.geom_type=="Polygon" else list(surface.geoms)
    containing=[p for p in components if p.covers(origin)]
    if len(containing)!=1:raise ValueError("Centre is not on one connected receiver component")
    surface=containing[0]
    clearance=float(surface.boundary.distance(origin))
    if support_radius_m is not None:
        if not np.isfinite(support_radius_m) or support_radius_m<=0:
            raise ValueError("Invalid analytic support radius")
        disc=bool(clearance>=support_radius_m)
    else:disc=None
    angles=sorted(set(map(float,angles_deg)))
    if not angles or not np.isfinite(angles).all():raise ValueError("Invalid angle samples")
    rect=box(*(-e),*e);rows=[]
    for a in angles:
        patch=rotate(rect,a,origin=(0,0))
        outside=float(patch.difference(surface).area)
        inside=bool(surface.covers(patch))
        gap=float(surface.boundary.distance(patch)) if inside else 0.
        rows.append(dict(angle_deg=a,missing_area_m2=outside,edge_clearance_m=gap,
                         fits=inside and gap>=edge_clearance_m))
    best=min(rows,key=lambda r:(not r["fits"],r["missing_area_m2"],-r["edge_clearance_m"],r["angle_deg"]))
    return dict(receiver_area_m2=float(surface.area),center_clearance_m=clearance,
                support_radius_m=support_radius_m,disc_support_fits=disc,
                half_extent_m=e.tolist(),angle_samples=len(angles),rectangle=best,
                occlusion_checked=False,split_certified=False)
