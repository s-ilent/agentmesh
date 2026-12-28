"""Parametric padded panels, cushions and seam paths (metres).

A superellipse perimeter and radial rings give a smooth, symmetric
upholstered form. This is authored geometry, not a cloth simulation.
"""
import numpy as np
import math

def cushion_mesh(width,depth,thickness,*,roundness=4.,fullness=1.5,segments=48,rings=8):
    if not np.isfinite([width,depth,thickness,roundness,fullness]).all() or min(width,depth,thickness)<=0 or not 2<=roundness<=12 or not .5<=fullness<=4:
        raise ValueError("Invalid padded-panel dimensions or profile")
    if type(segments) is not int or segments<12 or segments%4 or type(rings) is not int or not 2<=rings<=128:
        raise ValueError("Use a multiple of four perimeter samples and at least two rings")
    # Uniform perimeter distance via oversampling and interpolation. Retain
    # exact cardinal extrema by sampling one quadrant and reflecting it.
    t=np.linspace(0,math.pi/2,max(1025,segments*16))
    q=np.c_[width/2*np.cos(t)**(2/roundness),depth/2*np.sin(t)**(2/roundness)]
    q[0]=[width/2,0];q[-1]=[0,depth/2]
    d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]
    u=np.linspace(0,d[-1],segments//4+1)
    a=np.c_[np.interp(u,d,q[:,0]),np.interp(u,d,q[:,1])]
    perimeter=np.concatenate([a[:-1],a[::-1][:-1]*[-1,1],a[:-1]*[-1,-1],a[::-1][:-1]*[1,-1]])
    v=[[0,0,thickness/2],[0,0,-thickness/2]]
    # Angle rather than radial spacing gives more even resolution around rim.
    def ring(theta,sign):
        r=math.sin(theta);z=sign*thickness/2*math.cos(theta)**fullness
        return np.c_[perimeter*r,np.full(segments,z)].tolist()
    top=[];bottom=[]
    for k in range(1,rings):
        theta=k/rings*math.pi/2
        top.append(list(range(len(v),len(v)+segments)));v.extend(ring(theta,1))
        bottom.append(list(range(len(v),len(v)+segments)));v.extend(ring(theta,-1))
    rim=list(range(len(v),len(v)+segments));v.extend(np.c_[perimeter,np.zeros(segments)].tolist())
    top.append(rim);bottom.append(rim)
    faces=[]
    for center,rows,sign in [(0,top,1),(1,bottom,-1)]:
        for j in range(segments):
            face=[center,rows[0][j],rows[0][(j+1)%segments]]
            faces.append(face if sign==1 else face[::-1])
        for inner,outer in zip(rows,rows[1:]):
            for j in range(segments):
                k=(j+1)%segments
                face=[inner[j],outer[j],outer[k],inner[k]]
                faces.append(face if sign==1 else face[::-1])
    return np.asarray(v),faces,np.asarray(rim)

def piping_mesh(perimeter,radius,*,sides=8):
    """Closed circular piping around an explicitly planar XY seam.
    Input perimeter is ordered CCW without repeated endpoint. Separate
    solid; intentionally overlaps the upholstery if placed on its rim."""
    p=np.asarray(perimeter,float)
    if p.ndim!=2 or p.shape[1]!=3 or len(p)<4 or not np.isfinite(p).all() or np.ptp(p[:,2])>1e-9 or not np.isfinite(radius) or radius<=0 or type(sides) is not int or sides<6:
        raise ValueError("Invalid piping seam")
    edge=np.roll(p,-1,axis=0)-p
    length=np.linalg.norm(edge,axis=1)
    if np.any(length<=1e-12) or radius>=length.min()/2:raise ValueError("Piping radius too large for seam sampling")
    t=edge/length[:,None];t=t+np.roll(t,1,axis=0)
    n=np.linalg.norm(t,axis=1)
    if np.any(n<=1e-12):raise ValueError("Reversing seam")
    t/=n[:,None];out=np.c_[t[:,1],-t[:,0],np.zeros(len(t))]
    theta=np.arange(sides)*2*np.pi/sides
    v=p[:,None,:]+radius*(out[:,None,:]*np.cos(theta)[None,:,None]+np.array([0,0,1])*np.sin(theta)[None,:,None])
    f=[]
    for i in range(len(p)):
        for j in range(sides):
            k=(i+1)%len(p);l=(j+1)%sides
            f.append([i*sides+j,k*sides+j,k*sides+l,i*sides+l])
    return v.reshape(-1,3),f
