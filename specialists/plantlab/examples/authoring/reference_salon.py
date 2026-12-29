"""Salon vegetation: reconstruct repeated laminae, stem rings and compact
clump volumes from the original atlas. Preserve the authored rose and bud
meshes, containers and soil. Never approximate layered petals with beads.
"""
import argparse,json,sys,subprocess,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from collections import Counter
from plant_mesh import load,import_mesh,export_glb,metrics
from programming import preset,run_native
from reference_organs import edge_groups,lamina,subset,fit_distance
from preview import sheet

def ring_grid(part,f,swap=False):
    ix=np.unique(f);p=part['position'][ix];uv=part['uv'][ix]
    a=uv[:,::-1] if swap else uv
    vals=np.unique(np.round(a[:,1],4));rings=[];us=[]
    for t in vals:
        ids=np.flatnonzero(abs(a[:,1]-t)<.00011)
        # Group duplicate UVs from split normals.
        q=np.unique(np.round(a[ids,0],4))
        rings.append([p[ids[abs(a[ids,0]-u)<.00011]].mean(0) for u in q])
        us.append([uv[ids[abs(a[ids,0]-u)<.00011]].mean(0) for u in q])
    pp,uu=np.asarray(rings),np.asarray(us)
    if pp.ndim!=3 or pp.shape[1]<4:raise ValueError('Invalid salon ring grid')
    c=pp[0,:-1].mean(0);ax=pp[1,:-1].mean(0)-c
    if np.dot(np.cross(pp[0,1]-pp[0,0],ax),pp[0,0]-c)<0:
        pp=pp[:,::-1];uu=uu[:,::-1]
    return dict(kind='ring',rows=len(pp)-1,cols=pp.shape[1]-1,rings=pp.tolist(),uv_rings=uu.tolist())

def leaf(part,f,compact):
    o=lamina(dict(part,uv=part['uv'][:,::-1]),f,4 if compact else 6,1)
    for k in ('uv_left','uv_mid','uv_right'):o[k]=np.array(o[k])[:,::-1].tolist()
    return o

def bead(part,f,rows,cols,ripple=0):
    ix=np.unique(f);p=part['position'][ix];uv=part['uv'][ix]
    lo,hi=p.min(0),p.max(0)
    return dict(kind='bead',rows=rows,cols=cols,centre=((lo+hi)/2).tolist(),
        radius=((hi-lo)/2).tolist(),uv_min=uv.min(0).tolist(),uv_max=uv.max(0).tolist(),ripple=ripple)

def extract(part,compact=True):
    groups=edge_groups(part)
    cent=np.array([part['position'][np.unique(f)].mean(0) for f in groups])
    pairs=cKDTree(cent[:,[0,2]]).query_pairs(.65,output_type='ndarray')
    n,lab=connected_components(coo_matrix((np.ones(len(pairs)),(pairs[:,0],pairs[:,1])),shape=(len(cent),)*2),directed=False)
    if n!=3:raise ValueError('Expected three salon specimens')
    results=[]
    for k in range(n):
        fs=[groups[j] for j in np.flatnonzero(lab==k)]
        organs=[];plant=[];pots=[];flowers=[];omitted=0;counts=Counter()
        for f in fs:
            uv=part['uv'][np.unique(f)];lo,hi=uv.min(0),uv.max(0)
            ntri=len(f)
            if ntri==10 and hi[0]>.9:
                o=leaf(part,f,compact);counts['leaves']+=1
            elif ntri==56:
                o=ring_grid(part,f,True);counts['stems']+=1
            elif ntri==20 and lo[0]<.1:
                o=ring_grid(part,f);counts['trunks']+=1
            elif ntri==560:
                flowers.extend(f.tolist());counts['blooms']+=1;continue
            elif ntri==70:
                o=bead(part,f,5,10);counts['foliage_clumps']+=1
            elif ntri==20 and .42<lo[0]<.45:
                flowers.extend(f.tolist());counts['buds']+=1;continue
            elif ntri in (40,400) or (ntri==20 and lo[0]>.47):
                pots.extend(f.tolist());continue
            elif ntri==2 or ntri==10:
                omitted+=ntri;continue
            else:raise ValueError(f'Unclassified salon component {ntri}: {lo} {hi}')
            organs.append(o);plant.extend(f.tolist())
        results.append(dict(organs=organs,counts=dict(counts),source=subset(part,np.concatenate(fs)),
            target=subset(part,plant),pot=subset(part,pots),
            flowers=subset(part,flowers) if flowers else None,omitted=omitted))
    return results

