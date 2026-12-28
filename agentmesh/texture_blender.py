"""Apply generated shared PBR tile to explicit UVs; no unique-atlas bake."""
import numpy as np,json
from pathlib import Path
from .trim_blender import material as shared_material

def material(name,folder,*,layer_name="TileUV"):
    return shared_material(name,folder,layer_name=layer_name,metadata="texture.json")

def assign_planar(obj,face_ids,folder,origin,u,v,*,layer_name="TileUV"):
    """Map metric physical tile periods on explicitly selected planar faces."""
    from .trim import planar_uv
    spec=json.loads((Path(folder)/"texture.json").read_text())
    period=np.asarray(spec["period_m"],float);o,a,b=map(lambda x:np.asarray(x,float),(origin,u,v))
    if period.shape!=(2,) or not np.isfinite(period).all() or np.any(period<=0) or any(x.shape!=(3,) or not np.isfinite(x).all() for x in (o,a,b)):raise ValueError("Invalid metric tile frame")
    n=np.cross(a,b);frame=np.stack([a,b,n],axis=1)
    if not np.allclose(frame.T@frame,np.eye(3),atol=1e-8,rtol=0):raise ValueError("Expected orthonormal frame")
    if obj.type!="MESH" or obj.mode!="OBJECT":raise ValueError("Expected mesh in object mode")
    ids=list(face_ids);mesh=obj.data
    if not ids or len(set(ids))!=len(ids) or any(type(i) is not int or not 0<=i<len(mesh.polygons) for i in ids):raise ValueError("Invalid face selection")
    records=[]
    for i in ids:
        f=mesh.polygons[i]
        if np.dot(n,f.normal)<.999:raise ValueError("Face normal disagrees with tile frame")
        li=list(f.loop_indices);q=(np.asarray([tuple(mesh.vertices[mesh.loops[j].vertex_index].co) for j in li])-o)@frame
        if abs(q[:,2]).max()>1e-6:raise ValueError("Nonplanar tile receiver")
        records.append((li,q[:,:2]/period))
    layer=mesh.uv_layers.get(layer_name) or mesh.uv_layers.new(name=layer_name)
    for li,uv in records:
        for i,x in zip(li,uv):layer.data[i].uv=tuple(x)
    return layer
