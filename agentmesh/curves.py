"""Metric paths, loop fitting and parallel-transport sweep meshes.

Open paths only for capped sweeps; no silent self-intersection repair.
All positions are metres; returned arrays are independent of Blender.
"""
import numpy as np
import math

def points(a,dim=3,minimum=2):
    p=np.asarray(a,float)
    if p.ndim!=2 or p.shape[1]!=dim or len(p)<minimum or not np.isfinite(p).all():
        raise ValueError("Invalid finite point array")
    return p

def unit(v):
    n=np.linalg.norm(v,axis=-1,keepdims=True)
    if np.any(n<=1e-12):raise ValueError("Zero length vector")
    return v/n

def resample(path,count,*,closed=False):
    p=points(path)
    if type(count) is not int or count<(3 if closed else 2):raise ValueError("Invalid sample count")
    q=np.r_[p,p[:1]] if closed else p
    lengths=np.linalg.norm(np.diff(q,axis=0),axis=1)
    if np.any(lengths<=1e-12):raise ValueError("Repeated path points")
    t=np.r_[0,np.cumsum(lengths)]
    target=np.linspace(0,t[-1],count,endpoint=not closed)
    return np.column_stack([np.interp(target,t,q[:,i]) for i in range(3)])

def bezier(control,count=32):
    p=points(control,minimum=4)
    if len(p)!=4 or type(count) is not int or count<2:raise ValueError("Cubic Bezier requires four controls")
    t=np.linspace(0,1,count)[:,None];s=1-t
    return s**3*p[0]+3*s*s*t*p[1]+3*s*t*t*p[2]+t**3*p[3]

def catenary(start,end,sag,count=32):
    """Equal-height endpoints, vertical Z sag. Exact catenary in the vertical
    plane; solve a*(cosh(span/(2*a))-1)=sag by bisection."""
    a,b=points([start,end]);delta=b-a
    span=np.linalg.norm(delta[:2])
    if span<=1e-9 or abs(delta[2])>1e-9 or not np.isfinite(sag) or sag<=0 or type(count) is not int or count<2:raise ValueError("Expected equal-height endpoints and positive sag")
    # Dimensionless u=span/(2*a); restrict to well-conditioned range.
    def f(u):return span/(2*u)*(2*np.sinh(u/2)**2)
    lo,hi=1e-10,40.
    if not f(lo)<sag<f(hi):raise ValueError("Sag outside numerical range")
    for _ in range(80):
        mid=(lo+hi)/2
        if f(mid)<sag:lo=mid
        else:hi=mid
    u=(lo+hi)/2;t=np.linspace(0,1,count);p=a+t[:,None]*delta
    p[:,2]+=span/(2*u)*(np.cosh((2*t-1)*u)-np.cosh(u))
    return p

def helix(radius,pitch,turns,*,samples_per_turn=32):
    if not np.isfinite([radius,pitch,turns]).all() or radius<=0 or pitch==0 or turns<=0 or type(samples_per_turn) is not int or samples_per_turn<8:raise ValueError("Invalid helix")
    t=np.linspace(0,turns,math.ceil(turns*samples_per_turn)+1)
    return np.c_[radius*np.cos(2*np.pi*t),radius*np.sin(2*np.pi*t),pitch*t]

