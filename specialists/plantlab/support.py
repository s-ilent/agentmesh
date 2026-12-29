"""Support validation and world-space placement. Y-up; metres only if scale is calibrated."""
import math
from pathlib import Path
import numpy as np
def placement(origin=(0,0,0),yaw=0,scale=1):
    if len(origin)!=3 or not all(math.isfinite(float(x)) for x in [*origin,yaw,scale]) or scale<=0:
        raise ValueError("Invalid placement: finite xyz/yaw and positive uniform scale required")
    return dict(origin=list(origin),yaw=yaw,scale=scale)
def validate_trellis(options):
    t=options.get("trellis",{})
    if not t.get("enabled"):return
    for k in ["width","height","spacing","cylinderRadius"]:
        if not math.isfinite(t[k]) or t[k]<=0:raise ValueError("Invalid trellis "+k)
    if t["width"]/t["spacing"]+t["height"]/t["spacing"]>500:raise ValueError("Trellis grid too dense (500 bar limit)")
    for k in ["strength","maxDistance","falloff"]:
        if not math.isfinite(t["force"][k]) or t["force"][k]<=0:raise ValueError("Invalid trellis force "+k)
def mesh_guide(file,out,place):
    import trimesh
    scene=trimesh.load(file,force="scene",process=False)
    meshes=[]
    for node in scene.graph.nodes_geometry:
        mat,g=scene.graph[node]; m=scene.geometry[g].copy();m.apply_transform(mat);meshes.append(m)
    if not meshes:raise ValueError("Support contains no triangle geometry")
    m=trimesh.util.concatenate(meshes)
    if not 0<len(m.faces)<=10000:raise ValueError("Guide requires 1–10000 triangles; simplify support mesh first")
    a=np.radians(place["yaw"]);R=np.array([[np.cos(a),0,np.sin(a)],[0,1,0],[-np.sin(a),0,np.cos(a)]])
    tri=((m.triangles-np.array(place["origin"]))@R)/place["scale"]
    if not np.isfinite(tri).all():raise ValueError("Non-finite guide coordinates")
    np.asarray(tri,dtype="<f4").tofile(out)
    return len(tri)
