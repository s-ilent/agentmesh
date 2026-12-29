
"""Static GLB export and CPU diagnostics. Raw UVs index row 0 of stored texture."""
import json, struct, io
from pathlib import Path
import numpy as np
from PIL import Image

def load(directory):
    d=Path(directory); m=json.loads((d/'manifest.json').read_text()); parts=[]
    for p in m['parts']:
        def arr(k,dt,dim): return np.fromfile(d/f"{p['name']}_{k}.bin",dtype=dt).reshape(-1,dim)
        pos=arr('position','<f4',3); norm=arr('normal','<f4',3); uv=arr('uv','<f4',2); ix=arr('index','<u4',3)
        color=arr('color','<f4',3) if p['vertexColor'] else None
        if not len(pos) or not len(ix) or ix.max()>=len(pos) or not all(np.isfinite(v).all() for v in [pos,norm,uv]+([color] if color is not None else [])):
            raise ValueError(f"Invalid mesh buffers: {p['name']}")
        if len(pos)!=len(norm) or len(pos)!=len(uv) or (color is not None and len(pos)!=len(color)):
            raise ValueError("Mismatched attribute lengths")
        maps={}
        for key,(w,h) in p['maps'].items():
            maps[key]=np.fromfile(d/f"{p['name']}_tex_{key}.bin",dtype=np.uint8).reshape(h,w,4)
        # Overrides use ordinary PNG orientation (UV 0 is bottom in Three).
        override=d/f"override_{p['kind']}.png"
        mode=p['materialMode']
        if override.exists():
            maps={'albedo':np.asarray(Image.open(override).convert('RGBA'))[::-1].copy()};mode='user-supplied diagnostic'
        if 'albedo' not in maps and mode not in ('imported reference','native palette + static shader approximation','native solid material'): mode='placeholder'
        parts.append(dict(p,position=pos,normal=norm,uv=uv,index=ix,color=color,textures=maps,materialMode=mode))
    return m,parts

def metrics(parts):
    p=np.concatenate([x['position'] for x in parts]); lo=p.min(axis=0);hi=p.max(axis=0)
    return {'bounds':{'min':lo.tolist(),'max':hi.tolist()},'dimensions_xyz':(hi-lo).tolist(),
            'vertices':sum(len(x['position']) for x in parts),'triangles':sum(len(x['index']) for x in parts),
            'parts':[{'name':x.get('label',x['name']),'kind':x['kind'],'triangles':len(x['index']),'materialSource':x['materialMode']} for x in parts]}

def export_glb(parts,path):
    doc={'asset':{'version':'2.0','generator':'Plant Toolkit static exporter'},'scene':0,'scenes':[{'nodes':[]}],
         'nodes':[],'meshes':[],'materials':[],'buffers':[{}],'bufferViews':[],'accessors':[],'images':[],'textures':[],
         'samplers':[{'magFilter':9729,'minFilter':9987,'wrapS':10497,'wrapT':10497}]}
    buf=bytearray()
    def view(raw,target=None):
        buf.extend(b'\0'*((-len(buf))%4)); off=len(buf);buf.extend(raw);v={'buffer':0,'byteOffset':off,'byteLength':len(raw)}
        if target:v['target']=target
        doc['bufferViews'].append(v);return len(doc['bufferViews'])-1
    def accessor(a,typ,ct,target,bounds=False):
        v={'bufferView':view(a.tobytes(),target),'componentType':ct,'count':len(a),'type':typ}
        if bounds:v.update(min=a.min(0).tolist(),max=a.max(0).tolist())
        doc['accessors'].append(v);return len(doc['accessors'])-1
    def texture(a):
        f=io.BytesIO();Image.fromarray(a).save(f,format='PNG')
        doc['images'].append({'bufferView':view(f.getvalue()),'mimeType':'image/png'})
        doc['textures'].append({'source':len(doc['images'])-1,'sampler':0})
        return len(doc['textures'])-1
    for x in parts:
        at={k:accessor(x[src].astype('<f4'),typ,5126,34962,k=='POSITION') for k,src,typ in [('POSITION','position','VEC3'),('NORMAL','normal','VEC3'),('TEXCOORD_0','uv','VEC2')]}
        if x['color'] is not None:at['COLOR_0']=accessor(x['color'].astype('<f4'),'VEC3',5126,34962)
        inds=accessor(x['index'].reshape(-1).astype('<u4'),'SCALAR',5125,34963)
        t=x['textures'];pbr={'metallicFactor':0,'roughnessFactor':.75,'baseColorFactor':[1,1,1,1] if 'albedo' in t else x['baseColor']}
        if 'albedo' in t:pbr['baseColorTexture']={'index':texture(t['albedo'])}
        if 'orm' in t:pbr.update(metallicRoughnessTexture={'index':texture(t['orm'])},metallicFactor=1,roughnessFactor=1)
        label=x.get('label',x['name'])
        mat={'name':label+' '+x['materialMode'],'pbrMetallicRoughness':pbr,'doubleSided':x['kind'] in ('leaf','flower')}
        if 'normal' in t:mat['normalTexture']={'index':texture(t['normal'])}
        if 'albedo' in t and np.any(t['albedo'][:,:,3]<250):
            mat.update(alphaMode='MASK',alphaCutoff=x['alpha'] or .4)
        i=len(doc['materials']);doc['materials'].append(mat)
        doc['meshes'].append({'name':label,'primitives':[{'attributes':at,'indices':inds,'material':i}]})
        doc['nodes'].append({'mesh':i,'name':label});doc['scenes'][0]['nodes'].append(i)
    buf.extend(b'\0'*((-len(buf))%4));doc['buffers'][0]['byteLength']=len(buf)
    raw=json.dumps(doc,separators=(',',':')).encode();raw+=b' '*((-len(raw))%4)
    Path(path).write_bytes(struct.pack('<4sII',b'glTF',2,12+8+len(raw)+8+len(buf))+struct.pack('<I4s',len(raw),b'JSON')+raw+struct.pack('<I4s',len(buf),b'BIN\0')+buf)

