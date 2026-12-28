"""Compose explicitly authored horizontal trim channels; no resampling."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image
from agentmesh.trim import layout,compose,pack_metallic_roughness
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("spec",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    s=json.loads(a.spec.read_text());r=layout(s["width"],s["height"],s["bands"],gutter=s.get("gutter",8))
    images={}
    for b in s["bands"]:
        images[b["id"]]={}
        for channel,path in b["images"].items():
            if channel not in ("albedo","normal","roughness","metallic","emission","ao"):raise ValueError("Unknown trim channel")
            with Image.open(a.spec.parent/path) as im:images[b["id"]][channel]=np.array(im)
    maps=compose(r,images)
    if "roughness" in maps and "metallic" in maps:maps["metallic_roughness"]=pack_metallic_roughness(maps["roughness"],maps["metallic"])
    a.out.mkdir(parents=True,exist_ok=False)
    for k,v in maps.items():Image.fromarray(v).save(a.out/(k+".png"))
    (a.out/"trim.json").write_text(json.dumps(r,indent=2,allow_nan=False))
