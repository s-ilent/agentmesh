"""Metric horizontal trim bands for shared tiling materials (not unique UV bake).

U repeats across full texture width; V stays inside a named padded band.
All source images have the same width, no implicit resampling.
"""
import numpy as np

def layout(width,height,bands,*,gutter=8):
    if any(type(n) is not int or n<=0 for n in (width,height)) or type(gutter) is not int or gutter<1:raise ValueError("Invalid trim dimensions")
    if width&(width-1) or height&(height-1):raise ValueError("Use power-of-two trim textures")
    records={};y=0
    for b in bands:
        key=b["id"];h=b["height_px"];period=b["repeat_m"];physical=b["height_m"]
        if key in records or type(h) is not int or h<2 or not np.isfinite(period+physical) or min(period,physical)<=0:raise ValueError("Invalid trim band")
        lo=y+gutter;hi=lo+h
        if hi+gutter>height:raise ValueError("Trim bands exceed texture height")
        records[key]=dict(id=key,rows=[lo,hi],repeat_m=period,height_m=physical,
            v_min=(height-hi+.5)/height,v_max=(height-lo-.5)/height,
            padding_px=gutter)
        y=hi+gutter
    if not records:raise ValueError("No trim bands")
    return dict(width=width,height=height,bands=records,used_rows=y,gutter=gutter,uv_convention="bottom_left")

def compose(spec,images):
    """Images: band ID -> channel -> uint8 HxWxC. Output channels all
    required and explicit; scalar maps may be HxW. Fill gaps by edge rows.
    U edge continuity is the author's responsibility."""
    if set(images)!=set(spec["bands"]):raise ValueError("Missing band images")
    names=set(next(iter(images.values())))
    if not names:raise ValueError("No channels")
    out={}
    for channel in sorted(names):
        sample=np.asarray(next(iter(images.values()))[channel])
        if sample.dtype!=np.uint8 or sample.ndim not in (2,3):raise ValueError("Expected byte images")
        a=np.zeros((spec["height"],spec["width"])+sample.shape[2:],np.uint8)
        for key,b in spec["bands"].items():
            if set(images[key])!=names:raise ValueError("Channel sets differ")
            x=np.asarray(images[key][channel]);lo,hi=b["rows"];g=b["padding_px"]
            if x.dtype!=np.uint8 or x.shape!=(hi-lo,spec["width"])+sample.shape[2:]:raise ValueError("Wrong band image size")
            a[lo:hi]=x;a[lo-g:lo]=x[:1];a[hi:hi+g]=x[-1:]
        a[spec["used_rows"]:]=a[spec["used_rows"]-1]
        out[channel]=a
    return out

def planar_uv(points,band,origin,u,v,*,plane_tol_m=1e-6,phase=0.):
    """Map a declared physical plane. U may be outside [0,1] intentionally.
    V must stay within the trim band's physical height. Return bottom-left UV."""
    p=np.asarray(points,float);o=np.asarray(origin,float);u=np.asarray(u,float);v=np.asarray(v,float)
    if p.shape[-1]!=3 or any(a.shape!=(3,) for a in (o,u,v)) or not all(np.isfinite(a).all() for a in (p,o,u,v)) or not np.isfinite(plane_tol_m+phase) or plane_tol_m<=0:raise ValueError("Invalid trim frame")
    frame=np.stack([u,v,np.cross(u,v)],axis=1)
    if not np.allclose(frame.T@frame,np.eye(3),atol=1e-8,rtol=0):raise ValueError("Expected orthonormal trim frame")
    q=(p-o)@frame
    if np.max(abs(q[...,2]))>plane_tol_m:raise ValueError("Nonplanar trim receiver")
    h=q[...,1]/band["height_m"]
    if np.min(h)<-1e-7 or np.max(h)>1+1e-7:raise ValueError("Trim receiver exceeds band height")
    return np.stack([q[...,0]/band["repeat_m"]+phase,band["v_min"]+np.clip(h,0,1)*(band["v_max"]-band["v_min"])],axis=-1)

def pack_metallic_roughness(roughness,metallic):
    """glTF packing: R unused/white, G roughness, B metallic."""
    def scalar(x):
        a=np.asarray(x)
        if a.dtype!=np.uint8:raise ValueError("Expected byte scalar map")
        if a.ndim==2:return a
        if a.ndim==3 and a.shape[2]==1:return a[...,0]
        if a.ndim==3 and a.shape[2] in (3,4) and np.array_equal(a[...,0],a[...,1]) and np.array_equal(a[...,0],a[...,2]):return a[...,0]
        raise ValueError("Expected grayscale scalar map")
    r,m=scalar(roughness),scalar(metallic)
    if r.shape!=m.shape:raise ValueError("Scalar map sizes differ")
    return np.stack([np.full_like(r,255),r,m],axis=-1)
