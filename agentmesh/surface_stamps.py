"""Planar surface-space PBR stamps, for baked surface details.

Mesh-local metres; triangle arrays; UVs TOP-LEFT (glTF convention). Explicit
receiver faces, bounded footprint, conservative front-occluder test. No mesh,
UV, material count or geometry changes. Unique UV charts only. The caller
supplies all opaque blockers in the same coordinate system. No curved-surface
projection, post-bake UV relocation, or implicit surface-density increase.
"""
from dataclasses import dataclass
import numpy as np
from shapely.geometry import Polygon, box, MultiPoint
from shapely.ops import unary_union
from .host import uv_audit
from .uv_backends import chart_ids
from .chartmesh import raster_charts
from .atlas import srgb_decode,padding_map


def unit(x):
    x=np.asarray(x,dtype=float);n=np.linalg.norm(x,axis=-1,keepdims=True)
    if np.any(n<1e-12) or not np.isfinite(n).all():raise ValueError('Invalid direction')
    return x/n


def encode(x):return np.clip(np.rint(x*255),0,255).astype(np.uint8)
def srgb_encode(x):
    x=np.clip(x,0,1);return np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)

@dataclass(frozen=True)
class Stamp:
    id: str
    center: tuple
    u: tuple
    v: tuple
    half_extent_m: tuple
    faces: tuple
    evaluate: object
    plane_tol_m: float=2e-6
    support_polygons: tuple=()  # optional conservative union in local metres


def _support_region(s,ext):
    bounds=box(*(-ext),*ext)
    if not s.support_polygons:return bounds
    pieces=[]
    for points in s.support_polygons:
        a=np.asarray(points,float)
        if a.ndim!=2 or a.shape[1]!=2 or len(a)<3 or not np.isfinite(a).all():
            raise ValueError("Invalid declared stamp support")
        p=Polygon(a)
        if not p.is_valid or p.area<=0 or not bounds.buffer(1e-12).covers(p):
            raise ValueError("Declared stamp support must fit its bounding rectangle")
        pieces.append(p)
    return unary_union(pieces)

def disk_support(radius_m,segments=256):
    """Circumscribed polygon, conservatively enclosing a circular alpha support."""
    if not np.isfinite(radius_m) or radius_m<=0 or type(segments) is not int or segments<8 or segments%4:
        raise ValueError("Invalid disk support")
    a=(np.arange(segments)+.5)*(2*np.pi/segments)
    r=radius_m/np.cos(np.pi/segments)
    return (tuple(map(tuple,np.column_stack((np.cos(a),np.sin(a)))*r)),)

def _clip_front(tri,tol):
    # Clip triangle against z >= -tol, not merely its bounding-box depth.
    result=[]
    for a,b in zip(tri,np.roll(tri,-1,axis=0)):
        ina=a[2]>=-tol;inb=b[2]>=-tol
        if ina:result.append(a)
        if ina!=inb:result.append(a+(b-a)*((-tol-a[2])/(b[2]-a[2])))
    return np.asarray(result)


def _footprint(s,tri,extra):
    c=np.asarray(s.center,float);u=unit(s.u);v=unit(s.v);n=unit(np.cross(u,v));ext=np.asarray(s.half_extent_m,float)
    if c.shape!=(3,) or not np.isfinite(c).all() or u.shape!=(3,) or v.shape!=(3,) or abs(u@v)>1e-8 or ext.shape!=(2,) or np.any(ext<=0) or not np.isfinite(ext).all() or not 0<s.plane_tol_m<=.001:
        raise ValueError('Invalid stamp frame')
    if not s.faces or len(set(s.faces))!=len(s.faces) or any(type(i) is not int or i<0 or i>=len(tri) for i in s.faces):raise ValueError('Explicit unique receiver faces required')
    frame=np.stack((u,v,n),axis=1);q=(tri-c)@frame;face_ids=set(s.faces);bounds=_support_region(s,ext)
    polys=[]
    for i in sorted(face_ids):
        if np.max(np.abs(q[i,:,2]))>s.plane_tol_m:raise ValueError('Receiver is not planar in stamp frame')
        gn=unit(np.cross(tri[i,1]-tri[i,0],tri[i,2]-tri[i,0]))
        if gn@n<.999:raise ValueError('Receiver does not face stamp')
        poly=Polygon(q[i,:,:2]);polys.append(poly)
    surface=unary_union(polys)
    area=float(bounds.difference(surface).area)
    if area>max(1e-16,bounds.area*1e-8):raise ValueError('Stamp footprint extends beyond receiver')
    # Refuse blockers touching the footprint, including unrelated coplanar
    # surfaces; all depth in front is considered, regardless of face normal.
    for i,t in enumerate(q):
        if i in face_ids:continue
        front=_clip_front(t,s.plane_tol_m)
        if len(front) and MultiPoint(front[:,:2]).convex_hull.intersects(bounds):raise ValueError(f'Stamp blocked by mesh face {i}')
    for i,t in enumerate((extra-c)@frame):
        front=_clip_front(t,s.plane_tol_m)
        if len(front) and MultiPoint(front[:,:2]).convex_hull.intersects(bounds):raise ValueError(f'Stamp blocked by external face {i}')
    return frame,q,ext,area


