"""Conservative same-resolution integer-translation atlas repacking.

Exact reuse requires identical translated triangle coordinates, occupancy and
all named baked channel samples. No rotation, reflection, scaling or resampling.
Families affect placement only; never equivalence. UV1 is not an input.
"""
import hashlib
import numpy as np
from .atlas import padding_map,apply_padding,paired_audit
from .chartmesh import raster_charts,pixel_samples
from .host import uv_audit
from .hierarchy import hierarchical_pack

def _rects(uv,ids,labels,channels,families,reuse):
    h,w=labels.shape; result={}; aliases={}; seen={}
    for k in sorted(set(map(int,ids))):
        t=uv[ids==k]*[w,h]; t=t.copy();t[...,1]=h-t[...,1]
        lo=np.floor(t.min(axis=(0,1))).astype(int);hi=np.ceil(t.max(axis=(0,1))).astype(int)
        x,y=map(int,lo); X,Y=map(int,hi)
        if min(x,y)<0 or X>w or Y>h:raise ValueError("Outside atlas")
        mask=labels[y:Y,x:X]==k
        if mask.sum()!=np.count_nonzero(labels==k):raise ValueError("Incomplete chart bounds")
        # Exact oriented triangles: no tolerance, preserves corner ordering.
        tri=t-lo
        sig=hashlib.sha256()
        sig.update(str(mask.shape).encode());sig.update(mask.tobytes())
        for row in sorted(tuple(v.ravel()) for v in tri):
            sig.update(np.asarray(row,dtype="<f8").tobytes())
        for n,a in sorted(channels.items()):
            vals=np.ascontiguousarray(a[y:Y,x:X][mask])
            sig.update(n.encode()+str(vals.shape).encode()+str(vals.dtype).encode()+vals.tobytes())
        digest=sig.hexdigest()
        family=families[k]
        # Digest is only an index; verify equality before permitting reuse.
        canonical=seen.get((family,digest)) if reuse else None
        if canonical is not None:
            q=result[canonical]
            if (mask.shape!=q["mask"].shape or not np.array_equal(mask,q["mask"])
                or sorted(tuple(v.ravel()) for v in tri)!=q["tri"]
                or any(not np.array_equal(a[y:Y,x:X][mask],a[q["y"]:q["Y"],q["x"]:q["X"]][q["mask"]]) for a in channels.values())):
                raise ValueError("Reuse digest collision")
        else:canonical=k;seen[(family,digest)]=k
        aliases[k]=canonical
        result[k]=dict(x=x,y=y,X=X,Y=Y,mask=mask,tri=sorted(tuple(v.ravel()) for v in tri),family=family)
    return result,aliases

def _pack(rects,aliases,width,height,pad,mode):
    # MaxRects-style free-space splitting. Explicit deterministic tie breaks.
    free=[(0,0,width,height)]; places={}; groups={}
    keys=[k for k in rects if aliases[k]==k]
    def dims(k):
        q=rects[k];return q["X"]-q["x"]+2*pad,q["Y"]-q["y"]+2*pad
    def key(k):
        a,b=dims(k); return (-max(a,b),-a*b,k)
    if mode=="family":
        for k in keys:groups.setdefault(rects[k]["family"],[]).append(k)
        keys=[k for fam,ks in sorted(groups.items(),key=lambda kv:(-sum(dims(k)[0]*dims(k)[1] for k in kv[1]),kv[0])) for k in sorted(ks,key=key)]
    else:keys.sort(key=key)
    for k in keys:
        a,b=dims(k); options=[]
        for x,y,W,H in free:
            if a>W or b>H:continue
            same=[(px,py) for j,(px,py) in places.items() if rects[j]["family"]==rects[k]["family"]]
            dist=min((abs(x-px)+abs(y-py) for px,py in same),default=0)
            fit=(min(W-a,H-b),max(W-a,H-b))
            score=((*fit,dist,y,x) if mode=="size" else (dist+fit[0],fit[0],fit[1],y,x))
            options.append((score,x,y))
        if not options:return None
        _,x,y=min(options);places[k]=(x+pad,y+pad)
        new=[]
        for X,Y,W,H in free:
            R,B=X+W,Y+H
            if x>=R or x+a<=X or y>=B or y+b<=Y:new.append((X,Y,W,H));continue
            if x>X:new.append((X,Y,x-X,H))
            if x+a<R:new.append((x+a,Y,R-x-a,H))
            if y>Y:new.append((X,Y,W,y-Y))
            if y+b<B:new.append((X,y+b,W,B-y-b))
        new=sorted(set(new))
        free=[r for r in new if not any(r!=s and s[0]<=r[0] and s[1]<=r[1] and s[0]+s[2]>=r[0]+r[2] and s[1]+s[3]>=r[1]+r[3] for s in new)]
    return places

