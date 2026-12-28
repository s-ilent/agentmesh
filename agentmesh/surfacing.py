"""Metric smooth profile lofts and four-rail Coons patches.

Array-level functions depend only on NumPy; the Blender assembly builder
validates and imports their closed solids. These are controlled parametric
surfaces, not general NURBS intersection or automatic organic reconstruction.
"""
import numpy as np
from .curves import bezier,unit

def _resolution(x,minimum=2,maximum=256):
    if type(x) is not int or not minimum<=x<=maximum:raise ValueError("Invalid surface resolution")
    return x

def _pchip(x,y,t):
    """Shape-preserving cubic Hermite interpolant, componentwise.
    Interior slopes use weighted harmonic means; endpoint slopes limited.
    """
    x=np.asarray(x,float);y=np.asarray(y,float);t=np.asarray(t,float)
    h=np.diff(x);d=np.diff(y,axis=0)/h[:,None]
    slopes=np.zeros_like(y)
    if len(x)==2:slopes[:]=d[0]
    else:
        for i in range(1,len(x)-1):
            same=d[i-1]*d[i]>0
            a,b=2*h[i]+h[i-1],h[i]+2*h[i-1]
            slopes[i,same]=(a+b)/(a/d[i-1,same]+b/d[i,same])
        for i,j,k in [(0,0,1),(-1,-1,-2)]:
            s=((2*h[j]+h[k])*d[j]-h[j]*d[k])/(h[j]+h[k])
            s=np.where(s*d[j]<=0,0,s)
            s=np.where((d[j]*d[k]<0)&(abs(s)>3*abs(d[j])),3*d[j],s)
            slopes[i]=s
    i=np.clip(np.searchsorted(x,t,side="right")-1,0,len(x)-2)
    u=((t-x[i])/h[i])[:,None];hh=h[i,None]
    return (2*u**3-3*u**2+1)*y[i]+(u**3-2*u**2+u)*hh*slopes[i]+(-2*u**3+3*u**2)*y[i+1]+(u**3-u**2)*hh*slopes[i+1]

def profile_loft(sections,*,segments=32,steps_per_span=6):
    """Smooth axial loft through elliptical or superelliptic sections.

    Each row: z, center_x, center_y, radius_x, radius_y, exponent,
    twist_deg. z must increase; exponent=2 is ellipse, >2 squarer.
    Each control station is included exactly in the tessellated surface.
    End caps are planar; intended for grips, bodies and sculpted housings.
    """
    s=np.asarray(sections,float)
    n=_resolution(segments,8);steps=_resolution(steps_per_span,1,64)
    if s.ndim!=2 or s.shape[1]!=7 or not 2<=len(s)<=64 or not np.isfinite(s).all() or np.any(np.diff(s[:,0])<=1e-9) or np.any(s[:,3:5]<=1e-7) or np.any((s[:,5]<1.1)|(s[:,5]>8)):
        raise ValueError("Expected increasing finite loft sections with positive radii and exponent 1.1..8")
    if np.any(abs(np.diff(s[:,6]))>180):raise ValueError("Specify continuous unwrapped twists with steps <=180 degrees")
    z=np.concatenate([np.linspace(a,b,steps,endpoint=False) for a,b in zip(s[:-1,0],s[1:,0])]+[s[-1:,0]])
    if len(z)*n>250000:raise ValueError("Loft vertex budget exceeded")
    rows=_pchip(s[:,0],s[:,1:],z)
    angle=np.arange(n)*2*np.pi/n;c=np.cos(angle);si=np.sin(angle)
    rings=[]
    for h,(cx,cy,rx,ry,e,twist) in zip(z,rows):
        x=rx*np.sign(c)*abs(c)**(2/e);y=ry*np.sign(si)*abs(si)**(2/e)
        a=np.deg2rad(twist)
        rings.append(np.c_[cx+x*np.cos(a)-y*np.sin(a),cy+x*np.sin(a)+y*np.cos(a),np.full(n,h)])
    from .curves import loft_mesh
    v,f=loft_mesh(rings)
    return v,f,dict(stations=len(s),rings=len(z),segments=n,control_ring_indices=list(range(0,len(z),steps)))