def fit_circle(loop,*,regularize=False):
    """Best-fit plane and algebraic circle. Returns fit residuals and points.
    Regularize preserves input winding and starts at the first vertex angle.
    No automatic mesh mutation; caller chooses whether to apply the result."""
    p=points(loop,minimum=3);center=p.mean(0)
    _,s,v=np.linalg.svd(p-center,full_matrices=False)
    if s[1]<s[0]*1e-9:raise ValueError("Collinear circle points")
    axes=v[:2].T;xy=(p-center)@axes
    A=np.c_[2*xy,np.ones(len(xy))];r=np.linalg.lstsq(A,(xy*xy).sum(1),rcond=None)[0]
    if np.linalg.matrix_rank(A)<3:raise ValueError("Ill-conditioned circle")
    radius=float(np.sqrt(r[2]+r[:2]@r[:2]));q=xy-r[:2]
    angle=np.unwrap(np.arctan2(q[:,1],q[:,0]))
    if regularize:
        winding=np.sign(np.sum(q[:,0]*np.roll(q[:,1],-1)-q[:,1]*np.roll(q[:,0],-1)))
        if winding==0:raise ValueError("Ambiguous loop winding")
        angle=angle[0]+winding*np.arange(len(p))*2*np.pi/len(p)
    out=center+(r[:2]+radius*np.c_[np.cos(angle),np.sin(angle)])@axes.T
    return out,dict(center=(center+r[:2]@axes.T).tolist(),radius_m=radius,
                    plane_rms_m=float(np.sqrt(np.mean(((p-center)@v[2])**2))),
                    radial_rms_m=float(np.sqrt(np.mean((np.linalg.norm(q,axis=1)-radius)**2))))

def relax(loop,iterations=5,strength=.5,*,closed=True):
    """Laplacian smoothing with fixed open endpoints. Can shrink a loop."""
    q=points(loop,minimum=3).copy()
    if type(iterations) is not int or iterations<0 or not 0<=strength<=1:raise ValueError("Invalid relaxation")
    for _ in range(iterations):
        target=(np.roll(q,1,axis=0)+np.roll(q,-1,axis=0))/2
        if not closed:target[[0,-1]]=q[[0,-1]]
        q+=strength*(target-q)
    return q

def frames(path,up=None):
    """Minimum-twist parallel transport on an open sampled path."""
    p=points(path);edge=unit(np.diff(p,axis=0))
    tangent=np.r_[edge[:1],unit(edge[:-1]+edge[1:]),edge[-1:]] if len(edge)>1 else np.r_[edge,edge]
    ref=np.eye(3)[np.argmin(abs(tangent[0]))] if up is None else points([up,up])[0]
    normal=unit(ref-tangent[0]*(ref@tangent[0]));normals=[normal]
    for a,b in zip(tangent,tangent[1:]):
        cross=np.cross(a,b);sn=np.linalg.norm(cross);cs=np.clip(a@b,-1,1)
        if cs<-1+1e-9:raise ValueError("Reversing tangent")
        if sn>1e-12:
            k=cross/sn
            normal=normal*cs+np.cross(k,normal)*sn+k*(k@normal)*(1-cs)
        normal=unit(normal-b*(normal@b));normals.append(normal)
    normals=np.asarray(normals)
    return tangent,normals,np.cross(tangent,normals)

def sweep_mesh(path,profile,*,up=None,scales=None):
    """Closed simple profile swept along an open path, flat end caps.
    Caller must choose a path with sufficient bend radius and clearance.
    Topology is guaranteed by construction, not global collision freedom."""
    p=points(path);q=points(profile,dim=2,minimum=3)
    if len(np.unique(q,axis=0))!=len(q):raise ValueError("Duplicate profile vertex")
    t,n,b=frames(p,up)
    s=np.ones(len(p)) if scales is None else np.asarray(scales,float)
    if s.shape!=(len(p),) or np.any(s<=0) or not np.isfinite(s).all():raise ValueError("Invalid section scales")
    rings=p[:,None,:]+s[:,None,None]*(q[None,:,0,None]*n[:,None,:]+q[None,:,1,None]*b[:,None,:])
    return loft_mesh(rings)

def loft_mesh(sections):
    """Ruled loft between corresponding closed rings; same count and winding.
    End caps are planar; validate actual solids in Blender/CAD afterwards."""
    r=np.asarray(sections,float)
    if r.ndim!=3 or r.shape[2]!=3 or min(r.shape[0],r.shape[1])<2 or r.shape[1]<3 or not np.isfinite(r).all():raise ValueError("Invalid loft sections")
    m,n,_=r.shape
    if any(len(np.unique(q,axis=0))!=n for q in r):raise ValueError("Duplicate section vertices")
    f=[tuple(reversed(range(n))),tuple(range((m-1)*n,m*n))]
    for j in range(m-1):
        for i in range(n):f.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i))
    return r.reshape(-1,3),f
