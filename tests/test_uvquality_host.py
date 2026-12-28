"""Verify the full part-aware unwrap fixture after finish/export."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
import numpy as np
from agentmesh.host import uv_audit
from audit_atlas_export import audit
p=Path(sys.argv[1])
q=json.loads((p/"quality.json").read_text())
assert q["smart66"]["absent"]==12
assert q["seams"]["charts"]==27 and q["seams"]["absent"]==0
assert q["seams"]["min_pixels"]>=150
for method in q:
    with np.load(p/(method+".npz"),allow_pickle=False) as g:
        r=uv_audit(g["uv"].tolist())
        assert not any(r[k] for k in ("overlap_pairs","degenerate","outside"))
with np.load(p/"smart66.npz") as a,np.load(p/"seams.npz") as b:
    assert np.array_equal(a["vertices"],b["vertices"])
    assert np.array_equal(a["positions"],b["positions"])
f=json.loads((p/"finished"/"finished.json").read_text())
assert f["coverage"]["missing"]==0 and f["coverage"]["expected"]==f["coverage"]["hits"]
r=audit(p);assert r["structure"]["triangles"]==612
print(json.dumps(r,indent=2))
