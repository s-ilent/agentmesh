"""Feature-local texel requirements, BEFORE allocating or baking an atlas.

The width criterion is a sampling budget, not a guarantee of contrast,
compression quality or readability. Physical source dimensions in metres.
"""
import math

def patch_budget(extent_m,features,*,base_density_px_m=0,gutter_px=8,alignment=1):
    """features: [{"id":str,"width_m":float,"mip":int,"min_texels":float}].
    All features are protected hard requirements. Use one isotropic density
    for a planar patch; round up each dimension and allocation independently.
    """
    if len(extent_m)!=2 or any(not math.isfinite(x) or x<=0 for x in extent_m):
        raise ValueError("Invalid patch dimensions")
    if not math.isfinite(base_density_px_m) or base_density_px_m<0:
        raise ValueError("Invalid base density")
    if type(gutter_px) is not int or gutter_px<0 or type(alignment) is not int or alignment<1:
        raise ValueError("Invalid allocation settings")
    rows=[];seen=set();density=float(base_density_px_m)
    for f in features:
        name=f["id"];w=float(f["width_m"]);mip=f["mip"];n=float(f["min_texels"])
        if not isinstance(name,str) or not name or name in seen or not math.isfinite(w) or w<=0 or w>min(extent_m):
            raise ValueError("Invalid or duplicate feature")
        if type(mip) is not int or not 0<=mip<=30 or not math.isfinite(n) or n<=0:
            raise ValueError("Invalid mip or sample requirement")
        seen.add(name);required=n*(2**mip)/w
        density=max(density,required)
        rows.append(dict(id=name,width_m=w,mip=mip,min_texels=n,required_density_px_m=required))
    if density<=0:raise ValueError("No requested density")
    # Small relative tolerance avoids over-rounding exact integers due to fp noise.
    core=[max(1,math.ceil(x*density-1e-10)) for x in extent_m]
    actual=min(k/x for k,x in zip(core,extent_m))
    alloc=[math.ceil((k+2*gutter_px)/alignment)*alignment for k in core]
    for r in rows:r["predicted_width_at_mip"]=actual*r["width_m"]/(2**r["mip"])
    return dict(extent_m=list(extent_m),minimum_density_px_m=density,actual_density_px_m=actual,
                core_px=core,allocation_px=alloc,reserved_pixels=alloc[0]*alloc[1],
                gutter_px=gutter_px,alignment=alignment,features=rows)

def atlas_lower_bound(patches,width,height):
    """Area and axis-aligned bounding checks only, not a packing solver."""
    if type(width) is not int or type(height) is not int or min(width,height)<1:raise ValueError("Invalid atlas")
    area=sum(p["reserved_pixels"] for p in patches)
    oversized=[i for i,p in enumerate(patches) if p["allocation_px"][0]>width or p["allocation_px"][1]>height]
    return dict(reserved_pixels=area,atlas_pixels=width*height,
                fraction=area/(width*height),oversized=oversized,
                necessary_conditions_met=area<=width*height and not oversized,
                packing_certified=False)
