"""Meeting-room tree reference authoring: recover branch rings by graph
distance from open bases, and leaf organs by raw index connectivity.
Regenerate using native TreeGen patches; retain planter and source atlases.
This is reference-topology-specific, not a generic botanical inference system.
"""
import argparse,json,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components,shortest_path
from reference_organs import edge_groups,subset,lamina,fit_distance
from plant_mesh import load,import_mesh,export_glb,metrics
from programming import preset,run_native
from preview import sheet

def raw_groups(part):
    F=part['index'];u=F.ravel();v=np.roll(F,1,axis=1).ravel()
    _,lab=connected_components(coo_matrix((np.ones(len(u)),(u,v)),shape=(len(part['position']),)*2),directed=False)
    return [F[lab[F[:,0]]==k] for k in np.unique(lab[F[:,0]])]

def graph_rings(part,faces):
    ix=np.unique(faces);P=part['position'][ix];U=part['uv'][ix]
    _,inv=np.unique(np.round(P,5),axis=0,return_inverse=True)
    F=inv[np.searchsorted(ix,faces)]
    edges=np.sort(np.stack([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]],1).reshape(-1,2),axis=1)
    ed,n=np.unique(edges,axis=0,return_counts=True)
    base=np.unique(ed[n==1])
    if len(base)!=4:raise ValueError('Expected one open four-sided branch base')
    G=coo_matrix((np.ones(len(ed)*2),(np.r_[ed[:,0],ed[:,1]],np.r_[ed[:,1],ed[:,0]])),shape=(inv.max()+1,)*2).tocsr()
    dist=shortest_path(G,directed=False,indices=base,unweighted=True).min(0)
    if not np.isfinite(dist).all():raise ValueError('Disconnected branch')
    out=[]
    for d in np.unique(dist):
        mask=np.isin(inv,np.flatnonzero(dist==d))
        out.append((P[mask],U[mask]))
    return out

def branch_profile(part,faces,compact):
    rings=graph_rings(part,faces); pp=[]; uu=[]
    # Locate seam duplicates in each ring. Order samples across the atlas
    # between the two seam UVs, not by global atlas U or V.
    for i,(p,u) in enumerate(rings):
        xyz,inv=np.unique(np.round(p,5),axis=0,return_inverse=True)
        if len(xyz)==1 and i==len(rings)-1:
            pp.append(np.repeat(p[:1],5,axis=0));uu.append(np.repeat(u.mean(0)[None],5,axis=0));continue
        if len(xyz)!=4:raise ValueError('Unexpected branch cross section')
        seam=[np.flatnonzero(inv==j) for j in range(4)]
        candidates=[j for j in seam if len(j)>1]
        if len(candidates)!=1:raise ValueError('Expected one UV seam per ring')
        ids=candidates[0];a,b=max(((a,b) for a in ids for b in ids),key=lambda ab:np.linalg.norm(u[ab[0]]-u[ab[1]]))
        axis=u[b]-u[a];dominant=np.argmax(abs(axis))
        if axis[dominant]<0:a,b=b,a;axis=-axis
        other=[j[0] for j in seam if len(j)==1]
        other.sort(key=lambda j:float(np.dot(u[j]-u[a],axis)))
        order=[a]+other+[b]
        if len(order)!=5:raise ValueError('Unexpected branch UV station')
        pp.append(p[order]);uu.append(u[order])
    pp,uu=np.asarray(pp),np.asarray(uu)
    # Make outward-facing ring winding for native patch indexing.
    c=pp[0,:4].mean(0);ax=pp[1,:4].mean(0)-c
    if np.dot(np.cross(pp[0,1]-pp[0,0],ax),pp[0,0]-c)<0:
        pp=pp[:,::-1];uu=uu[:,::-1]
    # Retain physical ring placement even when unequal segment lengths.
    return dict(kind='ring',rows=(len(pp)-1)*(1 if compact else 2),
        cols=4 if compact else 8,rings=pp.tolist(),uv_rings=uu.tolist())

