"""Use the same physical contrast samples as the 0.14 stamp control."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from test_surface_stamps import hardware,controls
if __name__=="__main__":
    print(json.dumps({"controls":controls(),"hardware":hardware(sys.argv[1],sys.argv[2],allow_split=True)},indent=2,allow_nan=False))
