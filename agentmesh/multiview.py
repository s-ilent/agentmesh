"""Metric multi-view reference calibration with explicit named landmarks.

Host Python: NumPy, SciPy, OpenCV. Pinhole cameras, zero skew; pixel
coordinates have origin at the upper-left, x right, y down. All world
coordinates are metres. Rectify lens distortion before using this API.
"""
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares

def _points(x,dim,n=1):
    a=np.asarray(x,float)
    if a.ndim!=2 or a.shape[1]!=dim or len(a)<n or not np.isfinite(a).all():raise ValueError("Invalid landmark array")
    return a

def _intrinsics(k):
    k=np.asarray(k,float)
    if k.shape!=(3,3) or not np.isfinite(k).all() or min(k[0,0],k[1,1])<=0 or not np.allclose(k,[[k[0,0],0,k[0,2]],[0,k[1,1],k[1,2]],[0,0,1]],atol=1e-12,rtol=0):
        raise ValueError("Expected zero-skew positive pinhole intrinsics")
    return k

def _pose(camera):
    k=_intrinsics(camera["K"]);r=np.asarray(camera["R"],float);t=np.asarray(camera["t_m"],float)
    if r.shape!=(3,3) or t.shape!=(3,) or not np.isfinite(r).all() or not np.isfinite(t).all() or not np.allclose(r.T@r,np.eye(3),atol=1e-8,rtol=0) or abs(np.linalg.det(r)-1)>1e-8:raise ValueError("Invalid camera pose")
    return k,r,t

def project(camera,points):
    k,r,t=_pose(camera);q=_points(points,3)@r.T+t
    if np.any(q[:,2]<=1e-9):raise ValueError("Landmark behind camera")
    h=q@k.T
    return h[:,:2]/h[:,2:]

def fit_pose(world_m,pixels,K,*,max_error_px=2.,focal_bounds_px=None):
    """Known intrinsics PnP or optional shared focal scale estimation.
    Requires >=6 noncoplanar landmarks. Optional bounds adjust both fx/fy
    by the same factor (preserve pixel aspect ratio and principal point).
    No RANSAC/outlier removal: all provided points must meet the gate.
    """
    import cv2
    p=_points(world_m,3,6);y=_points(pixels,2,6);K=_intrinsics(K)
    if len(p)!=len(y) or len(np.unique(p,axis=0))!=len(p) or len(np.unique(y,axis=0))!=len(y):raise ValueError("Duplicate or unmatched landmarks")
    if not np.isfinite(max_error_px) or max_error_px<=0:raise ValueError("Invalid pixel error gate")
    s=np.linalg.svd(p-p.mean(0),compute_uv=False)
    if s[-1]<s[0]*1e-4 or s[0]<1e-9:raise ValueError("Need noncoplanar, well-conditioned 3D landmarks")
    origin=p.mean(0);scale=np.linalg.norm(np.ptp(p,axis=0));x=(p-origin)/scale
    base=K.copy();bounds=None
    if focal_bounds_px is not None:
        bounds=np.asarray(focal_bounds_px,float)
        if bounds.shape!=(2,) or not np.isfinite(bounds).all() or not 0<bounds[0]<bounds[1]:raise ValueError("Invalid focal bounds")
        starts=np.geomspace(bounds[0],bounds[1],5)
    else:starts=[K[0,0]]
    def intr(f):
        k=base.copy();k[0,0]=f;k[1,1]=base[1,1]*f/base[0,0];return k
    def prediction(v):
        r=Rotation.from_rotvec(v[:3]).as_matrix();q=x@r.T+v[3:6]
        k=base if bounds is None else intr(np.exp(v[6]))
        h=q@k.T
        return h[:,:2]/np.maximum(q[:,2:],1e-7),q[:,2]
    def residual(v):
        uv,z=prediction(v)
        return np.r_[(uv-y).ravel(),np.minimum(z-1e-6,0)*base[0,0]*10]
    attempts=[]
    for f in starts:
        k=intr(f)
        ok,rv,tv=cv2.solvePnP(np.ascontiguousarray(x),np.ascontiguousarray(y),k,None,flags=cv2.SOLVEPNP_SQPNP)
        if not ok:continue
        init=np.r_[rv.ravel(),tv.ravel()]
        if bounds is None:lo,hi=-np.inf,np.inf
        else:
            init=np.r_[init,np.log(f)];lo=np.r_[np.full(6,-np.inf),np.log(bounds[0])];hi=np.r_[np.full(6,np.inf),np.log(bounds[1])]
        fit=least_squares(residual,init,bounds=(lo,hi),max_nfev=500,x_scale="jac",ftol=1e-11,xtol=1e-11,gtol=1e-11)
        uv,z=prediction(fit.x)
        if fit.success and np.all(z>1e-6):attempts.append((float(np.sum((uv-y)**2)),fit))
    if not attempts:raise ValueError("No positive-depth camera fit converged")
    _,fit=min(attempts,key=lambda a:a[0]);v=fit.x
    # Diagnose local identifiability from the normalized residual Jacobian.
    sv=np.linalg.svd(fit.jac,compute_uv=False)
    if sv[-1]<sv[0]*1e-8:raise ValueError("Camera parameters not locally identifiable")
    r=Rotation.from_rotvec(v[:3]).as_matrix();t=v[3:6]*scale-r@origin
    k=base if bounds is None else intr(np.exp(v[6]))
    cam=dict(K=k.tolist(),R=r.tolist(),t_m=t.tolist(),center_m=(-r.T@t).tolist())
    err=np.linalg.norm(project(cam,p)-y,axis=1)
    if err.max()>max_error_px:raise ValueError("Calibration exceeds pixel error gate")
    return cam,dict(points=len(p),rms_px=float(np.sqrt(np.mean(err**2))),max_px=float(err.max()),
        residual_px=err.tolist(),focal_estimated=bounds is not None,converged_starts=len(attempts),
        jacobian_condition=float(sv[0]/sv[-1]),independent_validation=False)

