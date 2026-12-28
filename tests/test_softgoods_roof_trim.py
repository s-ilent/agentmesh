
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import numpy as np,json,trimesh
from agentmesh.softgoods import cushion_mesh,piping_mesh
from agentmesh.roofs import convex_roof
from agentmesh.trim import layout,compose,planar_uv

def run():
    result={}
    for role,n,r in (("high",64,12),("low",24,5)):
        v,f,rim=cushion_mesh(.5,.4,.1,segments=n,rings=r)
        # Triangulate mixed triangle/quad faces for host check.
        tri=[t for face in f for t in ([face] if len(face)==3 else [[face[0],face[1],face[2]],[face[0],face[2],face[3]]])]
        m=trimesh.Trimesh(vertices=v,faces=tri,process=False)
        assert m.is_watertight and m.is_winding_consistent and m.volume>0
        assert np.allclose(m.extents,[.5,.4,.1])
        pv,pf=piping_mesh(v[rim],.002,sides=8)
        pm=trimesh.Trimesh(vertices=pv,faces=pf,process=False)
        assert pm.is_watertight and pm.is_winding_consistent and abs(pm.volume)>0
        result[role]={"triangles":len(tri),"volume_m3":float(m.volume),"piping_triangles":len(pm.faces),"dimensions_m":m.extents.tolist()}
    roofs=[]
    for q in ([(0,0),(2,0),(2,3),(0,3)],[(0,0),(2,0),(2.5,1),(1.5,2),(0,1)]):
        roof=convex_roof(q,45)
        roofs.append({k:v for k,v in roof.items() if k not in ("vertices","faces")})
    assert abs(roofs[0]["height_m"]-1)<1e-10 and abs(roofs[0]["volume_m3"]-7/3)<1e-10
    spec=layout(128,128,[dict(id="metal",height_px=40,repeat_m=.25,height_m=.08),dict(id="wood",height_px=32,repeat_m=.5,height_m=.04)],gutter=8)
    a=np.full((40,128,3),[20,100,210],np.uint8);b=np.full((32,128,3),[190,70,20],np.uint8)
    out=compose(spec,{"metal":{"albedo":a},"wood":{"albedo":b}})["albedo"]
    for key,src in (("metal",a),("wood",b)):
        lo,hi=spec["bands"][key]["rows"]
        assert np.array_equal(out[lo:hi],src)
        assert np.all(out[lo-8:lo]==src[0]) and np.all(out[hi:hi+8]==src[-1])
    uv=planar_uv([[0,0,0],[.75,.08,0]],spec["bands"]["metal"],[0,0,0],[1,0,0],[0,1,0])
    assert abs(uv[1,0]-3)<1e-12
    negative=[]
    for name,fn in [("concave roof",lambda:convex_roof([(0,0),(2,0),(1,1),(2,2),(0,2)],45)),
        ("oversize trim",lambda:planar_uv([[0,.2,0]],spec["bands"]["metal"],[0,0,0],[1,0,0],[0,1,0])),
        ("nonplanar trim",lambda:planar_uv([[0,.01,.2]],spec["bands"]["metal"],[0,0,0],[1,0,0],[0,1,0]))]:
        try:fn()
        except ValueError as e:negative.append({"case":name,"error":str(e)})
        else:raise AssertionError(name)
    return dict(cushions=result,roofs=roofs,trim_layout=spec,trim_uv=uv.tolist(),negative_controls=negative)
def trim_fixture(folder):
    from pathlib import Path
    from PIL import Image
    import subprocess,sys
    folder=Path(folder).resolve()
    folder.mkdir(parents=True,exist_ok=False)
    channels={"albedo":np.full((40,128,3),[60,100,140],np.uint8),
              "normal":np.full((40,128,3),[128,128,255],np.uint8),
              "roughness":np.full((40,128),120,np.uint8),
              "metallic":np.full((40,128),180,np.uint8)}
    files={}
    for key,a in channels.items():
        name=key+".png";Image.fromarray(a).save(folder/name);files[key]=name
    spec=dict(width=128,height=128,gutter=8,
        bands=[dict(id="strip",height_px=40,repeat_m=.25,height_m=.08,images=files)])
    path=folder/"spec.json";path.write_text(json.dumps(spec))
    subprocess.run([sys.executable,str(_ROOT/"tools/build_trim.py"),str(path),str(folder/"composed")],check=True)
    return str(folder/"composed")

if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument("--trim-fixture")
    args=parser.parse_args();r=run()
    if args.trim_fixture:r["trim_fixture"]=trim_fixture(args.trim_fixture)
    print(json.dumps(r,indent=2,allow_nan=False))
