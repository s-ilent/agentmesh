#!/usr/bin/env python3
"""Plant toolkit CLI. All successful commands emit JSON on stdout."""
import argparse, json, sys, subprocess, shutil, os
from pathlib import Path
from plant_mesh import load, metrics, export_glb, reference_metrics, import_mesh
ROOT=Path(__file__).resolve().parent
ENGINES=['treegen','seedthree','eztree','overgrowth','vine']
def bridge(e,act,data,out=None):
    if e=='vine':
        import vine
        return vine.bridge(act,data)
    if e=='overgrowth':
        import overgrowth
        return overgrowth.bridge(act,data)
    cmd=['node']
    if e=='eztree':cmd+=['--loader',str(ROOT/'adapters/ez-loader.mjs')]
    cmd += [str(ROOT/'adapters/bridge.mjs'),e,os.environ.get('PLANT_ENGINES',str(ROOT/'engines')),act,json.dumps(data),str(out or ROOT)]
    r=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    if r.returncode:raise RuntimeError(r.stderr[-3000:])
    return json.loads(r.stdout.strip().splitlines()[-1])
def read(p):return json.loads(Path(p).read_text())
def save(p,obj):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,indent=2))
def merge(a,b):
    if not isinstance(b,dict):return b
    out=dict(a) if isinstance(a,dict) else {}
    for k,v in b.items():out[k]=merge(out.get(k),v)
    return out
def envelope(e,r,name=None):return {'format':'plant-toolkit/1','engine':e,'name':name or r['species'],'recipe':r}
def get_spec(path):
    s=read(path)
    if s.get('format')!='plant-toolkit/1' or s.get('engine') not in ENGINES or not isinstance(s.get('recipe'),dict):raise ValueError('Invalid toolkit recipe')
    return s
def generate(spec,out,lod=0,leaf=None,bark=None,origin=(0,0,0),yaw=0,scale=1,show_support=False,support_mesh=None):
    out=Path(out)
    if out.exists():raise FileExistsError(f'Output exists: {out}')
    out.mkdir(parents=True)
    try:
        from support import placement, validate_trellis, mesh_guide
        place=placement(origin,yaw,scale)
        if (show_support or support_mesh) and spec['engine'] not in ('eztree','overgrowth','vine'):raise ValueError('Support adapters require EZ-Tree, Overgrowth or Vine')
        if spec['engine']=='eztree':validate_trellis(spec['recipe']['options'])
        args={'recipe':spec['recipe'],'lod':lod,'placement':place,'showSupport':show_support}
        if spec['engine']=='vine':
            import vine
            vine.generate(spec['recipe'],lod,out,place,support_mesh)
        elif spec['engine']=='overgrowth':
            import overgrowth
            overgrowth.generate(spec['recipe'],lod,out,place,support_mesh)
            if support_mesh:import_mesh(out/'selected_host.glb',out/'context')
        else:
            if support_mesh:
                guide=out/'guide_triangles.bin';mesh_guide(support_mesh,guide,place);args['guide']=str(guide.resolve())
            bridge(spec['engine'],'generate',args,out)
            if support_mesh:import_mesh(support_mesh,out/'context')
        if (out/'context').exists():export_glb(load(out/'context')[1],out/'support.glb')
        for k,f in [('leaf',leaf),('wood',bark)]:
            if f:
                from PIL import Image
                Image.open(f).convert('RGBA').save(out/f'override_{k}.png')
        m,parts=load(out);info=metrics(parts);info.update(engine=spec['engine'],lod=lod,recipe=m['recipe'],placement=place,support=m.get('stats',{}).get('support'),supportMesh=str(support_mesh) if support_mesh else None,stats=m.get('stats',{}))
        save(out/'inspection.json',info);save(out/'plant.json',envelope(spec['engine'],m['recipe'],spec.get('name')));save(out/'placement.json',place)
        export_glb(parts,out/'plant.glb')
        return {'directory':str(out),'glb':str(out/'plant.glb'),'inspection':info}
    except Exception:
        shutil.rmtree(out)
        raise
