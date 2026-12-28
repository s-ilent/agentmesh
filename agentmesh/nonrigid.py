"""Locally initialized nonrigid surface fitting with soft ARAP regularization.

Rest and target positions are metres in a common frame. No automatic pose,
semantic matching, or collision-free guarantee. Independent area samples
qualify geometry; exact source indexing is retained.
"""
import numpy as np
from scipy.sparse import coo_matrix, diags
from scipy.sparse.linalg import spsolve
from scipy.sparse.csgraph import connected_components
from .surface_deform import _mesh, _indices, _normals
from .registration import Surface, sample


def _bary(tri, points):
    a,b=tri[:,1]-tri[:,0],tri[:,2]-tri[:,0];c=points-tri[:,0]
    dot=lambda x,y:np.einsum('ij,ij->i',x,y)
    aa,ab,bb,ac,bc=dot(a,a),dot(a,b),dot(b,b),dot(a,c),dot(b,c)
    det=aa*bb-ab*ab
    if np.any(det<=0):raise ValueError('Degenerate correspondence')
    v=(bb*ac-ab*bc)/det;w=(aa*bc-ab*ac)/det
    return np.column_stack([1-v-w,v,w])


def fit(source,faces,target,target_faces,*,max_correspondence_m,max_distance_m,
        max_move_m,max_edge_strain,pins=(),handles=None,iterations=25,
        rigidity=1.,normal_dot_min=.3,min_coverage=.95,mode='complete',
        reverse_samples=256,validation_samples=256,huber_m=None,
        min_area_ratio=.2,min_normal_dot=.1,source_parts=None,target_parts=None,seed=23):
    """Alternate closest-surface data terms and local/global ARAP.

    `mode=partial` fits observations (target) to a larger source; only the
    target-to-source coverage is gated, unobserved geometry is regularized.
    Parts are explicit per-face integer labels, requiring separate vertex
    sets between parts. No silent automatic correspondence across parts.
    Handles are absolute positions; pins retain rest positions.
    """
    p,f,e=_mesh(source,faces);tp,tf,_=_mesh(target,target_faces);n=len(p)
    numbers=[max_correspondence_m,max_distance_m,max_move_m,max_edge_strain,rigidity,normal_dot_min,min_coverage,min_area_ratio,min_normal_dot]
    if not np.isfinite(numbers).all() or min(max_correspondence_m,max_distance_m,max_move_m,rigidity)<=0 or max_edge_strain<0 or not 0<=normal_dot_min<=1 or not 0<min_coverage<=1 or not 0<min_area_ratio<=1 or not 0<min_normal_dot<=1 or mode not in ('complete','partial'):
        raise ValueError('Invalid fitting budgets')
    if type(iterations) is not int or not 1<=iterations<=100 or any(type(x) is not int or not 16<=x<=10000 for x in (reverse_samples,validation_samples)):
        raise ValueError('Invalid iteration/sample budget')
    huber_m=max_distance_m*2 if huber_m is None else float(huber_m)
    if not np.isfinite(huber_m) or huber_m<=0:raise ValueError('Invalid Huber scale')
    sp=np.zeros(len(f),int) if source_parts is None else np.asarray(source_parts)
    dp=np.zeros(len(tf),int) if target_parts is None else np.asarray(target_parts)
    if sp.shape!=(len(f),) or dp.shape!=(len(tf),) or sp.dtype.kind not in 'iu' or dp.dtype.kind not in 'iu' or set(sp)!=set(dp):raise ValueError('Expected matching explicit part labels')
    assigned=np.zeros(n,bool)
    groups=[]
    for k in sorted(set(sp)):
        si=np.flatnonzero(sp==k);ti=np.flatnonzero(dp==k);vi=np.unique(f[si]);tv=np.unique(tf[ti])
        if assigned[vi].any():raise ValueError('Parts must not share source vertices')
        assigned[vi]=True
        # Compact submeshes for exact surface queries and independent samples.
        sm=np.searchsorted(vi,f[si]);tm=np.searchsorted(tv,tf[ti]);target_surface=Surface(tp[tv],tm)
        obs,on=sample(tp[tv],tm,reverse_samples,seed+int(k)%100000)
        groups.append((int(k),vi,sm,target_surface,obs,on))
    fixed={i:p[i].copy() for i in _indices(pins,n)}
    for i,v in (handles or {}).items():
        _indices([i],n);a=np.asarray(v,float)
        if i in fixed or a.shape!=(3,) or not np.isfinite(a).all():raise ValueError('Invalid or conflicting handle')
        fixed[i]=a
    k=np.array(sorted(fixed),int);free=np.setdiff1d(np.arange(n),k);q=p.copy()
    if len(k):q[k]=[fixed[i] for i in k]
    i,j=e.T;edge=p[i]-p[j];length=np.linalg.norm(edge,axis=1)
    A=coo_matrix((np.ones(2*len(e)),(np.r_[i,j],np.r_[j,i])),shape=(n,n)).tocsr();L=diags(np.asarray(A.sum(1)).ravel())-A
    nc,components=connected_components(A,directed=False)
    # Smoothly initialize explicit landmark displacements instead of moving
    # only the constrained vertices before testing the geometry budgets.
    for component in set(components[k]):
        ki=k[components[k]==component];fi=free[components[free]==component]
        if len(fi):q[fi]=p[fi]+spsolve(L[fi][:,fi].tocsc(),-(L[fi][:,ki]@(q[ki]-p[ki])))
    _,oldarea,oldnormal=_normals(p,f)
    def check(x):
        move=np.linalg.norm(x-p,axis=1);strain=abs(np.linalg.norm(x[i]-x[j],axis=1)/length-1)
        _,area,norm=_normals(x,f);ar=area/oldarea;dot=np.einsum('ij,ij->i',norm,oldnormal)
        if move.max()>max_move_m+1e-10 or strain.max()>max_edge_strain+1e-10 or ar.min()<min_area_ratio or dot.min()<min_normal_dot:raise ValueError('Fit exceeds movement, strain, area or orientation budget')
        return dict(max_movement_m=float(move.max()),max_edge_strain=float(strain.max()),min_area_ratio=float(ar.min()),min_normal_dot=float(dot.min()))
    def audit(x):
        reports=[]
        for label,vi,sm,T,obs,on in groups:
            S=Surface(x[vi],sm);a,an=sample(x[vi],sm,validation_samples,seed+100001+label%100000);b,bn=sample(T.p,T.f,validation_samples,seed+200001+label%100000)
            def direction(points,norm,surface):
                _,d,ids=surface.nearest(points);compatible=np.einsum('ij,ij->i',norm,surface.normal[ids])>=normal_dot_min
                return dict(rms_m=float(np.sqrt(np.mean(d*d))),p95_m=float(np.quantile(d,.95)),coverage=float(np.mean((d<=max_distance_m)&compatible)),samples=len(d))
            reports.append(dict(part=label,source_to_target=direction(a,an,T),target_to_source=direction(b,bn,S)))
        return reports
    initial=audit(p);history=[]
    check(q)
    for step in range(iterations):
        c,_,_=_normals(q,f);vn=np.zeros_like(q)
        for z in range(3):np.add.at(vn,f[:,z],c)
        vl=np.linalg.norm(vn,axis=1);vn/=np.maximum(vl[:,None],1e-16)
        rows=[];cols=[];vals=[];goals=[];weights=[];active=set()
        def add(ids,bary,goal,d,base):
            row=len(goals);rows.extend([row]*len(ids));cols.extend(ids);vals.extend(bary);goals.append(goal)
            weights.append(base*min(1.,huber_m/max(d,1e-15)));active.update(components[ids].tolist())
        for label,vi,sm,T,obs,on in groups:
            S=Surface(q[vi],sm)
            if mode=='complete':
                cp,d,idx=T.nearest(q[vi]);ok=(d<=max_correspondence_m)&(np.einsum('ij,ij->i',vn[vi],T.normal[idx])>=normal_dot_min)&(vl[vi]>1e-16)
                for z in np.flatnonzero(ok):add([vi[z]],[1.],cp[z],d[z],1.)
            cp,d,idx=S.nearest(obs);ok=(d<=max_correspondence_m)&(np.einsum('ij,ij->i',on,S.normal[idx])>=normal_dot_min)
            w=_bary(S.tri[idx[ok]],cp[ok])
            for z,bary in zip(np.flatnonzero(ok),w):add(vi[sm[idx[z]]],bary,obs[z],d[z],len(vi)/len(obs))
        if not goals or active|set(components[k])!=set(range(nc)):raise ValueError('Missing compatible observations or constraints for a component')
        B=coo_matrix((vals,(rows,cols)),shape=(len(goals),n)).tocsr();W=diags(weights);goals=np.asarray(goals)
        current=q[i]-q[j];outer=current[:,:,None]*edge[:,None,:];cov=np.zeros((n,3,3));np.add.at(cov,i,outer);np.add.at(cov,j,outer)
        U,_,V=np.linalg.svd(cov);U[:,:,-1]*=np.linalg.det(U@V)[:,None];R=U@V
        desired=np.einsum('eij,ej->ei',(R[i]+R[j])/2,edge);rhs=np.zeros_like(q);np.add.at(rhs,i,desired);np.add.at(rhs,j,-desired)
        H=rigidity*L+B.T@W@B;rhs=rigidity*rhs+B.T@(W@goals)
        proposal=q.copy()
        if len(free):proposal[free]=spsolve(H[free][:,free].tocsc(),rhs[free]-H[free][:,k]@q[k])
        if not np.isfinite(proposal).all():raise ValueError('Invalid nonrigid solve')
        # Bounded backtracking prevents a single local solve violating budgets.
        accepted=False
        for factor in (1.,.5,.25,.125,.0625,.03125):
            candidate=q+(proposal-q)*factor
            try:check(candidate)
            except ValueError:continue
            accepted=True;break
        if not accepted:break
        change=float(np.linalg.norm(candidate-q,axis=1).max());q=candidate
        history.append(dict(data_constraints=len(goals),max_update_m=change,step_scale=factor))
        if change<1e-7:break
    final=audit(q);metrics=check(q)
    for r in final:
        required=('source_to_target','target_to_source') if mode=='complete' else ('target_to_source',)
        if any(r[d]['coverage']<min_coverage for d in required):raise ValueError('Nonrigid sampled coverage gate failed')
    if len(k) and not np.array_equal(q[k],np.asarray([fixed[z] for z in k])):raise ValueError('Hard constraints changed')
    return q,dict(mode=mode,initial=initial,final=final,iterations=len(history),last_step=history[-1] if history else None,
                  **metrics,hard_constraints=len(k),max_constraint_error_m=0.,source_topology_preserved=True,global_intersection_certified=False)
