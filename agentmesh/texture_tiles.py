"""Deterministic periodic PBR texture synthesis, host NumPy/Pillow.

Patterns evaluated on a toroidal pixel-center grid. All color inputs are
linear RGB; height and tile periods metres. Output normal is tangent-space
+Y (glTF convention), based on wrapped height derivatives. No lighting,
AO or shadows baked into base color. Artistic, not measured material data.
"""
import json,math,hashlib
from pathlib import Path
import numpy as np
from PIL import Image

def _scalar(x,name,lo=0.,hi=1.):
    x=float(x)
    if not math.isfinite(x) or not lo<=x<=hi:raise ValueError("Invalid "+name)
    return x

def _rgb(x):
    a=np.asarray(x,float)
    if a.shape!=(3,) or not np.isfinite(a).all() or np.any(a<0) or np.any(a>1):raise ValueError("Expected linear RGB")
    return a

def _counts(x,w,h):
    if len(x)!=2 or any(type(i) is not int or i<1 for i in x) or x[0]>w//4 or x[1]>h//4:raise ValueError("Pattern cells must be integer, at least four samples per cell")
    return x

def _noise(x,y,nx,ny,seed):
    rng=np.random.default_rng(seed);grid=rng.random((ny,nx))
    a=x*nx;b=y*ny;i=np.floor(a).astype(int);j=np.floor(b).astype(int)
    s=a-i;t=b-j;s=s*s*(3-2*s);t=t*t*(3-2*t)
    return (1-t)*((1-s)*grid[j%ny,i%nx]+s*grid[j%ny,(i+1)%nx])+t*((1-s)*grid[(j+1)%ny,i%nx]+s*grid[(j+1)%ny,(i+1)%nx])

def mask(spec,x,y,w,h):
    kind=spec["kind"];nx,ny=_counts(spec.get("cells",[8,8]),w,h);seed=spec.get("seed",0)
    if type(seed) is not int or seed<0:raise ValueError("Invalid seed")
    if kind=="noise":a=_noise(x,y,nx,ny,seed)
    elif kind=="grain":
        # Periodic directional grain with lower-frequency phase variation.
        warp=_noise(x,y,max(1,nx//4),max(1,ny//4),seed)
        a=.5+.5*np.cos(2*np.pi*(y*ny+_scalar(spec.get("warp",.5),"warp",0,4)*warp))
        a=.7*a+.3*_noise(x,y,nx,ny,seed+1)
    elif kind=="weave":
        # Smooth alternating crossing yarn relief. Even counts ensure
        # parity repeats seamlessly at both tile boundaries.
        if nx%2 or ny%2:raise ValueError("Weave counts must be even")
        u=x*nx;v=y*ny;parity=(np.floor(u).astype(int)+np.floor(v).astype(int))%2
        a=np.where(parity==0,np.sin(np.pi*(u%1))**2,np.sin(np.pi*(v%1))**2)
        # Blend at cell edges rather than discontinuous parity transitions.
        e=np.minimum(np.sin(np.pi*(u%1))**2,np.sin(np.pi*(v%1))**2)
        a=.55*e+.45*a*e
    elif kind=="brick":
        if ny%2:raise ValueError("Brick row count must be even")
        v=y*ny;u=x*nx+.5*(np.floor(v).astype(int)%2)
        d=np.minimum(np.minimum(u%1,1-u%1),np.minimum(v%1,1-v%1))
        mortar=_scalar(spec.get("mortar",.07),"mortar",.001,.45)
        a=np.clip((d-mortar*.5)/mortar,0,1);a=a*a*(3-2*a)
    else:raise ValueError("Unknown texture mask")
    return a

def generate(spec):
    w,h=spec.get("size",[512,512])
    if any(type(n) is not int or n<16 or n>2048 or n&(n-1) for n in (w,h)):raise ValueError("Texture size must be power of two, 16..2048")
    period=np.asarray(spec["period_m"],float)
    if period.shape!=(2,) or not np.isfinite(period).all() or np.any(period<=0):raise ValueError("Invalid physical period")
    x,y=np.meshgrid((np.arange(w)+.5)/w,1-(np.arange(h)+.5)/h)
    base=spec["base"];color=np.broadcast_to(_rgb(base["color"]),(h,w,3)).copy()
    rough=np.full((h,w),_scalar(base.get("roughness",.5),"roughness"))
    metal=np.full((h,w),_scalar(base.get("metallic",0.),"metallic"))
    height=np.zeros((h,w))
    for layer in spec.get("layers",[]):
        m=mask(layer["mask"],x,y,w,h)
        lo,hi=layer.get("range",[0,1])
        if not math.isfinite(lo+hi) or not 0<=lo<hi<=1:raise ValueError("Invalid mask range")
        m=np.clip((m-lo)/(hi-lo),0,1)*_scalar(layer.get("opacity",1.),"opacity")
        if "color" in layer:color=color*(1-m[:,:,None])+_rgb(layer["color"])*m[:,:,None]
        if "roughness" in layer:rough=rough*(1-m)+_scalar(layer["roughness"],"roughness")*m
        if "metallic" in layer:metal=metal*(1-m)+_scalar(layer["metallic"],"metallic")*m
        if "height_m" in layer:
            d=float(layer["height_m"])
            if not math.isfinite(d) or abs(d)>min(period)/2:raise ValueError("Invalid relief height")
            height+=d*m
    dx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))/(2*period[0]/w)
    # Image rows run opposite to UV V; +Y normal convention.
    dy=(np.roll(height,1,axis=0)-np.roll(height,-1,axis=0))/(2*period[1]/h)
    normal=np.stack([-dx,-dy,np.ones_like(dx)],axis=-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    srgb=np.where(color<=.0031308,12.92*color,1.055*color**(1/2.4)-.055)
    byte=lambda a:np.rint(np.clip(a,0,1)*255).astype(np.uint8)
    r,m=byte(rough),byte(metal)
    maps={"albedo":byte(srgb),"roughness":r,"metallic":m,"normal":byte(normal*.5+.5),
        "metallic_roughness":np.stack([np.full_like(r,255),r,m],axis=-1)}
    # Height stored as normalized 16-bit plus explicit physical min/max.
    low,high=float(height.min()),float(height.max())
    maps["height"]=np.rint((height-low)/max(high-low,1e-30)*65535).astype(np.uint16)
    report=dict(width=w,height=h,period_m=period.tolist(),height_range_m=[low,high],
        normal_convention="tangent +Y, RGB; periodic central differences",color_space="albedo sRGB; all other channels linear",
        max_slope=float(np.sqrt(dx*dx+dy*dy).max()),layers=len(spec.get("layers",[])),
        periodic_domain=True,physically_measured=False)
    return maps,report

def export(spec,out):
    out=Path(out)
    maps,report=generate(spec)
    out.mkdir(parents=True,exist_ok=False)
    report["sha256"]={}
    for k,a in maps.items():
        p=out/(k+".png");Image.fromarray(a).save(p)
        report["sha256"][k]=hashlib.sha256(p.read_bytes()).hexdigest()
    (out/"texture.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    return report
