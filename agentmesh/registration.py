"""Rigid registration of complete, approximately matching triangle surfaces.

Deterministic area sampling, proper rotations, PCA hypotheses and robust
point-to-surface ICP. No scale fitting or reflection. Finite sampled
validation, not globally optimal registration or certified Hausdorff.
"""
import numpy as np
from itertools import permutations, product
from scipy.spatial import cKDTree

def _mesh(p,f):
    p=np.asarray(p,float);f=np.asarray(f)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)):
        raise ValueError("Invalid triangle mesh")
    if len(np.unique(f))!=len(p):raise ValueError("Unused vertices")
    tri=p[f];c=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);a=np.linalg.norm(c,axis=1)
    if np.any(a<=1e-16):raise ValueError("Degenerate triangles")
    return p,f,tri,a*.5,c/a[:,None]

def sample(p,f,n,seed=0):
    """Deterministic area-weighted samples, independent of triangle density."""
    _,_,t,a,norm=_mesh(p,f)
    if type(n) is not int or not 16<=n<=100000:raise ValueError("Invalid sample count")
    rng=np.random.default_rng(seed)
    ids=rng.choice(len(t),size=n,p=a/a.sum())
    uv=rng.random((n,2));uv=np.where(uv.sum(1)[:,None]>1,1-uv,uv)
    w=np.column_stack([1-uv.sum(1),uv])
    return np.einsum("ni,nij->nj",w,t[ids]),norm[ids]

def _rigid(a,b):
    """Unweighted proper Kabsch transform, row point convention."""
    ac=a.mean(0);bc=b.mean(0);u,s,v=np.linalg.svd((a-ac).T@(b-bc))
    if s[1]<=s[0]*1e-12:raise ValueError("Collinear alignment constraints")
    r=v.T@u.T
    if np.linalg.det(r)<0:v[-1]*=-1;r=v.T@u.T
    return r,bc-r@ac

def apply(points,R,t):
    return np.asarray(points,float)@np.asarray(R,float).T+np.asarray(t,float)

class Surface:
    """Exact closest triangle via centroid distance bound.

    Query all centroids within current best distance + maximum triangle
    circumradius about centroid; no nearest-centroid shortcut. Chunking
    bounds temporary memory for coarse or unevenly tessellated inputs.
    """
    def __init__(self,p,f):
        self.p,self.f,self.tri,self.area,self.normal=_mesh(p,f)
        self.centers=self.tri.mean(1)
        self.radius=np.linalg.norm(self.tri-self.centers[:,None],axis=2).max(1)
        self.tree=cKDTree(self.centers)
        levels=np.floor(np.log2(self.radius/self.radius.min())).astype(int)
        self.groups=[]
        for level in np.unique(levels):
            ii=np.flatnonzero(levels==level)
            self.groups.append((ii,cKDTree(self.centers[ii]),float(self.radius[ii].max())))
    def nearest(self,points):
        from trimesh.triangles import closest_point
        x=np.asarray(points,float)
        if x.ndim!=2 or x.shape[1]!=3 or not len(x) or not np.isfinite(x).all():raise ValueError("Invalid query points")
        _,ids=self.tree.query(x)
        best=closest_point(self.tri[ids],x)
        ds=np.linalg.norm(best-x,axis=1)
        face=ids.copy()
        # Group by triangle radius, so one huge polygon does not force all
        # small triangles into every search. Exact bound in each group.
        for ii,tree,bound in self.groups:
            for start in range(0,len(x),128):
                end=min(start+128,len(x));xx=x[start:end]
                hits=tree.query_ball_point(xx,ds[start:end]+bound+1e-12)
                for j,h in enumerate(hits):
                    if not h:continue
                    k=start+j;h=ii[np.asarray(h,int)]
                    h=h[np.linalg.norm(self.centers[h]-x[k],axis=1)<=ds[k]+self.radius[h]+1e-12]
                    for z in range(0,len(h),4096):
                        jj=h[z:z+4096]
                        cp=closest_point(self.tri[jj],np.broadcast_to(x[k],(len(jj),3)))
                        d=np.linalg.norm(cp-x[k],axis=1);m=int(np.argmin(d))
                        if d[m]<ds[k]:ds[k]=d[m];best[k]=cp[m];face[k]=jj[m]
        return best,ds,face

