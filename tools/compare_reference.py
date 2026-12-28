"""Fixed-camera model comparison with optional reference overlay images."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.multiview import compare_landmarks
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("calibration",type=Path);p.add_argument("model",type=Path);p.add_argument("report",type=Path)
    p.add_argument("--overlay-dir",type=Path)
    a=p.parse_args();cal=json.loads(a.calibration.read_text());spec=json.loads(a.model.read_text())
    r=compare_landmarks(cal,spec["model_m"],spec["observations_px"],max_error_px=spec.get("max_error_px",2.))
    with a.report.open("x") as f:json.dump(r,f,indent=2,allow_nan=False)
    if a.overlay_dir:
        from PIL import Image,ImageDraw
        a.overlay_dir.mkdir(parents=True,exist_ok=False)
        for i,(view,rows) in enumerate(r["views"].items()):
            im=Image.open(a.model.parent/spec["images"][view]).convert("RGB")
            if list(im.size)!=cal["cameras"][view]["image_size"]:raise ValueError("Reference image dimensions changed")
            d=ImageDraw.Draw(im)
            for row in rows.values():
                x,y=row["reference_px"];u,v=row["model_px"]
                d.line([(x,y),(u,v)],fill=(255,190,50),width=2)
                d.ellipse((x-3,y-3,x+3,y+3),outline=(50,220,120),width=2)
                d.rectangle((u-3,v-3,u+3,v+3),outline=(255,70,70),width=2)
            im.save(a.overlay_dir/f"view-{i:03d}.png")
    print(json.dumps(r,indent=2,allow_nan=False))
    if not r["passes"]:raise SystemExit(2)
