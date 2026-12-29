
"""Diagnostic CPU rasterizer (albedo + vertex colours, no PBR or wind)."""
import math
import numpy as np
from PIL import Image, ImageDraw
from numba import njit
from plant_mesh import metrics

@njit(cache=True)
def raster(P,N,U,C,F,tex,base,cut,im,zbuf):
    H,W=im.shape[:2];th,tw=tex.shape[:2]
    for ids in F:
        i,j,k=ids;a,b,c=P[i],P[j],P[k]
        x0=max(0,int(math.floor(min(a[0],b[0],c[0]))));x1=min(W-1,int(math.ceil(max(a[0],b[0],c[0]))))
        y0=max(0,int(math.floor(min(a[1],b[1],c[1]))));y1=min(H-1,int(math.ceil(max(a[1],b[1],c[1]))))
        den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(den)<1e-7:continue
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                u=((b[1]-c[1])*(x+.5-c[0])+(c[0]-b[0])*(y+.5-c[1]))/den
                v=((c[1]-a[1])*(x+.5-c[0])+(a[0]-c[0])*(y+.5-c[1]))/den;w=1-u-v
                if min(u,v,w)<0:continue
                z=u*a[2]+v*b[2]+w*c[2]
                if z<=zbuf[y,x]:continue
                tx=int(((u*U[i,0]+v*U[j,0]+w*U[k,0])%1)*tw);ty=int(((u*U[i,1]+v*U[j,1]+w*U[k,1])%1)*th)
                if tex[ty,tx,3]<cut*255:continue
                nx=u*N[i,0]+v*N[j,0]+w*N[k,0];ny=u*N[i,1]+v*N[j,1]+w*N[k,1];nz=u*N[i,2]+v*N[j,2]+w*N[k,2]
                length=max(1e-6,math.sqrt(nx*nx+ny*ny+nz*nz))
                light=.53+.47*abs((.38*nx+.83*ny+.4*nz)/length)
                for ch in range(3):
                    vc=max(0,u*C[i,ch]+v*C[j,ch]+w*C[k,ch])
                    # vertex colours and base factor are linear, albedo is sRGB
                    im[y,x,ch]=min(255,int(tex[ty,tx,ch]*(max(0,base[ch]*vc*light)**(1/2.2))))
                zbuf[y,x]=z

def render(parts,az=35,el=12,size=420,frame=None):
    m=metrics(parts);lo=np.array(m['bounds']['min']);hi=np.array(m['bounds']['max'])
    center=(lo+hi)/2;extent=max(hi-lo)
    if frame is not None:center,extent=frame
    a,e=np.radians([az,el]);forward=np.array([np.sin(a)*np.cos(e),np.sin(e),np.cos(a)*np.cos(e)])
    right=np.cross([0,1,0],forward);right/=np.linalg.norm(right);up=np.cross(forward,right)
    basis=np.stack([right,up,forward],axis=1)
    im=np.full((size,size,3),[39,45,53],dtype=np.uint8);z=np.full((size,size),-1e20,np.float32)
    scale=size*.81/max(extent,1e-6)
    for p in parts:
        P=(p['position']-center)@basis;P[:,0]=size/2+P[:,0]*scale;P[:,1]=size/2-P[:,1]*scale
        t=p['textures'].get('albedo',np.full((1,1,4),255,np.uint8))
        base=np.array([1,1,1] if 'albedo' in p['textures'] else p['baseColor'][:3],np.float32)
        C=p['color'] if p['color'] is not None else np.ones_like(p['position'])
        raster(P,p['normal']@basis,p['uv'],C,p['index'],t,base,p['alpha'] or .4,im,z)
    return Image.fromarray(im)
def sheet(rows,path,size=420,angles=(0,45,90,135),world_frame=False):
    # shared scale for all candidates, centered at each plant's bounds midpoint
    ext=max(max(metrics(parts)['dimensions_xyz']) for _,parts in rows)
    if world_frame:
        bounds=[metrics(parts)['bounds'] for _,parts in rows];lo=np.min([b['min'] for b in bounds],axis=0);hi=np.max([b['max'] for b in bounds],axis=0);world_ctr=(lo+hi)/2;ext=max(hi-lo)
    out=Image.new('RGB',(size*len(angles),(size+35)*len(rows)),(28,33,40));d=ImageDraw.Draw(out)
    for i,(label,parts) in enumerate(rows):
        m=metrics(parts);ctr=(np.array(m['bounds']['min'])+m['bounds']['max'])/2
        if world_frame:ctr=world_ctr
        for j,a in enumerate(angles):
            out.paste(render(parts,a,12,size,(ctr,ext)),(j*size,i*(size+35)))
            d.text((j*size+8,i*(size+35)+size+8),f'{label} | {a} deg',(230,235,240))
    out.save(path)
