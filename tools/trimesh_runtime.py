"""Use acquired trimesh in isolation from AgentMesh's older core host dependency."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import venv

COMMIT = "87548dfe8c31cc4d084ebb75873c43290f2bddf4"
VERSION = "5.2.6"

def paths():
    root = Path(os.environ["AGENTMESH_UPSTREAM_SRC"]).resolve(strict=True)
    source = (root / "trimesh/trimesh").resolve(strict=True)
    if not source.is_relative_to(root) or not (source / "pyproject.toml").is_file():
        raise ValueError("Provision the verified trimesh source")
    return source, root.parent / "runtime/trimesh"

def env():
    e = os.environ.copy()
    for key in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV"):
        e.pop(key, None)
    e["PYTHONNOUSERSITE"] = "1"
    return e

def install(wheelhouse):
    source, runtime = paths()
    runtime.parent.mkdir(parents=True, exist_ok=True)
    runtime.mkdir(exist_ok=False)
    try:
        venv.EnvBuilder(with_pip=True).create(runtime)
        py = runtime / "bin/python"
        flags = ["--no-index", "--find-links", str(Path(wheelhouse).resolve(strict=True))] if wheelhouse else []
        subprocess.run([str(py), "-m", "pip", "install", *flags, str(source),
                        "scipy", "networkx", "shapely", "rtree", "mapbox_earcut>=1.0.2", "triangle", "pillow"], env=env(), check=True)
        subprocess.run([str(py), "-m", "pip", "check"], env=env(), check=True)
        version = subprocess.check_output([str(py), "-c", "import trimesh; print(trimesh.__version__)"], text=True, env=env()).strip()
        assert version == VERSION, version
        receipt = {"source_commit": COMMIT, "trimesh": version, "dependencies": subprocess.check_output(
            [str(py), "-m", "pip", "freeze"], env=env(), text=True).splitlines()}
        (runtime / "receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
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
    e = sub.add_parser("exec")
    e.add_argument("args", nargs=argparse.REMAINDER)
    a = p.parse_args()
    if a.mode == "install":
        install(a.wheelhouse)
    else:
        _, runtime = paths()
        receipt = json.loads((runtime/"receipt.json").read_text())
        if receipt.get("source_commit") != COMMIT or not a.args:
            p.error("Install the pinned trimesh runtime and supply a script")
        raise SystemExit(subprocess.run([str(runtime/"bin/python"), *a.args], env=env()).returncode)

if __name__ == "__main__":
    main()
