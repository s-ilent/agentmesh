"""Continuous grooves/ridges on a closed, explicitly selected prismatic quad belt.

Replace only the belt faces between two existing matched vertex loops. Each
profile station is a true offset of the original supporting face planes,
with a miter at each longitudinal corner. No booleans, global remesh, UV
reconstruction or automatic seam detection. Blender 4.5; metres.
"""
import numpy as np
import bpy
from .refine import _static
from .recess_detail import _pre_uv
from .mesh_edit import _copy,_discard
from .mesh_inspect import overlaps
from .core import diagnostics


def _loops(mesh,a,b):
    a,b=list(a),list(b)
    if not 3<=len(a)<=2048 or len(a)!=len(b) or len(set(a+b))!=2*len(a) or any(type(i) is not int or not 0<=i<len(mesh.vertices) for i in a+b):
        raise ValueError('Expected two disjoint, ordered equal-size closed rails')
    cells={}; wanted=[]
    for i in range(len(a)):
        j=(i+1)%len(a);q=[a[i],a[j],b[j],b[i]]
        wanted.append(q);cells[frozenset(q)]=[]
    for f in mesh.polygons:
        key=frozenset(f.vertices)
        if key in cells:cells[key].append(f.index)
    chosen=[];reverse=[]
    for q in wanted:
        ids=cells[frozenset(q)]
        if len(ids)!=1:raise ValueError('Belt requires exactly one quad per rail cell')
        f=list(mesh.polygons[ids[0]].vertices);k=f.index(q[0]);f=f[k:]+f[:k]
        if f==q:reverse.append(False)
        elif f==q[:1]+q[:0:-1]:reverse.append(True)
        else:raise ValueError('Belt quad order does not match rails')
        chosen.append(ids[0])
    if len(set(chosen))!=len(chosen) or len(set(reverse))!=1:raise ValueError('Inconsistent belt winding')
    return a,b,chosen,reverse[0]


def trace_belt(obj,face_indices,*,direction=(0,0,1)):
    """Recover the two ordered rails from an explicitly selected quad belt.

    No automatic face classification. Direction is object-local and chooses
    which rail comes first. A branched, incomplete or multi-row patch rejects.
    """
    from collections import Counter,defaultdict
    _static(obj);mesh=obj.data;ids=list(face_indices)
    if not 3<=len(ids)<=2048 or len(set(ids))!=len(ids) or any(type(i) is not int or not 0<=i<len(mesh.polygons) for i in ids):raise ValueError('Invalid explicit belt face selection')
    n=np.asarray(direction,float)
    if n.shape!=(3,) or not np.isfinite(n).all() or np.linalg.norm(n)<1e-12:raise ValueError('Invalid belt direction')
    n/=np.linalg.norm(n);counts=Counter()
    for i in ids:
        f=list(mesh.polygons[i].vertices)
        if len(f)!=4:raise ValueError('Belt selection requires quads')
        counts.update(tuple(sorted((a,b))) for a,b in zip(f,f[1:]+f[:1]))
    if max(counts.values())>2:raise ValueError('Nonmanifold belt selection')
    adj=defaultdict(list)
    for (a,b),c in counts.items():
        if c==1:adj[a].append(b);adj[b].append(a)
    if not adj or any(len(x)!=2 for x in adj.values()):raise ValueError('Belt boundary is not closed loops')
    remaining=set(adj);loops=[]
    while remaining:
        start=min(remaining);loop=[start];last=start;cur=min(adj[start])
        while cur!=start:
            if cur not in remaining or cur in loop:raise ValueError('Boundary loops intersect')
            loop.append(cur);nxt=[x for x in adj[cur] if x!=last]
            if len(nxt)!=1:raise ValueError('Branched boundary')
            last,cur=cur,nxt[0]
        remaining.difference_update(loop);loops.append(loop)
    if len(loops)!=2 or len(loops[0])!=len(loops[1]) or len(loops[0])!=len(ids):raise ValueError('Expected one closed row of quads between two rails')
    p=np.array([tuple(v.co) for v in mesh.vertices]);loops.sort(key=lambda x:float(p[x].mean(0)@n))
    a,other=loops;B=set(other);b=[]
    for i in a:
        found=[j for j in B if counts.get(tuple(sorted((i,j))),0)==2]
        if len(found)!=1:raise ValueError('Ambiguous transverse edge')
        b.append(found[0])
    if len(set(b))!=len(a):raise ValueError('Rails do not match')
    if abs((p[b].mean(0)-p[a].mean(0))@n)<1e-8:raise ValueError('Direction does not distinguish rails')
    a,b,chosen,_=_loops(mesh,a,b)
    if set(chosen)!=set(ids):raise ValueError('Selection differs from traced belt')
    return a,b


