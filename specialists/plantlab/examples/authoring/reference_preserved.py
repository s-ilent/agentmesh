"""Feature-preserving rebuild of the supplied A/B/C reference plants.

Retain authored indexed surfaces and all GLB attributes/materials. The original
FBX is required; this is not a generator for replacement leaf geometry.
A JSON recipe identifies the editable organs without embedding source meshes.
"""
import argparse, copy, hashlib, json, struct, subprocess, sys
from collections import Counter
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from reference_organs import edge_groups

def read_glb(path):
    raw = Path(path).read_bytes()
    magic, version, length = struct.unpack_from('<4sII', raw)
    if (magic, version, length) != (b'glTF', 2, len(raw)):
        raise ValueError('Expected GLB 2.0')
    n, tag = struct.unpack_from('<I4s', raw, 12)
    if tag != b'JSON':
        raise ValueError('Expected JSON chunk')
    d = json.loads(raw[20:20+n])
    m, tag = struct.unpack_from('<I4s', raw, 20+n)
    if tag != b'BIN\0' or 28+n+m != len(raw) or len(d['buffers']) != 1:
        raise ValueError('Expected one embedded buffer')
    return d, bytearray(raw[28+n:])

def accessor(d, buf, i):
    a = d['accessors'][i]
    if 'sparse' in a:
        raise ValueError('Sparse accessors not supported')
    v = d['bufferViews'][a['bufferView']]
    dt = np.dtype({5126:'<f4',5121:'u1',5123:'<u2',5125:'<u4'}[a['componentType']])
    w = {'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
    return np.ndarray((a['count'],w), dtype=dt, buffer=buf,
        offset=v.get('byteOffset',0)+a.get('byteOffset',0),
        strides=(v.get('byteStride',dt.itemsize*w),dt.itemsize))

def write_glb(d, buf, path):
    raw = json.dumps(d, separators=(',',':')).encode()
    raw += b' ' * ((-len(raw))%4)
    buf = bytes(buf) + b'\0' * ((-len(buf))%4)
    Path(path).write_bytes(struct.pack('<4sII',b'glTF',2,28+len(raw)+len(buf))
        +struct.pack('<I4s',len(raw),b'JSON')+raw
        +struct.pack('<I4s',len(buf),b'BIN\0')+buf)

def classify(variant, pi, f, uv):
    n=len(f); lo,hi=uv[np.unique(f)].min(0),uv[np.unique(f)].max(0)
    if variant=='A':
        return 'planter' if lo[0]>.68 else 'leaf_and_petiole'
    if variant=='B':
        if pi==0:return 'planter'
        return {90:'frond',40:'stem',5:'stem_cap'}[n]
    if variant=='C':
        if lo[0]>.5 or (.18<lo[0]<.20 and hi[0]>.30):return 'planter'
        if n==6 and lo[0]>.35:return 'leaf'
        if lo[0]<.17 and n>=168:return 'jointed_cane'
        if .20<lo[0]<.23 and hi[0]<.30 and n>=8:return 'stem'
        return 'termination_detail'
    raise ValueError('Expected A, B or C')

EXPECTED={
 'A':{'planter':304,'leaf_and_petiole':464},
 'B':{'planter':76,'frond':810,'stem':360,'stem_cap':45},
 'C':{'planter':400,'leaf':576,'jointed_cane':616,'stem':432,'termination_detail':184},
}

def inspect(source, variant):
    d,b=read_glb(source)
    if len(d['meshes'])!=1:
        raise ValueError('Expected original reference mesh')
    groups=[]; count=Counter(); ids=Counter()
    for pi,p in enumerate(d['meshes'][0]['primitives']):
        a=p['attributes']
        pos=accessor(d,b,a['POSITION'])
        uv=accessor(d,b,a['TEXCOORD_0']).copy();uv[:,1]=1-uv[:,1]
        f=accessor(d,b,p['indices']).reshape(-1,3)
        organ_groups=edge_groups(dict(position=pos,uv=uv,index=f))
        for g in organ_groups:
            k=classify(variant,pi,g,uv); ids[k]+=1;count[k]+=len(g)
            ix=np.unique(g)
            groups.append(dict(id=f'{k}_{ids[k]:03}',kind=k,primitive=pi,
                               triangles=len(g),vertices=ix.tolist()))
    if dict(count)!=EXPECTED[variant]:
        raise ValueError(f'Unexpected reference topology: {dict(count)}')
    return dict(format='plant-preserved-reference/1',variant=variant,
        source_sha256=hashlib.sha256(Path(source).read_bytes()).hexdigest(),
        groups=groups,triangle_counts=dict(count),edits=[])

def build(source, recipe, output):
    expected=inspect(source,recipe['variant'])
    if any(recipe[k]!=expected[k] for k in ('format','source_sha256','groups','triangle_counts')):
        raise ValueError('Recipe does not match source reference')
    d,b=read_glb(source)
    primitives=d['meshes'][0]['primitives']
    # Preserve all source vertex buffers and indices at neutral settings.
    # Explicit edits transform a whole authored A_01 leaf + petiole together.
    # Do not independently move palm/bamboo stems/caps; their attachment
    # relationships are not yet represented as an editable hierarchy.
    lookup={g['id']:g for g in expected['groups']}
    touched=set()
    for edit in recipe['edits']:
        g=lookup[edit['organ']]
        if recipe['variant']!='A' or g['kind']!='leaf_and_petiole':
            raise ValueError('Individual edits currently supported only for complete A leaves')
        if g['id'] in touched:
            raise ValueError('Duplicate organ edit')
        touched.add(g['id'])
        pi=g['primitive'];ix=np.asarray(g['vertices'])
        for other in expected['groups']:
            if other['id']!=g['id'] and other['primitive']==pi and np.intersect1d(ix,other['vertices']).size:
                raise ValueError('Cannot edit shared vertex independently')
        a=primitives[pi]['attributes'];pos=accessor(d,b,a['POSITION'])
        normal=accessor(d,b,a['NORMAL'])
        # Local Blender coordinate: -Z is up after the source node rotation.
        # The original petiole base is the low end of this atlas's V.
        uv=accessor(d,b,a['TEXCOORD_0'])
        low=uv[ix,1].max();base=pos[ix[np.abs(uv[ix,1]-low)<.002]].mean(0)
        ang=np.radians(float(edit.get('yaw_degrees',0)))
        if not np.isfinite(ang):raise ValueError('Non-finite rotation')
        R=np.array([[np.cos(ang),-np.sin(ang),0],
                    [np.sin(ang),np.cos(ang),0],[0,0,1]])
        pos[ix]=(pos[ix]-base)@R.T+base
        normal[ix]=normal[ix]@R.T
        if 'TANGENT' in a:
            tangent=accessor(d,b,a['TANGENT']);tangent[ix,:3]=tangent[ix,:3]@R.T
        d['accessors'][a['POSITION']].update(min=pos.min(0).tolist(),max=pos.max(0).tolist())
    d['meshes'][0].setdefault('extras',{})['plantToolkit']={
        'policy':'authored feature preservation',
        'organ_counts':dict(Counter(g['kind'] for g in expected['groups'])),
        'triangle_counts':expected['triangle_counts']}
    write_glb(d,b,output)
    return expected['triangle_counts']

def convert(archive, blender, variant, out):
    import zipfile
    name=f'w01_1f_plant{variant}_01.model.fbx'
    with zipfile.ZipFile(archive) as z:
        z.extract(name,out)
    glb=out/'reference.glb'
    r=subprocess.run([str(blender),'-b','-t','2','-P',str(ROOT/'blender_reference.py'),
                      '--',str(out/name),str(glb)],capture_output=True,text=True,timeout=180)
    (out/'blender.log').write_text(r.stdout+r.stderr)
    if not glb.is_file():raise RuntimeError('FBX conversion failed')
    return glb

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('variant',choices=list('ABC'));p.add_argument('output',type=Path)
    p.add_argument('--glb',type=Path);p.add_argument('--archives',type=Path)
    p.add_argument('--blender',type=Path);p.add_argument('--recipe',type=Path)
    a=p.parse_args()
    if not (a.glb or (a.archives and a.blender)):
        p.error('Provide --glb or --archives and --blender')
    a.output.mkdir(parents=True,exist_ok=False)
    source=a.glb or convert(a.archives/'plants.zip',a.blender,a.variant,a.output)
    recipe=json.loads(a.recipe.read_text()) if a.recipe else inspect(source,a.variant)
    if recipe['variant']!=a.variant:raise ValueError('Recipe variant mismatch')
    counts=build(source,recipe,a.output/'reconstruction.glb')
    (a.output/'recipe.json').write_text(json.dumps(recipe,indent=2))
    print(json.dumps(counts,indent=2))

if __name__=='__main__':main()