def _moments(p,f):
    # Exact area-weighted first and second moments of triangle interiors.
    _,_,t,a,_=_mesh(p,f);w=a/a.sum()
    c=np.einsum("i,ij->j",w,t.mean(1));q=t-c
    s=q.sum(1)
    cov=(np.einsum("i,ijk,ijl->kl",w,q,q)+np.einsum("i,ij,ik->jk",w,s,s))/12
    _,axes=np.linalg.eigh(cov)
    if np.linalg.det(axes)<0:axes[:,0]*=-1
    return c,axes

def _hypotheses(sp,sf,tp,tf):
    a,A=_moments(sp,sf);b,B=_moments(tp,tf)
    for perm in permutations(range(3)):
        for sign in product((-1,1),repeat=3):
            r=B[:,perm]@np.diag(sign)@A.T
            if np.linalg.det(r)>0:yield r,b-r@a

def _report(a,threshold):
    return dict(rms_m=float(np.sqrt(np.mean(a*a))),p95_m=float(np.quantile(a,.95)),max_m=float(a.max()),
                coverage=float(np.mean(a<=threshold)),samples=len(a))

def register(sp,sf,tp,tf,*,max_distance_m, min_coverage=.98,samples=768,
             iterations=30,trim_fraction=.9,ambiguity_m=None,initial=None,
             candidates=6,seed=7):
    """Return proper source-to-target rigid transform and qualification.

    Coarse PCA is not reliable for all symmetric or partial surfaces.
    An explicit initial 4x4 pose may be supplied, bypassing global search.
    Two-way independent surface samples gate the result. Competing poses
    within ambiguity_m of the winning RMS are rejected if materially
    different. This is sampled ambiguity detection, not a uniqueness proof.
    """
    sp,sf,*_=_mesh(sp,sf);tp,tf,*_=_mesh(tp,tf)
    if not np.isfinite(max_distance_m) or max_distance_m<=0 or not 0<min_coverage<=1 or not .5<=trim_fraction<=1 or type(iterations) is not int or not 1<=iterations<=100 or type(candidates) is not int or not 2<=candidates<=24 or type(samples) is not int or not 64<=samples<=10000:
        raise ValueError("Invalid registration settings")
    ambiguity_m=max_distance_m*.1 if ambiguity_m is None else float(ambiguity_m)
    if not np.isfinite(ambiguity_m) or ambiguity_m<0:raise ValueError("Invalid ambiguity tolerance")
    a,_=sample(sp,sf,samples,seed);b,_=sample(tp,tf,samples,seed+1)
    # Separate samples for candidate selection/gating, not used in refinement.
    va,_=sample(sp,sf,samples,seed+2);vb,_=sample(tp,tf,samples,seed+3)
    S,T=Surface(sp,sf),Surface(tp,tf)
    if initial is not None:
        m=np.asarray(initial,float)
        if m.shape!=(4,4) or not np.isfinite(m).all() or not np.allclose(m[3],[0,0,0,1]) or not np.allclose(m[:3,:3].T@m[:3,:3],np.eye(3),atol=1e-8,rtol=0) or abs(np.linalg.det(m[:3,:3])-1)>1e-8:raise ValueError("Expected proper rigid initial transform")
        starts=[(m[:3,:3],m[:3,3])]
    else:
        starts=list(_hypotheses(sp,sf,tp,tf))
    # Fast bidirectional sampled score for coarse ranking only.
    ta,tb=cKDTree(a),cKDTree(b)
    def coarse(r,t):
        d=tb.query(apply(a,r,t))[0];e=ta.query((b-t)@r)[0]
        return float(np.mean(d*d)+np.mean(e*e))
    starts=sorted(starts,key=lambda z:coarse(*z))[:candidates]
    results=[]
    keep=max(3,int(samples*trim_fraction))
    for r,t in starts:
        prev=np.inf
        for it in range(iterations):
            x=apply(a,r,t);cp,d,_=T.nearest(x)
            rev,dr,_=S.nearest((b-t)@r)
            i=np.argsort(d,kind="stable")[:keep];j=np.argsort(dr,kind="stable")[:keep]
            nr,nt=_rigid(np.r_[a[i],rev[j]],np.r_[cp[i],b[j]])
            error=float(np.mean(d[i]**2)+np.mean(dr[j]**2))
            change=np.linalg.norm(nr-r)+np.linalg.norm(nt-t)
            r,t=nr,nt
            if change<1e-9 or abs(error-prev)<1e-16:break
            prev=error
        _,d,_=T.nearest(apply(va,r,t));_,e,_=S.nearest((vb-t)@r)
        rms=float(np.sqrt((np.mean(d*d)+np.mean(e*e))/2))
        results.append((rms,r,t,d,e,it+1))
    results.sort(key=lambda x:x[0])
    score,r,t,d,e,it=results[0]
    ab,ba=_report(d,max_distance_m),_report(e,max_distance_m)
    if min(ab["coverage"],ba["coverage"])<min_coverage or max(ab["p95_m"],ba["p95_m"])>max_distance_m:raise ValueError("Bidirectional registration coverage/error gate failed")
    distinct=[]
    for s,rr,tt,*_ in results[1:]:
        # Difference of transforms on the actual source samples.
        delta=float(np.sqrt(np.mean(np.sum((apply(va,r,t)-apply(va,rr,tt))**2,axis=1))))
        if delta>max_distance_m*2:
            distinct.append(dict(rms_m=s,pose_disagreement_m=delta))
            if s-score<=ambiguity_m:raise ValueError("Ambiguous rigid registration: competing pose")
    m=np.eye(4);m[:3,:3]=r;m[:3,3]=t
    return m,dict(source_to_target=ab,target_to_source=ba,combined_rms_m=score,iterations=it,
                 refined_candidates=len(results),distinct_competitors=distinct,initial_pose_supplied=initial is not None,
                 sampled_ambiguity_checked=initial is None,global_optimality_certified=False,
                 max_distance_m=max_distance_m,min_coverage=min_coverage)


