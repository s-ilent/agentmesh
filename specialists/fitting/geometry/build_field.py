"""Create reusable controls from paired anatomical rings on two triangulated OBJ bodies.
Profiles deliberately require manually verified landmarks, common T-pose, metres/Y-up.
"""
import argparse,json
import numpy as np
import trimesh

def ring(mesh,axis,h,side,x_limit,y_min,n):
    normal=np.eye(3)[axis]
    seg=trimesh.intersections.mesh_plane(mesh,normal,normal*h)
    m=seg.mean(1);sel=np.ones(len(m),dtype=bool)
    if side:sel &= m[:,0]*side>0
    if x_limit is not None:sel &= np.abs(m[:,0])<x_limit
    if y_min is not None:sel &= m[:,1]>y_min
    seg=seg[sel]
    if len(seg)==0:return np.zeros((n,3)),np.zeros(n,dtype=bool)
    dims=[i for i in range(3) if i!=axis];q=seg[:,:,dims];c=(q.min((0,1))+q.max((0,1)))/2
    a=np.arange(n)*2*np.pi/n;dirs=np.stack([np.cos(a),np.sin(a)],1);p=q[:,0]-c;e=q[:,1]-q[:,0]
    cross=lambda a,b:a[...,0]*b[...,1]-a[...,1]*b[...,0]
    den=cross(dirs[:,None,:],e[None,:,:]);den[np.abs(den)<1e-12]=np.nan
    r=cross(p,e)[None,:]/den;u=cross(p[None,:,:],dirs[:,None,:])/den
    r=np.where((u>=-1e-6)&(u<=1+1e-6)&(r>=0),r,-1).max(1)
    out=np.zeros((n,3));out[:,axis]=h;out[:,dims]=c+dirs*r[:,None];return out,r>=0

def build(source,target,profile):
    A=[];B=[];regions=[];missing=[]
    for section in profile['sections']:
        label=section['name'];axis=section['axis'];count=section['rings'];n=section['angles'];side=section.get('side',0);x=section['source'];y=section['target']
        if len(x['levels'])!=len(y['levels']):raise ValueError('Landmark counts differ: '+label)
        hs=np.interp(np.linspace(0,len(x['levels'])-1,count),np.arange(len(x['levels'])),x['levels']);ht=np.interp(np.linspace(0,len(y['levels'])-1,count),np.arange(len(y['levels'])),y['levels'])
        for i,(h,j) in enumerate(zip(hs,ht)):
            a,am=ring(source,axis,h,side,x.get('x_limit'),x.get('y_min'),n);b,bm=ring(target,axis,j,side,y.get('x_limit'),y.get('y_min'),n);ok=am&bm
            if not ok.all():missing.append((label,i,int(n-ok.sum())))
            A.extend(a[ok]);B.extend(b[ok]);regions.extend([label]*int(ok.sum()))
    A=np.asarray(A);B=np.asarray(B);regions=np.asarray(regions)
    if len(A)<4:raise ValueError('Too few controls; check pose, scale and profile')
    _,ix=np.unique(np.round(A,5),axis=0,return_index=True)
    return A[ix],B[ix],regions[ix],missing

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source_obj');p.add_argument('target_obj');p.add_argument('profile');p.add_argument('output');args=p.parse_args()
    s=trimesh.load(args.source_obj,force='mesh',process=False);t=trimesh.load(args.target_obj,force='mesh',process=False);profile=json.load(open(args.profile));a,b,r,missing=build(s,t,profile);np.savez_compressed(args.output,source=a,target=b,region=r,smoothing=profile.get('smoothing',.004),**profile.get('foot',{}));print(json.dumps({'controls':len(a),'missing_rings':missing},indent=2))