def repack(uv,ids,labels,hits,channels,background,semantics,families,*,padding=4,mode="family",reuse=True,levels=4,baseline_padding=12,extend_padding=True,subgroup_size=8,beam_width=32,vertices=None,positions=None,content_weight=.5,edge_weight=.5):
    uv=np.asarray(uv,dtype=np.float64);ids=np.asarray(ids);labels=np.asarray(labels)
    h,w=labels.shape
    if not np.array_equal(raster_charts(uv,ids,w,h),labels):raise ValueError("Source chart mask mismatch")
    source_audit=uv_audit(uv.tolist())
    if any(source_audit[k] for k in ("overlap_pairs","outside","degenerate")):raise ValueError("Invalid source UVs")
    if set(families)!=set(map(int,ids)) or any(not isinstance(v,str) for v in families.values()):raise ValueError("Need explicit family for every physical chart")
    if set(channels)!=set(background) or set(channels)!=set(semantics) or not channels:raise ValueError("Incomplete channel set")
    if mode not in ("family","size","hierarchy") or not isinstance(padding,int) or padding<0:raise ValueError("Invalid packing settings")
    for n,a in channels.items():
        if a.shape[:2]!=labels.shape or not np.isfinite(a[labels>0]).all():raise ValueError("Invalid channel "+n)
    base_map=padding_map(labels,hits,baseline_padding);base=apply_padding(channels,base_map,background)
    rects,aliases=_rects(uv,ids,labels,channels,families,reuse)
    hierarchy=None
    if mode=="hierarchy":
        desc=None
        if vertices is not None or positions is not None:
            from .locality import descriptors
            desc=descriptors(ids,vertices,positions,labels,channels,semantics,edge_weight=edge_weight)
        places,hierarchy=hierarchical_pack(rects,aliases,w,h,padding,subgroup_size=subgroup_size,beam_width=beam_width,descriptors=desc,content_weight=content_weight)
    else:places=_pack(rects,aliases,w,h,padding,mode)
    if places is None:raise ValueError("No fit at requested density and padding: "+str(hierarchy))
    dst=np.zeros_like(labels);reserve=np.zeros_like(labels)
    raw={k:np.empty_like(a) for k,a in channels.items()}
    for k,a in raw.items():a[:]=background[k]
    for k,(x,y) in places.items():
        q=rects[k];W=q["X"]-q["x"];H=q["Y"]-q["y"];mask=q["mask"]
        r=reserve[y-padding:y+H+padding,x-padding:x+W+padding]
        if np.any(r):raise AssertionError("Overlapping allocations")
        r[:]=k;dst[y:y+H,x:x+W][mask]=k
        for n,a in raw.items():a[y:y+H,x:x+W][mask]=channels[n][q["y"]:q["Y"],q["x"]:q["X"]][mask]
    moved=uv.copy();offsets={}
    for k,q in rects.items():
        x,y=places[aliases[k]];dx=x-q["x"];dy=y-q["y"];offsets[k]=(dx,dy)
        moved[ids==k]+=[dx/w,-dy/h]
    # Blender stores UVs as float32: certify actual stored coordinates.
    moved=moved.astype(np.float32).astype(np.float64)
    storage=np.array([aliases[int(k)] for k in ids],dtype=ids.dtype)
    if not np.array_equal(raster_charts(moved,storage,w,h),dst):raise ValueError("UV translation changed raster")
    keep=ids==storage
    dest_audit=uv_audit(moved[keep].tolist())
    if any(dest_audit[k] for k in ("overlap_pairs","outside","degenerate")):raise ValueError("Invalid canonical UVs")
    # Float32 UV storage can round integer translations at exponent boundaries.
    # Bound both position drift and relative local UV Jacobian perturbation.
    ideal=uv+np.array([[offsets[int(k)][0]/w,-offsets[int(k)][1]/h] for k in ids])[:,None,:]
    drift=float(np.max(np.abs((moved-ideal)*[w,h])))
    orig=np.transpose(uv[:,1:]-uv[:,:1],(0,2,1))
    new=np.transpose(moved[:,1:]-moved[:,:1],(0,2,1))
    jac=float(np.max(np.linalg.norm(new@np.linalg.inv(orig)-np.eye(2),axis=(1,2))))
    if drift>0.0001 or jac>0.0001:raise ValueError("UV storage perturbation exceeds tolerance; rebake required")
    for k in aliases:
        if aliases[k]!=k:
            if sorted(tuple(v.ravel()) for v in moved[ids==k])!=sorted(tuple(v.ravel()) for v in moved[ids==aliases[k]]):
                raise ValueError("Alias geometry differs after float32 storage")
    mapping=padding_map(dst,dst>0,max(padding,baseline_padding) if extend_padding else padding,reservations=None if extend_padding else reserve)
    out=apply_padding(raw,mapping,background)
    sample_ids,old_uv=pixel_samples(labels);new_uv=old_uv.copy()
    for k,(dx,dy) in offsets.items():new_uv[sample_ids==k]+=[dx/w,-dy/h]
    expected=np.array([aliases[int(k)] for k in sample_ids])
    audit=paired_audit(base,out,semantics,base_map[0],mapping[0],sample_ids,old_uv,new_uv,levels,families,owner_ids=[sample_ids,expected])
    for c in audit["levels"][0]["channels"].values():
        if c["layout_delta"]["max"]>1e-7:raise ValueError("Changed base chart samples")
    report=dict(mode=mode,padding=padding,extend_padding=extend_padding,physical_charts=len(rects),storage_charts=len(places),
                physical_pixels=int((labels>0).sum()),storage_pixels=int((dst>0).sum()),
                aliases=aliases,offsets=offsets,max_uv_rounding_px=drift,max_relative_jacobian_error=jac,audit=audit)
    if hierarchy is not None:
        hierarchy["edge_weight"]=edge_weight if vertices is not None else None
        report["hierarchy"]=hierarchy
    return moved,out,report


