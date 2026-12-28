"""Apply verified host fit positions to a static Blender source copy."""
import bpy,numpy as np,json,hashlib
from pathlib import Path
from mathutils import Vector
from .mesh_inspect import evaluated,overlaps


def fitted_copy(obj,source_path,fit_directory,*,name=None):
    if obj.type!='MESH' or obj.mode!='OBJECT' or obj.modifiers or obj.data.shape_keys or obj.data.has_custom_normals or obj.animation_data or obj.constraints:
        raise ValueError('Expected explicit static mesh without custom normals')
    if obj.matrix_world.to_3x3().determinant()<=0:raise ValueError('Expected positive world orientation')
    source_path=Path(source_path);folder=Path(fit_directory)
    report=json.loads((folder/'fit-report.json').read_text());src=json.loads(source_path.read_text());dst=json.loads((folder/'fitted.json').read_text())
    if hashlib.sha256(source_path.read_bytes()).hexdigest()!=report.get('source_sha256'):raise ValueError('Source file identity mismatch')
    if any(x.get('schema')!=1 or x.get('units')!='m' for x in (src,dst)):raise ValueError('Expected metre triangle meshes')
    p,f=evaluated(obj);q=np.asarray(dst['vertices'],float)
    if not np.array_equal(f,src['faces']) or not np.array_equal(f,dst['faces']) or q.shape!=p.shape or not np.isfinite(q).all() or not np.allclose(p,src['vertices'],atol=1e-8,rtol=0):raise ValueError('Source mesh indexing or world positions changed')
    if overlaps(q,f)['pair_count']:raise ValueError('Fitted mesh has nonadjacent intersections')
    out=obj.copy();out.data=obj.data.copy();bpy.context.collection.objects.link(out)
    out.parent=None;out.matrix_world=obj.matrix_world.copy();out.name=name or obj.name+'.fitted'
    inv=out.matrix_world.inverted()
    for v,x in zip(out.data.vertices,q):v.co=inv@Vector(x)
    out.data.update();bpy.context.view_layer.update()
    return out,dict(source_unchanged=True,nonadjacent_intersections=0,topology_preserved=True)
