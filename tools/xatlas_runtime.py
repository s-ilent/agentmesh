"""Build the original pinned xatlas Python binding and its exact Git submodules."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquire_sources import registry
from collect_sources import _git

SUBMODULES = {
    "extern/pybind11": "https://github.com/pybind/pybind11.git",
    "extern/xatlas": "https://github.com/jpcy/xatlas.git",
}

def paths():
    root = Path(os.environ["AGENTMESH_UPSTREAM_SRC"]).resolve(strict=True)
    source = (root / "xatlas-python/xatlas-python").resolve(strict=True)
    if not source.is_relative_to(root) or not (source / "pyproject.toml").is_file():
        raise ValueError("Provision the pinned xatlas-python source first")
    return source, root.parent / "runtime/xatlas"

def environment():
    env = os.environ.copy()
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(key, None)
    env["PYTHONNOUSERSITE"] = "1"
    return env

def install(fetch, local, wheelhouse):
    source, runtime = paths()
    row = registry()["xatlas-python"]
    links = {}
    for line in row["gitlinks"]:
        meta, path = line.split("\t")
        mode, kind, commit = meta.split()
        if mode != "160000" or kind != "commit" or path not in SUBMODULES:
            raise ValueError("Unexpected xatlas gitlink")
        links[path] = commit
    if set(links) != set(SUBMODULES):
        raise ValueError("Incomplete xatlas gitlink lock")
    if not fetch and set(local) != set(SUBMODULES):
        raise ValueError("Offline build requires both exact local Git repositories")
    runtime.parent.mkdir(parents=True, exist_ok=True)
    runtime.mkdir(exist_ok=False)
    try:
        stage = runtime / "source"
        shutil.copytree(source, stage)
        for path, commit in links.items():
            target = stage / path
            target.mkdir(parents=True, exist_ok=True)
            if any(target.iterdir()):
                raise ValueError("Unexpected contents in submodule directory")
            _git(["init", "-q"], 180, cwd=target)
            origin = str(Path(local[path]).resolve(strict=True)) if path in local else SUBMODULES[path]
            _git(["fetch", "--depth=1", "--no-tags", origin, commit], 180, cwd=target)
            _git(["checkout", "--detach", commit], 180, cwd=target)
            assert _git(["rev-parse", "HEAD"], 180, cwd=target).decode().strip() == commit
        venv.EnvBuilder(with_pip=True).create(runtime)
        py = runtime / "bin/python"
        flags = ["--no-index", "--find-links", str(Path(wheelhouse).resolve(strict=True))] if wheelhouse else []
        env = environment()
        subprocess.run([str(py), "-m", "pip", "install", *flags, str(stage),
                        "numpy", "trimesh", "shapely", "pillow"], env=env, check=True)
        subprocess.run([str(py), "-m", "pip", "check"], env=env, check=True)
        version = subprocess.check_output([str(py), "-c", "import xatlas; print(xatlas.__version__)"], env=env, text=True).strip()
        freeze = subprocess.check_output([str(py), "-m", "pip", "freeze"], env=env, text=True)
        (runtime / "receipt.json").write_text(json.dumps({
            "source_commit": row["resolved_commit"], "gitlinks": links,
            "binding_version": version, "dependencies": freeze.splitlines()
        }, indent=2) + "\n")
        print(py)
    except BaseException:
        shutil.rmtree(runtime)
        raise

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    i = sub.add_parser("install")
    g = i.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch", action="store_true")
    g.add_argument("--wheelhouse")
    i.add_argument("--local-git", action="append", default=[], metavar="SUBMODULE=REPO")
    e = sub.add_parser("exec")
    e.add_argument("args", nargs=argparse.REMAINDER)
    a = p.parse_args()
    if a.mode == "install":
        local = {}
        for entry in a.local_git:
            path, sep, value = entry.partition("=")
            if not sep or not value or path not in SUBMODULES or path in local:
                p.error("Specify unique extern/xatlas=REPO and extern/pybind11=REPO")
            local[path] = value
        install(a.fetch, local, a.wheelhouse)
    else:
        _, runtime = paths()
        if not a.args or not (runtime / "receipt.json").is_file():
            p.error("Install xatlas first and supply Python arguments")
        raise SystemExit(subprocess.run([str(runtime / "bin/python"), *a.args], env=environment()).returncode)

if __name__ == "__main__":
    main()
