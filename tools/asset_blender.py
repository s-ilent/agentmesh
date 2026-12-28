
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from agentmesh.build_asset import prepare,bake,finalize,model_only
args=sys.argv[sys.argv.index("--")+1:]
mode=args[0]
if mode=="model":
    spec=Path(args[1]).resolve()
    model_only(json.loads(spec.read_text()),spec.parent,Path(args[2]).resolve(),overrides=json.loads(args[3]))
elif mode in ("prepare","construct"):
    spec=Path(args[1]).resolve()
    prepare(json.loads(spec.read_text()),spec.parent,Path(args[2]).resolve(),json.loads(args[3]),construct_only=mode=="construct")
elif mode=="bake":
    bake(Path(args[1]).resolve(),candidate=Path(args[2]).resolve() if len(args)>2 else None)
elif mode=="finalize":
    print("RUNTIME",json.dumps(finalize(Path(args[1]).resolve())))
else:raise ValueError(mode)