def _samples(t,lo,hi,ox,oy):
    y,x=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]]
    pts=np.stack((x+ox,y+oy),axis=-1)
    b=(pts-t[0])@np.linalg.inv(t[1:]-t[0]);b=np.concatenate((1-b.sum(-1,keepdims=True),b),axis=-1)
    ok=(b>=-1e-10).all(-1)
    return y[ok],x[ok],b[ok]


def _field(sample,key,shape,lo=0,hi=1):
    a=np.broadcast_to(np.asarray(sample[key],float),shape)
    if not np.isfinite(a).all() or np.any((a<lo)|(a>hi)):raise ValueError('Invalid stamp field '+key)
    return a


def apply_stamps(positions,indices,uv,normals,tangents,maps,stamps,*,supersample=4,gutter=8,blockers=None):
    """Return copied RGB8 maps and report. Keys: albedo, normal, metallic_roughness;
    optional emissive (sRGB). Evaluator accepts Nx2 physical coordinates and
    returns alpha, optional linear albedo/roughness/metallic/emissive, and
    optional gradient (height slope per physical u,v metre). Flat ink never
    modifies normals. Relief adds tangent-space slopes to existing normal.
    Packed ORM red (AO) is never edited, including in padding.
    Each stamp is applied in supplied order; overlapping stamp supports are
    rejected at pixel level. Normal green sign follows supplied glTF tangents.
    """
    p=np.asarray(positions,float);i=np.asarray(indices);uv=np.asarray(uv,float);no=np.asarray(normals,float);ta=np.asarray(tangents,float)
    if i.ndim!=2 or i.shape[1]!=3 or i.dtype.kind not in 'iu' or np.any(i<0) or np.any(i>=len(p)) or p.shape!=(len(p),3) or uv.shape!=(len(p),2) or no.shape!=p.shape or ta.shape!=(len(p),4) or not all(np.isfinite(a).all() for a in (p,uv,no,ta)) or not np.all(np.isin(ta[:,3],[-1,1])):raise ValueError('Invalid mesh attributes')
    if set(maps)-{'albedo','normal','metallic_roughness','emissive'} or not {'albedo','normal','metallic_roughness'}<=set(maps):raise ValueError('Unexpected map set')
    out={k:np.asarray(a).copy() for k,a in maps.items()};h,w=out['albedo'].shape[:2]
    if any(a.shape!=(h,w,3) or a.dtype!=np.uint8 for a in out.values()):raise ValueError('Expected equal-sized RGB8 maps')
    if type(supersample) is not int or not 1<=supersample<=16 or type(gutter) is not int or gutter<0:raise ValueError('Invalid raster settings')
    tri=p[i];uvtri=uv[i];report=uv_audit(uvtri.tolist())
    if any(report[k] for k in ('overlap_pairs','outside','degenerate')):raise ValueError('Unique non-overlapping UVs required')
    # Recover physical vertex IDs from exact positions (UV and tangent splits
    # in GLB are expected). No tolerance welding of nearby components.
    _,weld=np.unique(p,axis=0,return_inverse=True);chart=chart_ids(weld[i],uvtri)
    blender_uv=uvtri.copy();blender_uv[...,1]=1-blender_uv[...,1]
    owner=raster_charts(blender_uv,chart,w,h)
    extra=np.zeros((0,3,3)) if blockers is None else np.asarray(blockers,float)
    if extra.ndim!=3 or extra.shape[1:]!=(3,3) or not np.isfinite(extra).all():raise ValueError('Invalid blocker triangles')
    touched=np.zeros((h,w),bool);reports=[];changed_by_channel={k:np.zeros((h,w),bool) for k in out}
    orm_changed=np.zeros((h,w,2),bool)
    for s in stamps:
        if any(r['id']==s.id for r in reports):raise ValueError('Duplicate stamp ID')
        frame,q,ext,missing=_footprint(s,tri,extra)
        support=_support_region(s,ext) if s.support_polygons else None
        if support is not None:
            from shapely import contains_xy
            support=support.buffer(1e-12)
        # Restrict each triangle raster to UV bounding box of the clipped
        # physical footprint (avoids scanning a whole atlas for each screw).
        candidates=[]
        for f in sorted(s.faces):
            local=q[f,:,:2];piece=Polygon(local).intersection(box(*(-ext),*ext))
            if piece.is_empty or piece.area<=0:continue
            a=np.array(piece.exterior.coords);b=(a-local[0])@np.linalg.inv(local[1:]-local[0]);pix=(uvtri[f,0]+b@(uvtri[f,1:]-uvtri[f,0]))*[w,h]
            lo=np.maximum(0,np.floor(pix.min(0)).astype(int));hi=np.minimum([w,h],np.ceil(pix.max(0)).astype(int))
            if np.all(hi>lo):candidates.append((f,lo,hi))
        acc={};alpha={};geom_mask=np.zeros((h,w),bool)
        # Per-field alpha allows flat art to leave unrelated PBR channels exact.
        for oy in (np.arange(supersample)+.5)/supersample:
            for ox in (np.arange(supersample)+.5)/supersample:
                seen=np.zeros((h,w),bool)
                for f,lo,hi in candidates:
                    y,x,b=_samples(uvtri[f]*[w,h],lo,hi,ox,oy)
                    local=b@q[f,:,:2];ok=(np.abs(local)<=ext+1e-12).all(1)&(owner[y,x]==chart[f])&~seen[y,x]
                    y,x,b,local=y[ok],x[ok],b[ok],local[ok]
                    if not len(y):continue
                    seen[y,x]=True
                    sm=s.evaluate(local)
                    if set(sm)-{'alpha','albedo','roughness','metallic','emissive','gradient'} or 'alpha' not in sm:raise ValueError('Unknown stamp field')
                    a=_field(sm,'alpha',(len(y),));hit=a>0
                    if support is not None and np.any(hit & ~contains_xy(support,local[:,0],local[:,1])):
                        raise ValueError('Evaluator exceeds declared stamp support')
                    geom_mask[y[hit],x[hit]]=True
                    for key in sorted(set(sm)-{'alpha'}):
                        if key=='emissive' and key not in out:raise ValueError('No emissive map')
                        dim=3 if key in ('albedo','emissive') else 2 if key=='gradient' else 1
                        val=_field(sm,key,(len(y),dim) if dim>1 else (len(y),),-100 if key=='gradient' else 0,100 if key=='gradient' else 1).reshape(len(y),dim)
                        if key=='gradient':
                            n=unit(b@no[i[f]]);t=b@ta[i[f],:3];t=unit(t-n*(t*n).sum(1,keepdims=True));sign=b@ta[i[f],3]
                            if np.any(abs(sign)<.999):raise ValueError('Mixed tangent handedness inside face')
                            bt=np.cross(n,t)*np.sign(sign[:,None]);slope=-val@frame[:,:2].T
                            val=np.column_stack(((slope*t).sum(1),(slope*bt).sum(1)))
                        if key not in acc:acc[key]=np.zeros((h,w,dim));alpha[key]=np.zeros((h,w))
                        acc[key][y,x]+=a[:,None]*val;alpha[key][y,x]+=a
        if not geom_mask.any():raise ValueError('Stamp has no covered texel samples; increase local density')
        if np.any(touched&geom_mask):raise ValueError('Overlapping stamp samples require an explicit combined evaluator')
        if not acc:raise ValueError('Stamp has no PBR fields')
        touched|=geom_mask
        record={'id':s.id,'covered_pixels':int(geom_mask.sum()),'footprint_missing_area_m2':missing,'channel_changes':{}}
        for key,a in alpha.items():
            m=a>0;a=a[m]/supersample**2;val=acc[key][m]/supersample**2
            dst='normal' if key=='gradient' else 'metallic_roughness' if key in ('roughness','metallic') else key
            if key=='gradient':
                # Integrate the height-gradient contribution in existing tangent
                # space; retain the baked baseline slope (rather than overwriting).
                old=unit(out[dst][m]/127.5-1)
                if np.any(old[:,2]<=1e-4):raise ValueError('Cannot compose slope with back-facing baked normal')
                slope=old[:,:2]/old[:,2:]+val
                new=encode((unit(np.column_stack((slope,np.ones(len(slope)))))+1)/2)
            elif key in ('roughness','metallic'):
                j=1 if key=='roughness' else 2;old=out[dst][m,j]
                new=encode(old/255*(1-a)+val[:,0]);different=new!=old
                out[dst][m,j]=new;ys,xs=np.where(m);changed_by_channel[dst][ys[different],xs[different]]=True
                orm_changed[ys[different],xs[different],j-1]=True
                record['channel_changes'][key]=int(different.sum());continue
            else:
                old=out[dst][m];new=encode(srgb_encode(srgb_decode(old/255)*(1-a[:,None])+val))
            different=np.any(new!=out[dst][m],axis=1);out[dst][m]=new;ys,xs=np.where(m);changed_by_channel[dst][ys[different],xs[different]]=True
            record['channel_changes'][key]=int(different.sum())
        reports.append(record)
    # Update only gutter texels whose nearest chart-owned texel actually changed.
    # Existing padding and unrelated channel bytes stay intact everywhere else.
    _,sy,sx=padding_map(owner,owner>0,gutter)
    pad_counts={}
    for key,a in out.items():
        fill=(owner==0)&changed_by_channel[key][sy,sx]
        if key=='metallic_roughness':
            # ORM channels are independent scalar fields. A roughness stamp
            # must not repad metallic or the original AO, and vice versa.
            for j in (1,2):
                selected=(owner==0)&orm_changed[sy,sx,j-1]
                a[selected,j]=a[sy[selected],sx[selected],j]
        else:
            a[fill]=a[sy[fill],sx[fill]]
        pad_counts[key]=int(fill.sum())
    return out,dict(stamps=reports,changed_interior_by_map={k:int(m.sum()) for k,m in changed_by_channel.items()},updated_gutter_by_map=pad_counts,chart_count=int(len(np.unique(chart))),supersample=supersample,gutter=gutter)


