"""Register open cylindrical patches in a shared authored axis/seam frame.

Coordinates are angle (radians), axial metres; no automatic axis fitting or
closed wrap welding. The existing overlay checks domain equality and
preserves the actual target surface; a 3D correspondence gate checks the
mapped source surface, not merely UV agreement.
"""
import numpy as np
from .seam_overlay import split

def parameterize(vertices,faces,*,origin,axis,radial,angle_limit_rad=np.pi*1.9):
    p=np.asarray(vertices,float);f=np.asarray(faces);o=np.asarray(origin,float);a=np.asarray(axis,float);r=np.asarray(radial,float)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)):raise ValueError("Invalid mesh")
    if any(v.shape!=(3,) or not np.isfinite(v).all() for v in (o,a,r)) or np.linalg.norm(a)<1e-12 or np.linalg.norm(r)<1e-12 or not np.isfinite(angle_limit_rad) or not 0<angle_limit_rad<2*np.pi:raise ValueError("Invalid cylindrical frame")
    a=a/np.linalg.norm(a);r=r-a*(r@a)
    if np.linalg.norm(r)<1e-12:raise ValueError("Radial axis parallel to cylinder")
    r/=np.linalg.norm(r);b=np.cross(a,r)
    q=p-o;x=q@r;y=q@b;z=q@a
    if np.any(np.hypot(x,y)<1e-9):raise ValueError("Vertex lies on cylinder axis")
    theta=np.arctan2(y,x)
    if np.ptp(theta)>angle_limit_rad or np.any(np.ptp(theta[f],axis=1)>=np.pi):raise ValueError("Patch crosses branch cut or is too wide")
    u=np.column_stack([theta,z])
    det=np.linalg.det(u[f][:,1:]-u[f][:,:1])
    if np.any(det<=1e-14):raise ValueError("Expected outward winding and injective cylindrical parameterization")
    return u

def transfer(source_positions,source_faces,source_charts,source_values,target_positions,target_faces,*,origin,axis,radial,max_distance_m,max_triangles=250000):
    if not np.isfinite(max_distance_m) or max_distance_m<=0:raise ValueError("Invalid correspondence budget")
    sp=np.asarray(source_positions,float);sf=np.asarray(source_faces);tp=np.asarray(target_positions,float);tf=np.asarray(target_faces)
    frame=dict(origin=origin,axis=axis,radial=radial)
    su=parameterize(sp,sf,**frame);tu=parameterize(tp,tf,**frame)
    # Common endpoint angles/axial levels can differ by floating-point
    # rounding. Round only the parameter domain, not physical positions.
    su=np.round(su,12);tu=np.round(tu,12)
    result,report=split(su,sf,source_charts,source_values,tu,tf,tp,max_triangles=max_triangles,precision_grid=1e-12)
    pts=result["vertices"][result["faces"]];uv=result["parameter_uv"][result["faces"]];parents=result["source_parent"]
    source=[]
    for tri,i in zip(uv,parents):
        q=su[sf[i]]
        w=np.linalg.solve((q[1:]-q[0]).T,(tri-q[0]).T).T
        source.append(np.column_stack([1-w.sum(1),w])@sp[sf[i]])
    delta=np.linalg.norm(pts-np.asarray(source),axis=2)
    if delta.max()>max_distance_m:raise ValueError("Registered source/target surface distance exceeds budget")
    # Difference is affine on each common-domain fragment; Euclidean norm
    # is convex, so testing fragment vertices bounds all interior points.
    report.update(max_registered_distance_m=float(delta.max()),cylindrical_frame={k:np.asarray(v,float).tolist() for k,v in frame.items()},
                  distance_bound_on_piecewise_linear_mapping=True,axis_automatically_fitted=False)
    return result,report
