"""Fixed-camera silhouette and feature-mask diagnostics.

Input masks are explicitly authored binary foreground labels, not inferred
from photographic brightness. Distances are in image pixels. An optional
valid region excludes known occlusion/uncertain labels; it is not a way
to silently hide failed geometry. No image registration is performed.
"""
import numpy as np
from scipy.ndimage import binary_erosion,distance_transform_edt,label

def _mask(x):
    a=np.asarray(x)
    if a.ndim!=2 or not a.size or a.dtype!=bool:raise ValueError("Expected nonempty 2D boolean mask")
    return a

def _limits(limits):
    allowed={"min_iou","max_boundary_p95_px","max_area_error_fraction","max_centroid_shift_px"}
    if set(limits)-allowed:raise ValueError("Unknown comparison limit")
    for k,v in limits.items():
        if not np.isfinite(v) or v<0 or k=="min_iou" and v>1:raise ValueError("Invalid comparison limit")

def compare(reference,model,*,valid=None,limits=None,max_regions=8):
    a,b=_mask(reference),_mask(model)
    v=np.ones_like(a) if valid is None else _mask(valid)
    if a.shape!=b.shape or a.shape!=v.shape or not v.any():raise ValueError("Mask dimensions or valid region invalid")
    if type(max_regions) is not int or not 0<=max_regions<=100:raise ValueError("Invalid region budget")
    limits={} if limits is None else dict(limits);_limits(limits)
    # Keep physical mask boundaries separate from artificial occlusion edges.
    ea=a&~binary_erosion(a);eb=b&~binary_erosion(b)
    interior=binary_erosion(v,border_value=1)
    ea&=interior;eb&=interior
    a=a&v;b=b&v
    if not a.any() or not b.any() or not ea.any() or not eb.any():raise ValueError("No comparable foreground or boundaries")
    # Distances to boundaries within the valid region; paths need not stay
    # within valid pixels. This is Euclidean screen-space comparison.
    da=distance_transform_edt(~ea)[eb];db=distance_transform_edt(~eb)[ea]
    fp=b&~a;fn=a&~b;inter=a&b;union=a|b
    area=int(a.sum());ma=int(b.sum())
    def center(x):
        y,x=np.nonzero(x);return np.array([x.mean()+.5,y.mean()+.5])
    ac,bc=center(a),center(b)
    def stats(x):return dict(mean_px=float(x.mean()),p95_px=float(np.quantile(x,.95)),max_px=float(x.max()),samples=len(x))
    regions=[]
    for kind,mask in (("missing",fn),("extra",fp)):
        ids,n=label(mask)
        if n:
            counts=np.bincount(ids.ravel());counts[0]=0
            for i in np.argsort(-counts,kind="stable")[:max_regions]:
                if not counts[i]:continue
                y,x=np.nonzero(ids==i)
                regions.append(dict(kind=kind,pixels=int(counts[i]),bbox_xyxy=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]))
    regions=sorted(regions,key=lambda r:-r["pixels"])[:max_regions]
    r=dict(iou=float(inter.sum()/union.sum()),reference_pixels=area,model_pixels=ma,
        missing_pixels=int(fn.sum()),extra_pixels=int(fp.sum()),area_error_fraction=float(abs(ma-area)/area),
        reference_centroid_px=ac.tolist(),model_centroid_px=bc.tolist(),
        centroid_shift_px=float(np.linalg.norm(ac-bc)),reference_to_model_boundary=stats(db),
        model_to_reference_boundary=stats(da),boundary_p95_px=float(max(np.quantile(da,.95),np.quantile(db,.95))),
        valid_fraction=float(v.mean()),excluded_pixels=int((~v).sum()),
        reference_boundary_pixels=int(ea.sum()),model_boundary_pixels=int(eb.sum()),
        largest_error_regions=regions)
    gate={"min_iou":r["iou"]>=limits.get("min_iou",0),
          "max_boundary_p95_px":r["boundary_p95_px"]<=limits.get("max_boundary_p95_px",np.inf),
          "max_area_error_fraction":r["area_error_fraction"]<=limits.get("max_area_error_fraction",np.inf),
          "max_centroid_shift_px":r["centroid_shift_px"]<=limits.get("max_centroid_shift_px",np.inf)}
    r["limits"]=limits;r["gates"]={k:bool(gate[k]) for k in limits};r["passes"]=bool(all(r["gates"].values())) if limits else None
    return r,dict(reference=a,model=b,missing=fn,extra=fp,reference_edge=ea,model_edge=eb,valid=v)

def overlay(masks,image=None):
    """RGB diagnostic overlay. Missing=blue; extra=orange; overlap=neutral."""
    a=masks["reference"];b=masks["model"]
    if image is None:out=np.full((*a.shape,3),38.,float);out[a&b]=[148,155,163]
    else:
        x=np.asarray(image)
        if x.shape!=(*a.shape,3) or x.dtype!=np.uint8:raise ValueError("Expected uint8 RGB background matching masks")
        out=x.astype(float)*.65
    for key,color in (("missing",[70,160,255]),("extra",[255,142,45])):
        m=masks[key];out[m]=out[m]*.2+np.array(color)*.8
    out[masks["reference_edge"]&~masks["model_edge"]]=[70,160,255]
    out[masks["model_edge"]&~masks["reference_edge"]]=[255,142,45]
    out[~masks["valid"]]*=.35
    return np.clip(out,0,255).astype(np.uint8)