def triangulate(cameras,pixels,*,min_ray_angle_deg=3.,max_error_px=2.):
    """Triangulate one landmark from at least two calibrated views; metric
    scale comes from the known calibration dimensions. Reject weak baselines."""
    cameras=list(cameras);y=_points(pixels,2,2)
    if len(cameras)!=len(y) or not np.isfinite(min_ray_angle_deg+max_error_px) or not 0<min_ray_angle_deg<90 or max_error_px<=0:raise ValueError("Invalid triangulation inputs")
    rays=[];centers=[]
    for camera,pix in zip(cameras,y):
        k,r,t=_pose(camera);d=r.T@np.linalg.solve(k,np.r_[pix,1.]);rays.append(d/np.linalg.norm(d));centers.append(-r.T@t)
    rays=np.asarray(rays);centers=np.asarray(centers)
    angles=np.degrees(np.arccos(np.clip(abs(rays@rays.T),0,1)))
    angle=float(angles.max())
    if angle<min_ray_angle_deg:raise ValueError("Insufficient triangulation ray angle")
    A=np.eye(3)-rays[:,:,None]*rays[:,None,:]
    x=np.linalg.lstsq(A.sum(0),np.einsum("ijk,ik->j",A,centers),rcond=None)[0]
    def residual(x):
        rows=[]
        for camera,pix in zip(cameras,y):
            k,r,t=_pose(camera);q=r@x+t;h=k@q
            rows.extend(h[:2]/max(q[2],1e-9)-pix)
            rows.append(min(q[2]-1e-9,0)*1e6)
        return rows
    opt=least_squares(residual,x,max_nfev=200)
    if not opt.success:raise ValueError("Triangulation refinement failed")
    x=opt.x;err=np.array([np.linalg.norm(project(c,[x])[0]-pix) for c,pix in zip(cameras,y)])
    if err.max()>max_error_px:raise ValueError("Triangulation exceeds pixel error gate")
    return x,dict(views=len(y),max_ray_angle_deg=angle,rms_px=float(np.sqrt(np.mean(err**2))),max_px=float(err.max()),residual_px=err.tolist())

