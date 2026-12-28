"""Read explicitly pinned acquisition bytes from supported offline layouts."""
import hashlib
from pathlib import PurePosixPath


def read_pinned(z, name, sha256):
    if PurePosixPath(name).name != name or not name:
        raise ValueError(f"Expected archive basename: {name!r}")
    candidates = (f"upstream-snapshots/{name}", f"quarantine/{name}", name)
    matches = [info for info in z.infolist() if info.filename in candidates]
    if not matches:
        raise FileNotFoundError(f"Missing pinned acquisition member {name}")
    if len(matches) != 1:
        raise ValueError(f"Ambiguous acquisition member {name}")
    raw = z.read(matches[0])
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError(f"Digest mismatch: {name}")
    return raw
