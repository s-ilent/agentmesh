"""Metric paths, loop fitting and parallel-transport sweep meshes.

Open paths only for capped sweeps; no silent self-intersection repair.
All positions are metres; returned arrays are independent of Blender.
"""
import numpy as np
import math

def points(a,dim=3,minimum=2):
    p=np.asarray(a,float)
    if p.ndim!=2 or p.shape[1]!=dim or len(p)<minimum or not np.isfinite(p).all():
        raise ValueError("Invalid finite point array")
    return p

def unit(v):
    n=np.linalg.norm(v,axis=-1,keepdims=True)
    if np.any(n<=1e-12):raise ValueError("Zero length vector")
    return v/n

def resample(path,count,*,closed=False):
    p=points(path)
    if type(count) is not int or count<(3 if closed else 2):raise ValueError("Invalid sample count")
    q=np.r_[p,p[:1]] if closed else p
    lengths=np.linalg.norm(np.diff(q,axis=0),axis=1)
    if np.any(lengths<=1e-12):raise ValueError("Repeated path points")
    t=np.r_[0,np.cumsum(lengths)]
    target=np.linspace(0,t[-1],count,endpoint=not closed)
    return np.column_stack([np.interp(target,t,q[:,i]) for i in range(3)])

def bezier(control,count=32):
    p=points(control,minimum=4)
    if len(p)!=4 or type(count) is not int or count<2:raise ValueError("Cubic Bezier requires four controls")
    t=np.linspace(0,1,count)[:,None];s=1-t
    return s**3*p[0]+3*s*s*t*p[1]+3*s*t*t*p[2]+t**3*p[3]

def catenary(start,end,sag,count=32):
    """Equal-height endpoints, vertical Z sag. Exact catenary in the vertical
    plane; solve a*(cosh(span/(2*a))-1)=sag by bisection."""
    a,b=points([start,end]);delta=b-a
    span=np.linalg.norm(delta[:2])
    if span<=1e-9 or abs(delta[2])>1e-9 or not np.isfinite(sag) or sag<=0 or type(count) is not int or count<2:raise ValueError("Expected equal-height endpoints and positive sag")
    # Dimensionless u=span/(2*a); restrict to well-conditioned range.
    def f(u):return span/(2*u)*(2*np.sinh(u/2)**2)
    lo,hi=1e-10,40.
    if not f(lo)<sag<f(hi):raise ValueError("Sag outside numerical range")
    for _ in range(80):
        mid=(lo+hi)/2
        if f(mid)<sag:lo=mid
        else:hi=mid
    u=(lo+hi)/2;t=np.linspace(0,1,count);p=a+t[:,None]*delta
    p[:,2]+=span/(2*u)*(np.cosh((2*t-1)*u)-np.cosh(u))
    return p

def helix(radius,pitch,turns,*,samples_per_turn=32):
    if not np.isfinite([radius,pitch,turns]).all() or radius<=0 or pitch==0 or turns<=0 or type(samples_per_turn) is not int or samples_per_turn<8:raise ValueError("Invalid helix")
    t=np.linspace(0,turns,math.ceil(turns*samples_per_turn)+1)
    return np.c_[radius*np.cos(2*np.pi*t),radius*np.sin(2*np.pi*t),pitch*t]