def _area(p,axis):
    # Recenter to avoid cancellation for parts away from the origin.
    q=p-p[0]
    return float(np.cross(q,np.roll(q,-1,axis=0)).sum(0)@axis/2)


def _ring_simple(p,axis,tol):
    """Reject non-adjacent intersecting projected edges, including touches."""
    x=p[1]-p[0];x/=np.linalg.norm(x);y=np.cross(axis,x)
    q=np.column_stack([(p-p[0])@x,(p-p[0])@y]);r=np.roll(q,-1,axis=0)
    def cross(a,b):return a[...,0]*b[...,1]-a[...,1]*b[...,0]
    for i in range(len(q)):
        j=np.arange(i+2,len(q))
        if i==0:j=j[j!=len(q)-1]
        if not len(j):continue
        a,b=q[i],r[i];c,d=q[j],r[j]
        e=b-a;f=d-c
        s=cross(e,c-a);t=cross(e,d-a);u=cross(f,a-c);v=cross(f,b-c)
        near=tol*max(np.linalg.norm(e),1e-9);near2=tol*np.linalg.norm(f,axis=1)
        box=np.all(np.maximum(np.minimum(a,b),np.minimum(c,d))<=np.minimum(np.maximum(a,b),np.maximum(c,d))+tol,axis=1)
        hit=box&(np.minimum(s,t)<=near)&(np.maximum(s,t)>=-near)&(np.minimum(u,v)<=near2)&(np.maximum(u,v)>=-near2)
        if np.any(hit):raise ValueError('Offset ring intersects itself')


def seam_profile(width_m,depth_m,*,belt_width_m,bevel_m=0.,floor_material_index=None):
    """Centered trapezoidal groove (positive depth) or ridge (negative).

    Width includes both slopes. A vertical wall needs duplicate axial
    coordinates, which the general profile supports. Return authored
    internal stations; boundary stations at 0 and belt_width are implicit.
    """
    if not np.isfinite([width_m,depth_m,belt_width_m,bevel_m]).all() or not 0<width_m<belt_width_m or depth_m==0 or not 0<=bevel_m<width_m/2:raise ValueError('Invalid seam dimensions')
    a=(belt_width_m-width_m)/2;b=a+width_m;d=-depth_m
    rows=[dict(at_m=a,offset_m=0.),dict(at_m=a+bevel_m,offset_m=d),dict(at_m=b-bevel_m,offset_m=d),dict(at_m=b,offset_m=0.)]
    if floor_material_index is not None:rows[2]['material_index']=floor_material_index
    return rows


def rounded_seam_profile(width_m,depth_m,*,belt_width_m,lip_radius_m,bottom_radius_m,segments=8,floor_material_index=None):
    """Centered U profile with sampled quarter-circle lips and bottom fillets.

    Signed depth: positive groove, negative raised ridge. Each radius is
    measured in the axial/support-plane normal section, not a certified 3D
    corner fillet. Smooth curved bands and sharp-free tangential junctions.
    """
    w,D,W,r,b=map(float,(width_m,abs(depth_m),belt_width_m,lip_radius_m,bottom_radius_m))
    if not np.isfinite([w,D,W,r,b]).all() or not 0<w<W or min(r,b)<=0 or 2*(r+b)>=w or r+b>=D or type(segments) is not int or not 2<=segments<=12:raise ValueError('Invalid rounded seam profile')
    a=(W-w)/2;sign=-np.sign(depth_m)
    left=[(a,0.)]
    for i in range(1,segments+1):
        t=np.pi*i/(2*segments);left.append((a+r*np.sin(t),r*(1-np.cos(t))))
    left.append((a+r,D-b))
    for i in range(1,segments+1):
        t=np.pi*i/(2*segments);left.append((a+r+b*(1-np.cos(t)),D-b+b*np.sin(t)))
    # Mirror about the axial center. The destination of the central band
    # owns its material; both sides carry smooth shading for arc strips.
    full=left+[(W-z,d) for z,d in left[::-1]]
    rows=[dict(at_m=float(z),offset_m=float(sign*d),smooth=True) for z,d in full]
    if floor_material_index is not None:rows[len(left)]['material_index']=floor_material_index
    return rows


