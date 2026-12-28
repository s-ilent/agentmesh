"""Bounded local perspective matching from photographic edges.

Model geometry remains fixed. No segmentation or labelled landmarks
required, but an approximate view and known metric scale are required.
Uses a frozen set of visible, sharp mesh edges from the initial camera.
Not arbitrary-view camera recovery or calibrated measurement.
"""
import numpy as np
from scipy.ndimage import distance_transform_edt,map_coordinates
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from .multiview import _pose,project

def edges_from_photo(rgb,*,low=45,high=110):
    import cv2
    a=np.asarray(rgb)
    if a.dtype!=np.uint8 or a.ndim!=3 or a.shape[2]!=3 or not 0<low<high<=255:raise ValueError("Expected RGB image and ordered Canny thresholds")
    gray=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY)
    return cv2.Canny(cv2.GaussianBlur(gray,(3,3),.65),low,high)>0

def seed_camera(vertices,image_size,*,azimuth_deg=0,elevation_deg=15,focal_px=None,fill=.72):
    """Azimuth 0 looks from -Y; +90 from +X. Elevation +90 from above."""
    p=np.asarray(vertices,float);w,h=image_size
    if p.ndim!=2 or p.shape[1]!=3 or not len(p) or not np.isfinite(p).all() or not 0<fill<1 or not -89.9<=elevation_deg<=89.9 or not np.isfinite(azimuth_deg) or min(w,h)<16:raise ValueError("Invalid seed view")
    center=(p.max(0)+p.min(0))/2;diag=np.linalg.norm(np.ptp(p,axis=0))
    if diag<=1e-9:raise ValueError("Zero model extent")
    az,el=np.deg2rad([azimuth_deg,elevation_deg])
    outward=np.array([np.sin(az)*np.cos(el),-np.cos(az)*np.cos(el),np.sin(el)])
    z=-outward;x=np.cross(z,[0,0,1]);x/=np.linalg.norm(x);y=np.cross(z,x)
    R=np.array([x,y,z]);focal=float(max(w,h) if focal_px is None else focal_px)
    if not np.isfinite(focal) or focal<=0:raise ValueError("Invalid focal length")
    q=(p-center)@R.T
    extent=max(np.ptp(q[:,0])*focal/(w*fill),np.ptp(q[:,1])*focal/(h*fill))
    depth=max(extent-q[:,2].min(),diag*.6)
    t=np.array([0,0,depth])-R@center
    return dict(K=[[focal,0,w/2],[0,focal,h/2],[0,0,1]],R=R.tolist(),t_m=t.tolist(),image_size=[w,h])