def fit_circle(loop,*,regularize=False):
    """Best-fit plane and algebraic circle. Returns fit residuals and points.
    Regularize preserves input winding and starts at the first vertex angle.
    No automatic mesh mutation; caller chooses whether to apply the result."""
    p=points(loop,minimum=3);center=p.mean(0)
    _,s,v=np.linalg.svd(p-center,full_matrices=False)
    if s[1]<s[0]*1e-9:raise ValueError("Collinear circle points")
    axes=v[:2].T;xy=(p-center)@axes
    A=np.c_[2*xy,np.ones(len(xy))];r=np.linalg.lstsq(A,(xy*xy).sum(1),rcond=None)[0]
    if np.linalg.matrix_rank(A)<3:raise ValueError("Ill-conditioned circle")
    radius=float(np.sqrt(r[2]+r[:2]@r[:2]));q=xy-r[:2]
    angle=np.unwrap(np.arctan2(q[:,1],q[:,0]))
    if regularize:
        winding=np.sign(np.sum(q[:,0]*np.roll(q[:,1],-1)-q[:,1]*np.roll(q[:,0],-1)))
        if winding==0:raise ValueError("Ambiguous loop winding")
        angle=angle[0]+winding*np.arange(len(p))*2*np.pi/len(p)
    out=center+(r[:2]+radius*np.c_[np.cos(angle),np.sin(angle)])@axes.T
    return out,dict(center=(center+r[:2]@axes.T).tolist(),radius_m=radius,
                    plane_rms_m=float(np.sqrt(np.mean(((p-center)@v[2])**2))),
                    radial_rms_m=float(np.sqrt(np.mean((np.linalg.norm(q,axis=1)-radius)**2))))

def relax(loop,iterations=5,strength=.5,*,closed=True):
    """Laplacian smoothing with fixed open endpoints. Can shrink a loop."""
    q=points(loop,minimum=3).copy()
    if type(iterations) is not int or iterations<0 or not 0<=strength<=1:raise ValueError("Invalid relaxation")
    for _ in range(iterations):
        target=(np.roll(q,1,axis=0)+np.roll(q,-1,axis=0))/2
        if not closed:target[[0,-1]]=q[[0,-1]]
        q+=strength*(target-q)
    return q

def frames(path,up=None):
    """Minimum-twist parallel transport on an open sampled path."""
    p=points(path);edge=unit(np.diff(p,axis=0))
    tangent=np.r_[edge[:1],unit(edge[:-1]+edge[1:]),edge[-1:]] if len(edge)>1 else np.r_[edge,edge]
    ref=np.eye(3)[np.argmin(abs(tangent[0]))] if up is None else points([up,up])[0]
    normal=unit(ref-tangent[0]*(ref@tangent[0]));normals=[normal]
    for a,b in zip(tangent,tangent[1:]):
        cross=np.cross(a,b);sn=np.linalg.norm(cross);cs=np.clip(a@b,-1,1)
        if cs<-1+1e-9:raise ValueError("Reversing tangent")
        if sn>1e-12:
            k=cross/sn
            normal=normal*cs+np.cross(k,normal)*sn+k*(k@normal)*(1-cs)
        normal=unit(normal-b*(normal@b));normals.append(normal)
    normals=np.asarray(normals)
    return tangent,normals,np.cross(tangent,normals)

def sweep_mesh(path,profile,*,up=None,scales=None):
    """Closed simple profile swept along an open path, flat end caps.
    Caller must choose a path with sufficient bend radius and clearance.
    Topology is guaranteed by construction, not global collision freedom."""
    p=points(path);q=points(profile,dim=2,minimum=3)
    if len(np.unique(q,axis=0))!=len(q):raise ValueError("Duplicate profile vertex")
    t,n,b=frames(p,up)
    s=np.ones(len(p)) if scales is None else np.asarray(scales,float)
    if s.shape!=(len(p),) or np.any(s<=0) or not np.isfinite(s).all():raise ValueError("Invalid section scales")
    rings=p[:,None,:]+s[:,None,None]*(q[None,:,0,None]*n[:,None,:]+q[None,:,1,None]*b[:,None,:])
    return loft_mesh(rings)

def loft_mesh(sections):
    """Ruled loft between corresponding closed rings; same count and winding.
    End caps are planar; validate actual solids in Blender/CAD afterwards."""
    r=np.asarray(sections,float)
    if r.ndim!=3 or r.shape[2]!=3 or min(r.shape[0],r.shape[1])<2 or r.shape[1]<3 or not np.isfinite(r).all():raise ValueError("Invalid loft sections")
    m,n,_=r.shape
    if any(len(np.unique(q,axis=0))!=n for q in r):raise ValueError("Duplicate section vertices")
    f=[tuple(reversed(range(n))),tuple(range((m-1)*n,m*n))]
    for j in range(m-1):
        for i in range(n):f.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i))
    return r.reshape(-1,3),f


