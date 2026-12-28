"""Surface-connected brushes and rotation-aware constrained deformation.

Edge-graph geodesic approximation (not exact continuous geodesics).
ARAP uses uniform positive edge weights and a sparse host SciPy solve.
"""
import numpy as np
import heapq

def _mesh(vertices,faces):
    p=np.asarray(vertices,float);f=np.asarray(faces)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or not len(f) or np.any(f<0) or np.any(f>=len(p)):raise ValueError("Invalid triangle mesh")
    t=p[f];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    if np.any(np.linalg.norm(n,axis=1)<1e-16) or len(np.unique(f))!=len(p):raise ValueError("Degenerate triangle or unused vertex")
    e=np.unique(np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
    return p,f,e

def _indices(ids,n):
    a=list(ids)
    if any(not isinstance(i,(int,np.integer)) or not 0<=i<n for i in a):raise ValueError("Invalid vertex index")
    return a

def distances(vertices,faces,seeds,*,barriers=(),limit_m=np.inf):
    p,f,e=_mesh(vertices,faces);seeds=_indices(seeds,len(p))
    if not seeds or np.isnan(limit_m) or limit_m<=0:raise ValueError("Invalid distance query")
    blocked=set()
    for a,b in barriers:blocked.add(tuple(sorted(_indices([a,b],len(p)))))
    if not blocked<=set(map(tuple,e)):raise ValueError("Unknown barrier edge")
    adj=[[] for _ in p]
    for a,b in e:
        if (a,b) in blocked:continue
        d=float(np.linalg.norm(p[a]-p[b]));adj[a].append((b,d));adj[b].append((a,d))
    dist=np.full(len(p),np.inf);heap=[]
    for i in sorted(set(seeds)):dist[i]=0.;heapq.heappush(heap,(0.,i))
    while heap:
        d,i=heapq.heappop(heap)
        if d!=dist[i]:continue
        for j,w in adj[i]:
            nd=d+w
            if nd<=limit_m and nd<dist[j]:dist[j]=nd;heapq.heappush(heap,(nd,j))
    return dist

def _normals(p,f):
    t=p[f];c=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);l=np.linalg.norm(c,axis=1)
    if np.any(l<1e-16):raise ValueError("Collapsed triangle")
    return c,l,c/l[:,None]

def brush(vertices,faces,strokes,*,pins=(),barriers=(),max_move_m=.03,min_normal_dot=.1):
    p,f,e=_mesh(vertices,faces);q=p.copy();pins=_indices(pins,len(p))
    if not np.isfinite(max_move_m+min_normal_dot) or max_move_m<=0 or not 0<min_normal_dot<=1:raise ValueError("Invalid brush budget")
    _,_,old=_normals(p,f)
    for s in strokes:
        seed=s["seed"];_indices([seed],len(p))
        radius=float(s["radius_m"]);amount=float(s["amount_m"])
        if not np.isfinite(radius+amount) or radius<=0:raise ValueError("Invalid brush stroke")
        d=distances(q,f,[seed],barriers=barriers,limit_m=radius)
        w=np.clip(1-d/radius,0,1);w=w*w*(3-2*w);w[pins]=0
        if "direction" in s:
            a=np.asarray(s["direction"],float)
            if a.shape!=(3,) or not np.isfinite(a).all() or np.linalg.norm(a)<1e-12:raise ValueError("Invalid brush direction")
            a=a/np.linalg.norm(a)
        else:
            c,_,_=_normals(q,f);a=np.zeros_like(q)
            for j in range(3):np.add.at(a,f[:,j],c)
            length=np.linalg.norm(a,axis=1)
            if np.any(length[w>0]<1e-16):raise ValueError("Undefined affected vertex normal")
            a/=np.maximum(length[:,None],1e-16)
        q+=amount*w[:,None]*a
    move=np.linalg.norm(q-p,axis=1);_,_,new=_normals(q,f)
    dot=np.einsum("ij,ij->i",old,new)
    if move.max()>max_move_m or dot.min()<min_normal_dot:raise ValueError("Brush exceeds movement/orientation budget")
    return q,dict(max_movement_m=float(move.max()),moved_vertices=int(np.count_nonzero(move>1e-12)),pinned_vertices=len(pins),min_normal_dot=float(dot.min()),distance_model="edge_graph",global_intersection_certified=False)

