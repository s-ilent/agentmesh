"""Restricted GLB adapter for surface_stamps: one opaque static primitive,
unique UV0, explicit untransformed mesh coordinates, embedded RGB(A) PNG maps.
Optional AO must share the packed ORM binding; its red channel is protected.
No geometry serialization; only replace image buffer views and their offsets.
"""
import copy,io,json,struct,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
from .surface_stamps import apply_stamps


def read(path):
    raw=Path(path).read_bytes();magic,ver,length=struct.unpack_from('<4sII',raw)
    if (magic,ver,length)!=(b'glTF',2,len(raw)):raise ValueError('Expected GLB 2')
    n,kind=struct.unpack_from('<I4s',raw,12);m,k=struct.unpack_from('<I4s',raw,20+n)
    if kind!=b'JSON' or k!=b'BIN\0' or 28+n+m!=len(raw):raise ValueError('Unexpected GLB chunks')
    doc=json.loads(raw[20:20+n]);buf=raw[28+n:];nodes=doc.get('nodes',[])
    if (len(doc.get('meshes',[]))!=1 or len(doc['meshes'][0]['primitives'])!=1 or len(doc.get('materials',[]))!=1 or len(nodes)!=1 or nodes[0].get('mesh')!=0 or set(nodes[0])-{'mesh','name','extras'} or len(doc.get('buffers',[]))!=1 or 'uri' in doc['buffers'][0] or doc.get('animations') or doc.get('skins') or doc.get('extensionsRequired')):raise ValueError('Expected one untransformed static mesh and material')
    prim=doc['meshes'][0]['primitives'][0]
    if prim.get('mode',4)!=4 or prim.get('material')!=0 or prim.get('targets') or prim.get('extensions'):raise ValueError('Unsupported primitive')
    def view(j):
        v=doc['bufferViews'][j];o=v.get('byteOffset',0);n=v['byteLength']
        if v.get('buffer')!=0 or not 0<=o<=o+n<=len(buf):raise ValueError('Invalid buffer view')
        return buf[o:o+n]
    def accessor(j):
        a=doc['accessors'][j];k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']];dt=np.dtype({5126:'<f4',5123:'<u2',5125:'<u4',5121:'u1'}[a['componentType']]);v=doc['bufferViews'][a['bufferView']]
        if a.get('sparse') or a.get('normalized') or v.get('byteStride',k*dt.itemsize)!=k*dt.itemsize:raise ValueError('Unsupported accessor')
        return np.frombuffer(view(a['bufferView']),dtype=dt,count=a['count']*k,offset=a.get('byteOffset',0)).reshape(-1,k).copy()
    attrs={k:accessor(v) for k,v in prim['attributes'].items()};faces=accessor(prim['indices']).reshape(-1,3)
    if not {'POSITION','NORMAL','TANGENT','TEXCOORD_0','TEXCOORD_1'}<=set(attrs):raise ValueError('Required attributes missing')
    mat=doc['materials'][0];pbr=mat['pbrMetallicRoughness'];tex={'albedo':pbr['baseColorTexture'],'normal':mat['normalTexture'],'metallic_roughness':pbr['metallicRoughnessTexture']}
    if mat.get('alphaMode','OPAQUE')!='OPAQUE' or mat.get('extensions') or pbr.get('baseColorFactor',[1]*4)!=[1]*4 or pbr.get('metallicFactor',1)!=1 or pbr.get('roughnessFactor',1)!=1 or tex['normal'].get('scale',1)!=1:raise ValueError('Unsupported material configuration')
    if 'occlusionTexture' in mat:
        ao=mat['occlusionTexture'];mr=tex['metallic_roughness']
        if (ao['index']!=mr['index'] or ao.get('texCoord',0)!=mr.get('texCoord',0)
            or ao.get('extensions')!=mr.get('extensions') or ao.get('strength',1)!=1
            or set(ao)-{'index','texCoord','extensions','strength'}):
            raise ValueError('AO must share the ORM texture and UV binding at unit strength')
    if 'emissiveTexture' in mat:
        if mat.get('emissiveFactor',[0,0,0])!=[1,1,1]:raise ValueError('Expected unit emissive factor')
        tex['emissive']=mat['emissiveTexture']
    images={};maps={}
    for key,t in tex.items():
        if t.get('texCoord',0)!=0 or t.get('extensions'):raise ValueError('Expected UV0 without texture transforms')
        img=doc['images'][doc['textures'][t['index']]['source']]
        if img.get('mimeType')!='image/png' or 'uri' in img:raise ValueError('Expected embedded PNG')
        j=img['bufferView'];images[key]=j
        with Image.open(io.BytesIO(view(j))) as im:
            if im.mode not in ('RGB','RGBA'):raise ValueError('Expected RGB(A) PNG')
            if im.mode=='RGBA' and np.any(np.asarray(im)[...,3]!=255):raise ValueError('Nonopaque image')
            maps[key]=np.array(im.convert('RGB'))
    if len(set(images.values()))!=len(images) or len(doc['images'])!=len(images) or set(images.values())&{a['bufferView'] for a in doc['accessors']}:raise ValueError('Unexpected image view sharing')
    return doc,buf,attrs,faces,images,maps


