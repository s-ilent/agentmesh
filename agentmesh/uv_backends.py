"""Optional pre-bake UV engines; caller must rebake, audit and review.
No post-bake use, topology changes, or automatic application.
"""
import subprocess
import numpy as np

def split_uv(v,uv,ids):
    keys={};xref=[];coords=[];ix=[]
    for f,t in enumerate(v):
        for j,k in enumerate(t):
            key=(int(ids[f]),int(k),*uv[f,j])
            if key not in keys:
                keys[key]=len(xref);xref.append(k);coords.append(uv[f,j])
            ix.append(keys[key])
    return np.asarray(xref),np.asarray(coords),np.asarray(ix,np.int32).reshape(-1,3)

def chart_ids(v,u):
    parent=list(range(len(v)));edges={}
    def root(x):
        while parent[x]!=x:x=parent[x]
        return x
    for f,face in enumerate(v):
        for i,j in [(0,1),(1,2),(2,0)]:
            a,b=(int(face[i]),*u[f,i]),(int(face[j]),*u[f,j]);key=tuple(sorted((a,b)))
            if key in edges:
                x,y=root(f),root(edges[key]);parent[max(x,y)]=min(x,y)
            else:edges[key]=f
    roots=[root(f) for f in range(len(v))];mp={k:i+1 for i,k in enumerate(sorted(set(roots)))}
    return np.array([mp[k] for k in roots],np.int32)

def xatlas(exe,p,v,u,ids,size,pad,pack):
    if pack:_,p,v=split_uv(v,u,ids)
    txt=f'{len(p)} {len(v)}\n'+'\n'.join(' '.join(map(str,row)) for row in p)+'\n'+' '.join(map(str,v.ravel()))+'\n'+' '.join(map(str,ids))+'\n'
    q=subprocess.run([exe,'pack' if pack else 'unwrap',str(size),str(pad)],input=txt,text=True,capture_output=True,timeout=30,check=True)
    header,*rows=q.stdout.splitlines();w,h,n=map(int,header.split());a=np.array([list(map(float,line.split())) for line in rows]);assert a.shape==(v.size,3)
    # Isotropic normalization of the entire packed extent, not per-axis stretch.
    return a[:,:2].reshape(-1,3,2)/max(w,h),dict(native_extent=[w,h],reported_charts=n)

def rust(p,v,u,ids,size,pad,pack,mode,block=False,seams=False):
    import uvunwrap
    kw={}
    if pack:
        xref,uv,v=split_uv(v,u,ids);p=p[xref];kw['existing_uvs']=uv;kw['face_materials']=ids.astype(np.uint32)
    elif seams:kw['face_materials']=ids.astype(np.uint32)
    mesh=uvunwrap.Mesh(p,v,**kw)
    a=uvunwrap.generate([mesh],page_size=size,padding=pad,packing=mode,block_align=block)
    if a.page_count!=1 or max(a.width,a.height)>size or min(a.width,a.height)<=0:raise ValueError("Expected one atlas within requested size")
    o=a.meshes[0];ix=np.asarray(o.indices).reshape(-1,3);xref=np.asarray(o.xref)
    if not np.all(np.asarray(o.page)[ix]==0):raise ValueError("Nonzero or missing atlas page")
    if not np.array_equal(xref[ix],v):raise ValueError('Triangle correspondence changed')
    uv=np.asarray(o.corner_uvs).reshape(-1,3,2)*np.array([a.width,a.height])/max(a.width,a.height)
    return uv,dict(native_extent=[a.width,a.height],page_count=a.page_count,texels_per_unit=a.texels_per_unit)

def auto(p,v,u,ids,size,pad):
    import autouv
    r=autouv.unwrap(autouv.Mesh(p,v),weld=False,resolution=size,padding_texels=pad,verbose=False)
    # Recover source face/corner correspondence via exact positions; reject ambiguity.
    table={}
    for i,f in enumerate(v):
        for j in range(3):
            key=tuple(map(tuple,p[np.roll(f,-j)]))
            if key in table:raise ValueError('Ambiguous source faces')
            table[key]=(i,j)
    out=np.full(u.shape,np.nan);seen=set()
    for f in r.faces:
        k=tuple(map(tuple,r.vertices[f]));i,j=table[k]
        if i in seen:raise ValueError('Duplicate face')
        out[i]=np.roll(r.uv[f],j,axis=0);seen.add(i)
    if len(seen)!=len(v) or not np.isfinite(out).all():raise ValueError('Incomplete source face map')
    return out,r.stats



def preferred_pack(p,v,u,ids,*,size=512,padding=4,block_align=False):
    """Preferred optional PRE-BAKE packing backend (uvunwrap 0.3.0).

    Retains authored chart partition, validates float32 UVs and geometry
    correspondence, and returns a candidate. Caller must apply to a fresh
    mesh and rebake; this is not a post-bake relocation tool.
    """
    from .host import uv_audit
    from .uvquality import quality
    from importlib.metadata import version
    if version('uvunwrap')!='0.3.0':raise ValueError('Provision pinned uvunwrap 0.3.0')
    p,v,u,ids=map(np.asarray,(p,v,u,ids))
    if v.shape!=(len(ids),3) or u.shape!=(len(ids),3,2) or p.ndim!=2 or p.shape[1]!=3 or v.dtype.kind not in 'iu' or ids.dtype.kind not in 'iu' or np.any(ids<=0) or np.any(v<0) or np.any(v>=len(p)) or not np.isfinite(u).all() or not np.isfinite(p).all():
        raise ValueError('Invalid source triangle data')
    if type(size) is not int or size<16 or size&(size-1) or type(padding) is not int or not 0<=padding<size//2:raise ValueError('Invalid atlas size or padding')
    def partition(a,b):
        return len(np.unique(a))==len(np.unique(b)) and all(len(np.unique(b[a==k]))==1 for k in np.unique(a)) and all(len(np.unique(a[b==k]))==1 for k in np.unique(b))
    if not partition(ids,chart_ids(v,u)):raise ValueError('Source chart partition mismatch')
    src=uv_audit(u.tolist())
    if any(src[k] for k in ('overlap_pairs','degenerate','outside')):raise ValueError('Source UVs must be unique and valid')
    uv,meta=rust(p,v,u,ids,size,padding,True,'shape',block=block_align)
    uv=np.asarray(uv,dtype=np.float32).astype(float);chart=chart_ids(v,uv)
    if not partition(ids,chart):raise ValueError('Backend changed authored chart partition')
    audit=uv_audit(uv.tolist());q=quality(uv,chart,v,p,size)
    if any(audit[k] for k in ('overlap_pairs','degenerate','outside')) or q['absent']:raise ValueError('Invalid packed candidate')
    return uv,chart,dict(backend='uvunwrap 0.3.0',status='pre_bake_candidate',size=size,padding_requested=padding,block_align=block_align,metadata=meta,continuous=audit,quality=q)
