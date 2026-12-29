"""Run a native authoring commission using the source archives, not baked donors.
Usage: python examples/authoring/commissions.py calathea OUT
       python examples/authoring/commissions.py reference OUT --archives DIR --blender PATH
       python examples/authoring/commissions.py garden OUT [--distant]
Run after installing all required engines. Each OUT must not already exist.
"""
import argparse, json, os, subprocess, sys, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import numpy as np
import trimesh
import plant
from programming import preset, run_native, review
from plant_mesh import load, import_mesh, export_glb, metrics
from composition import transform, yaw_matrix
from preview import render, sheet
from reference_features import features
HERE=Path(__file__).resolve().parent

def calathea(out):
    base=preset('treegen','Prayer Plant',42)
    plant.generate(base,out/'prayer_base')
    intermediate=preset('treegen','Prayer Plant',42,height=.56,spread=1.08,
        leaf='#39784f',tips='#d4e6c3',variation=.18,roughness=.52,
        detail='closeup',resolution=512,natureOverrides={'count':13,'width':.235})
    intermediate['name']='Goeppertia orbifolia study'
    plant.generate(intermediate,out/'metadata')
    authored=json.loads(json.dumps(intermediate))
    authored['recipe'].update(natureOverrides={'count':16,'width':.185},spread=.92)
    run_native(HERE/'orbifolia.mjs',authored,out/'authored')
    review([('Stock Prayer Plant',out/'prayer_base'),('Metadata only',out/'metadata'),
            ('Native brush authoring',out/'authored')],out/'comparison.png',400,(0,60,120))

def reference(out,archives,blender):
    if not blender:raise ValueError('Supply --blender /path/to/blender')
    name='w01_1f_plantA_01.model.fbx'
    with zipfile.ZipFile(Path(archives)/'plants.zip') as z:z.extract(name,out)
    target=out/'reference.glb'
    result=subprocess.run([str(blender),'-b','-t','2','-P',str(ROOT/'blender_reference.py'),
        '--',str(out/name),str(target)],capture_output=True,text=True,timeout=180)
    (out/'blender.log').write_text(result.stdout+result.stderr)
    # Our supplied Blender build exported successfully but crashed at shutdown.
    # Validate the actual GLB rather than accepting exit status alone.
    if not target.is_file():raise RuntimeError('Blender did not produce a GLB')
    import_mesh(target,out/'imported')
    params,height,ref,pot,origin=features(out/'imported',out/'pot.glb')
    spec=preset('treegen','Prayer Plant',42,height=height,spread=1,leaf='#467d19',
        tips='#87a946',variation=.18,detail='closeup',resolution=512,roughness=.65)
    run_native(HERE/'reconstruct_a01.mjs',spec,out/'new_foliage',params)
    parts=load(out/'new_foliage')[1]+[pot]
    export_glb(parts,out/'reconstructed.glb')
    sheet([('Original A_01',[ref]),('Regenerated foliage + original pot',parts)],
          out/'comparison.png',420,(0,45,90,135),world_frame=True)
    plant.save(out/'measurements.json',dict(original=metrics([ref]),candidate=metrics(parts),
        leaf_count=len(params['leaves']),origin=origin.tolist(),blender_exit=result.returncode))

def planter(x,y,z,width=1.35,depth=.85):
    # Non-botanical scene support; not a new plant algorithm.
    meshes=[]
    for ext,ctr,col in [([width,.32,depth],[x,y+.16,z],[116,81,56,255]),
                         ([width-.1,.025,depth-.1],[x,y+.33,z],[60,41,28,255])]:
        m=trimesh.creation.box(extents=ext,transform=trimesh.transformations.translation_matrix(ctr))
        m.visual.vertex_colors=np.tile(col,(len(m.vertices),1));meshes.append(m)
    return meshes

def garden(out,distant=False):
    engines=Path(os.environ.get('PLANT_ENGINES',str(ROOT/'engines')))
    original=trimesh.load(engines/'plants-main/web/assets/house.glb',force='scene',process=False)
    host=trimesh.Scene()
    for node in original.graph.nodes_geometry:
        matrix,g=original.graph[node]
        if 'LOD0' in str(g):
            x=original.geometry[g].copy();x.apply_transform(matrix)
            host.add_geometry(x,node_name=node,geom_name=g)
    host.export(out/'host.glb');import_mesh(out/'host.glb',out/'host_imported')
    ivy=preset('overgrowth','Ivy on host',73)
    ivy['recipe']['params'].update({'climber.seeds':8,'climber.roofSeeds':4,'climber.budget':2000,'climber.leafSize':.14,'climber.leafDensity':1.35})
    ivy['recipe']['host'].update(include='LOD0',ground_margin=1.,tag_rules=[
        {'pattern':'window|glass|door|sign','tag':'noGrow'},
        {'pattern':'ground|terrain','tag':'ground'}])
    plant.generate(ivy,out/'background_ivy',lod=1,support_mesh=out/'host.glb')
    vine=preset('vine','Path-guided ivy',17)
    vine['recipe']['strokes']=[[{'position':[x,6.52,3.03],'normal':[0,0,1]}
        for x in [3.6,3.1,2.6,2.1,1.6,.9,.3,-.3,-.9,-1.5,-2.1,-2.7,-3.3]]]
    vine['recipe']['settings'].update(branchDensity=4,branchLength=.9,leafDensity=11,
        leafSize=.15,flowerDensity=1.5,flowerSize=.12)
    vine['recipe']['bloom']='open'
    plant.generate(vine,out/'guided_vine',support_mesh=out/'host.glb')
    fern=preset('treegen','Boston Fern',12,detail='closeup',height=.65,resolution=256)
    bird=preset('treegen','Bird’s Nest Fern',21,detail='closeup',height=.74,resolution=256)
    for key,spec in [('fern',fern),('birdfern',bird)]:
        plant.generate(spec,out/key,lod=1 if distant else 0)
    locs=[(-5.6,3.2,-.8),(-3.1,6.4,1.7),(-1.45,6.4,1.7),(.25,6.4,1.7),(2.2,6.4,1.7)]
    scene=trimesh.Scene([m for loc in locs for m in planter(*loc)])
    scene.export(out/'planters.glb');import_mesh(out/'planters.glb',out/'planters_imported')
    parts=[]
    for key in ['host_imported','background_ivy','guided_vine','planters_imported']:
        parts.extend(load(out/key)[1])
    for i,(x,y,z) in enumerate(locs):
        donor=load(out/('fern' if i%2==0 else 'birdfern'))[1]
        parts.extend(transform(donor,[(np.array([x-.25,y+.34,z]),yaw_matrix(i*57),.85),
                    (np.array([x+.25,y+.34,z]),yaw_matrix(i*57+110),.67)]))
    export_glb(parts,out/'garden.glb')
    render(parts,35,27,1000).save(out/'hero.png')
    sheet([('Roof garden',parts)],out/'comparison.png',620,(0,35,90,180))
    plant.save(out/'measurements.json',metrics(parts))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('task',choices=['calathea','reference','garden'])
    ap.add_argument('output',type=Path)
    ap.add_argument('--archives',type=Path,default=Path.cwd())
    ap.add_argument('--blender',type=Path)
    ap.add_argument('--distant',action='store_true')
    a=ap.parse_args();out=a.output.resolve();out.mkdir(parents=True)
    if a.task=='calathea':calathea(out)
    elif a.task=='reference':reference(out,a.archives,a.blender)
    else:garden(out,a.distant)
if __name__=='__main__':main()
