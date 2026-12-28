"""Repair authored rounded strips in place (on a copy), not rebuild housings.

Explicit ordered transverse rows, fixed tangent rails, analytic circular or
orthogonal elliptical sections. World-space dimensions. Geometry only;
UVs/attributes remain on the same loops and require review after edits.
"""
import numpy as np
from .refine import _static, _ids, _corner_normals, _angles
from .mesh_edit import _copy, _discard
from .mesh_inspect import evaluated, overlaps


def _row(ids,n):
    ids=list(ids)
    if len(ids)<3 or len(set(ids))!=len(ids) or any(type(i) is not int or not 0<=i<n for i in ids):
        raise ValueError('Expected an ordered transverse row of >=3 unique vertices')
    return ids


def trace_quad_strip(obj,face_indices,start_row):
    """Trace selected quad cells from one ordered boundary cross-section.

    Selection must be one rectangular, unbranched, open strip of quads.
    No automatic face classification. Vertex order follows start_row.
    """
    _static(obj);mesh=obj.data;ids=_ids(obj,face_indices)
    row=_row(start_row,len(mesh.vertices));rows=[row];remaining=set(ids)
    lookup={}
    for i in ids:
        vv=list(mesh.polygons[i].vertices)
        if len(vv)!=4:raise ValueError('Trace requires quad faces')
        for a,b in zip(vv,vv[1:]+vv[:1]):lookup.setdefault(tuple(sorted((a,b))),[]).append(i)
    used=set(row)
    while remaining:
        nxt=[];consumed=[]
        for a,b in zip(row,row[1:]):
            found=[i for i in lookup.get(tuple(sorted((a,b))),[]) if i in remaining]
            if len(found)!=1:raise ValueError('Strip has fork, gap or nonboundary starting row')
            i=found[0];vv=list(mesh.polygons[i].vertices);k=vv.index(a)
            if vv[(k+1)%4]==b:aa,bb=vv[(k-1)%4],vv[(k+2)%4]
            elif vv[(k-1)%4]==b:aa,bb=vv[(k+1)%4],vv[(k+2)%4]
            else:raise ValueError('Invalid quad adjacency')
            if nxt and nxt[-1]!=aa:raise ValueError('Inconsistent strip cross-section')
            if not nxt:nxt.append(aa)
            nxt.append(bb);consumed.append(i)
        if len(set(consumed))!=len(consumed) or len(set(nxt))!=len(nxt) or used.intersection(nxt):raise ValueError('Strip revisits face or vertex')
        rows.append(nxt);remaining.difference_update(consumed);used.update(nxt);row=nxt
    if len(rows)<2:raise ValueError('Need two or more rows')
    return rows


def _unit_rows(x,count):
    a=np.asarray(x,float)
    if a.shape==(3,):a=np.tile(a,(count,1))
    if a.shape!=(count,3) or not np.isfinite(a).all():raise ValueError('Expected one normal or one normal per row')
    l=np.linalg.norm(a,axis=1)
    if np.any(l<1e-12):raise ValueError('Undefined support normal')
    return a/l[:,None]


def _sections(p,rows,n0,n1,mode,tolerance,parameters):
    """Analytic sections constrained by existing rails, never a free fit."""
    targets=p.copy();metrics=[]
    for i,row in enumerate(rows):
        a,b=p[row[0]],p[row[-1]];u,v=n0[i],n1[i]
        dot=float(np.clip(u@v,-1,1));angle=float(np.arccos(dot));delta=b-a
        if not np.deg2rad(5)<angle<np.deg2rad(175):raise ValueError('Support normals too nearly parallel or opposite')
        if mode=='circle':
            diff=v-u;r=float(delta@diff/(diff@diff));r0=r1=r
            w=(v-dot*u)/np.sin(angle);t=parameters*angle
            direction=np.cos(t)[:,None]*u+np.sin(t)[:,None]*w
            displacement=r*direction
        else:
            if abs(dot)>1e-6:raise ValueError('Elliptical mode requires orthogonal support normals')
            r0=float(-delta@u);r1=float(delta@v)
            t=parameters*np.pi/2;displacement=r0*np.cos(t)[:,None]*u+r1*np.sin(t)[:,None]*v
        if min(abs(r0),abs(r1))<1e-6 or r0*r1<=0:raise ValueError('Incompatible signed section radii')
        c0=a-r0*u;c1=b-r1*v;closure=float(np.linalg.norm(c0-c1))
        if closure>tolerance:raise ValueError('Existing rails do not admit requested tangent section')
        center=(c0+c1)/2;q=center+displacement
        q[0]=a;q[-1]=b;targets[row]=q
        metrics.append(dict(row=i,radii_m=[r0,r1],support_angle_deg=float(np.rad2deg(angle)),rail_closure_m=closure,
                            rms_before_m=float(np.sqrt(np.mean(np.sum((p[row]-q)**2,axis=1))))))
    return targets,metrics