def visible_edges(vertices,faces,camera,*,crease_deg=35,spacing_px=3,max_samples=2500):
    """Sample boundaries, front-visible creases and silhouette edges.
    Visibility uses exact ray/triangle tests at initial sample positions.
    Explicitly bounded brute force; simplify very large meshes first.
    """
    p=np.asarray(vertices,float);f=np.asarray(faces)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)) or not 0<crease_deg<180 or not 0<spacing_px or type(max_samples)!=int or not 32<=max_samples<=10000:raise ValueError("Invalid edge mesh or settings")
    k,R,t=_pose(camera);center=-R.T@t;w,h=camera["image_size"]
    tri=p[f];norm=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);length=np.linalg.norm(norm,axis=1)
    if np.any(length<=1e-16):raise ValueError("Degenerate triangle")
    norm/=length[:,None];front=np.einsum("ij,ij->i",norm,center-tri[:,0])>0
    adj={}
    for i,row in enumerate(f):
        for a,b in zip(row,np.roll(row,-1)):adj.setdefault(tuple(sorted((int(a),int(b)))),[]).append(i)
    selected=[]
    for e,ii in sorted(adj.items()):
        if len(ii)>2:raise ValueError("Nonmanifold edge; use explicit cleaned geometry")
        if not any(front[ii]):continue
        if len(ii)==1 or front[ii[0]]!=front[ii[1]] or norm[ii[0]]@norm[ii[1]]<np.cos(np.deg2rad(crease_deg)):
            selected.append(e)
    if not selected:raise ValueError("No front-visible structural edges")
    pairs=p[np.asarray(selected)];flat=pairs.reshape(-1,3)
    uv=project(camera,flat).reshape(-1,2,2);length=np.linalg.norm(uv[:,1]-uv[:,0],axis=1)
    counts=np.maximum(1,np.ceil(length/spacing_px).astype(int))
    if counts.sum()>max_samples:counts=np.maximum(1,np.floor(counts*max_samples/counts.sum()).astype(int))
    if counts.sum()>max_samples:raise ValueError("Too many structural edges for sample budget")
    points=[];edge_ids=[]
    for i,n in enumerate(counts):
        u=(np.arange(n)+.5)/n
        points.extend(pairs[i,0]+u[:,None]*(pairs[i,1]-pairs[i,0]));edge_ids.extend([i]*n)
    pts=np.asarray(points);edge_ids=np.asarray(edge_ids);uv=project(camera,pts)
    inside=(uv[:,0]>=1)&(uv[:,0]<w-1)&(uv[:,1]>=1)&(uv[:,1]<h-1)
    pts=pts[inside];edge_ids=edge_ids[inside]
    if len(pts)*len(f)>40_000_000:raise ValueError("Visibility work budget exceeded; simplify mesh or reduce samples")
    # Moller-Trumbore; rays normalized so intersection parameter is metres.
    e1=tri[:,1]-tri[:,0];e2=tri[:,2]-tri[:,0];s=center-tri[:,0]
    q=np.cross(s,e1);diag=np.linalg.norm(np.ptp(p,axis=0));eps=max(diag*1e-6,1e-8)
    keep=[]
    for start in range(0,len(pts),32):
        ray=pts[start:start+32]-center;depth=np.linalg.norm(ray,axis=1);ray/=depth[:,None]
        hh=np.cross(ray[:,None,:],e2[None,:,:]);a=np.einsum("rti,ti->rt",hh,e1)
        valid=abs(a)>1e-15;inv=np.divide(1,a,out=np.zeros_like(a),where=valid)
        u=inv*np.einsum("rti,ti->rt",hh,s)
        v=inv*(ray@q.T);d=inv*np.einsum("ti,ti->t",e2,q)
        hit=valid&(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)&(d>eps)&(d<depth[:,None]-eps)
        keep.extend(~hit.any(1))
    pts=pts[keep];edge_ids=edge_ids[keep]
    if len(pts)<32:raise ValueError("Insufficient visible edge samples")
    return pts,edge_ids,dict(candidate_edges=len(selected),visible_samples=len(pts),visible_edges=len(np.unique(edge_ids)),visibility_frozen=True)

