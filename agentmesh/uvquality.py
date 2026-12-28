"""Pre-bake, explicitly classified hard-surface unwraps and chart diagnostics."""
import numpy as np
from .chartmesh import raster_charts

def quality(uv,ids,vertices,positions,size):
    labels=raster_charts(uv,ids,size,size,require_all=False)
    counts=np.bincount(labels.ravel(),minlength=int(ids.max())+1)
    areas=np.linalg.norm(np.cross(positions[vertices[:,1]]-positions[vertices[:,0]],positions[vertices[:,2]]-positions[vertices[:,0]]),axis=1)/2
    a=uv[:,1]-uv[:,0];b=uv[:,2]-uv[:,0]
    uvarea=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])/2
    if np.any(areas<=0):raise ValueError("Degenerate spatial triangle")
    density=size*np.sqrt(uvarea/areas)
    # Singular values of the triangle map from local physical tangent coordinates
    # to UV pixel coordinates: relative stretch, not a perceptual metric.
    e=positions[vertices[:,1]]-positions[vertices[:,0]]
    d=positions[vertices[:,2]]-positions[vertices[:,0]]
    length=np.linalg.norm(e,axis=1);along=np.sum(d*e,axis=1)/length
    across=2*areas/length
    basis=np.zeros((len(ids),2,2));basis[:,0,0]=length;basis[:,0,1]=along;basis[:,1,1]=across
    jac=size*np.stack((a,b),axis=-1)@np.linalg.inv(basis)
    sig=np.linalg.svd(jac,compute_uv=False);stretch=sig[:,0]/sig[:,1]
    return dict(stretch_p95=float(np.quantile(stretch,.95)),stretch_max=float(stretch.max()),charts=int(len(np.unique(ids))),absent=int(sum(counts[k]==0 for k in np.unique(ids))),
                charts_under_4=int(sum(counts[k]<4 for k in np.unique(ids))),
                min_pixels=int(min(counts[k] for k in np.unique(ids))),
                occupied=int((labels>0).sum()),density_p05=float(np.quantile(density,.05)),
                density_p95=float(np.quantile(density,.95)))

def seam_unwrap(obj,name,part_types,margin=.015):
    """Explicitly classified Z-aligned box/cylinder parts.
    Caller supplies PART_ groups and a mapping to box/cylinder; use only on aligned rigid components.
    No normal, geometry or existing UV layer edits. Pre-bake only."""
    import bpy
    import math
    from .core import select
    me=obj.data
    groups={g.index:g.name for g in obj.vertex_groups}
    part=[]
    for v in me.vertices:
        found=[groups[g.group] for g in v.groups if groups[g.group].startswith("PART_")]
        if len(found)!=1:raise ValueError("Expected one PART_ group per vertex")
        part.append(found[0])
    centers={}
    for k in sorted(set(part)):
        coords=np.array([tuple(v.co) for v in me.vertices if part[v.index]==k])
        centers[k]=coords.mean(axis=0)
    types=dict(part_types)
    if set(types)!=set(centers) or any(t not in ("box","cylinder") for t in types.values()):
        raise ValueError("Explicit box/cylinder classification required for all parts")
    if name in me.uv_layers:raise ValueError("Refusing to overwrite UV layer")
    classes={}
    edge_faces={}
    for f in me.polygons:
        k=part[f.vertices[0]]
        if any(part[v]!=k for v in f.vertices):raise ValueError("Face crosses parts")
        n=np.array(f.normal)
        if types[k]=="box":
            axis=int(np.argmax(np.abs(n)));group=(k,axis,int(n[axis]>=0))
        else:
            group=(k,"cap",int(n[2]>=0)) if abs(n[2])>.85 else (k,"side")
        classes[f.index]=group
        for edge in f.edge_keys:edge_faces.setdefault(tuple(sorted(edge)),[]).append(f.index)
    old=[e.use_seam for e in me.edges]
    layer=me.uv_layers.new(name=name);me.uv_layers.active=layer
    try:
        for e in me.edges:
            a,b=e.vertices;k=part[a];fs=edge_faces.get(tuple(sorted((a,b))),[])
            seam=len(fs)!=2 or classes[fs[0]]!=classes[fs[1]]
            if not seam and types[k]=="cylinder" and classes[fs[0]][1]=="side":
                c=centers[k];pa=np.array(me.vertices[a].co)-c;pb=np.array(me.vertices[b].co)-c
                # Open side strip at the negative X radial generator.
                if pa[0]<0 and pb[0]<0 and abs(pa[1])<1e-6 and abs(pb[1])<1e-6:seam=True
            e.use_seam=seam
        select(obj);bpy.ops.object.mode_set(mode="EDIT");bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.unwrap(method="ANGLE_BASED",margin=margin)
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(rotate=True,margin=margin,margin_method="FRACTION")
    finally:
        if obj.mode!="OBJECT":bpy.ops.object.mode_set(mode="OBJECT")
        for e,s in zip(me.edges,old):e.use_seam=s
    return layer
