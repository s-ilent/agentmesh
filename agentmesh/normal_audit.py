"""Audit intentionally planar manufactured faces using actual split normals.
Explicit face indices; never automatically flatten a curved or beveled face.
"""
import numpy as np


def audit(obj,face_indices,*,max_angle_deg=1.,planarity_m=1e-6):
    if obj.type!='MESH' or obj.mode!='OBJECT' or obj.modifiers:raise ValueError('Expected static explicit mesh')
    ids=list(face_indices)
    if not ids or len(set(ids))!=len(ids) or any(not isinstance(i,(int,np.integer)) or not 0<=i<len(obj.data.polygons) for i in ids) or not np.isfinite(max_angle_deg+planarity_m) or not 0<=max_angle_deg<90 or planarity_m<=0:raise ValueError('Invalid face selection or tolerance')
    mesh=obj.data;mesh.update();world=np.asarray(obj.matrix_world,float);linear=world[:3,:3]
    if not np.isfinite(world).all() or np.linalg.det(linear)<=0:raise ValueError('Expected positive nonsingular object transform')
    normal_matrix=np.linalg.inv(linear).T
    def normal(v):
        n=normal_matrix@np.asarray(v,float);l=np.linalg.norm(n)
        if l<1e-12:raise ValueError('Undefined face/corner normal')
        return n/l
    rows=[]
    for i in ids:
        f=mesh.polygons[i];n=normal(f.normal);p=np.asarray([mesh.vertices[j].co for j in f.vertices])@linear.T
        dev=float(abs((p-p[0])@n).max())
        if dev>planarity_m:raise ValueError(f'Selected face {i} is not planar within tolerance')
        a=[float(np.degrees(np.arccos(np.clip(normal(mesh.corner_normals[j].vector)@n,-1,1)))) for j in f.loop_indices]
        rows.append(dict(face=int(i),corners=len(a),max_angle_deg=max(a),planarity_error_m=dev,passes=max(a)<=max_angle_deg))
    return dict(faces=len(rows),corners=sum(r['corners'] for r in rows),max_angle_deg=max(r['max_angle_deg'] for r in rows),failed_faces=[r['face'] for r in rows if not r['passes']],passes=all(r['passes'] for r in rows),details=rows)
