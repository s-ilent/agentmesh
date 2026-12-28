"""Native Blender photo comparison, immutable camera/reference, changed geometry."""
import sys,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/"tests"))
from test_photo_review import fixture
from agentmesh.photo_review import seed_camera
from PIL import Image
def run(blender,out):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    p,f=fixture();true=seed_camera(p,[640,480],azimuth_deg=28,elevation_deg=20,focal_px=730)
    cfg=dict(initial=true,clay=True,fit=dict(low=20,high=65),crops=dict(crop_size=160,max_crops=4))
    (out/"settings.json").write_text(json.dumps(cfg));(out/"true-camera.json").write_text(json.dumps(true))
    def call(cmd,name,expected=0):
        with (out/(name+".log")).open("w") as log:
            result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=90)
        assert result.returncode==expected,(name,result.returncode)
    base=[blender,"-b"];py=[sys.executable]+(["-S"] if sys.flags.no_site else [])
    call(base+["-t","4","--python-exit-code","1","-P",str(ROOT/"tests/photo_fixture_blender.py"),"--",str(out/"correct.blend")],"fixture")
    call(base+[str(out/"correct.blend"),"-t","4","--python-exit-code","1","-P",str(ROOT/"tests/photo_iteration_fixture.py"),"--",str(out/"wrong.blend")],"wrong")
    call(base+[str(out/"correct.blend"),"-t","4","--python-exit-code","1","-P",str(ROOT/"tools/photo_review_blender.py"),"--","render",str(out/"settings.json"),str(out/"true-camera.json"),str(out/"reference.png")],"reference")
    import hashlib,numpy as np
    ref=Image.open(out/"reference.png").convert("RGB")
    lock=dict(camera=true,reference_rgb_sha256=hashlib.sha256(np.asarray(ref).tobytes()).hexdigest(),edge_settings={"low":20,"high":65},render_frame=dict(center_m=((p.min(0)+p.max(0))/2).tolist(),diagonal_m=float(np.linalg.norm(np.ptp(p,axis=0)))),clay=True)
    (out/"lock.json").write_text(json.dumps(lock))
    (out/"locked-settings.json").write_text(json.dumps(dict(lock="lock.json",clay=True,crops=cfg["crops"])))
    for name,model in [("before","wrong.blend"),("after","correct.blend")]:
        call(py+[str(ROOT/"am.py"),"photo-review",str(out/model),str(out/"reference.png"),str(out/"locked-settings.json"),str(out/name),"--blender",blender],name)
    call(py+[str(ROOT/"am.py"),"photo-iterations",str(out/"before"),str(out/"after"),str(out/"reference.png"),str(out/"comparison")],"comparison")
    r=json.loads((out/"comparison/iterations.json").read_text())
    assert r["camera_identical"] and r["edge_rms_delta_px"]<0,r
    assert Image.open(out/"comparison/iterations.png").size==(1920,504)
    assert r["crops"]
    # Ensure modified reference is rejected before any camera re-fit.
    altered=ref.copy();altered.putpixel((0,0),(255,0,0));altered.save(out/"changed.png")
    call(py+[str(ROOT/"am.py"),"photo-review",str(out/"correct.blend"),str(out/"changed.png"),str(out/"locked-settings.json"),str(out/"rejected"),"--blender",blender],"reject",1)
    print(json.dumps(r,indent=2))
if __name__=="__main__":run(sys.argv[1],sys.argv[2])
