"""Planar reference calibration and explicit landmark residuals.

Image coordinates are supplied in pixels; target face coordinates in mm.
A homography is only a planar model. No hidden geometry or metric accuracy
is inferred from the image. Caller owns correspondences and tolerances.
"""
import numpy as np

def _points(a,minimum=1):
    a=np.asarray(a,dtype=float)
    if a.ndim!=2 or a.shape[1]!=2 or len(a)<minimum or not np.isfinite(a).all():
        raise ValueError("Expected finite Nx2 points")
    return a

def project(h,points):
    p=_points(points);h=np.asarray(h,float)
    if h.shape!=(3,3) or not np.isfinite(h).all():raise ValueError("Invalid homography")
    scale=np.max(np.abs(h))
    if scale==0:raise ValueError("Zero homography")
    h=h/scale
    q=np.column_stack((p,np.ones(len(p))))@h.T
    if np.any(np.abs(q[:,2])<=1e-12*np.maximum(1,np.max(np.abs(q),axis=1))):
        raise ValueError("Point near projective infinity")
    return q[:,:2]/q[:,2:]

def _normalize(p):
    center=p.mean(0);dist=np.mean(np.linalg.norm(p-center,axis=1))
    if dist<=1e-12:raise ValueError("Coincident calibration points")
    s=np.sqrt(2)/dist
    t=np.array([[s,0,-s*center[0]],[0,s,-s*center[1]],[0,0,1]])
    return project(t,p),t

def calibrate(image_px,face_mm):
    """Normalized DLT; at least four non-degenerate paired landmarks."""
    x=_points(image_px,4);y=_points(face_mm,4)
    if x.shape!=y.shape:raise ValueError("Correspondence count mismatch")
    if len(np.unique(x,axis=0))!=len(x) or len(np.unique(y,axis=0))!=len(y):
        raise ValueError("Duplicate calibration landmarks")
    x,tx=_normalize(x);y,ty=_normalize(y)
    a=[]
    for (u,v),(X,Y) in zip(x,y):
        a.extend([[-u,-v,-1,0,0,0,u*X,v*X,X],[0,0,0,-u,-v,-1,u*Y,v*Y,Y]])
    _,s,vh=np.linalg.svd(a,full_matrices=True)
    if s[7]<=s[0]*1e-10:raise ValueError("Degenerate planar calibration")
    h=np.linalg.inv(ty)@vh[-1].reshape(3,3)@tx
    h/=np.max(np.abs(h))
    if abs(np.linalg.det(h))<1e-18:raise ValueError("Singular calibration")
    return h

def residuals(reference_mm,model_mm,tolerances_mm):
    """Named physical correspondences; missing/extra names rejected.
    No auto-pass for provisional points. Tolerance is an explicit design input.
    """
    if not reference_mm or set(reference_mm)!=set(model_mm) or set(reference_mm)!=set(tolerances_mm):
        raise ValueError("Landmark names must match exactly")
    rows=[]
    for name in sorted(reference_mm):
        r=_points([reference_mm[name]])[0];m=_points([model_mm[name]])[0]
        t=float(tolerances_mm[name])
        if not np.isfinite(t) or t<0:raise ValueError("Invalid tolerance")
        d=m-r;e=float(np.linalg.norm(d))
        rows.append(dict(name=name,reference_mm=r.tolist(),model_mm=m.tolist(),delta_mm=d.tolist(),error_mm=e,tolerance_mm=t,pass_gate=e<=t))
    return dict(landmarks=rows,rms_mm=float(np.sqrt(np.mean([r["error_mm"]**2 for r in rows]))),
                max_mm=max(r["error_mm"] for r in rows),all_within_tolerance=all(r["pass_gate"] for r in rows))

def overlay_geometry(h,reference_mm,model_mm):
    """Return pixel coordinates for drawing overlay markers and residual lines.
    Does not draw on a source image or infer missing landmarks.
    """
    if set(reference_mm)!=set(model_mm) or not reference_mm:raise ValueError("Landmark names must match")
    inv=np.linalg.inv(np.asarray(h,float))
    names=sorted(reference_mm)
    r=project(inv,[reference_mm[n] for n in names]);m=project(inv,[model_mm[n] for n in names])
    return {n:dict(reference_px=a.tolist(),model_px=b.tolist()) for n,a,b in zip(names,r,m)}
