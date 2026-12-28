"""Conservative surface fitting and skin-weight transfer in Blender.

Nearest-surface fitting requires an already approximately aligned garment.
It is not cloth simulation, automatic rigging or a global collision solver.
"""
import numpy as np
from mathutils import Vector
from .correspondence import _mesh
from .mesh_inspect import bvh,overlaps

def fit_surface(p,f,body_p,body_f,*,clearance_m=.002,max_move_m=.025,max_strain=.25,pins=(),normal_dot_min=.2):
    p,f,n=_mesh(p,f);bp,bf,bn=_mesh(body_p,body_f)
    if not np.isfinite(clearance_m+max_move_m+max_strain+normal_dot_min) or clearance_m<=0 or max_move_m<=0 or max_strain<0 or not -1<=normal_dot_min<=1:raise ValueError("Invalid fitting limits")
    fixed=set(pins)
    if any(not isinstance(i,(int,np.integer)) or not 0<=i<len(p) for i in fixed):raise ValueError("Invalid pin")
    tree=bvh(bp,bf);q=p.copy()
    # Area-weighted source vertex normals; require consistent orientation.
    t=p[f];cross=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);vn=np.zeros_like(p)
    for i in range(3):np.add.at(vn,f[:,i],cross)
    length=np.linalg.norm(vn,axis=1)
    if np.any(length<=1e-16):raise ValueError("Invalid garment vertex normal")
    vn/=length[:,None]
    for i,x in enumerate(p):
        loc,_,j,d=tree.find_nearest(Vector(x))
        if j is None or d>max_move_m+clearance_m:raise ValueError("Garment outside body correspondence range")
        if bn[j]@vn[i]<normal_dot_min:raise ValueError("Garment/body normal disagreement")
        if i not in fixed:q[i]=np.asarray(loc)+clearance_m*bn[j]
    move=np.linalg.norm(q-p,axis=1)
    if move.max()>max_move_m:raise ValueError("Fit exceeds movement budget")
    edges=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
    a=np.linalg.norm(p[edges[:,0]]-p[edges[:,1]],axis=1)
    b=np.linalg.norm(q[edges[:,0]]-q[edges[:,1]],axis=1)
    strain=np.abs(b/a-1.)
    if strain.max()>max_strain:raise ValueError("Fit exceeds edge strain budget")
    _,_,nn=_mesh(q,f)
    if np.any(np.einsum("ij,ij->i",n,nn)<=0):raise ValueError("Garment triangle reversal")
    tri=q[f];samples=np.concatenate([q,tri.mean(1),((tri+np.roll(tri,1,axis=1))*.5).reshape(-1,3)])
    signed=[]
    for x in samples:
        loc,_,j,d=tree.find_nearest(Vector(x))
        signed.append(float((x-np.asarray(loc))@bn[j]))
    # Curvature can reduce actual clearance below the vertex offset. Report
    # minimum sampled signed distance, reject inward samples or crossings.
    if min(signed)<-1e-6 or overlaps(q,f,bp,bf)["pair_count"]:raise ValueError("Fitted garment intersects body or lies on wrong side")
    return q,dict(max_movement_m=float(move.max()),max_edge_strain=float(strain.max()),
        min_sampled_signed_clearance_m=min(signed),samples=len(samples),pinned_vertices=len(fixed),
        surface_intersection_pairs=0,self_intersection_certified=False)