def junction_sweep(path,profile,*,holes=(),up=(0,0,1),closed=False,mitre_limit=2.5,
                   join="auto",upright=False):
    """Manufactured profile sweep with common mitre rings and no internal caps.

    The ordinary sweep uses transported perpendicular sections. Project
    each incident section to the tangent bisector along its own segment:
    both projections coincide, including a slope-to-level transition.
    Upright mode uses the horizontal mitre and a vertical section, useful
    for glazing and skirting. An acute turn can be replaced by a short
    bevel connector; a folded or too-short segment is rejected.

    Returns triangulated solid geometry and continuous metric profile UV
    station coordinates. Closed loops require compatible transported frames.
    Like sweep_mesh, this is not a global collision solver.
    """
    from shapely.geometry import Polygon
    from shapely import constrained_delaunay_triangles
    import trimesh as tm
    p=points(path,minimum=3 if closed else 2)
    outer=points(profile,dim=2,minimum=3)
    inner=[points(h,dim=2,minimum=3) for h in holes]
    region=Polygon(outer,inner)
    if not region.is_valid or region.area<1e-10:
        raise ValueError("Invalid manufactured profile")
    from shapely.geometry.polygon import orient
    region=orient(region,sign=1.)
    contours=[np.asarray(r.coords)[:-1] for r in (region.exterior,*region.interiors)]
    q=np.concatenate(contours)
    if len(np.unique(q,axis=0))!=len(q):
        raise ValueError("Duplicate manufactured profile vertex")
    offsets=np.r_[0,np.cumsum([len(r) for r in contours])].astype(int)
    if not math.isfinite(mitre_limit) or mitre_limit<1.5 or join not in ("auto","mitre","bevel"):
        raise ValueError("Invalid junction policy")
    radius=max(abs(q[:,0])) if upright else max(np.linalg.norm(q,axis=1))
    # The chamfer is part of the same swept solid, not a separate box
    # overlapping two rails. Trim both incident segments before lofting.
    result=[];connectors=0
    for i,x in enumerate(p):
        if not closed and i in (0,len(p)-1):result.append(x);continue
        prev=p[(i-1)%len(p)];nxt=p[(i+1)%len(p)]
        a=x-prev;b=nxt-x
        if upright:
            ta=unit(a[:2]);tb=unit(b[:2])
        else:ta=unit(a);tb=unit(b)
        cosine=float(np.clip(ta@tb,-1,1))
        if cosine<-1+1e-8:raise ValueError("Reversing profile path")
        ratio=math.sqrt(2/(1+cosine))
        if ratio>mitre_limit or (join=="bevel" and cosine<1-1e-8):
            if join=="mitre":raise ValueError("Mitre exceeds limit")
            setback=max(radius*2.5,radius*math.sqrt(max(0,(1-cosine)/(1+cosine)))*1.15)
            if setback>min(np.linalg.norm(a),np.linalg.norm(b))*.36:
                raise ValueError("Insufficient length for bevel connector")
            result.extend((x-unit(a)*setback,x+unit(b)*setback));connectors+=1
        else:result.append(x)
    p=np.asarray(result);n=len(p);k=len(q)
    path2=np.r_[p,p[:1]] if closed else p
    t=unit(np.diff(path2,axis=0))
    if upright:
        tangents=unit(t[:,:2]);normals=np.c_[-tangents[:,1],tangents[:,0],np.zeros(len(t))]
        binormals=np.tile([0.,0.,1.],(len(t),1))
    else:
        # Reuse the existing parallel-transport frame convention, here
        # on true segment tangents instead of averaged vertex tangents.
        ref=np.asarray(up,float)
        if ref.shape!=(3,) or not np.isfinite(ref).all() or np.linalg.norm(ref)<1e-12:
            raise ValueError("Invalid profile up direction")
        if np.linalg.norm(np.cross(ref,t[0]))<1e-9:
            ref=np.eye(3)[np.argmin(abs(t[0]))]
        first=unit(np.cross(ref,t[0]))
        def transport(a,b,v):
            cross=np.cross(a,b);sn=np.linalg.norm(cross);cs=float(np.clip(a@b,-1,1))
            if cs<-1+1e-9:raise ValueError("Reversing profile segment")
            if sn>1e-12:
                axis=cross/sn
                v=v*cs+np.cross(axis,v)*sn+axis*(axis@v)*(1-cs)
            return unit(v-b*(v@b))
        normals=[first]
        for a,b in zip(t,t[1:]):normals.append(transport(a,b,normals[-1]))
        if closed and np.linalg.norm(transport(t[-1],t[0],normals[-1])-first)>1e-6:
            raise ValueError("Closed path has nonzero section twist")
        normals=np.asarray(normals);binormals=np.cross(t,normals)
    rings=[];ratios=[];max_error=0.
    for i,x in enumerate(p):
        incoming=(i-1)%len(t);outgoing=i%len(t)
        if not closed and i==0:
            rings.append(x+q[:,0,None]*normals[0]+q[:,1,None]*binormals[0]);continue
        if not closed and i==n-1:
            rings.append(x+q[:,0,None]*normals[-1]+q[:,1,None]*binormals[-1]);continue
        if upright:
            a,b=tangents[incoming],tangents[outgoing]
            bis=unit(a+b);ratio=1/float(a@bis)
            lateral=np.r_[-bis[1],bis[0],0.]*ratio
            ring=x+q[:,0,None]*lateral+q[:,1,None]*np.array([0.,0.,1.])
        else:
            a,b=t[incoming],t[outgoing];bis=unit(a+b);ratio=1/float(a@bis)
            def projected(j):
                v=q[:,0,None]*normals[j]+q[:,1,None]*binormals[j]
                return v-(v@bis)[:,None]*t[j]/float(t[j]@bis)
            left,right=projected(incoming),projected(outgoing)
            error=float(np.max(np.linalg.norm(left-right,axis=1)))
            max_error=max(max_error,error)
            if error>1e-7:raise ValueError("Mitre projections disagree")
            ring=x+(left+right)*.5
        if ratio>mitre_limit+1e-7:raise ValueError("Connector mitre exceeds limit")
        ratios.append(ratio);rings.append(ring)
    rings=np.asarray(rings)
    for j,axis in enumerate(t):
        delta=rings[(j+1)%n]-rings[j]
        direction=np.r_[tangents[j],0.] if upright else axis
        if np.min(delta@direction)<=1e-6:
            raise ValueError("Profile rings fold or consume segment")
    # Reuse the existing ruled loft's face ordering. Triangulate its caps
    # using the same constrained planar triangulator as profiles.extrude.
    verts=rings.reshape(-1,3)
    faces=[]
    for a,b in zip(offsets,offsets[1:]):
        size=b-a
        if closed:
            faces.extend((j*k+a+i,j*k+a+(i+1)%size,((j+1)%n)*k+a+(i+1)%size,((j+1)%n)*k+a+i)
                         for j in range(n) for i in range(size))
        else:
            # Reuse loft sides for each contour; oriented holes face into
            # the lumen, and the annular cap is triangulated only once.
            _,polys=loft_mesh(rings[:,a:b])
            faces.extend(tuple(int(v//size*k+a+v%size) for v in face) for face in polys[2:])
    triangles=[]
    for x,y,z,v in faces:triangles.extend(((x,y,z),(x,z,v)))
    if not closed:
        index={tuple(v):i for i,v in enumerate(q)}
        for tri in constrained_delaunay_triangles(region).geoms:
            xyz=list(tri.exterior.coords)[:3]
            ids=[index[tuple(v)] for v in xyz]
            if not tri.exterior.is_ccw:ids=ids[::-1]
            triangles.append(tuple(reversed(ids)))
            triangles.append(tuple((n-1)*k+i for i in ids))
    mesh=tm.Trimesh(verts,triangles,process=False)
    if not mesh.is_watertight or not mesh.is_winding_consistent or mesh.volume<=1e-10:
        raise ValueError("Invalid joined profile solid")
    longitudinal=np.r_[np.zeros((1,k)),np.cumsum(np.linalg.norm(np.diff(rings,axis=0),axis=2),axis=0)]
    contours_uv=[];perimeters=[]
    for a,b,contour in zip(offsets,offsets[1:],contours):
        around=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(np.r_[contour,contour[:1]],axis=0),axis=1))]
        contours_uv.append(around[:-1])
        perimeters.append(dict(start=int(a),end=int(b),perimeter=float(around[-1])))
    uv=np.stack((longitudinal,np.tile(np.concatenate(contours_uv),(n,1))),axis=-1)
    end=longitudinal[-1]+(np.linalg.norm(rings[0]-rings[-1],axis=1) if closed else 0.)
    return dict(vertices=mesh.vertices.tolist(),faces=mesh.faces.tolist(),path=p.tolist(),
                uv=uv.reshape(-1,2).tolist(),ring_size=k,closed=closed,
                end_u=end.tolist(),perimeter=perimeters[0]["perimeter"],contours=perimeters,
                junctions=len(ratios),connectors=connectors,max_mitre=max(ratios,default=1.),
                max_join_error_m=max_error)


