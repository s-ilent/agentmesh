"""Provision the pinned build123d source in an isolated native CAD environment."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import venv

COMMIT = "a57e0e9de57b6760ffa71b47b57fbf4bb48a6002"

def paths():
    root = Path(os.environ["AGENTMESH_UPSTREAM_SRC"]).resolve(strict=True)
    source = (root / "build123d/build123d").resolve(strict=True)
    if not source.is_relative_to(root) or not (source / "pyproject.toml").is_file():
        raise ValueError("Missing pinned build123d source; provision --extra-toolkit build123d")
    return source, root.parent / "runtime/build123d"

def environment():
    env = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        env.pop(name, None)
    env["PYTHONNOUSERSITE"] = "1"
    return env

def install(wheelhouse=None):
    source, runtime = paths()
    runtime.parent.mkdir(parents=True, exist_ok=True)
    runtime.mkdir(exist_ok=False)
    env = environment()
    env["SETUPTOOLS_SCM_PRETEND_VERSION_FOR_BUILD123D"] = "0.0+git." + COMMIT[:12]
    venv.EnvBuilder(with_pip=True).create(runtime)
    py = runtime / "bin/python"
    flags = ["--no-index", "--find-links", str(Path(wheelhouse).resolve(strict=True))] if wheelhouse else []
    subprocess.run([str(py), "-m", "pip", "install", *flags, str(source), "opencv-python-headless", "pillow"], env=env, check=True)
    subprocess.run([str(py), "-m", "pip", "check"], env=env, check=True)
    freeze = subprocess.check_output([str(py), "-m", "pip", "freeze"], env=env, text=True)
    (runtime / "receipt.json").write_text(json.dumps({"source_commit": COMMIT, "dependencies": freeze.splitlines()}, indent=2)+"\n")
    print(py)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    i = sub.add_parser("install")
    g = i.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch", action="store_true")
    g.add_argument("--wheelhouse")
    e = sub.add_parser("exec")
    e.add_argument("args", nargs=argparse.REMAINDER)
    a = p.parse_args()
    if a.mode == "install":
        install(a.wheelhouse)
    else:
        _, runtime = paths()
        if not a.args or not (runtime / "receipt.json").is_file():
            p.error("Install build123d first and supply a Python script or arguments")
        raise SystemExit(subprocess.run([str(runtime / "bin/python"), *a.args], env=environment()).returncode)

if __name__ == "__main__":
    main()