def coons_patch(rails,*,u_segments=24,v_segments=24):
    """Four cubic Bezier boundary curves; exact boundary interpolation.

    bottom/top go left->right; left/right go bottom->top.
    Returns a regular quad grid and UV coordinates. This is positional
    boundary interpolation, not guaranteed G1/G2 continuity to neighbours.
    """
    nu=_resolution(u_segments,2);nv=_resolution(v_segments,2)
    if set(rails)!={"bottom","top","left","right"}:raise ValueError("Expected four named rails")
    b,t,l,r=[np.asarray(rails[k],float) for k in ("bottom","top","left","right")]
    if any(x.shape!=(4,3) or not np.isfinite(x).all() for x in (b,t,l,r)):raise ValueError("Expected four cubic controls per rail")
    for a,c in ((b[0],l[0]),(b[-1],r[0]),(t[0],l[-1]),(t[-1],r[-1])):
        if np.linalg.norm(a-c)>1e-9:raise ValueError("Rail endpoints disagree")
    u=np.linspace(0,1,nu+1);v=np.linspace(0,1,nv+1)
    B,T=bezier(b,nu+1),bezier(t,nu+1);L,R=bezier(l,nv+1),bezier(r,nv+1)
    U,V=np.meshgrid(u,v);U=U[...,None];V=V[...,None]
    bilinear=(1-U)*(1-V)*b[0]+U*(1-V)*b[-1]+(1-U)*V*t[0]+U*V*t[-1]
    grid=(1-V)*B+V*T+(1-U)*L[:,None]+U*R[:,None]-bilinear
    du=np.gradient(grid,axis=1);dv=np.gradient(grid,axis=0);norm=unit(np.cross(du,dv))
    faces=[]
    for j in range(nv):
        for i in range(nu):
            k=j*(nu+1)+i;faces.append([k,k+1,k+nu+2,k+nu+1])
    return grid.reshape(-1,3),faces,norm.reshape(-1,3),np.column_stack([U.ravel(),V.ravel()])

def patch_shell(rails,thickness_m,*,u_segments=24,v_segments=24):
    """Close a Coons patch with normal-offset skins and perimeter walls."""
    if not np.isfinite(thickness_m) or thickness_m<=0:raise ValueError("Invalid shell thickness")
    p,f,n,uv=coons_patch(rails,u_segments=u_segments,v_segments=v_segments)
    count=len(p);top=p+n*thickness_m/2;bottom=p-n*thickness_m/2
    f=np.asarray(f,int);edges={}
    for q in f:
        for a,b in zip(q,np.roll(q,-1)):
            key=tuple(sorted((int(a),int(b))))
            if key in edges:edges[key]=None
            else:edges[key]=(int(a),int(b))
    for skin in (top,bottom):
        for tri in (f[:,[0,1,2]],f[:,[0,2,3]]):
            q=skin[tri];cross=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
            if np.any(np.einsum("ij,ij->i",cross,n[tri].mean(1))<=1e-16):raise ValueError("Offset skin folds or collapses")
    faces=f[:,::-1].tolist()+(f+count).tolist()
    for e in edges.values():
        if e is not None:
            a,b=e;faces.append([a,b,b+count,a+count])
    return np.r_[bottom,top],faces,dict(surface_quads=len(f),thickness_m=thickness_m,boundary_edges=sum(e is not None for e in edges.values()))

def sculpt_displacement(vertices,faces,strokes,*,pins=(),max_move_m=.03,min_normal_dot=.1):
    """Deterministic local sculpt-like normal or directional displacement.
    Compact smooth radial falloff in Euclidean space, not geodesic sculpt.
    No topology changes. Recompute area-weighted normals each stroke.
    """
    p=np.asarray(vertices,float);f=np.asarray(faces)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)) or not np.isfinite(max_move_m+min_normal_dot) or max_move_m<=0 or not 0<min_normal_dot<=1:
        raise ValueError("Invalid sculpt input")
    fixed=list(pins)
    if any(not isinstance(i,(int,np.integer)) or not 0<=i<len(p) for i in fixed):raise ValueError("Invalid sculpt pin")
    def cross(q):
        t=q[f];return np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    old=unit(cross(p));q=p.copy()
    for s in strokes:
        center=np.asarray(s["center_m"],float);radius=float(s["radius_m"]);amount=float(s["amount_m"])
        if center.shape!=(3,) or not np.isfinite(center).all() or not np.isfinite(radius+amount) or radius<=0:raise ValueError("Invalid stroke")
        w=np.clip(1-np.linalg.norm(q-center,axis=1)/radius,0,1);w=w*w*(3-2*w)
        if fixed:w[fixed]=0
        if "direction" in s:
            direction=unit(np.asarray(s["direction"],float))
            if direction.shape!=(3,) or not np.isfinite(direction).all():raise ValueError("Invalid direction")
        else:
            vn=np.zeros_like(q);a=cross(q)
            for k in range(3):np.add.at(vn,f[:,k],a)
            direction=unit(vn)
        q+=amount*w[:,None]*direction
    move=np.linalg.norm(q-p,axis=1);dot=np.einsum("ij,ij->i",old,unit(cross(q)))
    if move.max()>max_move_m or dot.min()<min_normal_dot:raise ValueError("Sculpt displacement or triangle orientation budget exceeded")
    return q,dict(max_movement_m=float(move.max()),moved_vertices=int(np.count_nonzero(move>1e-12)),min_normal_dot=float(dot.min()),pinned_vertices=len(fixed),global_intersection_certified=False)
