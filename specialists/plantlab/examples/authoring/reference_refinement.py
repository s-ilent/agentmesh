"""A_01 measured blade profile study. Private reference atlas is read from
the original imported reference; no original foliage geometry is emitted.
Run against a reference commission's imported directory, or use the original
commission to create it. Output folder must not exist.
"""
import argparse,sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from programming import preset,run_native
from plant_mesh import load,export_glb,metrics
from preview import sheet
from reference_features import features
from scipy.spatial import cKDTree

def transfer_atlas(part,params,ref):
    # Native sweep: 8 rows x 6 cols; blade: 18 rows x 8 cols.
    # Native brush emits regular grids in insertion order. Interpolate the
    # measured U/V atlas stations independently of the regenerated triangles.
    uv=[];offset=0
    for leaf in params['leaves']:
        a=np.asarray(leaf['atlas']);start=leaf['blade_start']
        for rows,cols,station in [(8,6,a[:start+1]),(18,8,a[start:])]:
            for t in np.linspace(0,1,rows+1):
                k=t*(len(station)-1);i=min(int(k),len(station)-1)
                row=station[i]*(1-(k-i))+station[min(i+1,len(station)-1)]*(k-i)
                for u in np.linspace(0,1,cols+1):
                    # Sweep uses two mirrored halves of the atlas strip;
                    # the blade maps left/midrib/right continuously.
                    if cols==6:u=1-abs(2*u-1)
                    j=min(int(2*u),1);s=2*u-j
                    uv.append(row[j]*(1-s)+row[j+1]*s)
    uv=np.asarray(uv,dtype='<f4')
    if len(uv)!=len(part['position']):raise ValueError('Unexpected native grid topology')
    return dict(part,uv=uv,color=None,textures={'albedo':ref['textures']['albedo']},
                materialMode='original reference atlas remapped',alpha=ref['alpha'],
                baseColor=[1,1,1,1])

def distance(ref,parts,params):
    # Sample foliage only, not pot. Use a fixed seed and area-weighted samples.
    # This is a geometric error diagnostic, not a visual quality score.
    import trimesh
    def sample(p,n):
        mesh=trimesh.Trimesh(vertices=p['position'],faces=p['index'],process=False)
        return trimesh.sample.sample_surface(mesh,n,seed=42)[0]
    # Pot triangles are in original atlas's right-hand region.
    p=dict(ref,index=ref['index'][np.min(ref['uv'][ref['index'],0],axis=1)<.68])
    a=sample(p,15000);b=sample(parts[0],15000)
    ab=cKDTree(b).query(a)[0];ba=cKDTree(a).query(b)[0]
    return {'symmetric_mean_m':float((ab.mean()+ba.mean())/2),
            'symmetric_p95_m':float(np.percentile(np.r_[ab,ba],95))}

def run(imported,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    params,height,ref,pot,origin=features(imported,out/'pot.glb')
    spec=preset('treegen','Prayer Plant',42,height=height,spread=1,leaf='#467d19',
        tips='#87a946',variation=.18,detail='closeup',resolution=512,roughness=.65)
    for name,program in [('baseline','reconstruct_a01.mjs'),('profile','reconstruct_profile.mjs')]:
        run_native(Path(__file__).with_name(program),spec,out/name,params)
    old=load(out/'baseline')[1];new=load(out/'profile')[1]
    textured=[transfer_atlas(new[0],params,ref)]
    for name,parts in [('profile_native',new),('profile_atlas',textured)]:
        export_glb(parts+[pot],out/(name+'.glb'))
    sheet([('Original A_01',[ref]),('Previous native blade',old+[pot]),
           ('Measured blade profile',new+[pot]),('Profile + original atlas',textured+[pot])],
          out/'review.png',360,(0,45,90,135),world_frame=True)
    report={'previous':distance(ref,old,params),'refined':distance(ref,new,params),
            'native':metrics(new+[pot]),'atlas':metrics(textured+[pot]),'origin':origin.tolist()}
    (out/'measurements.json').write_text(json.dumps(report,indent=2))
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('imported',type=Path);ap.add_argument('out',type=Path)
    a=ap.parse_args();print(json.dumps(run(a.imported,a.out),indent=2))