def arap(vertices,faces,handles,*,pins=(),iterations=30,max_move_m=None,max_edge_strain=None,min_area_ratio=.05):
    """Local/global as-rigid-as-possible surface solve.

    Handles are absolute target positions; pins stay in their original
    positions. Every connected component must be constrained. Proper local
    rotations are estimated by SVD. Not a global nonintersection solver.
    """
    from scipy.sparse import coo_matrix,diags
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse.linalg import factorized
    p,f,e=_mesh(vertices,faces);n=len(p)
    if type(iterations) is not int or not 1<=iterations<=100 or not np.isfinite(min_area_ratio) or not 0<min_area_ratio<=1:raise ValueError("Invalid ARAP settings")
    for bound in (max_move_m,max_edge_strain):
        if bound is not None and (not np.isfinite(bound) or bound<0):raise ValueError("Invalid deformation budget")
    fixed={i:p[i].copy() for i in _indices(pins,n)}
    for i,v in handles.items():
        _indices([i],n);a=np.asarray(v,float)
        if i in fixed or a.shape!=(3,) or not np.isfinite(a).all():raise ValueError("Invalid or conflicting target handle")
        fixed[i]=a
    if not fixed:raise ValueError("Need constraints")
    i,j=e.T
    A=coo_matrix((np.ones(2*len(e)),(np.r_[i,j],np.r_[j,i])),shape=(n,n)).tocsr()
    L=diags(np.asarray(A.sum(1)).ravel())-A
    count,labels=connected_components(A,directed=False)
    k=np.array(sorted(fixed));free=np.setdiff1d(np.arange(n),k)
    if set(labels[k])!=set(range(count)):raise ValueError("Unconstrained connected component")
    q=p.copy();q[k]=np.asarray([fixed[x] for x in k])
    if len(free):solve=factorized(L[free][:,free].tocsc());boundary=L[free][:,k]@q[k]
    edge=p[i]-p[j];length=np.linalg.norm(edge,axis=1)
    energies=[]
    for step in range(iterations):
        current=q[i]-q[j]
        outer=current[:,:,None]*edge[:,None,:];cov=np.zeros((n,3,3))
        np.add.at(cov,i,outer);np.add.at(cov,j,outer)
        U,S,V=np.linalg.svd(cov);sign=np.linalg.det(U@V)
        U[:,:,-1]*=sign[:,None];R=U@V
        target=np.einsum("eij,ej->ei",(R[i]+R[j])/2,edge)
        rhs=np.zeros_like(p);np.add.at(rhs,i,target);np.add.at(rhs,j,-target)
        if len(free):q[free]=solve(rhs[free]-boundary)
        if not np.isfinite(q).all():raise ValueError("Invalid ARAP solve")
        d=q[i]-q[j]
        energy=float(.5*np.sum((d-np.einsum("eij,ej->ei",R[i],edge))**2+(d-np.einsum("eij,ej->ei",R[j],edge))**2))
        energies.append(energy)
    move=np.linalg.norm(q-p,axis=1);strain=abs(np.linalg.norm(q[i]-q[j],axis=1)/length-1)
    _,oldarea,_=_normals(p,f);_,newarea,_=_normals(q,f)
    area=newarea/oldarea
    if area.min()<min_area_ratio or max_move_m is not None and move.max()>max_move_m or max_edge_strain is not None and strain.max()>max_edge_strain:raise ValueError("ARAP exceeds displacement, strain or area budget")
    return q,dict(iterations=iterations,initial_energy=energies[0],final_energy=energies[-1],max_edge_strain=float(strain.max()),max_movement_m=float(move.max()),min_area_ratio=float(area.min()),max_constraint_error_m=float(np.max(abs(q[k]-np.asarray([fixed[x] for x in k])))),global_intersection_certified=False)