def refine_belt(obj,rail_a,rail_b,profile,*,max_offset_m,max_miter=3.,tolerance_m=1e-6,crease_deg=35.):
    """Insert an authored axial/normal profile around a prismatic belt.

    rail_b is a rigid translation of rail_a. Both lie in cross-section
    planes perpendicular to that translation. Positive offset raises a
    ridge, negative offset recesses a groove. Profile stations are absolute
    axial distances from rail_a in metres, strictly inside the band;
    equal consecutive axial distances produce vertical steps. Each band's
    material/smooth override belongs to its destination station. Boundary
    stations preserve source material and smooth flag. Source pre-UV only.
    """
    _pre_uv(obj);M=_static(obj)
    if not np.allclose(M[:3,:3].T@M[:3,:3],np.eye(3),atol=1e-6,rtol=0):raise ValueError('Apply scale before belt refinement')
    if not np.isfinite([max_offset_m,max_miter,tolerance_m,crease_deg]).all() or max_offset_m<=0 or max_miter<1 or tolerance_m<=0 or not 0<crease_deg<180:raise ValueError('Invalid belt limits')
    mesh=obj.data;mesh.update();a,b,ids,reverse=_loops(mesh,rail_a,rail_b)
    p=np.array([tuple(v.co) for v in mesh.vertices],float);A=p[a];B=p[b]
    delta=(B-A).mean(0);width=float(np.linalg.norm(delta))
    if width<=4*tolerance_m:raise ValueError('Belt too narrow')
    axis=delta/width
    if np.max(np.linalg.norm(B-A-delta,axis=1))>tolerance_m or np.max(abs((A-A[0])@axis))>tolerance_m:raise ValueError('Expected matching translated planar rails')
    e=np.roll(A,-1,axis=0)-A;length=np.linalg.norm(e,axis=1)
    if min(length)<=4*tolerance_m:raise ValueError('Degenerate rail segment')
    normal=np.cross(e,axis);normal/=np.linalg.norm(normal,axis=1)[:,None]
    if reverse:normal=-normal
    actual=np.array([tuple(mesh.polygons[i].normal) for i in ids])
    if np.min(np.einsum('ij,ij->i',actual,normal))<1-1e-6:raise ValueError('Source belt faces do not match supporting planes')
    prev=np.roll(normal,1,axis=0);dot=np.einsum('ij,ij->i',prev,normal)
    if np.any(dot<-1+1e-8):raise ValueError('Reversing rail corner')
    miter=(prev+normal)/(1+dot[:,None]);ml=np.linalg.norm(miter,axis=1)
    if ml.max()>max_miter:raise ValueError('Corner miter exceeds bound')
    before=diagnostics(obj);mesh.calc_loop_triangles();tri=np.array([tuple(t.vertices) for t in mesh.loop_triangles],int)
    if before['nonmanifold_edges'] or before['degenerate_faces'] or before['volume_m3']<=0 or overlaps(p,tri)['pair_count']:raise ValueError('Expected valid closed source solid')
    _ring_simple(A,axis,tolerance_m);base_area=abs(_area(A,axis))
    stations=[(0.,0.,None,None)]
    for row in profile:
        z=float(row['at_m']);d=float(row['offset_m']);m=row.get('material_index');s=row.get('smooth')
        if not np.isfinite([z,d]).all() or not tolerance_m<z<width-tolerance_m or z<stations[-1][0] or (z==stations[-1][0] and d==stations[-1][1]) or abs(d)>max_offset_m:raise ValueError('Invalid station position/offset')
        if m is not None and (type(m) is not int or not 0<=m<max(1,len(mesh.materials))):raise ValueError('Invalid material index')
        if s is not None and type(s) is not bool:raise ValueError('Invalid smooth flag')
        stations.append((z,d,m,s))
    if not 2<=len(stations)<=65 or not any(s[1] for s in stations):raise ValueError('Expected bounded nontrivial profile')
    stations.append((width,0.,None,None))
    for i in range(1,len(stations)-1):
        if stations[i-1][0]==stations[i][0]==stations[i+1][0]:raise ValueError('Repeated axial step may fold back')
    verts=p.tolist();rings=[a];sections=[A];area=[base_area]
    for z,d,_,_ in stations[1:-1]:
        q=A+z*axis+d*miter
        if np.min(np.einsum('ij,ij->i',np.roll(q,-1,axis=0)-q,e)/length**2)<=1e-5:raise ValueError('Offset reverses or collapses rail segment')
        _ring_simple(q,axis,tolerance_m)
        ar=abs(_area(q,axis))
        if ar<=tolerance_m**2:raise ValueError('Collapsed offset cross-section')
        rings.append(list(range(len(verts),len(verts)+len(q))));verts.extend(q.tolist());sections.append(q);area.append(ar)
    rings.append(b);sections.append(B);area.append(base_area)
    faces=[];mats=[];smooth=[];removed=set(ids)
    for f in mesh.polygons:
        if f.index not in removed:faces.append(list(f.vertices));mats.append(f.material_index);smooth.append(f.use_smooth)
    untouched=len(faces);sharp={tuple(sorted(e.vertices)) for e in mesh.edges if e.use_edge_sharp};sharp_ring=set()
    # Preserve long corner creases and break shading at profile corners.
    slopes=np.array([[q[0]-s[0],q[1]-s[1]] for s,q in zip(stations,stations[1:])]);slopes/=np.linalg.norm(slopes,axis=1)[:,None]
    for k in range(1,len(rings)-1):
        if slopes[k-1]@slopes[k]<np.cos(np.deg2rad(crease_deg)):sharp_ring.add(k)
    for k,(r,t) in enumerate(zip(rings,rings[1:])):
        _,_,m,s=stations[k+1]
        for i,j in zip(range(len(a)),np.roll(np.arange(len(a)),-1)):
            f=[r[i],r[j],t[j],t[i]]
            if reverse:f=f[::-1]
            orig=mesh.polygons[ids[i]];faces.append(f);mats.append(orig.material_index if m is None else m);smooth.append(orig.use_smooth if s is None else s)
            if dot[i]<np.cos(np.deg2rad(crease_deg)) or tuple(sorted((a[i],b[i]))) in sharp:sharp.add(tuple(sorted((r[i],t[i]))))
    for k in sharp_ring:
        r=rings[k]
        sharp.update(tuple(sorted((r[i],r[(i+1)%len(r)]))) for i in range(len(r)))
    # Independent swept cross-sectional area integral (quadratic in offset).
    expected=0.
    for k in range(len(stations)-1):
        dz=stations[k+1][0]-stations[k][0]
        expected+=dz*((area[k]+4*abs(_area((sections[k]+sections[k+1])/2,axis))+area[k+1])/6-base_area)
    cp=_copy(obj,obj.name+'.belt-detail');copied=cp.data;new=bpy.data.meshes.new(mesh.name+'.belt-detail')
    try:
        new.from_pydata(verts,[],faces);new.update()
        if new.validate(verbose=False):raise ValueError('Generated mesh required repair')
        for m in mesh.materials:new.materials.append(m)
        for f,m,s in zip(new.polygons,mats,smooth):f.material_index=m;f.use_smooth=s
        for edge in new.edges:
            if tuple(sorted(edge.vertices)) in sharp:edge.use_edge_sharp=True
        cp.data=new
        if copied.users==0:bpy.data.meshes.remove(copied)
        bpy.context.view_layer.update();after=diagnostics(cp)
        pp=np.array([tuple(v.co) for v in new.vertices]);new.calc_loop_triangles();ff=np.array([tuple(t.vertices) for t in new.loop_triangles],int)
        if after['nonmanifold_edges'] or after['degenerate_faces'] or after['volume_m3']<=0 or overlaps(pp,ff)['pair_count']:raise ValueError('Invalid belt solid or detected nonadjacent intersection')
        if not np.array_equal(p,pp[:len(p)]) or [list(f.vertices) for f in new.polygons[:untouched]]!=faces[:untouched]:raise ValueError('Unrelated geometry changed')
        actual=after['volume_m3']-before['volume_m3']
        if abs(actual-expected)>max(1e-11,abs(expected)*1e-4,before['volume_m3']*3e-7):raise ValueError('Swept volume mismatch')
        err=0.
        for k,r in enumerate(rings[1:-1],1):
            z,d,_,_=stations[k];q=pp[r]-A-z*axis
            err=max(err,float(np.max(abs(np.einsum('ij,ij->i',q,normal)-d))),float(np.max(abs(np.einsum('ij,ij->i',q,prev)-d))))
        if err>tolerance_m:raise ValueError('Actual offset outside tolerance')
        return cp,dict(belt_width_m=width,source_belt_faces=len(ids),profile_stations=len(stations),preserved_vertices=len(p),preserved_faces=untouched,max_miter=float(ml.max()),max_actual_offset_error_m=err,volume_delta_m3=actual,expected_volume_delta_m3=expected,detected_nonadjacent_intersections=0,before=before,after=after,source_unchanged=True,global_wall_thickness_certified=False)
    except Exception:
        assigned=cp.data==new;_discard(cp)
        if not assigned and new.users==0:bpy.data.meshes.remove(new)
        raise
