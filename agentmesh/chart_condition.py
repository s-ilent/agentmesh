"""Diagnose uvunwrap 0.3.0 chart conditioning before pre-bake packing.

The upstream topology code excludes triangles with altitude <= 1e-6 of the
welded chart bounding-box diagonal. Reproduce its float32 input conversion
and use chart-local positions. This is not a substitute for a backend run:
UV overlap/fold validation and later packing can still reject the chart.
"""
import numpy as np
from .uv_backends import split_uv

def inspect(p,v,u,ids):
    p,v,u,ids=map(np.asarray,(p,v,u,ids))
    if not np.isfinite(p).all() or not np.isfinite(u).all():raise ValueError("Nonfinite mesh")
    rows=[]
    for k in sorted(map(int,np.unique(ids))):
        sel=np.flatnonzero(ids==k)
        xref,uv,ix=split_uv(v[sel],u[sel],ids[sel])
        pp=p[xref]
        pp=(pp-pp.mean(0)).astype(np.float32).astype(float)
        t=pp[ix];diag=float(np.linalg.norm(np.ptp(pp,axis=0)))
        edge=np.linalg.norm(t-np.roll(t,1,axis=1),axis=2).max(1)
        area=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)
        alt=np.divide(area,edge,out=np.zeros_like(area),where=edge>0)
        # Also inspect the UV winding and skinny UV triangles. These are
        # diagnostic, not identical to upstream overlap/area validation.
        q=u[sel];signed=np.linalg.det(q[:,1:]-q[:,:1])/2
        rows.append(dict(chart=k,triangles=len(sel),diag_m=diag,
                         min_altitude_m=float(alt.min()),cutoff_m=diag*1e-6,
                         thin_faces=sel[alt<=diag*1e-6].tolist(),
                         mixed_uv_winding=bool(np.any(signed>0) and np.any(signed<0)),
                         min_relative_uv_area=float(abs(signed).min()/max(abs(signed).sum(),1e-300))))
    return rows

def rotate_circle_patch(patch,degrees):
    """Rotate a circular feature's allocation frame, NOT the stamp.
    Reject any rectangular support because its orientation is meaningful."""
    from dataclasses import replace
    if patch.support_radius_m is None or patch.support_rectangles_m:raise ValueError("Circular support only")
    if not np.isfinite(degrees) or abs(degrees)>45:raise ValueError("Expected bounded allocation rotation")
    u,v=np.asarray(patch.u,float),np.asarray(patch.v,float)
    c,s=np.cos(np.deg2rad(degrees)),np.sin(np.deg2rad(degrees))
    return replace(patch,u=tuple(c*u+s*v),v=tuple(-s*u+c*v))