def solve(spec):
    """Named multi-view workflow with independent held-out landmarks and
    optional measured distances from triangulated points."""
    world=spec["landmarks_m"];cams={};reports={}
    for name,v in spec["views"].items():
        obs=v["calibration_px"];test=v.get("holdout_px",{})
        if set(obs)&set(test):raise ValueError("Holdout overlaps calibration points")
        names=sorted(obs);size=v["image_size"]
        if len(size)!=2 or any(type(n) is not int or n<=0 for n in size):raise ValueError("Invalid image size")
        c,r=fit_pose([world[k] for k in names],[obs[k] for k in names],v["K"],
                     max_error_px=v.get("max_error_px",2.),focal_bounds_px=v.get("focal_bounds_px"))
        c["image_size"]=size;r["calibration_names"]=names
        if test:
            names=sorted(test);e=np.linalg.norm(project(c,[world[k] for k in names])-np.asarray([test[k] for k in names]),axis=1)
            if e.max()>v.get("max_holdout_error_px",2.):raise ValueError("Independent landmark error gate failed: "+name)
            r["holdout"]={k:float(x) for k,x in zip(names,e)}
            r["independent_validation"]=True
        cams[name]=c;reports[name]=r
    points={};tri_reports={}
    for name,obs in spec.get("reconstruct_px",{}).items():
        names=sorted(obs);x,r=triangulate([cams[k] for k in names],[obs[k] for k in names],
            min_ray_angle_deg=spec.get("min_ray_angle_deg",3.),max_error_px=spec.get("max_triangulation_error_px",2.))
        points[name]=x.tolist();tri_reports[name]=r
    measurements={}
    for name,m in spec.get("measurements",{}).items():
        a,b=[np.asarray(points[k]) for k in m["points"]];d=float(np.linalg.norm(a-b))
        measurements[name]={"distance_m":d}
        if "expected_m" in m:
            expected=float(m["expected_m"]);tol=float(m["tolerance_m"])
            if not np.isfinite(expected+tol) or expected<0 or tol<0 or abs(d-expected)>tol:raise ValueError("Reconstructed dimension gate failed: "+name)
            measurements[name].update(expected_m=expected,error_m=d-expected,tolerance_m=tol)
    return dict(cameras=cams,calibration=reports,reconstructed_m=points,triangulation=tri_reports,
                measurements=measurements,source=spec.get("source"),distortion_model="none; use rectified images",
                metric_scale="supplied 3D calibration landmarks",automatic_image_feature_detection=False)


def compare_landmarks(calibration,model_m,observations,*,max_error_px=2.):
    """Compare independently authored model landmarks against reference
    observations; calibration is fixed, never refit to the candidate."""
    if not np.isfinite(max_error_px) or max_error_px<=0:raise ValueError("Invalid model landmark tolerance")
    if not observations:raise ValueError("No reference observations")
    views={};errors=[]
    for view,obs in observations.items():
        names=sorted(obs)
        if not names or not set(names)<=set(model_m) or view not in calibration["cameras"]:
            raise ValueError("Missing model landmarks or camera")
        expected=_points([obs[n] for n in names],2)
        actual=project(calibration["cameras"][view],[model_m[n] for n in names])
        err=np.linalg.norm(actual-expected,axis=1);errors.extend(err.tolist())
        views[view]={n:dict(reference_px=e.tolist(),model_px=a.tolist(),error_px=float(d),passes=bool(d<=max_error_px))
                     for n,e,a,d in zip(names,expected,actual,err)}
    return dict(views=views,rms_px=float(np.sqrt(np.mean(np.asarray(errors)**2))),
        max_px=max(errors),passes=max(errors)<=max_error_px,camera_refitted=False,
        tolerance_px=max_error_px)
