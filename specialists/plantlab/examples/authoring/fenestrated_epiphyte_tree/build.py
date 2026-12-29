"""Build independent native specimens. No reference inputs."""
import sys,json,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
import plant
from programming import run_native
from plant_mesh import load
from preview import render
from PIL import Image,ImageDraw
import trimesh
def build(output,seeds=(91,207)):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    specs=json.loads((Path(__file__).parent/'recipes.json').read_text())
    results={}
    for name,s in specs.items():
        for seed in seeds:
            spec=plant.merge(s['recipe'],{'recipe':{'seed':seed}})
            path=output/f'{name}_{seed}'
            info=run_native(Path(__file__).parent/'specimens.mjs',spec,path,s['parameters'])
            scene=trimesh.load(path/'plant.glb',force='scene',process=False)
            count=sum(len(m.faces) for m in scene.geometry.values())
            assert count==info['triangles'], (name,seed,count,info['triangles'])
            results[f'{name}_{seed}']={'triangles':count,'dimensions_xyz':info['dimensions_xyz']}
    size=400;canvas=Image.new('RGB',(size*len(seeds)*2,(size+30)*len(specs)),(28,33,40));d=ImageDraw.Draw(canvas)
    for i,name in enumerate(specs):
        for j,seed in enumerate(seeds):
            parts=load(output/f'{name}_{seed}')[1]
            for k,(az,el) in enumerate({"monstera":((20,20),(110,38)),"bromeliad":((20,15),(110,45)),"willow":((20,10),(110,25))}[name]):
                x=(j*2+k)*size;y=i*(size+30)
                canvas.paste(render(parts,az,el,size*2).resize((size,size),Image.Resampling.LANCZOS),(x,y));d.text((x+8,y+size+5),f'{name} | seed {seed} | {az}/{el}',fill='white')
    canvas.save(output/'review.jpg',quality=94)
    plant.save(output/'results.json',results)
    return results
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('output',type=Path);ap.add_argument('--seeds',type=int,nargs='+',default=[91,207]);args=ap.parse_args()
    print(json.dumps(build(args.output,args.seeds),indent=2))
