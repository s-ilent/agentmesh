"""Verify pinned acquisition bytes, or the exact decompressed source tar.

Source tar pins deliberately ignore only gzip encoding. Binary artifacts
and older source records without tar pins still require exact bytes.
"""
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import zlib


ROOT = Path(__file__).resolve().parents[1]


def _read_member(z, name):
    if PurePosixPath(name).name != name or not name:
        raise ValueError(f"Expected archive basename: {name!r}")
    candidates = (f"upstream-snapshots/{name}", f"quarantine/{name}", name)
    matches = [info for info in z.infolist() if info.filename in candidates]
    if not matches:
        raise FileNotFoundError(f"Missing pinned acquisition member {name}")
    if len(matches) != 1:
        raise ValueError(f"Ambiguous acquisition member {name}")
    return z.read(matches[0])


def read_pinned(z, name, sha256):
    raw = _read_member(z, name)
    if hashlib.sha256(raw).hexdigest() != sha256:
        raise ValueError(f"Digest mismatch: {name}")
    return raw


def verify_source(raw, row):
    """Return the original gzip stream after validating its pinned tar payload."""
    name = row["archive"]
    if "archive_tar_sha256" not in row and "archive_tar_bytes" not in row:
        if len(raw) != row["archive_bytes"] or hashlib.sha256(raw).hexdigest() != row["archive_sha256"]:
            raise ValueError(f"Archive differs from pinned bytes: {name}")
        return raw
    size = row["archive_tar_bytes"]
    expected = row["archive_tar_sha256"]
    if type(size) is not int or size <= 0 or not isinstance(expected, str) or len(expected) != 64:
        raise ValueError(f"Invalid source tar pin: {name}")
    digest = hashlib.sha256()
    total = 0
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
            while True:
                # Read one extra byte at the boundary, checking gzip CRC/EOF
                # and refusing larger decompressed streams without inflating them.
                chunk = stream.read(min(1024 * 1024, size - total + 1))
                if not chunk:
                    break
                total += len(chunk)
                if total > size:
                    raise ValueError(f"Source tar exceeds pinned length: {name}")
                digest.update(chunk)
    except (OSError, EOFError, zlib.error) as exc:
        raise ValueError(f"Invalid gzip source: {name}") from exc
    if total != size or digest.hexdigest() != expected:
        raise ValueError(f"Source tar differs from pinned bytes: {name}")
    return raw


def read_source(z, row):
    return verify_source(_read_member(z, row["archive"]), row)


def read_locked_source(z, name, legacy_sha256):
    """Bridge older component locks to the central source registry.

    A component's original compressed digest must agree with the registry;
    only registered sources can use a tar pin. Binary UV locks never call this.
    """
    rows = json.loads((ROOT / "config/upstream-lock.json").read_text())
    matches = [r for r in rows if r["archive"] == name]
    if len(matches) != 1 or matches[0]["archive_sha256"] != legacy_sha256:
        raise ValueError(f"Inconsistent component source pin: {name}")
    return read_source(z, matches[0])