def connected_paths(edges,*,digits=7):
    """Deterministic path/loop extraction from unbranched topology edges."""
    graph={};links=set()
    for edge in edges:
        a,b=(tuple(round(float(v),digits) for v in p) for p in edge)
        if a==b:raise ValueError("Zero length profile edge")
        key=tuple(sorted((a,b)))
        if key in links:continue
        links.add(key)
        graph.setdefault(a,set()).add(b);graph.setdefault(b,set()).add(a)
    if any(len(v)>2 for v in graph.values()):raise ValueError("Branched profile requires explicit junction")
    paths=[]
    while links:
        active={p for e in links for p in e}
        ends=sorted(p for p in active if sum(tuple(sorted((p,q))) in links for q in graph[p])==1)
        start=ends[0] if ends else min(active)
        path=[start];p=start;closed=False
        while True:
            choices=sorted(q for q in graph[p] if tuple(sorted((p,q))) in links)
            if not choices:break
            q=choices[0];links.remove(tuple(sorted((p,q))))
            if q==start:closed=True;break
            path.append(q);p=q
        paths.append((path,closed))
    return paths


def connected_triangle_shell(faces):
    """Connected closed indexed triangle shell, without optional graph engines."""
    faces=np.asarray(faces,dtype=int)
    if faces.ndim!=2 or faces.shape[1]!=3 or not len(faces):return False
    if len(np.unique(np.sort(faces,axis=1),axis=0))!=len(faces):return False
    edges={}
    parent=list(range(len(faces)))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for i,(a,b,c) in enumerate(faces):
        if len({a,b,c})!=3:return False
        for u,v in ((a,b),(b,c),(c,a)):
            key=(min(u,v),max(u,v))
            if key not in edges:edges[key]=[i]
            else:
                other=edges[key]
                if len(other)!=1:return False
                parent[root(i)]=root(other[0]);other.append(i)
    return all(len(v)==2 for v in edges.values()) and len({root(i) for i in range(len(faces))})==1


