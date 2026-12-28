"""Editable bicubic Bezier patch strips with shared C0/C1 seam constraints.

Nets have shape [4,4,3], indexed [v,u]. Adjacent patches run in the
same u direction, sharing right/left boundaries. The common derivative
is expressed per unit local u; C1 is parametric, not curvature continuity.
"""
import numpy as np

def _nets(nets):
    a=np.asarray(nets,float)
    if a.ndim!=4 or a.shape[1:]!=(4,4,3) or not 1<=len(a)<=64 or not np.isfinite(a).all():raise ValueError("Expected finite bicubic control nets")
    return a

def join(nets,*,mode="c1",max_edit_m=.02):
    p=_nets(nets);q=p.copy()
    if mode not in ("c0","c1") or not np.isfinite(max_edit_m) or max_edit_m<0:raise ValueError("Invalid seam settings")
    before=[];after=[]
    for i in range(len(q)-1):
        a,b=q[i],q[i+1]
        gap=np.linalg.norm(a[:,3]-b[:,0],axis=1)
        da=a[:,3]-a[:,2];db=b[:,1]-b[:,0]
        before.append(dict(gap_m=float(gap.max()),derivative_delta_m=float((3*np.linalg.norm(da-db,axis=1)).max())))
        mid=(a[:,3]+b[:,0])/2
        a[:,3]=b[:,0]=mid
        if mode=="c1":
            d=(da+db)/2
            if np.any(np.linalg.norm(d,axis=1)<1e-10):raise ValueError("Degenerate seam tangent controls")
            a[:,2]=mid-d;b[:,1]=mid+d
        after.append(dict(gap_m=float(np.linalg.norm(a[:,3]-b[:,0],axis=1).max()),derivative_delta_m=float((3*np.linalg.norm((a[:,3]-a[:,2])-(b[:,1]-b[:,0]),axis=1)).max())))
    delta=float(np.linalg.norm(q-p,axis=-1).max())
    if delta>max_edit_m:raise ValueError("Patch control correction exceeds budget")
    return q,dict(mode=mode,patches=len(p),max_control_edit_m=delta,before=before,after=after)

def _basis(t):
    t=np.asarray(t,float);s=1-t
    return np.stack([s**3,3*s*s*t,3*s*t*t,t**3],axis=-1)

def _derivative(t):
    t=np.asarray(t,float);s=1-t
    return np.stack([-3*s*s,3*s*s-6*s*t,6*s*t-3*t*t,3*t*t],axis=-1)

def sample(nets,*,u_segments=16,v_segments=16,mode="c1",tolerance_m=1e-8):
    """Sample a conforming welded strip and its analytic derivative normals.
    Input must already share seams. No arbitrary patch graph or T-junctions.
    """
    p=_nets(nets)
    if any(type(n) is not int or not 2<=n<=128 for n in (u_segments,v_segments)) or len(p)*u_segments*v_segments>250000 or mode not in ("c0","c1") or not np.isfinite(tolerance_m) or tolerance_m<=0:raise ValueError("Invalid patch sampling")
    for a,b in zip(p[:-1],p[1:]):
        if np.max(abs(a[:,3]-b[:,0]))>tolerance_m:raise ValueError("Unjoined patch boundary")
        if mode=="c1" and np.max(abs((a[:,3]-a[:,2])-(b[:,1]-b[:,0])))>tolerance_m:raise ValueError("Unmatched seam derivatives")
    u=np.linspace(0,1,u_segments+1);v=np.linspace(0,1,v_segments+1)
    B,C=_basis(u),_basis(v);D,E=_derivative(u),_derivative(v)
    grids=[];normals=[];seam_error=[]
    for net in p:
        g=np.einsum("vi,uj,ijc->vuc",C,B,net)
        du=np.einsum("vi,uj,ijc->vuc",C,D,net)
        dv=np.einsum("vi,uj,ijc->vuc",E,B,net)
        cross=np.cross(du,dv);length=np.linalg.norm(cross,axis=2)
        if np.any(length<1e-14):raise ValueError("Singular sampled patch derivative")
        n=cross/length[:,:,None]
        if grids:
            dot=np.sum(normals[-1][:,-1]*n[:,0],axis=1)
            seam_error.append(float(np.degrees(np.arccos(np.clip(dot,-1,1))).max()))
            if mode=="c1" and dot.min()<1-1e-9:raise ValueError("Sampled tangent mismatch")
        grids.append(g);normals.append(n)
    g=np.concatenate([grids[0]]+[a[:,1:] for a in grids[1:]],axis=1)
    if mode=="c0":
        # Average normals on positional seams; this is only a shading/offset
        # choice, not a claim of tangent continuity.
        for i in range(len(normals)-1):
            n=normals[i][:,-1]+normals[i+1][:,0]
            l=np.linalg.norm(n,axis=1)
            if np.any(l<1e-8):raise ValueError("Opposed patch normals")
            normals[i][:,-1]=n/l[:,None]
    n=np.concatenate([normals[0]]+[a[:,1:] for a in normals[1:]],axis=1)
    width=g.shape[1];f=[]
    for j in range(v_segments):
        for i in range(width-1):
            k=j*width+i;f.append([k,k+1,k+width+1,k+width])
    q=g.reshape(-1,3);n=n.reshape(-1,3);f=np.asarray(f,int)
    _skin_check(q,f,n)
    uv=np.stack(np.meshgrid(np.linspace(0,1,width),v),axis=-1).reshape(-1,2)
    return q,f,n,uv,dict(patches=len(p),quads=len(f),welded_seam_vertices=(len(p)-1)*(v_segments+1),max_seam_normal_angle_deg=max(seam_error,default=0.),mode=mode)

def _skin_check(p,f,n):
    for ids in (f[:,[0,1,2]],f[:,[0,2,3]]):
        a=p[ids];c=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0])
        if np.any(np.einsum("ij,ij->i",c,n[ids].mean(1))<=1e-16):raise ValueError("Sampled patch skin folds or collapses")

def shell(nets,thickness_m,**options):
    if not np.isfinite(thickness_m) or thickness_m<=0:raise ValueError("Invalid skin thickness")
    p,f,n,uv,r=sample(nets,**options)
    a=p-n*thickness_m/2;b=p+n*thickness_m/2;count=len(p)
    _skin_check(a,f,n);_skin_check(b,f,n)
    edges={}
    for t in f:
        for x,y in zip(t,np.roll(t,-1)):
            key=tuple(sorted((int(x),int(y))))
            edges[key]=None if key in edges else (int(x),int(y))
    faces=f[:,::-1].tolist()+(f+count).tolist()
    for e in edges.values():
        if e is not None:
            x,y=e;faces.append([x,y,y+count,x+count])
    r.update(thickness_m=thickness_m,perimeter_edges=sum(e is not None for e in edges.values()),global_intersection_certified=False)
    return np.r_[a,b],faces,r
