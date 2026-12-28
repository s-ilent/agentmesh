"""Native silhouette qualification against independent slab-ray masks."""
import sys, json, subprocess
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.compare_masks import run
def analytic(c,occluded=False):
    w,h=c["image_size"];x,y=np.meshgrid(np.arange(w)+.5,np.arange(h)+.5)
    rays=np.stack([x,y,np.ones_like(x)],axis=-1)@np.linalg.inv(c["K"]).T@np.array(c["R"])
    origin=-np.array(c["R"]).T@np.array(c["t_m"])
    def hit(lo,hi):
        lo=np.asarray(lo);hi=np.asarray(hi)
        with np.errstate(divide="ignore",invalid="ignore"):
            t1=(lo-origin)/rays;t2=(hi-origin)/rays
        parallel=abs(rays)<1e-15
        outside=parallel&((origin<lo)|(origin>hi))
        near=np.maximum(np.where(parallel,-np.inf,np.minimum(t1,t2)).max(axis=-1),0)
        far=np.where(parallel,np.inf,np.maximum(t1,t2)).min(axis=-1)
        return np.where((far>=near)&~outside.any(axis=-1),near,np.inf)
    d=np.minimum.reduce([hit([-.06,-.04,-.002],[-.048,.04,.002]),
                         hit([.048,-.04,-.002],[.06,.04,.002]),
                         hit([-.048,-.04,-.002],[.048,-.028,.002]),
                         hit([-.048,.028,-.002],[.048,.04,.002])])
    if occluded:return np.isfinite(d)&(d<hit([.0125,-.05,.0085],[.0375,.05,.0115]))
    return np.isfinite(d)
def main(blender,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    cam=dict(K=[[240.,0.,128.],[0.,240.,96.],[0.,0.,1.]],R=[[1.,0.,0.],[0.,-1.,0.],[0.,0.,-1.]],t_m=[0.,0.,.302],image_size=[256,192])
    cam2=dict(K=[[250.,0.,119.],[0.,220.,101.],[0.,0.,1.]],R=cam["R"],t_m=[.012,.006,.302],image_size=[256,192])
    spec=dict(cameras={"front":cam,"shifted":cam2},groups={"frame":{"objects":["frame"]},"filled":{"objects":["filled"]},"occluded":{"objects":["frame"],"occluders":["occluder"]}})
    (out/"render-spec.json").write_text(json.dumps(spec))
    def invoke(args,log):
        with (out/log).open("w") as stream:
            subprocess.run([blender,*args],stdout=stream,stderr=subprocess.STDOUT,check=True,timeout=90)
    invoke(["-b","-t","4","--python-exit-code","1","-P",str(ROOT/"tests/visual_fixture_blender.py"),"--",str(out)],"fixture.log")
    invoke(["-b",str(out/"fixture.blend"),"-t","4","--python-exit-code","1","-P",str(ROOT/"tools/render_reference_masks.py"),"--",str(out/"render-spec.json"),str(out/"renders")],"render.log")
    comparisons=[]
    for view,c in spec["cameras"].items():
        for occ in (False,True):
            name=f"{view}-{'occluded' if occ else 'frame'}.png"
            Image.fromarray(analytic(c,occ).astype(np.uint8)*255).save(out/name)
        for group in spec["groups"]:
            comparisons.append(dict(view=view,group=group,reference_mask=f"{view}-{'occluded' if group=='occluded' else 'frame'}.png",limits={"min_iou":.96,"max_boundary_p95_px":1.5}))
    cfg=dict(cameras=spec["cameras"],comparisons=comparisons)
    (out/"compare-spec.json").write_text(json.dumps(cfg))
    r=run(cfg,out,out/"renders",out/"comparison")
    for x in r["comparisons"]:
        assert x["passes"]==(x["group"]!="filled"),x
        if x["group"]!="filled":assert x["iou"]>.99,x
    # Verify CLI rejects intentionally bad geometry and writes diagnostics.
    proc=subprocess.run([sys.executable,"-S",str(ROOT/"am.py"),"compare-masks",str(out/"compare-spec.json"),str(out/"renders"),str(out/"cli-comparison")],capture_output=True,text=True,timeout=45) if sys.flags.no_site else subprocess.run([sys.executable,str(ROOT/"am.py"),"compare-masks",str(out/"compare-spec.json"),str(out/"renders"),str(out/"cli-comparison")],capture_output=True,text=True,timeout=45)
    assert proc.returncode==2,proc.stderr
    print(json.dumps(dict(comparisons=[{k:x[k] for k in ("view","group","iou","boundary_p95_px","extra_pixels","missing_pixels","passes")} for x in r["comparisons"]],cli_rejected_bad_geometry=True),indent=2))
if __name__=="__main__":main(sys.argv[1],sys.argv[2])
