"""Mesh-space and baked-content grouping; never an equivalence proof."""
import numpy as np

def descriptors(ids,vertices,positions,labels,channels,semantics,*,edge_weight=.5):
    if not np.isfinite(edge_weight) or not 0<=edge_weight<=1:raise ValueError("Invalid edge weight")
    ids=np.asarray(ids);v=np.asarray(vertices);p=np.asarray(positions,float)
    if v.shape!=(len(ids),3) or v.dtype.kind not in "iu" or p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or np.any(v<0) or np.any(v>=len(p)):
        raise ValueError("Invalid physical triangle positions")
    t=p[v];a=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)/2
    if np.any(a<=0):raise ValueError("Degenerate physical triangles")
    scale=float(np.linalg.norm(np.ptp(t.reshape(-1,3),axis=0)))
    if not scale:raise ValueError("Empty physical extent")
    out={}
    for k in sorted(set(map(int,ids))):
        sel=ids==k;mask=labels==k
        if not mask.any():raise ValueError("Missing chart samples")
        centroid=np.average(t[sel].mean(axis=1),weights=a[sel],axis=0)
        features=[];edge_features=[]
        padded=np.pad(mask,1,constant_values=False)
        interior=mask & padded[:-2,1:-1] & padded[2:,1:-1] & padded[1:-1,:-2] & padded[1:-1,2:]
        edge=(mask & ~interior)[mask]
        for n,im in sorted(channels.items()):
            raw=im[mask];x=raw.astype(float)
            if raw.dtype.kind in "ui":x/=np.iinfo(raw.dtype).max
            if semantics[n]=="srgb":x=np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
            elif semantics[n]=="normal":
                x=x*2-1
                lens=np.linalg.norm(x,axis=-1,keepdims=True)
                if np.any(lens<=1e-12):raise ValueError("Invalid normal")
                x=x/lens
            # Per-channel mean and std; equal channel weighting independent of dimensionality.
            features.append(np.r_[x.mean(axis=0).ravel(),x.std(axis=0).ravel()]/np.sqrt(2*x.shape[-1]))
            y=x[edge]
            edge_features.append(np.r_[y.mean(axis=0).ravel(),y.std(axis=0).ravel()]/np.sqrt(2*x.shape[-1]))
        f=np.concatenate(features)/np.sqrt(len(features))
        e=np.concatenate(edge_features)/np.sqrt(len(edge_features))
        out[k]=(centroid/scale,np.r_[np.sqrt(1-edge_weight)*f,np.sqrt(edge_weight)*e])
    return out

def chunks(keys,desc,limit,weight):
    """Greedy compact groups: seed by physical Morton rank, then choose nearest
    candidate to current group's centroid in joint normalized feature space."""
    from .hierarchy import morton
    if not np.isfinite(weight) or not 0<=weight<=1:raise ValueError("Invalid content weight")
    keys=sorted(keys);pos=np.array([desc[k][0] for k in keys]);lo=pos.min(0)
    q=np.round((pos-lo)/max(float(np.ptp(pos,axis=0).max()),1e-12)*1023).astype(int)
    def code3(a):
        return sum(((int(a[j])>>i)&1)<<(3*i+j) for i in range(10) for j in range(3))
    rank={k:code3(a) for k,a in zip(keys,q)}
    remaining=set(keys);out=[]
    while remaining:
        seed=min(remaining,key=lambda k:(rank[k],k));remaining.remove(seed);group=[seed]
        while remaining and len(group)<limit:
            p=np.mean([desc[k][0] for k in group],axis=0)
            f=np.mean([desc[k][1] for k in group],axis=0)
            def score(k):
                a,b=desc[k]
                return ((1-weight)*float(np.linalg.norm(a-p))+weight*float(np.linalg.norm(b-f)),rank[k],k)
            k=min(remaining,key=score);remaining.remove(k);group.append(k)
        out.append(group)
    return out