def ink_rectangle(width_m,height_m,color,*,roughness=None,metallic=None,emissive=None):
    """Analytic printed rectangle, including thin-wide rules. No normal relief."""
    if min(width_m,height_m)<=0 or not np.isfinite([width_m,height_m]).all():raise ValueError('Invalid print size')
    def evaluate(xy):
        a=(np.abs(xy)<=np.array([width_m,height_m])/2).all(1).astype(float)
        r={'alpha':a,'albedo':np.asarray(color)}
        for k,v in [('roughness',roughness),('metallic',metallic),('emissive',emissive)]:
            if v is not None:r[k]=v
        return r
    return evaluate


def rgba_art(rgba,extent_m):
    """Supplied raster artwork (straight-alpha sRGB RGBA8), sampled in metres.
    Premultiply in linear light before filtering; no font embedding or invention.
    Local +v is up. Caller owns rasterization of SVG/text and its license.
    """
    from scipy.ndimage import map_coordinates
    a=np.asarray(rgba);ext=np.asarray(extent_m,float)
    if a.ndim!=3 or a.shape[-1]!=4 or a.dtype!=np.uint8 or ext.shape!=(2,) or not np.isfinite(ext).all() or np.any(ext<=0):raise ValueError('Expected RGBA8 and positive extent')
    alpha=a[...,3]/255.;rgb=srgb_decode(a[...,:3]/255.)*alpha[...,None]
    def evaluate(xy):
        st=xy/ext+.5;pos=np.stack(((1-st[:,1])*a.shape[0]-.5,st[:,0]*a.shape[1]-.5))
        def sample(x):return map_coordinates(x,pos,order=1,mode='grid-constant',cval=0)
        A=sample(alpha);C=np.column_stack([sample(rgb[...,j]) for j in range(3)])
        return {'alpha':np.clip(A,0,1),'albedo':np.clip(np.divide(C,A[:,None],out=np.zeros_like(C),where=A[:,None]>1e-12),0,1)}
    return evaluate


