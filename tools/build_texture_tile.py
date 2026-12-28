
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.texture_tiles import export
if __name__=="__main__":
    p=argparse.ArgumentParser(description="Generate reusable periodic metric PBR texture maps")
    p.add_argument("spec",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    print(json.dumps(export(json.loads(a.spec.read_text()),a.out),indent=2))
