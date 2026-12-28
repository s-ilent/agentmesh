"""Export Blender evaluated world meshes and apply a host registration pose."""
import bpy,numpy as np,json
from mathutils import Matrix
from pathlib import Path
from .mesh_inspect import evaluated

def export_mesh(obj,path):
    p,f=evaluated(obj)
    with Path(path).open("x") as stream:json.dump(dict(schema=1,units="m",vertices=p.tolist(),faces=f.tolist()),stream,separators=(",",":"),allow_nan=False)

def aligned_copy(obj,transform,*,name=None):
    m=np.asarray(transform,float)
    if obj.type!="MESH" or obj.mode!="OBJECT" or obj.modifiers or obj.data.shape_keys or obj.constraints or obj.animation_data:
        raise ValueError("Expected explicit static unanimated mesh")
    if m.shape!=(4,4) or not np.isfinite(m).all() or not np.allclose(m[3],[0,0,0,1],atol=1e-9,rtol=0) or not np.allclose(m[:3,:3].T@m[:3,:3],np.eye(3),atol=1e-8,rtol=0) or abs(np.linalg.det(m[:3,:3])-1)>1e-8:raise ValueError("Expected proper rigid matrix")
    q=obj.copy();q.data=obj.data.copy();bpy.context.collection.objects.link(q)
    q.parent=None;q.matrix_world=Matrix(m.tolist())@obj.matrix_world
    q.name=name or obj.name+".registered";bpy.context.view_layer.update()
    return q