def run(imported,out,compact=True):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    parts=load(imported)[1]
    if len(parts)!=1:raise ValueError('Expected a single salon atlas mesh')
    part=parts[0];spec=preset('treegen','Prayer Plant',42,height=1,spread=1,detail='closeup',resolution=128)
    reports=[];allparts=[];rows=[]
    for i,s in enumerate(extract(part,compact)):
        path=out/f'specimen_{i}'
        run_native(Path(__file__).with_name('reconstruct_organs.mjs'),spec,path,{'organs':s['organs']})
        a=load(path)[1][0]
        a=dict(a,name=f'specimen_{i}_plant',label=f'specimen_{i}_plant',kind='leaf',color=None,
               textures={'albedo':part['textures']['albedo']},alpha=part['alpha'],
               baseColor=[1,1,1,1],materialMode='original atlas; regenerated foliage and stems')
        x,y,z=a['position'][a['index']].transpose(1,0,2)
        a['index']=a['index'][np.linalg.norm(np.cross(y-x,z-x),axis=1)>1e-11]
        pot=dict(s['pot'],name=f'specimen_{i}_pot',label=f'specimen_{i}_pot')
        rebuilt=[a,pot]
        if s['flowers'] is not None:
            roses=dict(s['flowers'],name=f'specimen_{i}_roses',label=f'specimen_{i}_roses',
                       kind='flower',materialMode='original authored rose and bud geometry')
            rebuilt.append(roses)
        allparts+=rebuilt
        export_glb(rebuilt,path/'reconstruction.glb')
        sheet([('Original',[s['source']]),('Rebuilt + original roses',rebuilt)],path/'review.png',420,(0,45,90),world_frame=True)
        reports.append(dict(counts=s['counts'],omitted_triangles=s['omitted'],
            preserved_flower_triangles=0 if s['flowers'] is None else len(s['flowers']['index']),
            fit=fit_distance(s['target'],a),source=metrics([s['source']]),rebuilt=metrics(rebuilt)))
        rows += [(f'Specimen {i}: original',[s['source']]),(f'Specimen {i}: rebuilt',rebuilt)]
    export_glb(allparts,out/'salon.glb')
    # Each specimen pair has its own matched scale, not a common scene scale.
    from PIL import Image
    ims=[Image.open(out/f'specimen_{i}'/'review.png').convert('RGB') for i in range(len(reports))]
    img=Image.new('RGB',(max(x.width for x in ims),sum(x.height for x in ims)))
    y=0
    for im in ims:img.paste(im,(0,y));y+=im.height
    img.save(out/'review.png')
    report=dict(compact=compact,flower_policy='preserve original rose and bud meshes',specimens=reports,source=metrics(parts),rebuilt=metrics(allparts))
    (out/'measurements.json').write_text(json.dumps(report,indent=2))
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('output',type=Path)
    ap.add_argument('--imported',type=Path);ap.add_argument('--archives',type=Path);ap.add_argument('--blender',type=Path)
    ap.add_argument('--detailed',action='store_true');a=ap.parse_args()
    if a.imported:r=run(a.imported,a.output,not a.detailed)
    elif a.archives and a.blender:
        a.output.mkdir(parents=True,exist_ok=False)
        name='w01_2f_salon_plant.model.fbx'
        with zipfile.ZipFile(a.archives/'plants.zip') as z:z.extract(name,a.output)
        glb=a.output/'reference.glb'
        proc=subprocess.run([str(a.blender),'-b','-t','2','-P',str(ROOT/'blender_reference.py'),'--',str(a.output/name),str(glb)],capture_output=True,text=True,timeout=180)
        (a.output/'blender.log').write_text(proc.stdout+proc.stderr)
        if not glb.is_file():raise RuntimeError('Blender did not export reference')
        import_mesh(glb,a.output/'imported');r=run(a.output/'imported',a.output/'rebuilt',not a.detailed)
    else:ap.error('Provide --imported or --archives and --blender')
    print(json.dumps(r,indent=2))
