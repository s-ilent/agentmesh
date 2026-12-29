"""Reconstruct palm B_01 and bamboo C_01 from measured organs.
Private source atlases and planters are retained; no source plant triangles.
The palm remains an alpha-card frond, not explicit leaflet geometry.
"""
import argparse,sys,json,zipfile,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from programming import preset,run_native
from plant_mesh import load,export_glb,metrics,import_mesh
from preview import sheet

def edge_groups(part):
    """UV-aware edge connectivity: don't merge leaves that touch at a tip."""
    P,U,F=part['position'],part['uv'],part['index']
    _,inv=np.unique(np.round(np.c_[P,U],5),axis=0,return_inverse=True)
    tri=inv[F]
    ed=np.sort(np.stack([tri[:,[0,1]],tri[:,[1,2]],tri[:,[2,0]]],1).reshape(-1,2),axis=1)
    _,ei=np.unique(ed,axis=0,return_inverse=True)
    G=coo_matrix((np.ones(len(ei)),(np.repeat(np.arange(len(F)),3),ei)),
        shape=(len(F),ei.max()+1)).tocsr()
    _,lab=connected_components(G@G.T,directed=False)
    return [F[lab==k] for k in np.unique(lab)]

def stations(part,faces,tolerance=.001):
    ix=np.unique(faces); P=part['position'][ix]; U=part['uv'][ix]
    order=np.argsort(U[:,1]);cuts=np.flatnonzero(np.diff(U[order,1])>tolerance)+1
    return [(P[r],U[r]) for r in np.split(order,cuts)]

def lamina(part,faces,rows,cols):
    rings=stations(part,faces,.009)
    P=[];U=[]
    for p,u in rings:
        # Collapse split normals at the same UV station. Average the central
        # pair only when the atlas has no explicit centre vertex.
        a,b=np.argmin(u[:,0]),np.argmax(u[:,0])
        c=(u[a,0]+u[b,0])/2
        dd=abs(u[:,0]-c)
        ix=np.flatnonzero(dd<=dd.min()+.001)
        P.append([p[a],p[ix].mean(0),p[b]])
        U.append([u[a],u[ix].mean(0),u[b]])
    P,U=np.asarray(P),np.asarray(U)
    t=U[:,:,1].mean(1);t=(t-t[0])/(t[-1]-t[0])
    q=np.linspace(0,1,rows+1)
    # Shape-preserving cubic longitudinal interpolation avoids sharp card kinks.
    P=PchipInterpolator(t,P,axis=0)(q);U=PchipInterpolator(t,U,axis=0)(q)
    return dict(kind='lamina',rows=rows,cols=cols,left=P[:,0].tolist(),mid=P[:,1].tolist(),
        right=P[:,2].tolist(),uv_left=U[:,0].tolist(),uv_mid=U[:,1].tolist(),uv_right=U[:,2].tolist())

def tube(part,faces,cols=8,compact=False):
    rings=stations(part,faces,.0007)
    C=[];R=[];L=[];H=[]
    for p,u in rings:
        # UV seam duplicates must not bias ring centre.
        a=np.unique(np.round(p,6),axis=0)
        if len(a)<3:continue
        c=a.mean(0);r=np.linalg.norm(a-c,axis=1).mean()
        C.append(c);R.append([max(.0002,float(r))]);L.append(u[u[:,0].argmin()]);H.append(u[u[:,0].argmax()])
    if len(C)<2:raise ValueError('Not enough tube rings')
    rows=min(60,(1 if compact else 2)*(len(C)-1))
    return dict(kind='tube',rows=rows,cols=cols,centres=np.asarray(C).tolist(),radii=R,
                uv_left=np.asarray(L).tolist(),uv_right=np.asarray(H).tolist())

def subset(part,F):
    ix,inv=np.unique(np.asarray(F),return_inverse=True)
    return dict(part,position=part['position'][ix],normal=part['normal'][ix],uv=part['uv'][ix],
        index=inv.reshape(-1,3).astype('<u4'),color=None if part['color'] is None else part['color'][ix])