def reference_metrics(path):
    import trimesh
    scene=trimesh.load(path,force='scene',process=False)
    try:mesh=scene.to_geometry()
    except AttributeError:mesh=scene.dump(concatenate=True)
    if not hasattr(mesh,'faces') or not len(mesh.faces):raise ValueError("No triangular mesh")
    lo,hi=mesh.bounds
    return {'file':str(path),'vertices':len(mesh.vertices),'triangles':len(mesh.faces),'bounds':{'min':lo.tolist(),'max':hi.tolist()},'dimensions_xyz':(hi-lo).tolist(),'note':'Source coordinate system; convert to Y-up before shape comparisons.'}


def import_mesh(path,out,up='y'):
    """Convert triangulated reference meshes into diagnostic buffer format.
    Keeps node transforms, primary UV, vertex colours and base texture when readable."""
    import trimesh
    path=Path(path);out=Path(out)
    if path.suffix.lower()=='.fbx':
        raise ValueError('FBX requires conversion with Blender; see blender_reference.py')
    scene=trimesh.load(path,force='scene',process=False)
    out.mkdir(parents=True,exist_ok=False)
    try:
        parts=[]
        for node in scene.graph.nodes_geometry:
            mat,geom=scene.graph[node];mesh=scene.geometry[geom].copy();mesh.apply_transform(mat)
            if up=='z':
                mesh.apply_transform(np.array([[1,0,0,0],[0,0,1,0],[0,-1,0,0],[0,0,0,1]],float))
            pos=np.asarray(mesh.vertices,dtype='<f4')
            if not len(pos) or not len(mesh.faces):continue
            name='part'+str(len(parts));norm=np.asarray(mesh.vertex_normals,dtype='<f4')
            faces=np.asarray(mesh.faces,dtype='<u4');uv=np.zeros((len(pos),2),'<f4');color=None
            maps={};base=[.55,.55,.55,1];alpha=0
            vis=mesh.visual
            if getattr(vis,'uv',None) is not None:
                uv=np.asarray(vis.uv,dtype='<f4')
                material=vis.material
                # trimesh UV convention is lower-left; texture is flipped into buffer convention.
                image=getattr(material,'baseColorTexture',None)
                if image is None:image=getattr(material,'image',None)
                if image is not None:
                    a=np.asarray(image.convert('RGBA'))[::-1].copy()
                    a.tofile(out/f'{name}_tex_albedo.bin');maps['albedo']=[a.shape[1],a.shape[0]]
                    alpha=.4 if np.any(a[:,:,3]<250) else 0
                    base=[1,1,1,1]
                else:
                    c=getattr(material,'baseColorFactor',None)
                    if c is None:c=getattr(material,'diffuse',None)
                    if c is not None:
                        c=np.asarray(c,dtype=float);c=c/255 if c.max()>1 else c;base=c.tolist()
                        if len(base)==3:base.append(1)
            elif getattr(vis,'kind',None)=='vertex':
                c=np.asarray(vis.vertex_colors[:,:3],dtype=float)/255
                color=(c**2.2).astype('<f4');base=[1,1,1,1]
            for key,a in {'position':pos,'normal':norm,'uv':uv,'index':faces,**({'color':color} if color is not None else {})}.items():
                a.tofile(out/f'{name}_{key}.bin')
            parts.append({'name':name,'kind':'reference','vertices':len(pos),'triangles':len(faces),'instances':1,'maps':maps,'alpha':alpha,'vertexColor':color is not None,'materialMode':'imported reference','baseColor':base})
        if not parts:raise ValueError('No mesh geometry')
        (out/'manifest.json').write_text(json.dumps({'engine':'reference','lod':0,'recipe':{'source':path.name,'up':up},'parts':parts},indent=2))
        return metrics(load(out)[1])
    except Exception:
        import shutil
        shutil.rmtree(out);raise