def compare_mip_reports(reference,candidate,*,tolerance=1e-7):
    """Compare reports produced from the SAME source, channels and samples.

    Gate both chart-weighted mean and worst-chart mean at every audited mip.
    The caller is responsible for source identity; sweep_hierarchy ensures it
    by producing all reports from one argument set.
    """
    if tolerance<0 or not np.isfinite(tolerance):raise ValueError("Invalid tolerance")
    if any(reference[k]!=candidate[k] for k in ("physical_charts","physical_pixels")):
        raise ValueError("Incompatible physical sample counts")
    a=reference["audit"]["levels"];b=candidate["audit"]["levels"]
    if len(a)!=len(b):raise ValueError("Incompatible mip count")
    regressions=[];improvements=[]
    for p,q in zip(a,b):
        if p["mip"]!=q["mip"] or set(p["channels"])!=set(q["channels"]):
            raise ValueError("Incompatible audit")
        for channel in sorted(p["channels"]):
            for metric in ("chart_mean","worst_chart_mean"):
                old=float(p["channels"][channel]["repacked"][metric])
                new=float(q["channels"][channel]["repacked"][metric])
                row=dict(mip=p["mip"],channel=channel,metric=metric,reference=old,candidate=new)
                if new>old+tolerance:regressions.append(row)
                elif new<old-tolerance:improvements.append(row)
    return dict(eligible=not regressions and bool(improvements),regressions=regressions,
                improvements=improvements,tolerance=tolerance,
                policy="all audited mips; chart mean and worst chart mean; no regressions")

def sweep_hierarchy(*args,subgroup_sizes=(2,4,8,16),tolerance=1e-7,**kwargs):
    """Return reports only. Compare each hierarchy against family mode.

    No automatic atlas replacement. A no-fit result is retained as a finding.
    All other errors propagate, including projection and UV invariants.
    """
    if "mode" in kwargs or "subgroup_size" in kwargs:raise ValueError("Sweep chooses modes")
    _,_,base=repack(*args,mode="family",**kwargs)
    variants={}
    for n in sorted(set(subgroup_sizes)):
        try:_,_,r=repack(*args,mode="hierarchy",subgroup_size=n,**kwargs)
        except ValueError as e:
            if not str(e).startswith("No fit at requested density and padding:"):raise
            variants[n]={"status":"no_fit","reason":str(e)};continue
        variants[n]={"status":"candidate_only","report":r,
                     "comparison":compare_mip_reports(base,r,tolerance=tolerance)}
    return dict(reference=base,variants=variants,automatic_replacement=False)
