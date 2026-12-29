"""A_01-specific authoring study: measure the source's leaf stations and
retain its original planter. No reference foliage triangles are exported."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from plant_mesh import load, export_glb, metrics

def features(imported,pot_path):
    p=load(imported)[1][0];P=p['position'];F=p['index'];U=p['uv']
    _,inv=np.unique(np.round(P,5),axis=0,return_inverse=True)
    tri=inv[F];u=tri.ravel();v=np.roll(tri,1,axis=1).ravel()
    _,lab=connected_components(coo_matrix((np.ones(len(u)),(u,v)),shape=(inv.max()+1,)*2),directed=False)
    groups=lab[inv[F[:,0]]];leaves=[];plantids=[];potids=[]
    for k in np.unique(groups):
        fi=F[groups==k];idx=np.unique(fi);pos=P[idx];uv=U[idx]
        if uv[:,0].min()>.68:potids.extend(fi.tolist());continue
        plantids.extend(idx.tolist())
        # V increases from petiole base toward blade tip in this original atlas.
        order=np.argsort(uv[:,1]);cuts=np.flatnonzero(np.diff(uv[order,1])>max(.008,np.ptp(uv[:,1])*.045))+1
        rows=[x for x in np.split(order,cuts) if len(x)]
        centres=[];widths=[];sides=[]; ribs=[]; edges=[]; atlas=[]
        for row in rows:
            a=pos[row];q=uv[row]
            lo=a[np.argmin(q[:,0])];hi=a[np.argmax(q[:,0])]
            centres.append((lo+hi)*.5);widths.append(np.linalg.norm(hi-lo));sides.append(hi-lo)
            # Atlas U orders the three lamina stations. Preserve actual midrib
            # and edge measurements, not reference triangles.
            qlo=int(np.argmin(q[:,0]));qhi=int(np.argmax(q[:,0]))
            qm=int(np.argmin(abs(q[:,0]-(q[qlo,0]+q[qhi,0])*.5)))
            ribs.append(a[qm]);edges.append([a[qlo],a[qhi]])
            atlas.append([q[qlo],q[qm],q[qhi]])
        widths=np.array(widths);wid=int(np.argmax(widths))
        start=max(1,int(np.flatnonzero(widths>widths[wid]*.35)[0])-1)
        if len(centres)-start<2:raise ValueError('Unable to resolve blade stations')
        leaves.append(dict(stem=np.asarray(centres[:start+1]),blade=np.asarray(centres[start:]),
            side=(sides[wid]/widths[wid]).tolist(),width=float(widths[wid]/2),radius=float(np.clip(np.median(widths[:start])*.4,.003,.012)),
            midrib=np.asarray(ribs[start:]), edges=np.asarray(edges[start:]),
            stem_widths=widths[:start+1].tolist(), atlas=np.asarray(atlas).tolist(),
            blade_start=start))
    if len(leaves)!=13 or len(potids)!=304:raise ValueError('Unexpected A_01 topology; check reference import')
    fp=P[np.unique(plantids)];lo=fp.min(0);hi=fp.max(0);origin=(lo+hi)/2;origin[1]=lo[1]
    for leaf in leaves:
        for k in ('stem','blade','midrib','edges'):leaf[k]=(leaf[k]-origin).tolist()
    F=np.asarray(potids);ix,inv=np.unique(F,return_inverse=True)
    pot=dict(p,position=(P[ix]-origin).astype('<f4'),normal=p['normal'][ix],uv=U[ix],index=inv.reshape(-1,3).astype('<u4'),color=None if p['color'] is None else p['color'][ix])
    export_glb([pot],pot_path)
    ref=dict(p,position=(P-origin).astype('<f4'))
    return dict(leaves=leaves),float(hi[1]-lo[1]),ref,pot,origin
