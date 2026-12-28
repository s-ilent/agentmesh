"""Real hardware GLB control (0.13 uvunwrap pack), plus footprint, thin rule,
mirrored UV tangent and external blocker negative controls. No production model edits.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import json,sys
from pathlib import Path
import numpy as np
from agentmesh.surface_stamps import Stamp,apply_stamps,ink_rectangle,screw,rgba_art
from agentmesh.stamp_glb import read,write
from agentmesh.atlas import srgb_decode,_sample
from agentmesh.detail_budget import patch_budget

def quad():
    p=np.array([[0,0,0],[.028,0,0],[.028,.012,0],[0,.012,0]])
    i=np.array([[0,1,2],[0,2,3]]);uv=np.array([[.0625,.875],[.9375,.875],[.9375,.125],[.0625,.125]])
    n=np.tile([0,0,1.],(4,1));t=np.tile([1,0,0,-1.],(4,1))
    maps={'albedo':np.full((64,128,3),220,np.uint8),'normal':np.tile(np.array([128,128,255],np.uint8),(64,128,1)), 'metallic_roughness':np.full((64,128,3),128,np.uint8)}
    return p,i,uv,n,t,maps

def controls():
    p,i,uv,n,t,maps=quad();u=(1.,0.,0.);v=(0.,1.,0.);faces=(0,1)
    mark=Stamp('thin rule',(.014,.006,0),u,v,(.01,.00025),faces,ink_rectangle(.02,.0005,[.01]*3))
    out,r=apply_stamps(p,i,uv,n,t,maps,[mark],supersample=8,gutter=0)
    y,x=np.where(np.any(out['albedo']!=maps['albedo'],axis=2));bounds=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]
    assert bounds==[24,31,104,33],bounds
    assert len(x)==160 and np.array_equal(out['normal'],maps['normal']) and np.array_equal(out['metallic_roughness'],maps['metallic_roughness'])
    assert all(np.array_equal(a,b) for a,b in zip(apply_stamps(p,i,uv,n,t,maps,[mark],supersample=8,gutter=0)[0].values(),out.values()))
    bad=[]
    for key,stamp,kwargs in [('outside',Stamp('bad',(.025,.006,0),u,v,(.01,.00025),faces,mark.evaluate),{}),('blocker',mark,{'blockers':np.array([[[.012,.005,.001],[.016,.005,.001],[.014,.007,.001]]])}),('wrong side',Stamp('bad',mark.center,u,(0,-1,0),mark.half_extent_m,faces,mark.evaluate),{})]:
        try:apply_stamps(p,i,uv,n,t,maps,[stamp],**kwargs)
        except ValueError as e:bad.append([key,str(e)])
        else:raise AssertionError(key)
    # Near-edge mark updates only nearby unowned texels, no spill to any
    # other receiver, and no normal/MR mutation even in gutters.
    near=Stamp('edge rule',(.014,.0005,0),u,v,(.004,.00049),faces,ink_rectangle(.008,.00098,[.01]*3))
    edge_result,edge_report=apply_stamps(p,i,uv,n,t,maps,[near],supersample=8,gutter=4)
    assert edge_report['updated_gutter_by_map']['albedo']>0
    assert np.array_equal(edge_result['normal'],maps['normal']) and np.array_equal(edge_result['metallic_roughness'],maps['metallic_roughness'])
    try:apply_stamps(p,i,uv,n,t,maps,[mark,Stamp('second',mark.center,u,v,mark.half_extent_m,faces,mark.evaluate)])
    except ValueError as e:assert 'Overlapping' in str(e);bad.append(['overlap',str(e)])
    else:raise AssertionError('Overlapping stamp accepted')
    # RGBA art: fully transparent black should not darken an opaque white sample.
    rgba=np.array([[[255,255,255,255],[0,0,0,0]]],np.uint8);sample=rgba_art(rgba,(.01,.01))(np.array([[0.,0.]]));assert np.allclose(sample['albedo'],1) and np.allclose(sample['alpha'],.5)
    # Add a constant slope to a normal with an existing tilt. Verify signs on
    # opposite tangent handedness (same physical slope, different normal Y).
    def grad(x):return {'alpha':np.ones(len(x)),'gradient':[0.,.25]}
    relief=Stamp('slope',(.014,.006,0),u,v,(.003,.002),faces,grad)
    a,_=apply_stamps(p,i,uv,n,t,maps,[relief],gutter=0)
    b,_=apply_stamps(p,i,uv,n,t*np.array([1,1,1,-1]),maps,[relief],gutter=0)
    assert a['normal'][32,64,1]>128 and b['normal'][32,64,1]<128
    return dict(thin_rule_bounds=bounds,changed_pixels=len(x),normal_and_mr_exact=True,negative_controls=bad,deterministic=True,rgba_premultiplied=True,handedness_test=True,updated_gutter_pixels=edge_report['updated_gutter_by_map']['albedo'])

def hardware(source,dest,*,allow_split=False):
    d,b,a,i,images,maps=read(source);p=a['POSITION'][i];gn=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]);gn/=np.linalg.norm(gn,axis=1)[:,None]
    faces=tuple(map(int,np.where((abs(p[:,:,1]-.0288).max(1)<2e-6)&(gn[:,1]>.999))[0]));assert len(faces)>=2 if allow_split else len(faces)==2
    u=(1.,0.,0.);v=(0.,0.,-1.);y=.0288
    # Three deliberately placed microdetail test stamps on planar top panel,
    # avoiding the knob and previously baked vent/recess regions. Not a design approval.
    specs=[Stamp('rule',(-.026,y,.028),u,v,(.010,.00025),faces,ink_rectangle(.02,.0005,[.01,.01,.01])),
           Stamp('screw1',(-.071,y,-.021),u,v,(.004,.004),faces,screw(.003,angle=.3)),
           Stamp('screw2',(.071,y,.020),u,v,(.004,.004),faces,screw(.003,angle=1.2))]
    r=write(source,dest,specs,supersample=8,gutter=12)
    r['receiver_faces']=list(faces);r['sampling_budget_example']=patch_budget([.008,.008],[{'id':'slot','width_m':.003*.34,'mip':2,'min_texels':1}],gutter_px=8)
    # Paired physical slot-centre/cap samples, in linear colour. This is the
    # same type of contrast test as a baked surface detail audit, not a Unity
    # compression or rendered-equivalence claim.
    _,_,_,_,_,out=read(dest)
    def physical_uv(q):
        q=np.asarray(q,float);result=[]
        for pt in q:
            for f in faces:
                t=p[f].astype(float);B=np.linalg.lstsq((t[1:]-t[0]).T,pt-t[0],rcond=None)[0];B=np.r_[1-B.sum(),B]
                if B.min()>=-1e-8 and np.linalg.norm(B@t-pt)<2e-6:
                    uv=B@a['TEXCOORD_0'][i[f]];uv[1]=1-uv[1];result.append(uv);break
            else:raise AssertionError('Missing contrast sample')
        return np.array(result)
    pts=[]
    for s,angle in zip(specs[1:],[.3,1.2]):
        c=np.array(s.center);off=.003*.43*(-np.sin(angle)*np.array(u)+np.cos(angle)*np.array(v));pts.extend([c,c+off,c-off])
    uv=physical_uv(pts)
    def contrast(im):
        im=srgb_decode(im/255.);rows=[]
        for mip in range(5):
            vals=_sample(im,uv).reshape(2,3,3).mean(2)
            delta=vals[:,1:].mean(1)-vals[:,0]
            rows.append({'mip':mip,'slot_contrast':delta.tolist(),'above_0_02':int((delta>.02).sum())})
            H,W=im.shape[:2];im=im.reshape(H//2,2,W//2,2,3).mean((1,3))
        return rows
    r['mip_contrast']={'before':contrast(maps['albedo']),'after':contrast(out['albedo']), 'threshold':.02}
    # Negative control: existing knob occludes the same top panel.
    bad=Stamp('occluded',(.052,y,-.005),u,v,(.002,.002),faces,ink_rectangle(.004,.004,[0,0,0]))
    try:apply_stamps(a['POSITION'],i,a['TEXCOORD_0'],a['NORMAL'],a['TANGENT'],maps,[bad])
    except ValueError as e:
        assert 'blocked' in str(e);r['existing_knob_blocker_rejected']=str(e)
    else:raise AssertionError('Knob blocker accepted')
    return r

if __name__=='__main__':
    r={'controls':controls()}
    if len(sys.argv)>1:r['hardware']=hardware(sys.argv[1],sys.argv[2])
    print(json.dumps(r,indent=2,allow_nan=False))