def match(vertices,faces,rgb,initial,*,fit_focal=False,rotation_limit_deg=12,translation_limit_fraction=.18,focal_factor=1.3,crease_deg=35,low=45,high=110,min_inlier_fraction=.55,inlier_px=3):
    """Local robust edge-distance camera refinement. Separate sample holdout.
    Unknown scene/background edges can mislead this optimization.
    No model geometry changes, no automatic acceptance of camera accuracy.
    """
    rgb=np.asarray(rgb);h,w=rgb.shape[:2]
    if initial["image_size"]!=[w,h] or not 0<rotation_limit_deg<=30 or not 0<translation_limit_fraction<=.5 or not 1<focal_factor<=2 or not 0<min_inlier_fraction<=1 or not 0<inlier_px<=20:raise ValueError("Invalid matching bounds")
    k,R,t=_pose(initial);p=np.asarray(vertices,float)
    ed=edges_from_photo(rgb,low=low,high=high)
    if ed.sum()<32:raise ValueError("Insufficient photographic edges")
    pts,ids,vis=visible_edges(p,faces,initial,crease_deg=crease_deg)
    diag=np.linalg.norm(np.ptp(p,axis=0));origin=(p.min(0)+p.max(0))/2
    local=(pts-origin)/diag;tc=R@origin+t
    dt=distance_transform_edt(~ed)
    # Fit only 3/4 of sampled edge positions. Holdout shares edge
    # identities, so not independent photographic evidence.
    train=np.arange(len(pts))%4!=0;hold=~train
    def unpack(x):
        r=Rotation.from_rotvec(x[:3]).as_matrix()@R
        tt=tc+x[3:6]*diag
        kk=k.copy()
        if fit_focal:kk[0,0]*=np.exp(x[6]);kk[1,1]*=np.exp(x[6])
        return kk,r,tt
    def projections(x):
        kk,r,tt=unpack(x);q=local@r.T*diag+tt
        uv=(q@kk.T)[:,:2]/np.maximum(q[:,2:],1e-8)
        return uv,q[:,2]
    def residual(x):
        uv,z=projections(x)
        xy=np.clip(uv,[.5,.5],[w-.5,h-.5])
        d=map_coordinates(dt,[xy[:,1]-.5,xy[:,0]-.5],order=1,mode="nearest")
        return np.hypot(d,np.linalg.norm(uv-xy,axis=1))+np.maximum(0,1e-6-z)*1e5
    n=7 if fit_focal else 6
    bound=np.r_[np.full(3,np.deg2rad(rotation_limit_deg)),np.full(3,translation_limit_fraction)]
    if fit_focal:bound=np.r_[bound,np.log(focal_factor)]
    starts=[np.zeros(n)]
    for i in range(3):
        for sign in (-1,1):
            a=np.zeros(n);a[i]=sign*bound[i]*.35;starts.append(a)
    def score(x,subset):
        d=residual(x)[subset];return float(np.mean(np.minimum(d,12)**2))
    # Smooth robust loss, finite difference step in meaningful units.
    attempts=[]
    for x in sorted(starts,key=lambda x:score(x,train))[:4]:
        fit=least_squares(lambda x:residual(x)[train],x,bounds=(-bound,bound),loss="soft_l1",f_scale=2,max_nfev=180,diff_step=1e-4,x_scale="jac")
        attempts.append(fit)
    fit=min(attempts,key=lambda f:score(f.x,train));x=fit.x
    before=residual(np.zeros(n));after=residual(x)
    def stats(d):
        return dict(median_px=float(np.median(d)),p90_px=float(np.quantile(d,.9)),inlier_fraction=float(np.mean(d<=inlier_px)),truncated_rms_px=float(np.sqrt(np.mean(np.minimum(d,12)**2))))
    a,b=stats(before[hold]),stats(after[hold])
    improved=b["truncated_rms_px"]<=a["truncated_rms_px"]+1e-8
    at_bound=bool(np.any(abs(x)>=bound*.98))
    kk,r,tt=unpack(x);cam=dict(K=kk.tolist(),R=r.tolist(),t_m=(tt-r@origin).tolist(),image_size=[w,h])
    uv,_=projections(x)
    report=dict(initial_holdout=a,refined_holdout=b,train=stats(after[train]),inlier_threshold_px=inlier_px,
                accepted_candidate=bool(improved and b["inlier_fraction"]>=min_inlier_fraction and not at_bound),
                bound_reached=at_bound,rotation_adjustment_deg=float(np.linalg.norm(np.rad2deg(x[:3]))),
                translation_adjustment_m=float(np.linalg.norm(x[3:6])*diag),focal_estimated=fit_focal,
                candidate_starts=len(attempts),**vis,
                holdout_shares_edge_identities=True,calibration_certified=False,global_view_search=False)
    return cam,report,dict(points_px=uv,residual_px=after,reference_edges=ed,edge_ids=ids)


def evaluate(vertices,faces,rgb,camera,*,crease_deg=35,low=45,high=110,inlier_px=3):
    """Recompute visible edges at an unchanged camera; no pose optimization."""
    rgb=np.asarray(rgb);h,w=rgb.shape[:2]
    if camera["image_size"]!=[w,h] or not np.isfinite(inlier_px) or not 0<inlier_px<=20:raise ValueError("Invalid fixed-camera comparison")
    ed=edges_from_photo(rgb,low=low,high=high)
    if ed.sum()<32:raise ValueError("Insufficient photographic edges")
    pts,ids,vis=visible_edges(vertices,faces,camera,crease_deg=crease_deg)
    uv=project(camera,pts);dt=distance_transform_edt(~ed)
    d=map_coordinates(dt,[uv[:,1]-.5,uv[:,0]-.5],order=1,mode="nearest")
    # Bidirectional hint in a fixed full-image region. Reverse edge score
    # deliberately not used as a hard geometry gate (texture/lighting).
    raster=np.zeros_like(ed);xy=np.floor(uv).astype(int)
    raster[xy[:,1],xy[:,0]]=True
    rr=distance_transform_edt(~raster)
    lo=np.maximum(xy.min(0)-4,0);hi=np.minimum(xy.max(0)+5,[w,h])
    region=ed[lo[1]:hi[1],lo[0]:hi[0]]
    rev=rr[lo[1]:hi[1],lo[0]:hi[0]][region]
    report=dict(median_px=float(np.median(d)),p90_px=float(np.quantile(d,.9)),
                truncated_rms_px=float(np.sqrt(np.mean(np.minimum(d,12)**2))),
                inlier_fraction=float(np.mean(d<=inlier_px)),
                reference_hint_pixels=int(len(rev)),reference_unexplained_fraction=float(np.mean(rev>5)) if len(rev) else None,
                inlier_threshold_px=inlier_px,**vis)
    report["visibility_frozen"]=False
    return report,dict(points_px=uv,residual_px=d,reference_edges=ed,edge_ids=ids)

