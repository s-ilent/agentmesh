"""Rebuild the pinned acquisition ZIP from verified caches or exact Git commits.

Network access is explicit. No source code is executed and no pins are changed.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_STORED

from acquire_sources import registry, verify
from acquisition import verify_source

ROOT = Path(__file__).resolve().parents[1]


def selection(records, profile, names):
    if profile == "all":
        base = list(records)
    elif profile in ("core", "native"):
        construction = json.loads((ROOT / "config/construction-lock.json").read_text())
        base = ["blender-asset-pipeline", *construction, "uv-toolkit"]
        if profile == "native":
            base += ["manifold", "meshoptimizer"]
    elif profile == "selected":
        base = []
    else:
        raise ValueError("Unknown source profile")
    result = list(dict.fromkeys([*base, *names]))
    if not result or any(n not in records for n in result):
        raise ValueError("Select known upstream names")
    return result


def check(raw, row):
    return verify_source(raw, row)


def _git(args, timeout, *, cwd=None):
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("GIT_"):
            env.pop(key)
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    try:
        return subprocess.run(["git", *map(str, args)], cwd=cwd, env=env,
                              check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=timeout).stdout
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"Git command failed: {exc.stderr.decode(errors='replace').strip()}") from exc


def archive_git(row, repo, timeout):
    """Export the locked commit, independent of the current working tree."""
    commit = row["resolved_commit"]
    name = row["name"]
    actual = _git(["rev-parse", "--verify", commit + "^{commit}"], timeout, cwd=repo)
    if actual.decode().strip() != commit:
        raise ValueError(f"Unexpected commit for {name}")
    # Historical export settings are part of the archive identity.
    # Simple Collider's original export used CRLF for text=auto files.
    # Do not depend on the caller's Git config or try alternative pins.
    autocrlf = row.get("archive_autocrlf", False)
    if type(autocrlf) is not bool:
        raise ValueError(f"Invalid archive_autocrlf for {name}")
    raw = _git(["-c", "tar.umask=0002",
                "-c", "core.autocrlf=" + ("true" if autocrlf else "false"),
                "archive", "--format=tar.gz", "-6",
                "--prefix=" + name + "/", commit], timeout, cwd=repo)
    return check(raw, row)


def _publish(path, raw):
    """Publish a complete file without replacing an existing destination."""
    with tempfile.TemporaryDirectory(prefix=".collect-", dir=path.parent) as td:
        tmp = Path(td) / "snapshot"
        tmp.write_bytes(raw)
        os.link(tmp, path)


def collect(output, *, profile="core", names=(), cache=None, local=None,
            fetch=False, timeout=180):
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Expected a positive timeout")
    records = registry()
    selected = selection(records, profile, names)
    local = dict(local or {})
    if set(local) - set(selected):
        raise ValueError("Local Git overrides must name selected sources")
    output = Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    cache = Path(cache).resolve() if cache is not None else None
    if cache is not None:
        cache.mkdir(parents=True, exist_ok=True)
    origins = {}
    with tempfile.TemporaryDirectory(prefix=".acquisition-", dir=output.parent) as td:
        stage = Path(td)
        archive = stage / "acquisition.zip"
        with ZipFile(archive, "w", compression=ZIP_STORED) as z:
            for n in selected:
                row = records[n]
                filename = row["archive"]
                if Path(filename).name != filename or Path(n).name != n or n in (".", ".."):
                    raise ValueError("Invalid locked source name")
                cached = cache / filename if cache is not None else None
                if cached is not None and (cached.exists() or cached.is_symlink()):
                    if not cached.is_file() or cached.is_symlink():
                        raise ValueError(f"Invalid cached snapshot: {cached}")
                    raw = check(cached.read_bytes(), row)
                    origins[n] = "verified_cache"
                elif n in local:
                    raw = archive_git(row, Path(local[n]).resolve(strict=True), timeout)
                    origins[n] = "local_git"
                elif fetch:
                    repo = stage / "repository"
                    repo.mkdir()
                    try:
                        _git(["init", "-q"], timeout, cwd=repo)
                        _git(["fetch", "--depth=1", "--no-tags", row["upstream"],
                              row["resolved_commit"]], timeout, cwd=repo)
                        raw = archive_git(row, repo, timeout)
                    finally:
                        import shutil
                        shutil.rmtree(repo)
                    origins[n] = "upstream_git"
                else:
                    raise FileNotFoundError(
                        f"{n}: missing pinned snapshot; supply --cache, --local-git or --fetch")
                if cached is not None and not cached.exists():
                    _publish(cached, raw)
                z.writestr("upstream-snapshots/" + filename, raw)
            z.writestr("acquisition.json", json.dumps([records[n] for n in selected], indent=2) + "\n")
        verify(archive, selected)
        os.link(archive, output)
    return {"archive": str(output), "sources": origins, "execution_qualified": False}


def parse_local(values):
    result = {}
    for value in values:
        name, sep, path = value.partition("=")
        if not sep or not name or not path or name in result:
            raise ValueError("Use unique --local-git NAME=PATH arguments")
        result[name] = path
    return result
