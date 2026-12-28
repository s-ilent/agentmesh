"""Extract only the pinned upstream Python pipeline into an external workspace."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys, zipfile, tarfile, io, hashlib
from pathlib import Path
ARCHIVE="blender-asset-pipeline-6907ccf268e4.tar.gz"
SHA256="ae3e4c3c4758600d268950e2ca4d3e0e6cc1061ee762340add6502f9d95c1605"
source,dst=Path(sys.argv[1]),Path(sys.argv[2]).resolve()
with zipfile.ZipFile(source) as z:
    raw=z.read("quarantine/"+ARCHIVE)
if hashlib.sha256(raw).hexdigest()!=SHA256:
    raise RuntimeError("Upstream digest mismatch")
with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz") as t:
    for m in t:
        prefix="blender-asset-pipeline/src/pipeline/"
        if m.isfile() and m.name.startswith(prefix) and m.name.endswith(".py"):
            rel=Path(m.name).relative_to("blender-asset-pipeline/src")
            if ".." in rel.parts: raise RuntimeError("Unsafe path")
            dest=dst/rel;dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(t.extractfile(m).read())
        if m.name=="blender-asset-pipeline/LICENSE":
            dst.mkdir(parents=True,exist_ok=True)
            (dst/"UPSTREAM-LICENSE.txt").write_bytes(t.extractfile(m).read())
print(dst)