def search(vertices,faces,rgb,*,azimuths=None,elevations=None,focal_factors=(1.,),
           fills=(.72,),finalists=5,ambiguity_px=.35,fit_options=None):
    """Coarse sampled view hypotheses followed by bounded local refinement.

    No arbitrary pose guarantee. Broad azimuth/elevation grid assumes
    approximately upright, centered, uncropped object. Ambiguity is
    assessed only across tested finalists.
    """
    rgb=np.asarray(rgb);h,w=rgb.shape[:2]
    az=list(range(0,360,30)) if azimuths is None else list(azimuths)
    el=[0,25,50] if elevations is None else list(elevations)
    ff=list(focal_factors);fills=list(fills)
    if not az or not el or not ff or not fills or len(az)*len(el)*len(ff)*len(fills)>144 or type(finalists)!=int or not 2<=finalists<=12 or not np.isfinite(ambiguity_px) or ambiguity_px<0:raise ValueError("Invalid viewpoint search budget")
    opt=dict(fit_options or {})
    evaluation={k:opt[k] for k in ("crease_deg","low","high","inlier_px") if k in opt}
    ranked=[];failures=0
    # Evaluate all seed poses. The cap on edge/triangle tests remains
    # active, so excessive geometry is explicitly rejected.
    for a in az:
        for e in el:
            for f in ff:
                for fill in fills:
                    cam=seed_camera(vertices,[w,h],azimuth_deg=a,elevation_deg=e,focal_px=max(w,h)*f,fill=fill)
                    try:r,_=evaluate(vertices,faces,rgb,cam,**evaluation)
                    except ValueError:
                        failures+=1;continue
                    ranked.append((r["truncated_rms_px"],cam,dict(azimuth_deg=a,elevation_deg=e,focal_factor=f,fill=fill)))
    if not ranked:raise ValueError("No valid viewpoint hypotheses")
    ranked.sort(key=lambda x:x[0]);refined=[]
    for _,cam,seed in ranked[:finalists]:
        try:
            c,r,_=match(vertices,faces,rgb,cam,**opt)
            ev,d=evaluate(vertices,faces,rgb,c,**evaluation)
        except ValueError:
            failures+=1;continue
        refined.append((ev["truncated_rms_px"],c,r,d,ev,seed,cam))
    if not refined:raise ValueError("No viewpoint refinement succeeded")
    refined.sort(key=lambda x:x[0]);score,c,r,d,ev,seed,initial=refined[0]
    alternatives=[]
    for ss,cc,rr,_,ee,sd,_ in refined[1:]:
        rot=float(np.degrees(Rotation.from_matrix(np.asarray(cc["R"])@np.asarray(c["R"]).T).magnitude()))
        if rot>15 and ss-score<=ambiguity_px:
            alternatives.append(dict(rotation_difference_deg=rot,score_px=ss-score,seed=sd,camera=cc))
    r=dict(r);r.update(search_mode="coarse_view_grid",global_view_search=False,
        coarse_hypotheses=len(ranked),failed_hypotheses=failures,refined_hypotheses=len(refined),
        best_seed=seed,initial_camera=initial,fresh_visibility=ev,
        alternative_views=alternatives,ambiguous_view=bool(alternatives),
        accepted_candidate=bool(r["accepted_candidate"] and not alternatives and ev["inlier_fraction"]>=opt.get("min_inlier_fraction",.55)),
        search_scope="sampled upright view grid; not global optimum")
    return c,r,d
