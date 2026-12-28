"""Replay a real staged bake, then check rehashed texture tampering."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json,shutil
from pathlib import Path
import numpy as np
from PIL import Image
from repack_atlas import candidate
from certify_candidate import certify
from finish_atlas import sha
from audit_atlas_export import audit

def prepare(out):
    out=Path(out)
    r=candidate(out/"raw",out/"candidate",{1:"plastic",2:"plastic",3:"other",4:"other"},
                mode="hierarchy",padding=2,levels=4,subgroup_size=2)
    assert r["physical_charts"]==4 and r["storage_charts"]==3
    assert r["physical_pixels"]==27648 and r["storage_pixels"]==20736
    proof=certify(out/"raw",out/"candidate")
    bad=out/"bad-candidate";shutil.copytree(out/"candidate",bad)
    (bad/"certificate.json").unlink()
    im=np.array(Image.open(bad/"albedo.png"));im[0,0,0]^=1
    Image.fromarray(im).save(bad/"albedo.png")
    m=json.loads((bad/"candidate.json").read_text())
    m["files"]["albedo.png"]=sha(bad/"albedo.png")
    (bad/"candidate.json").write_text(json.dumps(m))
    try:certify(out/"raw",bad)
    except ValueError as e:assert "Replayed texture differs" in str(e)
    else:raise AssertionError("Replay accepted rehashed changed texture")
    finally:shutil.rmtree(bad)
    return proof

if __name__=="__main__":
    out=Path(sys.argv[2]).resolve()
    if sys.argv[1]=="prepare":print(prepare(out))
    elif sys.argv[1]=="audit":
        (out/"finished").symlink_to(out/"candidate",target_is_directory=True)
        print(json.dumps(audit(out),indent=2))
    else:raise ValueError("Expected prepare or audit")