def landmark_pose(source,target):
    """Rigid pose from >=3 noncollinear paired metric landmarks."""
    a,b=np.asarray(source,float),np.asarray(target,float)
    if a.ndim!=2 or a.shape[1]!=3 or a.shape!=b.shape or len(a)<3 or not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError("Expected paired finite landmarks")
    r,t=_rigid(a,b);m=np.eye(4);m[:3,:3]=r;m[:3,3]=t
    err=np.linalg.norm(apply(a,r,t)-b,axis=1)
    return m,dict(rms_m=float(np.sqrt(np.mean(err**2))),max_m=float(err.max()))

def correspondence(source_p,source_f,target_points,*,max_distance_m):
    """Closest surface points and barycentric weights for scalar/vector data.
    Caller must handle UV seams, normal orientation and semantic part labels.
    """
    if not np.isfinite(max_distance_m) or max_distance_m<0:raise ValueError("Invalid correspondence distance")
    surface=Surface(source_p,source_f);cp,d,i=surface.nearest(target_points)
    if d.max()>max_distance_m:raise ValueError("Point correspondence outside tolerance")
    tri=surface.tri[i];a=tri[:,1]-tri[:,0];b=tri[:,2]-tri[:,0];c=cp-tri[:,0]
    dot=lambda x,y:np.einsum("ij,ij->i",x,y)
    aa,ab,bb,ac,bc=dot(a,a),dot(a,b),dot(b,b),dot(a,c),dot(b,c)
    det=aa*bb-ab*ab
    if np.any(det<=0):raise ValueError("Degenerate correspondence triangle")
    v=(bb*ac-ab*bc)/det;w=(aa*bc-ab*ac)/det
    weights=np.column_stack([1-v-w,v,w])
    if np.any(weights<-1e-7) or np.any(weights>1+1e-7):raise ValueError("Invalid barycentric projection")
    return dict(triangle=i,barycentric=weights,points=cp,distance_m=d)
