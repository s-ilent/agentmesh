"""Shared planar metric UV mapping, independent of unique atlas packing."""
import numpy as np


def project(points,normal,*,origin=(0,0,0),grain=(1,0,0),fallback=(0,1,0),repeat_m=(1,1),planarity_m=1e-6):
    """Project one planar face using a right-handed orthonormal face frame.

    Grain is the preferred positive U direction, projected into the plane.
    Fallback is explicit for faces parallel to grain. Opposite faces have
    opposite V orientation; this is deliberate, not a continuous box unwrap.
    """
    p=np.asarray(points,float);n=np.asarray(normal,float);o=np.asarray(origin,float);a=np.asarray(grain,float);b=np.asarray(fallback,float);repeat=np.asarray(repeat_m,float)
    if p.ndim!=2 or p.shape[1]!=3 or len(p)<3 or any(v.shape!=(3,) for v in (n,o,a,b)) or repeat.shape!=(2,) or not all(np.isfinite(v).all() for v in (p,n,o,a,b,repeat)) or min(repeat)<=0 or not np.isfinite(planarity_m) or planarity_m<=0 or min(np.linalg.norm(v) for v in (n,a,b))<1e-12:raise ValueError('Invalid metric projection')
    n=n/np.linalg.norm(n);a=a/np.linalg.norm(a);b=b/np.linalg.norm(b)
    if abs((p-p[0])@n).max()>planarity_m:raise ValueError('Nonplanar face in metric projection')
    u=a-n*(a@n)
    if np.linalg.norm(u)<1e-6:u=b-n*(b@n)
    if np.linalg.norm(u)<1e-6:raise ValueError('Both grain axes parallel to face normal')
    u/=np.linalg.norm(u);v=np.cross(n,u);uv=(p-o)@np.stack([u,v],axis=1)/repeat
    # Independently check edge lengths in physical texture coordinates.
    edge=np.roll(p,-1,axis=0)-p;duv=(np.roll(uv,-1,axis=0)-uv)*repeat
    err=float(np.max(abs(np.linalg.norm(edge,axis=1)-np.linalg.norm(duv,axis=1))))
    if err>planarity_m:raise ValueError('Metric projection edge-length mismatch')
    return uv,dict(max_metric_edge_error_m=err)


def assign(obj,*,repeat_m,origin=(0,0,0),grain=(1,0,0),fallback=(0,1,0),frame='world',layer_name='MetricUV'):
    """Assign all explicit planar faces of a static object. World frame for
    continuous phase across modules; part frame for local grain orientation.
    Part frame requires rigid transform, world supports positive scale.
    Never overwrite a pre-existing layer or modify other UV maps.
    """
    if obj.type!='MESH' or obj.mode!='OBJECT' or obj.modifiers or frame not in ('world','part') or obj.data.uv_layers.get(layer_name):raise ValueError('Expected static mesh and unused UV layer name')
    mesh=obj.data;mesh.update();m=np.asarray(obj.matrix_world,float);linear=m[:3,:3]
    if not np.isfinite(m).all() or np.linalg.det(linear)<=0:raise ValueError('Invalid object frame')
    if frame=='part' and not np.allclose(linear.T@linear,np.eye(3),atol=1e-6,rtol=0):raise ValueError('Part metric UVs require applied scale')
    records=[];errors=[]
    for face in mesh.polygons:
        loops=list(face.loop_indices);p=np.asarray([mesh.vertices[mesh.loops[i].vertex_index].co for i in loops]);n=np.asarray(face.normal,float)
        if frame=='world':p=p@linear.T+m[:3,3];n=np.linalg.solve(linear.T,n)
        uv,r=project(p,n,origin=origin,grain=grain,fallback=fallback,repeat_m=repeat_m)
        records.append((loops,uv));errors.append(r['max_metric_edge_error_m'])
    if not records:raise ValueError('No faces')
    layer=mesh.uv_layers.new(name=layer_name)
    for loops,uv in records:
        for i,x in zip(loops,uv):layer.data[i].uv=tuple(x)
    return layer,dict(faces=len(records),max_metric_edge_error_m=max(errors),frame=frame,repeat_m=list(repeat_m),layer=layer_name)