def skin_weights(p,f,weights,targets,*,max_distance_m,max_influences=4,source_part=None,target_part=None,max_discarded_weight=None):
    p,f,_=_mesh(p,f);w=np.asarray(weights,float);q=np.asarray(targets,float)
    if w.ndim!=2 or w.shape[0]!=len(p) or w.shape[1]==0 or not np.isfinite(w).all() or np.any(w<0) or not np.allclose(w.sum(1),1,atol=1e-6,rtol=0):raise ValueError("Expected normalized nonnegative source weights")
    if q.ndim!=2 or q.shape[1]!=3 or not len(q) or not np.isfinite(q).all() or not np.isfinite(max_distance_m) or max_distance_m<0 or type(max_influences) is not int or max_influences<1:raise ValueError("Invalid weight transfer parameters")
    if max_discarded_weight is not None and (not np.isfinite(max_discarded_weight) or not 0<=max_discarded_weight<=1):raise ValueError("Invalid weight loss budget")
    sp=np.zeros(len(f),int) if source_part is None else np.asarray(source_part)
    tp=np.zeros(len(q),int) if target_part is None else np.asarray(target_part)
    if sp.shape!=(len(f),) or tp.shape!=(len(q),) or not set(tp)<=set(sp):raise ValueError("Missing source part")
    from .mesh_inspect import transfer
    out=np.zeros((len(q),w.shape[1]));dist=[];removed=[]
    for k in sorted(set(tp)):
        ids=np.flatnonzero(tp==k)
        a,r=transfer(p,f[sp==k],w,q[ids],max_distance_m=max_distance_m)
        if np.any(a<-1e-5):raise ValueError("Invalid interpolated weight")
        a=np.maximum(a,0)
        order=np.argsort(-a,axis=1,kind="stable")
        for i,row in enumerate(a):
            cut=order[i,max_influences:]
            removed.append(float(row[cut].sum()));row[cut]=0
            total=row.sum()
            if total<=0:raise ValueError("No retained weights")
            row/=total
        out[ids]=a;dist.extend(x["distance_m"] for x in r)
    if max_discarded_weight is not None and max(removed)>max_discarded_weight:raise ValueError("Weight truncation exceeds loss budget")
    return out,dict(target_vertices=len(q),max_distance_m=max(dist),max_discarded_weight=max(removed),
        max_influences=int(np.count_nonzero(out,axis=1).max()),normalization_error=float(abs(out.sum(1)-1).max()))

def fit_object(garment,body,**options):
    """Create fitted copy, retaining UVs/groups/materials. Static objects only."""
    import bpy
    from .mesh_inspect import evaluated
    for o in (garment,body):
        if o.type!="MESH" or o.mode!="OBJECT" or o.modifiers or o.data.shape_keys or o.data.has_custom_normals:
            raise ValueError("Expected explicit static mesh")
    p,f=evaluated(garment);q,g=evaluated(body)
    result,report=fit_surface(p,f,q,g,**options)
    out=garment.copy();out.data=garment.data.copy()
    bpy.context.collection.objects.link(out);out.parent=None
    out.matrix_world=garment.matrix_world.copy();out.name=garment.name+".fit"
    inv=out.matrix_world.inverted()
    for v,x in zip(out.data.vertices,result):v.co=inv@Vector(x)
    out.data.update()
    return out,report

def transfer_groups(source,target,*,groups,max_distance_m,max_influences=4,source_part=None,target_part=None,max_discarded_weight=None):
    """Transfer named deform groups, refusing existing target names. Explicit
    group list avoids mixing pins or masks into normalized skin weights."""
    from .mesh_inspect import evaluated
    for o in (source,target):
        if o.type!="MESH" or o.mode!="OBJECT" or o.modifiers or o.data.shape_keys:
            raise ValueError("Expected explicit static mesh")
    if not groups or len(set(groups))!=len(groups):raise ValueError("Expected unique group names")
    if any(source.vertex_groups.get(k) is None or target.vertex_groups.get(k) is not None for k in groups):
        raise ValueError("Missing source or existing target group")
    p,f=evaluated(source);q,_=evaluated(target)
    idx={source.vertex_groups[k].index:i for i,k in enumerate(groups)}
    w=np.zeros((len(p),len(groups)))
    for v in source.data.vertices:
        for a in v.groups:
            if a.group in idx:w[v.index,idx[a.group]]=a.weight
    result,report=skin_weights(p,f,w,q,max_distance_m=max_distance_m,max_influences=max_influences,
                              source_part=source_part,target_part=target_part,max_discarded_weight=max_discarded_weight)
    for i,k in enumerate(groups):
        g=target.vertex_groups.new(name=k)
        for j in np.flatnonzero(result[:,i]):g.add([int(j)],float(result[j,i]),"REPLACE")
    return report
