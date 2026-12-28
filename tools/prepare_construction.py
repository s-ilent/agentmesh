"""Provision pinned construction dependencies into a separate workspace (Python 3.12+)."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse, hashlib, io, json, tarfile, zipfile
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument("archive",type=Path); p.add_argument("destination",type=Path)
a=p.parse_args()
lock=json.loads((_ROOT/"config/construction-lock.json").read_text())
with zipfile.ZipFile(a.archive) as z:
    for name, item in lock.items():
        raw=z.read(item["archive"])
        if hashlib.sha256(raw).hexdigest()!=item["sha256"]: raise RuntimeError(f"{name}: digest mismatch")
        dst=a.destination/name
        if dst.exists() and any(dst.iterdir()): raise RuntimeError(f"Refusing to overlay {dst}")
        dst.mkdir(parents=True,exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(raw)) as t: t.extractall(dst,filter="data")
        print(name,dst)
