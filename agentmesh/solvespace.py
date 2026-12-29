"""Load the original SolveSpace binding from the pinned CAD Sketcher wheel.

Host CPython 3.13 / Linux x86-64 only. No Blender addon registration, global
installation, network fetch, or replacement constraint solver.
"""
from contextlib import contextmanager
import hashlib
import importlib
import importlib.util
import io
import os
from pathlib import Path
import platform
import sys
import tempfile
import threading
from zipfile import ZipFile

WHEEL = "slvs-3.2-cp313-cp313-manylinux_2_17_x86_64.manylinux2014_x86_64.whl"
SHA256 = "9ee04ff5a00482cef1751eed71658f4b01f605de42c56786373c7da9e5b25f80"
_module = None
_directory = None
_lock = threading.Lock()


def _wheel():
    libc, version = platform.libc_ver()
    if (sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 13)
            or platform.system() != "Linux" or platform.machine() != "x86_64"
            or libc != "glibc" or tuple(map(int, version.split("."))) < (2, 17)):
        raise RuntimeError("SolveSpace wheel qualified only on CPython 3.13 Linux x86-64 glibc >=2.17")
    base = Path(os.environ["AGENTMESH_UPSTREAM_SRC"]).resolve(strict=True)
    path = (base / "CAD_Sketcher/CAD_Sketcher/wheels" / WHEEL).resolve(strict=True)
    if not path.is_relative_to(base) or not path.is_file():
        raise ValueError("Expected SolveSpace wheel in provisioned CAD Sketcher source")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("SolveSpace wheel digest mismatch")
    return path, data


def availability():
    row = dict(env="AGENTMESH_UPSTREAM_SRC", version="3.2", files_present=False,
               execution_qualified=False)
    try:
        path, _ = _wheel()
        row.update(path=str(path), files_present=True, digest_verified=True)
    except (KeyError, OSError, RuntimeError, ValueError) as exc:
        row["error"] = str(exc)
    return row


def load():
    """Explicitly load upstream slvs for this process only.

    Not a sandbox. Use one isolated process per independent sketch job.
    The upstream solver has global state and can abort on invalid entity
    combinations; do not share it among simultaneous callers.
    """
    global _module, _directory
    if _module is not None:
        if sys.modules.get("slvs") is not _module:
            raise RuntimeError("SolveSpace module replaced; start a fresh process")
        return _module
    if "slvs" in sys.modules or importlib.util.find_spec("slvs") is not None:
        raise RuntimeError("Conflicting slvs installation; use a fresh isolated host process")
    _, data = _wheel()
    directory = tempfile.TemporaryDirectory(prefix="agentmesh-slvs-")
    path = Path(directory.name)
    try:
        # The exact verified wheel contains the package and license metadata.
        with ZipFile(io.BytesIO(data)) as z:
            z.extractall(path)
        sys.path.insert(0, str(path))
        try:
            module = importlib.import_module("slvs")
            if Path(module.__file__).resolve() != path / "slvs/__init__.py":
                raise RuntimeError("SolveSpace import escaped verified wheel")
        finally:
            sys.path.remove(str(path))
    except BaseException:
        for name in list(sys.modules):
            if name == "slvs" or name.startswith("slvs."):
                sys.modules.pop(name, None)
        directory.cleanup()
        raise
    _module, _directory = module, directory  # retain native library until process exit
    return module


@contextmanager
def sketch():
    """Clear upstream state at entry/exit; reject overlapping managed sketches."""
    if not _lock.acquire(blocking=False):
        raise RuntimeError("SolveSpace has one sketch per process")
    try:
        solver = load()
        solver.clear_sketch()
        try:
            yield solver
        finally:
            solver.clear_sketch()
    finally:
        _lock.release()