def main():
    ap=argparse.ArgumentParser(description=__doc__);sub=ap.add_subparsers(dest='command',required=True)
    ls=sub.add_parser('list');ls.add_argument('--engine',choices=ENGINES);ls.add_argument('--query',default='')
    i=sub.add_parser('inspect-species');i.add_argument('engine',choices=ENGINES);i.add_argument('species')
    n=sub.add_parser('new');n.add_argument('engine',choices=ENGINES);n.add_argument('species');n.add_argument('output');n.add_argument('--seed',type=int,default=42)
    ed=sub.add_parser('edit');ed.add_argument('recipe');ed.add_argument('patch',help='JSON file, merged into native recipe');ed.add_argument('output')
    cs=sub.add_parser('create-species');cs.add_argument('base_recipe');cs.add_argument('definition',help='JSON object: name, plus overrides; SeedThree supports definition for native new key');cs.add_argument('output')
    g=sub.add_parser('generate');g.add_argument('recipe');g.add_argument('output');g.add_argument('--lod',type=int,default=0);g.add_argument('--leaf');g.add_argument('--bark');g.add_argument('--origin',type=float,nargs=3,default=[0,0,0]);g.add_argument('--yaw',type=float,default=0);g.add_argument('--scale',type=float,default=1);g.add_argument('--show-support',action='store_true');g.add_argument('--support-mesh',help='Y-up GLB/OBJ/PLY host: native surface growth for Overgrowth; guided strokes for Vine; experimental attraction for EZ-Tree')
    ins=sub.add_parser('inspect');ins.add_argument('directory')
    ex=sub.add_parser('export');ex.add_argument('directory');ex.add_argument('output')
    ren=sub.add_parser('render');ren.add_argument('directory');ren.add_argument('output');ren.add_argument('--size',type=int,default=420);ren.add_argument('--angles',type=float,nargs='+',default=[0,45,90,135]);ren.add_argument('--context',action='store_true')
    co=sub.add_parser('compare');co.add_argument('directories',nargs='+');co.add_argument('--output',required=True);co.add_argument('--size',type=int,default=420);co.add_argument('--context',action='store_true');co.add_argument('--world-frame',action='store_true')
    ref=sub.add_parser('analyse-reference');ref.add_argument('file')
    ir=sub.add_parser('import-reference');ir.add_argument('file');ir.add_argument('output');ir.add_argument('--up',choices=['y','z'],default='y')
    rv=sub.add_parser('review-image');rv.add_argument('file');rv.add_argument('directory');rv.add_argument('output');rv.add_argument('--angle',type=float,default=35);rv.add_argument('--size',type=int,default=500)
    cp=sub.add_parser('compose');cp.add_argument('recipe');cp.add_argument('output')
    a=ap.parse_args()
    if a.command=='compose':
        from composition import compose
        return compose(read(a.recipe),Path(a.recipe).resolve().parent,a.output)
    if a.command=='list':
        result=[]
        for e in [a.engine] if a.engine else ENGINES:
            for row in bridge(e,'list',{}):
                if a.query.casefold() in json.dumps(row).casefold():result.append(dict(row,engine=e))
        return {'count':len(result),'species':result}
    if a.command=='inspect-species':return bridge(a.engine,'inspect',{'species':a.species})
    if a.command=='new':
        s=envelope(a.engine,bridge(a.engine,'recipe',{'species':a.species,'seed':a.seed}));save(a.output,s);return {'recipe':a.output,'spec':s}
    if a.command=='edit':
        s=get_spec(a.recipe);s['recipe']=merge(s['recipe'],read(a.patch));save(a.output,s);return {'recipe':a.output,'spec':s}
    if a.command=='create-species':
        s=get_spec(a.base_recipe);d=read(a.definition);s['name']=d['name']
        if s['engine']=='seedthree' and 'definition' in d:
            definition=d['definition'];s['recipe']['definition']={'base':s['recipe']['species'],**definition};s['recipe']['species']=definition['key']
            # Old default controls would overwrite new native definition; start clean.
            s['recipe']['controls']={}
        s['recipe']=merge(s['recipe'],d.get('overrides',{}));save(a.output,s)
        return {'recipe':a.output,'spec':s,'note':'New recipe; not necessarily a new botanical algorithm.'}
    if a.command=='generate':return generate(get_spec(a.recipe),a.output,a.lod,a.leaf,a.bark,a.origin,a.yaw,a.scale,a.show_support,a.support_mesh)
    if a.command=='inspect':
        path=Path(a.directory)/'inspection.json';return read(path) if path.exists() else metrics(load(a.directory)[1])
    if a.command=='export':
        export_glb(load(a.directory)[1],a.output);return {'glb':a.output}
    if a.command in ('render','compare'):
        from preview import sheet
        paths=[a.directory] if a.command=='render' else a.directories
        rows=[(Path(path).name,load(path)[1]+(load(Path(path)/'context')[1] if a.context and (Path(path)/'context').exists() else [])) for path in paths]
        sheet(rows,a.output,a.size,tuple(a.angles) if a.command=='render' else (0,45,90,135),world_frame=getattr(a,'world_frame',False))
        return {'image':a.output,'lighting':'diagnostic albedo + vertex color, no PBR or wind','scale':'shared world frame' if getattr(a,'world_frame',False) else 'shared maximum extent, individually centered'}
    if a.command=='import-reference':return import_mesh(a.file,a.output,a.up)
    if a.command=='review-image':
        from preview import render
        from PIL import Image,ImageDraw
        target=Image.open(a.file).convert('RGBA');target.thumbnail((a.size,a.size))
        review=Image.new('RGB',(2*a.size,a.size+36),(39,45,53));review.paste(target,((a.size-target.width)//2,(a.size-target.height)//2),target)
        review.paste(render(load(a.directory)[1],a.angle,12,a.size),(a.size,0))
        dr=ImageDraw.Draw(review);dr.text((8,a.size+10),'Reference (original framing)',fill='white');dr.text((a.size+8,a.size+10),'Candidate (auto framing)',fill='white');review.save(a.output)
        return {'image':a.output,'note':'Manual review only. Not camera-aligned, not a pixel similarity score.'}
    if a.command=='analyse-reference':
        if Path(a.file).suffix.lower() in ['.png','.jpg','.jpeg','.webp']:
            from PIL import Image
            import numpy as np
            im=Image.open(a.file).convert('RGBA');arr=np.asarray(im)
            if np.any(arr[:,:,3]<255):
                ys,xs=np.where(arr[:,:,3]>127);bounds=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())] if len(xs) else None
            else:bounds=None
            return {'file':a.file,'size':im.size,'alpha_subject_bounds':bounds,'note':'No automatic foreground segmentation or species classification.'}
        return reference_metrics(a.file)
if __name__=='__main__':
    try:print(json.dumps(main(),indent=2,default=str))
    except Exception as e:print(json.dumps({'error':str(e)}),file=sys.stderr);sys.exit(1)
