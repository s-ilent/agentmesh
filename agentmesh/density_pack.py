"""Per-chart fixed-density shape packing with uvunwrap 0.3.0.

Use a separate packing-only Mesh.scale for each authored chart. Source mesh
coordinates and topology are never edited. Output must be rebaked. Scale is
computed from authored UV area; validate the actual triangle metric after
float32 readback. Fixed density may require multiple pages: reject those.
"""
import numpy as np
from importlib.metadata import version
from .uv_backends import split_uv,chart_ids
from .host import uv_audit
from .uvquality import quality


def _metric(uv,p,size):
    e=p[:,1]-p[:,0];d=p[:,2]-p[:,0];length=np.linalg.norm(e,axis=1)
    if np.any(length<=0):raise ValueError('Degenerate physical edge')
    across=np.linalg.norm(np.cross(e,d),axis=1)/length
    if np.any(across<=0):raise ValueError('Degenerate physical face')
    b=np.zeros((len(p),2,2));b[:,0,0]=length;b[:,0,1]=np.sum(e*d,axis=1)/length;b[:,1,1]=across
    return np.linalg.svd(size*np.stack((uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]),axis=-1)@np.linalg.inv(b),compute_uv=False)


def pack(p,v,u,ids,scales,*,size=512,padding=8,min_density=None,block_align=False,outline_proxies=False,proxy_envelope_px=0.):
    import uvunwrap
    if version('uvunwrap')!='0.3.0':raise ValueError('Require pinned uvunwrap 0.3.0')
    p,v,u,ids=map(np.asarray,(p,v,u,ids))
    if p.ndim!=2 or p.shape[1]!=3 or v.shape!=(len(ids),3) or u.shape!=(len(ids),3,2) or v.dtype.kind not in 'iu' or ids.dtype.kind not in 'iu' or np.any(ids<=0) or np.any(v<0) or np.any(v>=len(p)) or not np.isfinite(p).all() or not np.isfinite(u).all():raise ValueError('Invalid source arrays')
    if type(size) is not int or size<16 or size&(size-1) or type(padding) is not int or not 0<=padding<size//2:raise ValueError('Invalid atlas settings')
    keys=set(map(int,ids));min_density={} if min_density is None else min_density
    if keys!=set(scales) or not set(min_density)<=keys or any(not np.isfinite(s) or s<=0 for s in [*scales.values(),*min_density.values()]):raise ValueError('Explicit positive chart scales required')
    def partition(a,b):return len(np.unique(a))==len(np.unique(b)) and all(len(np.unique(b[a==k]))==1 for k in np.unique(a)) and all(len(np.unique(a[b==k]))==1 for k in np.unique(b))
    if not partition(ids,chart_ids(v,u)):raise ValueError('Invalid chart partition')
    if any(uv_audit(u.tolist())[k] for k in ('overlap_pairs','outside','degenerate')):raise ValueError('Invalid source UVs')
    if isinstance(outline_proxies,bool):proxy_keys=keys if outline_proxies else set()
    else:
        proxy_keys=set(outline_proxies)
        if not proxy_keys<=keys:raise ValueError("Unknown proxy chart")
    if not np.isfinite(proxy_envelope_px) or not 0<=proxy_envelope_px<=.05:raise ValueError("Invalid proxy envelope")
    meshes=[];pieces=[];proxy_report={}
    if proxy_keys:
        from .packing_proxy import outline_proxy,restore
    for k in sorted(keys):
        sel=np.flatnonzero(ids==k);xref,uv,ix=split_uv(v[sel],u[sel],ids[sel]);pp=p[xref];tri=pp[ix];t=uv[ix]
        area_uv=np.abs(np.linalg.det(t[:,1:]-t[:,:1])).sum()/2
        area_p=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1).sum()/2
        if min(area_uv,area_p)<=0:raise ValueError('Invalid chart area')
        scale=float(np.sqrt(area_uv/area_p)*size*scales[k])
        if k in proxy_keys:
            proxy,ix,origin,meta=outline_proxy(u[sel],envelope_uv=proxy_envelope_px/size/scales[k])
            planar=np.column_stack((proxy,np.zeros(len(proxy))))
            meshes.append(uvunwrap.Mesh(planar,ix,existing_uvs=proxy,scale=float(size*scales[k])))
            pieces.append((k,sel,ix,proxy,origin))
            proxy_report[k]=meta
        else:
            meshes.append(uvunwrap.Mesh(pp-pp.mean(0),ix,existing_uvs=uv,scale=scale))
            pieces.append((k,sel,ix,None,None))
    atlas=uvunwrap.generate(meshes,page_size=size,texels_per_unit=1,padding=padding,packing='shape',block_align=block_align)
    if atlas.page_count!=1:raise ValueError('Fixed-density pack requires multiple pages: '+str(atlas.page_count))
    if atlas.width!=size or atlas.height!=size:raise ValueError('Unexpected page extent')
    out=np.full(u.shape,np.nan)
    for (k,sel,ix,proxy,origin),o in zip(pieces,atlas.meshes):
        oi=np.asarray(o.indices).reshape(-1,3)
        if not np.array_equal(np.asarray(o.xref)[oi],ix) or not np.all(np.asarray(o.page)[oi]==0):raise ValueError('Corner correspondence changed')
        corners=np.asarray(o.corner_uvs).reshape(-1,3,2)
        if k in proxy_keys:
            if len(np.unique(np.asarray(o.chart)[oi]))!=1:raise ValueError('Backend changed proxy chart partition: '+str(k))
            out[sel],meta=restore(u[sel],proxy,ix,origin,corners,scales[k],size)
            proxy_report[k].update(meta)
        else:out[sel]=corners
    out=out.astype(np.float32).astype(float);new_ids=chart_ids(v,out)
    if not partition(ids,new_ids):raise ValueError('Chart partition changed')
    audit=uv_audit(out.tolist());q=quality(out,new_ids,v,p,size)
    if any(audit[k] for k in ('overlap_pairs','outside','degenerate')) or q['absent']:raise ValueError('Packed UV validation failed')
    before=_metric(u,p[v],size);after=_metric(out,p[v],size);rows={}
    for k in sorted(keys):
        s=ids==k;target=before[s]*scales[k];actual=after[s]
        error=float(np.max(np.abs(actual/target-1)))
        if error>2e-3:raise ValueError('Chart metric changed: '+str(k))
        minimum=float(actual.min())
        if k in min_density and minimum+1e-6<min_density[k]:raise ValueError('Protected density lost: '+str(k))
        # Verify one chart-wide similarity transform, not just per-triangle
        # singular values (which alone could miss local folds).
        x=u[s].reshape(-1,2);y=out[s].reshape(-1,2);design=np.column_stack((x,np.ones(len(x))))
        fit=np.linalg.lstsq(design,y,rcond=None)[0]
        residual=float(np.max(np.linalg.norm(design@fit-y,axis=1))*size)
        sv=np.linalg.svd(fit[:2],compute_uv=False)
        if residual>0.002 or np.max(abs(sv/scales[k]-1))>2e-3:raise ValueError('Chart similarity changed: '+str(k))
        rows[k]={'scale':float(scales[k]),'min_px_m':minimum,'max_relative_metric_error':error,'required_min_px_m':min_density.get(k),'similarity_residual_px':residual,'reflected':bool(np.linalg.det(fit[:2])<0)}
    return out,new_ids,dict(backend='uvunwrap 0.3.0',mode='fixed density per chart',size=size,padding_requested=padding,block_align=block_align,quality=q,continuous=audit,charts=rows,requires_rebake=True,outline_proxies=sorted(proxy_keys),proxy_report=proxy_report)
