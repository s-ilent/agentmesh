"""One-command review on a known-camera Blender-rendered RGB proxy."""
import sys,json,subprocess,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/"tests"))
from test_photo_review import fixture
from agentmesh.photo_review import seed_camera
from PIL import Image
def run(blender,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    p,f=fixture();true=seed_camera(p,[640,480],azimuth_deg=28,elevation_deg=20,focal_px=730)
    cfg=dict(view=dict(azimuth_deg=25,elevation_deg=17,focal_px=730,fill=.68),clay=True,fit=dict(low=20,high=65),crops=dict(crop_size=160,max_crops=4))
    (out/"settings.json").write_text(json.dumps(cfg));(out/"true-camera.json").write_text(json.dumps(true))
    def invoke(cmd,log):
        with (out/log).open("w") as s:subprocess.run(cmd,stdout=s,stderr=subprocess.STDOUT,check=True,timeout=90)
    base=[blender,"-b"]
    invoke(base+["-t","4","--python-exit-code","1","-P",str(ROOT/"tests/photo_fixture_blender.py"),"--",str(out/"fixture.blend")],"fixture.log")
    invoke(base+[str(out/"fixture.blend"),"-t","4","--python-exit-code","1","-P",str(ROOT/"tools/photo_review_blender.py"),"--","render",str(out/"settings.json"),str(out/"true-camera.json"),str(out/"reference.png")],"reference.log")
    python=[sys.executable]+(["-S"] if sys.flags.no_site else [])
    invoke(python+[str(ROOT/"am.py"),"photo-review",str(out/"fixture.blend"),str(out/"reference.png"),str(out/"settings.json"),str(out/"review"),"--blender",blender],"review.log")
    r=json.loads((out/"review/review.json").read_text())
    assert r["accepted_candidate"] and r["refined_holdout"]["median_px"]<1 and r["refined_holdout"]["inlier_fraction"]>.75
    assert r["refined_holdout"]["truncated_rms_px"]<r["initial_holdout"]["truncated_rms_px"]
    assert Image.open(out/"review/side-by-side.png").size==(1280,504)
    assert (out/"review/reference-detail-hints.png").exists()
    assert len(r["crops"])==4 and all((out/"review"/x["file"]).exists() for x in r["crops"])
    print(json.dumps(r,indent=2))
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