def junction_section_sweep(path,regions,active,*,closed=False):
    """Welded upright sweep with a piecewise-constant section schedule.

    Node and triangulate the common planar section once. Emit only exposed
    cell edges and changing section caps, preserving shared mitres while
    removing all internal contact faces. Metric UVs use section edge
    stations and actual longitudinal ring-vertex distances.
    """
    import shapely as sh
    from shapely.geometry import LineString,Point
    from shapely.ops import polygonize
    import trimesh as tm
    p=points(path,minimum=3 if closed else 2)
    regions=[sh.orient_polygons(sh.set_precision(g,1e-9)) for g in regions]
    if any(not g.is_valid or g.is_empty or g.geom_type!="Polygon" for g in regions):
        raise ValueError("Invalid scheduled section")
    spans=len(p) if closed else len(p)-1
    if len(active)!=spans or any(not a or min(a)<0 or max(a)>=len(regions) for a in active):
        raise ValueError("Invalid section schedule")
    boundary=sh.union_all([g.boundary for g in regions],grid_size=1e-9)
    cells=[]
    for cell in polygonize(boundary):
        owners={i for i,g in enumerate(regions) if g.covers(cell.representative_point())}
        if not owners:continue
        for tri in sh.constrained_delaunay_triangles(cell).geoms:
            q=sh.orient_polygons(tri);cells.append((list(q.exterior.coords)[:3],owners))
    coords=sorted(set(tuple(v) for tri,_ in cells for v in tri));q=np.asarray(coords);k=len(q)
    ids={v:i for i,v in enumerate(coords)}
    tris=[(tuple(ids[tuple(v)] for v in tri),owners) for tri,owners in cells]
    x,y=q.min(0);X,Y=q.max(0)
    # Recover the exact affine mapping from the existing upright sweep.
    ref=junction_sweep(p,[(x,y),(X,y),(X,Y),(x,Y)],closed=closed,upright=True,join="mitre")
    base=np.asarray(ref["vertices"]).reshape(len(p),4,3)
    lateral=(base[:,1]-base[:,0])/(X-x);vertical=np.array([0.,0.,1.])
    if not np.allclose(base[:,3]-base[:,0],vertical*(Y-y),atol=1e-8):
        raise ValueError("Unexpected reference ring orientation")
    rings=base[:,0,None,:]+(q[None,:,0,None]-x)*lateral[:,None,:]+(q[None,:,1,None]-y)*vertical
    selected=[{i for i,(_,r) in enumerate(tris) if r&set(a)} for a in active]
    faces=[];edge_uv={};boundaries=[]
    for g in regions:
        for ring in (g.exterior,*g.interiors):
            station=0.
            for a,b in zip(ring.coords,list(ring.coords)[1:]):
                length=math.dist(a,b);boundaries.append((LineString([a,b]),station));station+=length
    def uv_edge(a,b):
        key=f"{min(a,b)}:{max(a,b)}"
        if key in edge_uv:return
        A,B=Point(coords[min(a,b)]),Point(coords[max(a,b)])
        for line,station in boundaries:
            if max(line.distance(A),line.distance(B))<1e-8:
                edge_uv[key]=[station+line.project(A),station+line.project(B)];return
        raise ValueError("Unmapped exposed section edge")
    def cap(i,indices,reverse):
        for j in sorted(indices):
            tri=tris[j][0];faces.append(tuple(i*k+a for a in (tri[::-1] if reverse else tri)))
    for i,current in enumerate(selected):
        j=(i+1)%len(p);edges={}
        for index in current:
            a,b,c=tris[index][0]
            for u,v in ((a,b),(b,c),(c,a)):
                key=tuple(sorted((u,v)))
                if key in edges:edges.pop(key)
                else:edges[key]=(u,v)
        for u,v in edges.values():
            uv_edge(u,v)
            a,b,c,d=i*k+u,i*k+v,j*k+v,j*k+u
            faces.extend(((a,b,c),(a,c,d)))
        prior=selected[i-1] if i or closed else set()
        cap(i,current-prior,True);cap(i,prior-current,False)
        if not closed and i==spans-1:cap(j,current,False)
    vertices=rings.reshape(-1,3)
    mesh=tm.Trimesh(vertices,faces,process=False);mesh.remove_unreferenced_vertices()
    if not mesh.is_watertight or not mesh.is_winding_consistent or not connected_triangle_shell(mesh.faces) or mesh.volume<=0:
        raise ValueError("Scheduled sweep does not form a single welded shell")
    long=np.r_[np.zeros((1,k)),np.cumsum(np.linalg.norm(np.diff(rings,axis=0),axis=2),axis=0)]
    end=long[-1]+(np.linalg.norm(rings[0]-rings[-1],axis=1) if closed else 0.)
    return dict(vertices=mesh.vertices.tolist(),faces=mesh.faces.tolist(),uv_vertices=vertices.tolist(),
                uv=np.stack((long,np.zeros_like(long)),axis=-1).reshape(-1,2).tolist(),
                ring_size=k,closed=closed,end_u=end.tolist(),perimeter=0.,contours=[],edge_uv=edge_uv,
                spans=spans,section_triangles=len(tris),junctions=ref["junctions"])