def screw(radius_m,angle=0):
    """Analytic screw stamp (not measured hardware).
    Based on furniture/audio/stamp_speaker.py at 75c3c89f711d82ce5cd583586363b0ef855e888e.
    """
    r=float(radius_m)
    if not np.isfinite([r,angle]).all() or r<=0:raise ValueError('Invalid screw')
    def smooth(a,b,x):
        t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
    def fields(xy):
        x,y=(xy/r).T;u=x*np.cos(angle)+y*np.sin(angle);v=-x*np.sin(angle)+y*np.cos(angle);rho=np.hypot(x,y)
        outer=1-smooth(.91,1.04,rho);face=1-smooth(.71,.91,rho);groove=(1-smooth(.10,.24,abs(v)))*(1-smooth(.68,.84,abs(u)))
        return outer,(.045+.21*face)*(1-.82*groove),r*(.09*face-.08*groove*face),.44-.12*face+.2*groove,.78*face
    def evaluate(xy):
        a,c,h,rr,mm=fields(xy);e=r*.0001
        grad=np.column_stack([(fields(xy+np.eye(2)[j]*e)[2]-fields(xy-np.eye(2)[j]*e)[2])/(2*e) for j in range(2)])
        return {'alpha':a,'albedo':c[:,None]*np.array([1,.98,.94]),'roughness':rr,'metallic':mm,'gradient':grad}
    return evaluate