def _shade_extrusion(obj,rows,selected,points,n0,n1,records,fractions,matrix,tolerance):
    """Analytic split normals only for a translational extrusion.

    Variable-profile strips must use their own surface shading; section
    normals alone are not the surface normals of a changing sweep.
    """
    if np.max(np.linalg.norm(n0-n0[0],axis=1))>1e-6 or np.max(np.linalg.norm(n1-n1[0],axis=1))>1e-6:raise ValueError('Analytic shading requires constant support normals')
    u,v=n0[0],n1[0];axis=np.cross(u,v);axis/=np.linalg.norm(axis)
    ref=points[rows[0]];stations=[]
    for row in rows:
        offset=points[row[0]]-ref[0];stations.append(float(offset@axis))
        if np.linalg.norm(offset-(offset@axis)*axis)>tolerance or np.linalg.norm(points[row]-ref-offset,axis=1).max()>tolerance:raise ValueError('Analytic shading requires identical translated sections')
    steps=np.diff(stations)
    if not (np.all(steps>tolerance) or np.all(steps<-tolerance)):raise ValueError('Invalid extrusion stations')
    a=abs(records[0]['radii_m'][0]);b=abs(records[0]['radii_m'][1]);angle=np.arccos(np.clip(u@v,-1,1));w=(v-(u@v)*u)/np.sin(angle)
    t=fractions*angle;norm=np.cos(t)[:,None]*u/a+np.sin(t)[:,None]*w/b
    norm/=np.linalg.norm(norm,axis=1)[:,None]
    mapping={j:n for row in rows for j,n in zip(row,norm)}
    mesh=obj.data;old=_corner_normals(obj);want=old.copy();chosen=np.zeros(len(old),bool)
    linear=matrix[:3,:3];inv=np.linalg.inv(linear)
    for i in selected:
        for j in mesh.polygons[i].loop_indices:
            n=mapping[mesh.loops[j].vertex_index]@linear;n/=np.linalg.norm(n)
            if n@np.asarray(mesh.polygons[i].normal)<=0:raise ValueError('Support normal points behind corrected face')
            want[j]=n;chosen[j]=True
    # Native custom-normal setter can split smooth fans. Check both the
    # intended result and unchanged unselected directions in world space.
    mesh.normals_split_custom_set(want.tolist());mesh.update()
    actual=_corner_normals(obj)
    err=float(_angles(want[chosen]@inv,actual[chosen]@inv).max());other=float(_angles(old[~chosen]@inv,actual[~chosen]@inv).max())
    if max(err,other)>.15:raise ValueError('Analytic normal correction exceeded angular gate')
    return dict(selected_corners=int(chosen.sum()),max_target_normal_error_deg=err,max_unselected_normal_change_deg=other,extruded_profile_only=True)


