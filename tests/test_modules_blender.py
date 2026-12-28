import sys,json,struct
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bpy,numpy as np
from mathutils import Vector
from agentmesh.build_asset import build
from agentmesh.modules import panel_array
from agentmesh.mesh_inspect import evaluated,bvh
from agentmesh.texture_blender import material
from agentmesh.core import export_glb,triangulate
from agentmesh.normal_audit import audit
from agentmesh.metric_uv import assign
root=Path(__file__).resolve().parents[1]
out=Path(sys.argv[sys.argv.index('--')+1]);out.mkdir(exist_ok=True)
spec=json.loads((root/'examples/measured-panel-array.json').read_text());m,r=panel_array(spec)
resolved,parts,collections,receipt=build(m,root)
max_phase=0.;max_socket_error=0.;holes=0;fasteners=0
for role in ('LOW','HIGH'):
    for group in resolved['groups']:
        key=group['id'];plate=parts[role][key+'.plate'];p,f=evaluated(plate);tree=bvh(p,f)
        uvs=plate.data.uv_layers['MetricUV'];top=[face for face in plate.data.polygons if face.normal.z>.99999]
        assert top
        for face in top:
            for li in face.loop_indices:
                pos=plate.matrix_world@plate.data.vertices[plate.data.loops[li].vertex_index].co
                max_phase=max(max_phase,float(np.max(abs(np.asarray(uvs.data[li].uv)-np.asarray(pos)[:2]/.25))))
        assert audit(plate,[face.index for face in top],max_angle_deg=1.)['passes']
        for k in range(4):
            fast=parts[role][f'{key}.fastener{k}'];origin=fast.matrix_world.translation
            # Hole center and four points just inside the shaft envelope must
            # be unobstructed throughout the plate. Nearby intact face hits.
            for dx,dy in [(0,0),(.0025,0),(-.0025,0),(0,.0025),(0,-.0025)]:
                pos=origin+Vector((dx,dy,.03));assert tree.ray_cast(pos,Vector((0,0,-1)),.06)[2] is None
            assert tree.ray_cast(origin+Vector((.007,0,.03)),Vector((0,0,-1)),.06)[2] is not None
            holes+=1
            q,g=evaluated(fast);t=bvh(q,g)
            loc,normal,i,dist=t.ray_cast(origin+Vector((0,0,.03)),Vector((0,0,-1)),.06)
            assert i is not None
            err=abs(loc.z-(origin.z+.004-.0025));assert err<1e-7
            max_socket_error=max(max_socket_error,err);fasteners+=1
assert max_phase<1e-6
# Export only plate modules with a single shared generated PBR material.
plates=[o for key,o in parts['LOW'].items() if key.endswith('.plate')]
mat=material('Shared panel tile',out/'texture',layer_name='MetricUV')
for o in plates:
    triangulate(o)
    o.data.materials.clear();o.data.materials.append(mat);o.data.uv_layers.active=o.data.uv_layers['MetricUV'];o.data.uv_layers['MetricUV'].active_render=True
    o.data.calc_tangents(uvmap='MetricUV')
# All geometry is placed in a single shared world-space texture phase.
# Read glTF UVs to confirm repeat ranges, and single shared PBR material.
export_glb(plates,out/'panels.glb')
raw=(out/'panels.glb').read_bytes();n,_=struct.unpack_from('<II',raw,12);doc=json.loads(raw[20:20+n]);buf=raw[28+n:]
assert len(doc['meshes'])==4 and len(doc['materials'])==1
pbr=doc['materials'][0]['pbrMetallicRoughness'];assert 'baseColorTexture' in pbr and 'metallicRoughnessTexture' in pbr and 'normalTexture' in doc['materials'][0]
uvmin=[];uvmax=[]
for mesh in doc['meshes']:
    assert 'TANGENT' in mesh['primitives'][0]['attributes']
    a=doc['accessors'][mesh['primitives'][0]['attributes']['TEXCOORD_0']];v=doc['bufferViews'][a['bufferView']]
    uv=np.frombuffer(buf,dtype='<f4',count=a['count']*2,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,2)
    uvmin.append(uv.min(0));uvmax.append(uv.max(0))
assert np.max(uvmax)>3 and np.min(uvmin)<0
for key,info in [('albedo',pbr['baseColorTexture']),('normal',doc['materials'][0]['normalTexture']),('metallic_roughness',pbr['metallicRoughnessTexture'])]:
    img=doc['images'][doc['textures'][info['index']]['source']];v=doc['bufferViews'][img['bufferView']]
    (out/(key+'-embedded.png')).write_bytes(buf[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']])
print('RESULT',json.dumps(dict(parts=len(receipt['parts']),hole_checks=holes,fastener_checks=fasteners,max_socket_floor_error_m=max_socket_error,max_uv_phase_error=max_phase,shared_material_count=len(doc['materials']),texture_count=len(doc['textures']),exported_plate_meshes=len(doc['meshes']),assembly_dimensions_m=receipt['dimensions_m'],low_triangles=sum(x['low']['triangles'] for x in receipt['parts']),high_triangles=sum(x['high']['triangles'] for x in receipt['parts']))))