def petiole(part,faces):
    # Petioles are two-sided folded strips with atlas U along their length.
    swapped=dict(part,uv=part['uv'][:,::-1])
    o=lamina(swapped,faces,1,2)
    for k in ('uv_left','uv_mid','uv_right'):
        o[k]=np.array(o[k])[:,::-1].tolist()
    return o

def extract(parts,compact):
    if len(parts)!=2:raise ValueError('Expected two source material parts')
    wood,leaf=sorted(parts,key=lambda p:len(p['index']))
    pot=[];branch=[];bf=[]
    for f in edge_groups(wood):
        if len(f) in (160,80,20):pot.extend(f.tolist())
        else:branch.append(branch_profile(wood,f,compact));bf.extend(f.tolist())
    blades=[];stems=[]
    for f in raw_groups(leaf):
        if len(f)==14:blades.append(lamina(leaf,f,3 if compact else 6,2 if compact else 4))
        elif len(f)==4:stems.append(petiole(leaf,f))
        else:raise ValueError('Unexpected foliage topology')
    if (len(branch),len(blades),len(stems),len(pot))!=(11,276,276,260):
        raise ValueError('Unexpected tree organ counts')
    return branch,blades+stems,subset(wood,bf),leaf,subset(wood,pot)

def run(imported,out,compact=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    parts=load(imported)[1];branch,fol,target_wood,target_leaf,pot=extract(parts,compact)
    spec=preset('treegen','Prayer Plant',42,height=1,spread=1,detail='closeup',resolution=128)
    new=[]
    for name,organs,target,kind in [('wood',branch,target_wood,'wood'),('foliage',fol,target_leaf,'leaf')]:
        run_native(Path(__file__).with_name('reconstruct_organs.mjs'),spec,out/name,{'organs':organs})
        a=load(out/name)[1][0]
        a=dict(a,name=name,label=name,kind=kind,color=None,textures={'albedo':target['textures']['albedo']},
               alpha=target['alpha'],baseColor=[1,1,1,1],materialMode='original reference atlas remapped')
        x,y,z=a['position'][a['index']].transpose(1,0,2)
        a['index']=a['index'][np.linalg.norm(np.cross(y-x,z-x),axis=1)>1e-11]
        new.append(a)
    export_glb(new+[pot],out/'reconstruction.glb')
    sheet([('Original',parts),('Native reconstruction',new+[pot])],out/'review.png',420,(0,45,90,135),world_frame=True)
    report={'compact':compact,'branches':len(branch),'leaf_blades':276,'petioles':276,
        'wood_fit':fit_distance(target_wood,new[0]),'foliage_fit':fit_distance(target_leaf,new[1]),
        'source_metrics':metrics(parts),'rebuilt_metrics':metrics(new+[pot])}
    (out/'measurements.json').write_text(json.dumps(report,indent=2))
    return report

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('output',type=Path)
    ap.add_argument('--imported',type=Path);ap.add_argument('--archives',type=Path);ap.add_argument('--blender',type=Path)
    ap.add_argument('--compact',action='store_true');a=ap.parse_args()
    if a.imported:r=run(a.imported,a.output,a.compact)
    elif a.archives and a.blender:
        a.output.mkdir(parents=True,exist_ok=False)
        name='w01_2f_croom_plant01.model.fbx'
        with zipfile.ZipFile(a.archives/'plants.zip') as z:z.extract(name,a.output)
        glb=a.output/'reference.glb'
        proc=subprocess.run([str(a.blender),'-b','-t','2','-P',str(ROOT/'blender_reference.py'),'--',str(a.output/name),str(glb)],capture_output=True,text=True,timeout=180)
        (a.output/'blender.log').write_text(proc.stdout+proc.stderr)
        if not glb.is_file():raise RuntimeError('Blender did not export reference')
        import_mesh(glb,a.output/'imported');r=run(a.output/'imported',a.output/'rebuilt',a.compact)
    else:ap.error('Provide --imported or --archives and --blender')
    print(json.dumps(r,indent=2))