def refine_strip(obj,rows,start_normals,end_normals,*,mode='circle',parameters=None,
                 preserve_end_rows=True,pinned_vertices=(),rail_tolerance_m=2e-6,
                 max_move_m,max_edge_strain=.15,min_normal_dot=.5,analytic_normals=False):
    """Replace irregular profile spacing/curvature with tangent arc sections.

    Each row contains the vertices across the rounded transition. Endpoints
    are the existing tangent rails and remain exactly fixed. Input support
    normals are world-space, signed outward; negative signed radii support
    concave sections too. Circular or orthogonal elliptical cross-sections.
    Interior vertices cannot belong to unrelated polygons unless pinned.
    End rows remain fixed by default (must already satisfy target profile).
    Parameters are shared monotonic arc fractions; default uniform angle.
    No general surface C1 guarantee along a varying rail, no topology edits.
    """
    matrix=_static(obj)
    if obj.data.has_custom_normals:raise ValueError('Clear/re-author custom normals before geometry edit')
    if mode not in ('circle','ellipse') or not np.isfinite([rail_tolerance_m,max_move_m,max_edge_strain,min_normal_dot]).all() or rail_tolerance_m<=0 or max_move_m<=0 or max_edge_strain<0 or not 0<min_normal_dot<=1:raise ValueError('Invalid section mode or edit limits')
    mesh=obj.data;rows=[_row(x,len(mesh.vertices)) for x in rows]
    if len(rows)<2 or len({len(x) for x in rows})!=1 or len(set(sum(rows,[])))!=sum(map(len,rows)):raise ValueError('Expected disjoint equal-width rows')
    flat=set(sum(rows,[]));m=len(rows[0]);n=len(rows)
    fractions=np.linspace(0,1,m) if parameters is None else np.asarray(parameters,float)
    if fractions.shape!=(m,) or not np.isfinite(fractions).all() or fractions[0]!=0 or fractions[-1]!=1 or np.any(np.diff(fractions)<=0):raise ValueError('Invalid section parameters')
    # Exact grid topology: each cell is one quad or two triangles. Use
    # incidence to exclude stray polygons touching movable strip vertices.
    face_map={};incident=[set() for _ in mesh.vertices]
    for f in mesh.polygons:
        key=frozenset(f.vertices);face_map.setdefault(key,[]).append(f.index)
        for j in f.vertices:incident[j].add(f.index)
    selected=set()
    from itertools import combinations
    for a,b in zip(rows,rows[1:]):
        for j in range(m-1):
            cell=(a[j],a[j+1],b[j+1],b[j]);key=frozenset(cell)
            ids=face_map.get(key,[])
            if len(ids)==1:
                vv=list(mesh.polygons[ids[0]].vertices)
                edge=lambda x:{frozenset((i,j)) for i,j in zip(x,x[1:]+x[:1])}
                if edge(vv)!=edge(list(cell)):raise ValueError('Quad order does not match strip grid')
            elif not ids:
                ids=[i for t in combinations(cell,3) for i in face_map.get(frozenset(t),[])]
                if len(ids)!=2:raise ValueError('Missing or ambiguous strip cell')
                common=set(mesh.polygons[ids[0]].vertices)&set(mesh.polygons[ids[1]].vertices)
                if common not in ({cell[0],cell[2]},{cell[1],cell[3]}):raise ValueError('Invalid cell triangulation')
            else:raise ValueError('Duplicate strip faces')
            if selected.intersection(ids):raise ValueError('Strip reuses faces')
            selected.update(ids)
    pins=set(pinned_vertices)
    if any(type(i) is not int or not 0<=i<len(mesh.vertices) for i in pins):raise ValueError('Invalid pinned vertex')
    pins.update(i for row in rows for i in (row[0],row[-1]))
    if preserve_end_rows:pins.update(rows[0]+rows[-1])
    for i in flat-pins:
        if incident[i]-selected:raise ValueError('Movable vertex belongs to unrelated faces; pin or isolate it')
    p,f=evaluated(obj)
    if overlaps(p,f)['pair_count']:raise ValueError('Source has detected nonadjacent intersections')
    n0,n1=_unit_rows(start_normals,n),_unit_rows(end_normals,n)
    q,records=_sections(p,rows,n0,n1,mode,rail_tolerance_m,fractions)
    analytic=q.copy()
    if pins and np.linalg.norm(q[list(pins)]-p[list(pins)],axis=1).max()>rail_tolerance_m:raise ValueError('Pinned section does not already satisfy target profile')
    q[list(pins)]=p[list(pins)]
    move=np.linalg.norm(q-p,axis=1)
    if move.max()>max_move_m:raise ValueError('Section correction exceeds movement budget')
    edges=np.array([tuple(e.vertices) for e in mesh.edges]);length=np.linalg.norm(p[edges[:,1]]-p[edges[:,0]],axis=1)
    if np.any(length<1e-12):raise ValueError('Degenerate source edge')
    strain=float(np.max(abs(np.linalg.norm(q[edges[:,1]]-q[edges[:,0]],axis=1)/length-1)))
    if strain>max_edge_strain:raise ValueError('Section correction exceeds strain budget')
    def normals(x,t):
        a=x[t];v=np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]);l=np.linalg.norm(v,axis=1)
        if np.any(l<1e-14):raise ValueError('Collapsed triangle')
        return v/l[:,None]
    dot=float(np.einsum('ij,ij->i',normals(p,f),normals(q,f)).min())
    if dot<min_normal_dot:raise ValueError('Section correction folds triangles')
    cp=_copy(obj,obj.name+'.rounded-refine')
    try:
        inv=np.linalg.inv(matrix[:3,:3]);local=(q-matrix[:3,3])@inv.T
        for i in flat-pins:cp.data.vertices[i].co=local[i]
        cp.data.update()
        import bpy
        bpy.context.view_layer.update();actual,ff=evaluated(cp)
        if overlaps(actual,ff)['pair_count']:raise ValueError('Refinement creates detected nonadjacent intersections')
        # Test actual triangulation against old face orientation; quad
        # diagonals may legitimately change after correction.
        cp.data.calc_loop_triangles();mesh.update()
        actual_n=normals(actual,ff)
        linear=matrix[:3,:3];old_face=np.array([tuple(x.normal) for x in mesh.polygons])@np.linalg.inv(linear)
        old_face/=np.linalg.norm(old_face,axis=1)[:,None]
        fi=np.array([t.polygon_index for t in cp.data.loop_triangles])
        if len(fi)!=len(ff) or not np.array_equal(ff,np.array([tuple(t.vertices) for t in cp.data.loop_triangles])):raise ValueError('Unexpected evaluated triangulation')
        # For warped original quads use a conservative local orientation gate.
        actual_dot=float(np.einsum('ij,ij->i',actual_n,old_face[fi]).min())
        if actual_dot<min_normal_dot:raise ValueError('Corrected triangle orientation exceeds limit')
        fixed=sorted(set(range(len(p)))-(flat-pins))
        fixed_error=float(np.max(np.linalg.norm(actual[fixed]-p[fixed],axis=1)))
        if fixed_error>1e-7 or any(tuple(cp.data.vertices[i].co)!=tuple(mesh.vertices[i].co) for i in fixed):raise ValueError('Fixed vertex position changed')
        target_error=float(np.max(np.linalg.norm(actual-q,axis=1)))
        if target_error>max(rail_tolerance_m,1e-7):raise ValueError('Actual section deviates from target')
        for rec,row in zip(records,rows):rec['rms_after_m']=float(np.sqrt(np.mean(np.sum((actual[row]-analytic[row])**2,axis=1))))
        shading=_shade_extrusion(cp,rows,selected,actual,n0,n1,records,fractions,matrix,rail_tolerance_m) if analytic_normals else None
        return cp,dict(mode=mode,rows=n,vertices_per_row=m,selected_faces=len(selected),fixed_vertices=len(fixed),
                       max_move_m=float(move.max()),max_edge_strain=strain,min_triangle_normal_dot=min(dot,actual_dot),
                       max_target_error_m=target_error,max_fixed_world_error_m=fixed_error,sections=records,analytic_shading=shading,source_unchanged=True,topology_changed=False,
                       detected_nonadjacent_intersections=0,global_tangency_certified=False,rebake_required=True)
    except Exception:_discard(cp);raise
