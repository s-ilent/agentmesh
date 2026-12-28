"""Calibrate one reference plane and compare explicitly authored landmarks."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
import numpy as np
from agentmesh.reference_fit import calibrate,project,residuals,overlay_geometry

def fit(spec):
    h=calibrate(spec["image_px"],spec["face_mm"])
    p=project(h,spec["image_px"])
    error=np.linalg.norm(p-np.asarray(spec["face_mm"]),axis=1)
    result=dict(homography=h.tolist(),calibration_rms_mm=float(np.sqrt(np.mean(error**2))),
                calibration_max_mm=float(error.max()),source=spec.get("source"),
                measured_depth=False,calibration_is_not_model_validation=True)
    if "landmarks_px" in spec:
        names=list(spec["landmarks_px"])
        mapped=project(h,[spec["landmarks_px"][n] for n in names])
        ref={n:x.tolist() for n,x in zip(names,mapped)}
        result["landmarks_mm"]=ref
        if "model_mm" in spec:
            result["fit"]=residuals(ref,spec["model_mm"],spec["tolerances_mm"])
            result["overlay_px"]=overlay_geometry(h,ref,spec["model_mm"])
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("input",type=Path);p.add_argument("--report",type=Path,required=True)
    p.add_argument("--overlay",type=Path,help="Output overlay PNG; requires source image and compared landmarks")
    a=p.parse_args();spec=json.loads(a.input.read_text());r=fit(spec)
    with a.report.open("x") as f:json.dump(r,f,indent=2,allow_nan=False)
    if a.overlay:
        from PIL import Image,ImageDraw
        im=Image.open(a.input.parent/spec["image"]).convert("RGB");d=ImageDraw.Draw(im)
        for row in r["overlay_px"].values():
            x,y=row["reference_px"];u,v=row["model_px"]
            d.line([(x,y),(u,v)],fill=(255,180,40),width=2)
            d.ellipse((x-3,y-3,x+3,y+3),outline=(45,220,120),width=2)
            d.rectangle((u-3,v-3,u+3,v+3),outline=(255,70,70),width=2)
        im.save(a.overlay)
    print(json.dumps(r,indent=2,allow_nan=False))
    if "fit" in r and not r["fit"]["all_within_tolerance"]:raise SystemExit(2)