def extract(parts,variant,compact=False):
    if variant=='B':
        if len(parts)!=2:raise ValueError('Unexpected palm mesh structure')
        pot=[parts[0]];fol=parts[1]
    elif variant=='C':
        if len(parts)!=1:raise ValueError('Unexpected bamboo mesh structure')
        fol=parts[0];pot=[]
    else:raise ValueError('Unsupported reference')
    organs=[];plant_faces=[];pot_faces=[];omitted=[]
    for f in edge_groups(fol):
        uv=fol['uv'][np.unique(f)]
        lo,hi=uv.min(0),uv.max(0)
        if variant=='B':
            if len(f)==90:org=lamina(fol,f,8 if compact else 16,4 if compact else 6)
            elif len(f)==40:org=tube(fol,f,5 if compact else 6,compact)
            else:omitted.extend(f.tolist());continue
        else:
            if lo[0]>.5 or (.18<lo[0]<.20 and hi[0]>.30):
                pot_faces.extend(f.tolist());continue
            if len(f)==6 and lo[0]>.35:org=lamina(fol,f,4 if compact else 8,1 if compact else 2)
            elif (lo[0]<.17 and len(f)>=168) or (.20<lo[0]<.23 and hi[0]<.30 and len(f)>=8):
                org=tube(fol,f,(6 if lo[0]<.17 else 4) if compact else (8 if lo[0]<.17 else 6),compact)
            else:omitted.extend(f.tolist());continue
        organs.append(org);plant_faces.extend(f.tolist())
    if variant=='C':pot=[subset(fol,pot_faces)]
    counts={k:sum(o['kind']==k for o in organs) for k in ('lamina','tube')}
    expected={'B':{'lamina':9,'tube':9},'C':{'lamina':96,'tube':29}}[variant]
    if counts!=expected:raise ValueError(f'Unexpected organ counts {counts}, expected {expected}')
    return organs,fol,pot,subset(fol,plant_faces),len(omitted),counts

def fit_distance(a,b):
    import trimesh
    def sample(p,n=22000):
        m=trimesh.Trimesh(vertices=p['position'],faces=p['index'],process=False)
        return trimesh.sample.sample_surface(m,n,seed=42)[0]
    A,B=sample(a),sample(b);ab=cKDTree(B).query(A)[0];ba=cKDTree(A).query(B)[0]
    return dict(mean_m=float((ab.mean()+ba.mean())/2),p95_m=float(np.percentile(np.r_[ab,ba],95)))

def run(imported,out,variant,compact=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    parts=load(imported)[1]
    organs,fol,pot,target,omitted,counts=extract(parts,variant,compact)
    spec=preset('treegen','Prayer Plant',42,height=1,spread=1,detail='closeup',resolution=128)
    run_native(Path(__file__).with_name('reconstruct_organs.mjs'),spec,out/'native',{'organs':organs})
    new=load(out/'native')[1][0]
    new=dict(new,color=None,textures={'albedo':fol['textures']['albedo']},alpha=fol['alpha'],
        baseColor=[1,1,1,1],materialMode='original reference atlas remapped')
    # Remove degenerate triangles at pointed blade ends.
    a,b,c=new['position'][new['index']].transpose(1,0,2)
    new['index']=new['index'][np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-11]
    export_glb([new]+pot,out/'reconstruction.glb')
    sheet([('Original '+variant+'_01',parts),('Native rebuilt organs',[new]+pot)],
          out/'review.png',400,(0,45,90,135),world_frame=True)
    report={'source':variant+'_01','compact':compact,'counts':counts,'omitted_source_cap_triangles':omitted,
        'fit':fit_distance(target,new),'source_metrics':metrics(parts),'rebuilt_metrics':metrics([new]+pot)}
    (out/'measurements.json').write_text(json.dumps(report,indent=2))
    return report

def from_archive(archives,blender,out,variant,compact=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    name=f'w01_1f_plant{variant}_01.model.fbx'
    with zipfile.ZipFile(Path(archives)/'plants.zip') as z:z.extract(name,out)
    glb=out/'reference.glb'
    r=subprocess.run([str(blender),'-b','-t','2','-P',str(ROOT/'blender_reference.py'),'--',
        str(out/name),str(glb)],capture_output=True,text=True,timeout=180)
    (out/'blender.log').write_text(r.stdout+r.stderr)
    if not glb.is_file():raise RuntimeError('Blender did not produce GLB')
    import_mesh(glb,out/'imported')
    return run(out/'imported',out/'rebuilt',variant,compact)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('variant',choices=['B','C']);ap.add_argument('output',type=Path)
    ap.add_argument('--imported',type=Path);ap.add_argument('--archives',type=Path)
    ap.add_argument('--blender',type=Path);ap.add_argument('--compact',action='store_true');a=ap.parse_args()
    if a.imported:report=run(a.imported,a.output,a.variant,a.compact)
    elif a.archives and a.blender:report=from_archive(a.archives,a.blender,a.output,a.variant,a.compact)
    else:ap.error('Provide --imported or --archives and --blender')
    print(json.dumps(report,indent=2))
