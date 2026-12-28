"""Single-command photo review: capture -> bounded edge fit -> render -> crops."""
import argparse,json,sys,subprocess,os,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image
import numpy as np
from agentmesh.photo_review import seed_camera,match,search,evaluate
from agentmesh.photo_sheet import make

def run(model,photo,config,out,blender):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
    cfg=json.loads(Path(config).read_text());im=Image.open(photo).convert("RGB")
    if max(im.size)>2048 or min(im.size)<32:raise ValueError("Use an oriented reference image at 32..2048 px")
    # Keep an explicit immutable configuration alongside review results.
    cfgpath=out/"settings.json";cfgpath.write_text(json.dumps(cfg,indent=2))
    env=os.environ.copy();env.pop("LD_PRELOAD",None)
    script=Path(__file__).with_name("photo_review_blender.py")
    def invoke(mode,args):
        with (out/(mode+".log")).open("w") as log:
            subprocess.run([str(blender),"-b",str(Path(model).resolve()),"-t","4","--python-exit-code","1","-P",str(script),"--",mode,str(cfgpath),*map(str,args)],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
    invoke("capture",[out/"mesh.json"])
    m=json.loads((out/"mesh.json").read_text())
    digest=hashlib.sha256(np.asarray(im).tobytes()).hexdigest()
    points=np.asarray(m["vertices"],float)
    frame=dict(center_m=((points.min(0)+points.max(0))/2).tolist(),diagonal_m=float(np.linalg.norm(np.ptp(points,axis=0))))
    edge_settings={k:cfg.get("fit",{})[k] for k in ("crease_deg","low","high","inlier_px") if k in cfg.get("fit",{})}
    if "lock" in cfg:
        if any(k in cfg for k in ("search","initial","view","fit")):raise ValueError("Locked review cannot refit camera or change edge settings")
        lock=json.loads((Path(config).parent/cfg["lock"]).read_text())
        if lock["reference_rgb_sha256"]!=digest or lock["camera"]["image_size"]!=list(im.size):raise ValueError("Locked reference changed")
        camera=initial=lock["camera"];edge_settings=lock["edge_settings"];frame=lock["render_frame"]
        if bool(cfg.get("clay",False))!=lock["clay"]:raise ValueError("Locked material review mode changed")
        ev,diag=evaluate(m["vertices"],m["faces"],np.asarray(im),camera,**edge_settings)
        report=dict(search_mode="locked",fresh_visibility=ev,accepted_candidate=None)
    elif "search" in cfg:
        if "initial" in cfg or "view" in cfg:raise ValueError("Choose either search or an explicit initial view")
        camera,report,diag=search(m["vertices"],m["faces"],np.asarray(im),fit_options=cfg.get("fit",{}),**cfg["search"])
        initial=report["initial_camera"]
    else:
        initial=cfg.get("initial") or seed_camera(m["vertices"],list(im.size),**cfg.get("view",{}))
        camera,report,_=match(m["vertices"],m["faces"],np.asarray(im),initial,**cfg.get("fit",{}))
        ev,diag=evaluate(m["vertices"],m["faces"],np.asarray(im),camera,**edge_settings)
        report.update(search_mode="local",fresh_visibility=ev)
    lock=dict(camera=camera,reference_rgb_sha256=digest,edge_settings=edge_settings,render_frame=frame,clay=bool(cfg.get("clay",False)))
    (out/"camera-lock.json").write_text(json.dumps(lock,indent=2,allow_nan=False))
    report.update(reference_rgb_sha256=digest,camera_locked=bool("lock" in cfg),edge_settings=edge_settings,clay=lock["clay"])
    cfg["render_frame"]=frame
    cfgpath.write_text(json.dumps(cfg,indent=2))
    (out/"camera.json").write_text(json.dumps(camera,indent=2,allow_nan=False))
    invoke("render",[out/"camera.json",out/"model.png"])
    crops=make(im,Image.open(out/"model.png"),diag,out,**cfg.get("crops",{}))
    report.update(initial_camera=initial,camera=camera,crops=crops,
                  render_lighting_matched=False,reference_masks_required=False,
                  visual_approval=False)
    (out/"review.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("model",type=Path);p.add_argument("photo",type=Path);p.add_argument("config",type=Path);p.add_argument("out",type=Path);p.add_argument("--blender",required=True);a=p.parse_args()
    r=run(a.model,a.photo,a.config,a.out,a.blender);print(json.dumps(r,indent=2,allow_nan=False))
    if r["accepted_candidate"] is False:raise SystemExit(2)