def geometry_hash(doc,buf,images):
    h=hashlib.sha256()
    for j,v in enumerate(doc['bufferViews']):
        if j in images.values():continue
        o=v.get('byteOffset',0);h.update(buf[o:o+v['byteLength']])
    return h.hexdigest()


def write(source,destination,stamps,**kwargs):
    src,dest=Path(source),Path(destination)
    if src.resolve()==dest.resolve() or dest.exists():raise ValueError('Use a new output path')
    doc,buf,a,i,images,maps=read(src)
    out,report=apply_stamps(a['POSITION'],i,a['TEXCOORD_0'],a['NORMAL'],a['TANGENT'],maps,stamps,**kwargs)
    if not np.array_equal(out['metallic_roughness'][...,0],maps['metallic_roughness'][...,0]):raise AssertionError('AO channel changed')
    new=copy.deepcopy(doc);bb=bytearray();rev={v:k for k,v in images.items()}
    for j,v in enumerate(new['bufferViews']):
        o=v.get('byteOffset',0);piece=buf[o:o+v['byteLength']]
        if j in rev:
            key=rev[j]
            if not np.array_equal(maps[key],out[key]):
                # Keep opaque RGBA images RGBA, including the exact alpha.
                # Do not silently discard colour profiles or ancillary PNG metadata.
                with Image.open(io.BytesIO(piece)) as original:
                    if original.info:raise ValueError('Cannot rewrite PNG with ancillary metadata')
                    pixels=out[key]
                    if original.mode=='RGBA':pixels=np.dstack((pixels,np.asarray(original)[...,3]))
                f=io.BytesIO();Image.fromarray(pixels).save(f,format='PNG');piece=f.getvalue()
        bb.extend(b'\0'*((-len(bb))%4));v['byteOffset']=len(bb);v['byteLength']=len(piece);bb.extend(piece)
    bb.extend(b'\0'*((-len(bb))%4));new['buffers'][0]['byteLength']=len(bb)
    js=json.dumps(new,separators=(',',':')).encode();js+=b' '*((-len(js))%4)
    data=struct.pack('<4sII',b'glTF',2,28+len(js)+len(bb))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(bb),b'BIN\0')+bb
    before=geometry_hash(doc,buf,images);after=geometry_hash(new,bb,images)
    if before!=after:raise AssertionError('Non-image bytes changed')
    with dest.open('xb') as f:f.write(data)
    d,b,aa,ii,im,mm=read(dest)
    if not np.array_equal(i,ii) or not all(np.array_equal(v,aa[k]) for k,v in a.items()) or not all(np.array_equal(v,mm[k]) for k,v in out.items()):raise AssertionError('Re-import differs')
    report.update(triangles=len(i),geometry_sha256=before,geometry_byte_identical=True,uv1_exact=True,embedded_maps_exact=True,ao_red_exact=True,source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),output_sha256=hashlib.sha256(data).hexdigest())
    return report
