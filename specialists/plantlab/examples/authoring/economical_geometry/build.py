"""Rebuild renderer-independent, opaque economical plants and matched full-detail controls."""
import argparse, json, sys, struct
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
import plant
from programming import run_native
from plant_mesh import load, metrics
from preview import render

DEFINITIONS={'broadleaf':'independent_definitions','palm':'independent_definitions','fern':'new_growth_forms'}

def verify(path):
    _, parts=load(path)
    info=metrics(parts)
    scene=trimesh.load(path/'plant.glb',force='scene',process=False)
    assert sum(len(m.faces) for m in scene.geometry.values())==info['triangles']
    assert sum(len(m.vertices) for m in scene.geometry.values())==info['vertices']
    for p in parts:
        a=p['position'][p['index']]
        area=np.linalg.norm(np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]),axis=1)*.5
        assert np.all(area>1e-12), 'Degenerate triangle'
        assert np.all(np.linalg.norm(p['normal'],axis=1)>.1), 'Invalid normal'
        assert p['textures']['albedo'][:,:,3].min()==255, 'Unexpected cutout'
    with (path/'plant.glb').open('rb') as f:
        assert f.read(4)==b'glTF'
        f.seek(12);n,tag=struct.unpack('<I4s',f.read(8));assert tag==b'JSON'
        doc=json.loads(f.read(n))
    assert all(m.get('alphaMode','OPAQUE')=='OPAQUE' for m in doc['materials'])
    info['materials']=len(doc['materials'])
    return info

def compare(output,seed,size=400):
    canvas=Image.new('RGB',(size*4,(size+30)*len(DEFINITIONS)),(28,33,40));d=ImageDraw.Draw(canvas)
    for i,name in enumerate(DEFINITIONS):
        pp=[load(output/f'{name}_{seed}_{mode}')[1] for mode in ['full','economy']]
        m=metrics(pp[0]);frame=((np.array(m['bounds']['min'])+np.array(m['bounds']['max']))/2,max(m['dimensions_xyz']))
        for j,(mode,parts) in enumerate(zip(['full','economy'],pp)):
            for k,(az,el) in enumerate([(20,12),(110,40)]):
                x=(j*2+k)*size;y=i*(size+30)
                canvas.paste(render(parts,az,el,size,frame),(x,y))
                d.text((x+8,y+size+6),f'{name} | {mode} | {metrics(parts)["triangles"]:,} tris',fill='white')
    canvas.save(output/f'comparison_{seed}.jpg',quality=94)

def build(output,seeds):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    results={}
    for name,folder in DEFINITIONS.items():
        d=ROOT/'examples/authoring'/folder
        s=json.loads((d/'recipes.json').read_text())[name]
        for seed in seeds:
            for mode in ['full','economy']+(['compact'] if name!='broadleaf' else []):
                spec=plant.merge(s['recipe'],{'recipe':{'seed':seed}})
                params=dict(s['parameters'])
                if mode!='full':params['economy']=True if mode=='economy' else 'compact'
                path=output/f'{name}_{seed}_{mode}'
                run_native(d/'specimens.mjs',spec,path,params)
                results[path.name]=verify(path)
            base=load(output/f'{name}_{seed}_full')[1][0]
            for mode in ['economy']+(['compact'] if name!='broadleaf' else []):
                path=output/f'{name}_{seed}_{mode}'
                candidate=load(path)[1][0]
                assert all(np.array_equal(base['textures'][k],candidate['textures'][k]) for k in base['textures'])
                assert results[path.name]['triangles']<results[f'{name}_{seed}_full']['triangles']
    for seed in seeds:compare(output,seed)
    plant.save(output/'results.json',results)
    return results

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('output',type=Path);ap.add_argument('--seeds',type=int,nargs='+',default=[91,207]);args=ap.parse_args()
    print(json.dumps(build(args.output,args.seeds),indent=2))
