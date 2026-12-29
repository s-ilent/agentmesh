"""Run the pinned Material Maker Godot project, not a substitute renderer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

VERSION = "4.8-stable"
ASSET = "Godot_v4.8-stable_linux.x86_64"
URL = "https://github.com/godotengine/godot-builds/releases/download/4.8-stable/" + ASSET + ".zip"
SHA256 = "df6cc1aa1dab73ae61bfe9607a4cbcd8e9d8312f1c2792bc7234c2c3bb3b8893"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def upstream():
    root = os.environ.get("AGENTMESH_UPSTREAM_SRC")
    if not root:
        raise ValueError("Provision material-maker with setup --extra-toolkit or extend; use --workspace")
    base = Path(root).resolve(strict=True)
    project = (base / "material-maker/material-maker").resolve(strict=True)
    if not project.is_relative_to(base) or not (project / "project.godot").is_file():
        raise ValueError("Missing pinned Material Maker Godot project")
    return base, project


def runtime_path(base):
    return base.parent / "runtime" / VERSION / ASSET


def install(archive=None, fetch=False):
    base, _ = upstream()
    binary = runtime_path(base)
    if binary.parent.exists():
        raise FileExistsError(f"Runtime directory already exists: {binary.parent}")
    binary.parent.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=binary.parent.parent) as d:
        staging = Path(d)
        if fetch:
            archive = staging / (ASSET + ".zip")
            with urllib.request.urlopen(URL, timeout=120) as response, archive.open("wb") as f:
                shutil.copyfileobj(response, f)
        archive = Path(archive).resolve(strict=True)
        if digest(archive) != SHA256:
            raise ValueError("Godot runtime ZIP SHA-256 mismatch")
        dest = staging / VERSION
        dest.mkdir()
        with zipfile.ZipFile(archive) as z:
            info = z.getinfo(ASSET)
            with z.open(info) as src, (dest / ASSET).open("wb") as f:
                shutil.copyfileobj(src, f)
        (dest / ASSET).chmod(0o755)
        check_version(dest / ASSET)
        (dest / "runtime.json").write_text(json.dumps({"url": URL, "archive_sha256": SHA256,
            "binary_sha256": digest(dest / ASSET)}, indent=2) + "\n")
        dest.rename(binary.parent)
    return str(binary)


def check_version(binary):
    binary = Path(binary).resolve(strict=True)
    version = subprocess.check_output([str(binary), "--version"], text=True, timeout=20).strip()
    if not version.startswith("4.8.stable."):
        raise ValueError(f"Material Maker requires Godot 4.8 stable, found {version}")
    return version


def run_export(graph, out, *, size=1024, target="Blender", godot=None, timeout=600, xvfb=False, expect=()):
    base, project = upstream()
    binary = Path(godot).resolve(strict=True) if godot else runtime_path(base)
    if not godot:
        receipt = json.loads((binary.parent / "runtime.json").read_text())
        if receipt["archive_sha256"] != SHA256 or receipt["binary_sha256"] != digest(binary):
            raise ValueError("Provisioned Godot runtime failed integrity check")
    version = check_version(binary)
    graph = Path(graph).resolve(strict=True)
    if not graph.is_file() or graph.suffix.lower() != ".ptex":
        raise ValueError("Expected a local .ptex graph")
    if size < 16 or size > 4096 or size & (size - 1):
        raise ValueError("Use a power-of-two export size from 16 to 4096")
    if timeout <= 0:
        raise ValueError("Expected a positive timeout")
    if any(Path(name).name != name or name in (".", "..") for name in expect):
        raise ValueError("Expected outputs must be simple filenames")
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    maps = out / "maps"
    maps.mkdir()
    env = os.environ.copy()
    # Material Maker user nodes, preferences and import logs must not come
    # from unrelated projects. Keep the imported .godot cache in its source.
    for key, sub in (("XDG_CONFIG_HOME", "config"), ("XDG_DATA_HOME", "data"),
                     ("XDG_CACHE_HOME", "cache")):
        p = out / "user" / sub
        p.mkdir(parents=True)
        env[key] = str(p)
    prefix = []
    if xvfb or not env.get("DISPLAY"):
        wrapper = shutil.which("xvfb-run")
        if not wrapper:
            raise RuntimeError("A real Vulkan rendering device is required; use X11 or install Xvfb")
        prefix = [wrapper, "-a", "-s", "-screen 0 1280x720x24"]
    common = [str(binary), "--path", str(project), "--rendering-method", "mobile",
              "--rendering-driver", "vulkan", "--audio-driver", "Dummy"]
    def launch(label, args):
        with (out / (label + ".log")).open("w", encoding="utf-8") as log:
            subprocess.run(prefix + common + args, cwd=project, env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True, timeout=timeout)
    # No --headless for rendering: Godot's dummy renderer cannot execute
    # Material Maker compute shaders. Import using the same display/device.
    launch("import", ["--editor", "--import"])
    # Upstream parse_args.gd reads get_cmdline_args, NOT user_args after "--".
    launch("export", ["--export-material", "--target", target, "--output-dir", str(maps),
                      "--size", str(size), str(graph)])
    files = sorted(p for p in maps.rglob("*") if p.is_file())
    if not files or any(not p.stat().st_size for p in files):
        raise RuntimeError("Upstream export produced missing/empty outputs; inspect export.log")
    if any(not (maps / name).is_file() or not (maps / name).stat().st_size for name in expect):
        raise RuntimeError("Expected output missing; inspect export.log and the upstream profile")
    receipt = {"godot_version": version, "graph_sha256": digest(graph), "target": target,
               "size": size, "outputs": {str(p.relative_to(maps)): {"bytes": p.stat().st_size,
                            "sha256": digest(p)} for p in files}}
    (out / "export.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    i = sub.add_parser("install")
    group = i.add_mutually_exclusive_group(required=True)
    group.add_argument("--archive", type=Path)
    group.add_argument("--fetch", action="store_true")
    e = sub.add_parser("export")
    e.add_argument("graph", type=Path)
    e.add_argument("out", type=Path)
    e.add_argument("--godot", type=Path)
    e.add_argument("--target", default="Blender")
    e.add_argument("--size", type=int, default=1024)
    e.add_argument("--timeout", type=int, default=600)
    e.add_argument("--xvfb", action="store_true")
    e.add_argument("--expect", action="append", default=[])
    a = p.parse_args()
    if a.mode == "install":
        print(install(a.archive, a.fetch))
    else:
        print(json.dumps(run_export(a.graph, a.out, size=a.size, target=a.target, godot=a.godot,
                                   timeout=a.timeout, xvfb=a.xvfb, expect=a.expect), indent=2))


if __name__ == "__main__":
    main()
