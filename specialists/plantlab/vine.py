
"""Headless adapter for VegetationGeneratorThreeJS, using its native IvyPlant."""
import json, math, os, sys, subprocess, zipfile, tarfile
from pathlib import Path
from PIL import Image
import numpy as np
ROOT=Path(__file__).resolve().parent
DEFAULT={'growthSpeed':.8,'stemRadius':.011,'branchDensity':6,'branchLength':.55,'wander':.5,'extend':.9,'leafDensity':14,'leafSize':.11,'flowerDensity':2.5,'flowerSize':.14}
RANGES={'growthSpeed':(.001,20),'stemRadius':(.0001,.2),'branchDensity':(0,25),'branchLength':(.03,3),'wander':(0,1),'extend':(0,5),'leafDensity':(0,80),'leafSize':(.005,1),'flowerDensity':(0,20),'flowerSize':(.005,1)}
def install(archives,dest):
    archives=Path(archives);dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    target=dest/'VegetationGeneratorThreeJS-main'
    if target.exists():raise ValueError(f'Refusing to overwrite {target}')
    with zipfile.ZipFile(archives/'VegetationGeneratorThreeJS-main.zip') as z:
        for m in z.infolist():
            p=Path(m.filename)
            if p.is_absolute() or '..' in p.parts or p.parts[0]!=target.name:raise ValueError('Unexpected archive path')
        z.extractall(dest)
    with tarfile.open(archives/'three-0.187.0.tgz') as t:
        for m in t.getmembers():
            if not m.isfile():continue
            p=Path(m.name)
            if p.parts[0]!='package' or '..' in p.parts:raise ValueError('Unexpected dependency path')
            d=target/'node_modules/three'/Path(*p.parts[1:]);d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(t.extractfile(m).read())
    return str(target)
def bridge(action,data):
    species='Path-guided ivy'
    if action=='list':return [dict(key=species,name=species,mode='painted surface stroke')]
    if data['species']!=species:raise ValueError('Unknown vine species')
    r=dict(species=species,seed=data.get('seed',42),settings=DEFAULT.copy(),strokes=[],snapDistance=.12,bloom='none')
    if action=='recipe':return r
    if action=='inspect':return dict(recipe=r,parameters={k:dict(default=v,min=RANGES[k][0],max=RANGES[k][1]) for k,v in DEFAULT.items()},strokes='List of paths; each path is a list of {position:[x,y,z],normal:[nx,ny,nz]} in host world coordinates, metres, Y-up.',lods=[0,1],bloom=['none','buds','open'],note='Ranges are toolkit safety limits; native growth uses a fixed 0.03 m step.')
    raise ValueError('Unknown action')
def validate(r):
    if r.get('species')!='Path-guided ivy':raise ValueError('Unknown vine species')
    if not isinstance(r.get('seed'),int) or not 0<=r['seed']<2**32:raise ValueError('Seed must be uint32')
    if r.get('bloom') not in ('none','buds','open'):raise ValueError('Invalid bloom mode')
    if not .005<=r.get('snapDistance',0)<=.5:raise ValueError('snapDistance must be 0.005..0.5 m')
    if set(r.get('settings',{}))-set(DEFAULT):raise ValueError('Unknown ivy setting')
    for k,v in r.get('settings',{}).items():
        lo,hi=RANGES[k]
        if not isinstance(v,(int,float)) or not lo<=v<=hi:raise ValueError('Setting outside toolkit range: '+k)
    strokes=r.get('strokes',[])
    if not 1<=len(strokes)<=24:raise ValueError('Supply 1..24 strokes')
    total=0
    for s in strokes:
        if not 2<=len(s)<=256:raise ValueError('Stroke requires 2..256 samples')
        ps=[]
        for sample in s:
            p=np.asarray(sample['position'],float);n=np.asarray(sample['normal'],float)
            if p.shape!=(3,) or n.shape!=(3,) or not np.isfinite(p).all() or not np.isfinite(n).all() or np.linalg.norm(n)<1e-6:raise ValueError('Invalid position or normal')
            ps.append(p)
        seg=np.linalg.norm(np.diff(ps,axis=0),axis=1)
        if (seg<.001).any():raise ValueError('Consecutive duplicate stroke points')
        total+=sum(seg)
    if total>30:raise ValueError('Total stroke length exceeds 30 m; split into batches')
    return total
def generate(recipe,lod,out,place,host):
    from plant_mesh import import_mesh
    if lod not in (0,1):raise ValueError('Vine quality is 0 (curved textured leaves), 1 (faceted leaves)')
    if not host:raise ValueError('Path-guided ivy requires --support-mesh')
    if place!=dict(origin=[0,0,0],yaw=0,scale=1):raise ValueError('Stroke coordinates already refer to world-space host; transform host and strokes first')
    validate(recipe)
    out=Path(out);context=out/'context'
    import_mesh(host,context)
    engine=Path(os.environ.get('PLANT_ENGINES',str(ROOT/'engines'))).resolve()
    if not (engine/'VegetationGeneratorThreeJS-main/src/ivy.ts').is_file():raise ValueError('Vine backend not installed; see vine.py install')
    cfg=out/'vine_input.json';cfg.write_text(json.dumps(dict(recipe=recipe,lod=lod,context=str(context.resolve()))))
    cmd=['node','--experimental-transform-types','--loader',str(ROOT/'adapters/vine-loader.mjs'),str(ROOT/'adapters/vine.mjs'),str(engine),str(cfg.resolve()),str(out.resolve())]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    if r.returncode:raise RuntimeError(r.stderr[-4000:])
    import cairosvg,io
    for f in out.glob('*_native.svg'):
        im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=f.read_bytes()))).convert('RGBA')
        # Buffer row 0 is UV v=0, i.e. bottom in upstream Three.js.
        np.asarray(im)[::-1].copy().tofile(out/(f.name.replace('_native.svg','_tex_albedo.bin')))
if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1]!='install':raise SystemExit('Usage: python vine.py install /path/to/archives')
    print(install(sys.argv[2],os.environ.get('PLANT_ENGINES',str(ROOT/'engines'))))
