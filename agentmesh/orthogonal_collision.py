"""Exact cell partition for closed axis-aligned orthogonal solids.

Not arbitrary convex decomposition. Coordinate grid is bounded; output
axis-aligned convex boxes. Every oriented exterior plane is compared
against source triangle unions; volume alone is not acceptance evidence.
"""
import numpy as np
from collections import defaultdict
from shapely.geometry import Polygon,box
from shapely.ops import unary_union

def decompose(vertices,faces,*,max_cells=250000,tolerance_m=1e-8):
    import trimesh
    p=np.asarray(vertices,float);f=np.asarray(faces)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)):raise ValueError("Invalid mesh")
    if not np.isfinite(tolerance_m) or tolerance_m<=0 or type(max_cells) is not int or max_cells<1:raise ValueError("Invalid grid limits")
    mesh=trimesh.Trimesh(vertices=p,faces=f,process=False)
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=0:raise ValueError("Expected closed outward solid")
    tri=p[f];n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);length=np.linalg.norm(n,axis=1)
    if np.any(length<=1e-16):raise ValueError("Degenerate triangle")
    n/=length[:,None];axes=np.argmax(abs(n),axis=1)
    if np.any(abs(n[np.arange(len(n)),axes])<1-1e-10):raise ValueError("Nonorthogonal surface")
    # Exact coordinate levels; avoid silently snapping physical dimensions.
    levels=[np.unique(p[:,i]) for i in range(3)]
    dims=tuple(len(x)-1 for x in levels)
    if min(dims)<1 or np.prod(dims,dtype=object)>max_cells:raise ValueError("Orthogonal grid exceeds budget")
    if any(np.min(np.diff(x))<tolerance_m for x in levels):raise ValueError("Nearly coincident grid planes; clean source first")
    source=defaultdict(list)
    for t,a,no in zip(tri,axes,n):
        if np.ptp(t[:,a])>tolerance_m:raise ValueError("Nonplanar grid triangle")
        other=[i for i in range(3) if i!=a]
        source[(int(a),float(t[0,a]),int(np.sign(no[a])))].append(Polygon(t[:,other]))
    source={k:unary_union(v) for k,v in source.items()}
    # Scan X intervals via oriented X-plane boundary crossings at interior
    # Y/Z sample. Use polygon union, not per-triangle parity at diagonal edges.
    from shapely.geometry import Point
    filled=np.zeros(dims,bool)
    xplanes=sorted((v,s,g) for (a,v,s),g in source.items() if a==0)
    for j in range(dims[1]):
        for k in range(dims[2]):
            yz=Point((levels[1][j]+levels[1][j+1])/2,(levels[2][k]+levels[2][k+1])/2)
            changes=defaultdict(int)
            for x,sign,g in xplanes:
                if g.covers(yz):changes[x]-=sign
            depth=0
            for i in range(dims[0]):
                depth+=changes[levels[0][i]]
                if depth not in (0,1):raise ValueError("Invalid oriented cell crossing")
                filled[i,j,k]=bool(depth)
            if depth+changes[levels[0][-1]]!=0:raise ValueError("Unclosed cell scan")
    # Compare exposed cell faces to source, preserving outward orientation.
    exterior=defaultdict(list)
    for idx in np.argwhere(filled):
        for a in range(3):
            other=[i for i in range(3) if i!=a]
            for sign in (-1,1):
                q=idx.copy();q[a]+=sign
                if all(0<=q[i]<dims[i] for i in range(3)) and filled[tuple(q)]:continue
                coord=levels[a][idx[a]+(sign>0)]
                u,v=other
                exterior[(a,float(coord),sign)].append(box(levels[u][idx[u]],levels[v][idx[v]],levels[u][idx[u]+1],levels[v][idx[v]+1]))
    error=0.
    for key in set(source)|set(exterior):
        a=source.get(key,Polygon());b=unary_union(exterior.get(key,[]))
        error+=a.symmetric_difference(b).area
    if error>max(tolerance_m**2,mesh.area*1e-9):raise ValueError("Orthogonal partition boundary mismatch")
    # Deterministic maximal greedy box growth; disjoint occupied cells.
    remaining=filled.copy();boxes=[]
    for i,j,k in np.argwhere(filled):
        if not remaining[i,j,k]:continue
        a,b,c=i+1,j+1,k+1
        while a<dims[0] and remaining[i:a+1,j:b,k:c].all():a+=1
        while b<dims[1] and remaining[i:a,j:b+1,k:c].all():b+=1
        while c<dims[2] and remaining[i:a,j:b,k:c+1].all():c+=1
        remaining[i:a,j:b,k:c]=False
        lo=np.array([levels[0][i],levels[1][j],levels[2][k]])
        hi=np.array([levels[0][a],levels[1][b],levels[2][c]])
        boxes.append(dict(center_m=((lo+hi)/2).tolist(),dimensions_m=(hi-lo).tolist(),volume_m3=float(np.prod(hi-lo))))
    volume=sum(b["volume_m3"] for b in boxes)
    if not boxes or remaining.any() or abs(volume-mesh.volume)>max(1e-14,mesh.volume*1e-9):raise ValueError("Partition volume mismatch")
    return dict(boxes=boxes,occupied_cells=int(filled.sum()),grid_cells=int(filled.size),source_volume_m3=float(mesh.volume),
                box_volume_m3=volume,boundary_difference_m2=float(error),arbitrary_3d=False)
