"""One-command game-asset construction, baking, and structural verification."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path:
        _sys.path.insert(0, str(_dir))

import argparse, json, os, subprocess, sys
from pathlib import Path
from finish_atlas import finish
from audit_atlas_export import audit

HERE = Path(__file__).resolve().parent

def run(manifest, out, blender, *, overrides=None, packing="native", padding=4, threads=4, model_only=False):
    manifest = Path(manifest).resolve()
    out = Path(out).resolve()
    if out.exists() and any(out.iterdir()):
        raise ValueError("Use a fresh output directory")
    out.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.pop("LD_PRELOAD", None)
    def command(label, cmd):
        with (out.parent/(out.name+"-"+label+".log")).open("w") as log:
            p = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, env=env)
        if p.returncode:
            raise RuntimeError(label+" failed; see "+str(out.parent/(out.name+"-"+label+".log")))
    def b(label, scene, args):
        command(
            label,
            [
                str(blender),
                "-b",
                *([str(scene)] if scene else []),
                "-t",
                str(threads),
                "--python-exit-code",
                "1",
                "-P",
                str(HERE/"asset_blender.py"),
                "--",
                *map(str, args)
            ]
        )
    if model_only:
        b("model", None, ["model", manifest, out, json.dumps(overrides or {})])
        return json.loads((out/"construction.json").read_text())
    b("construct", None, ["construct", manifest, out, json.dumps(overrides or {})])
    if packing == "uvunwrap":
        size = json.loads((out/"construction.json").read_text())["bake_settings"]["size"]
        candidate = out/"preferred.npz"
        command(
            "pack",
            [
                sys.executable,
                str(HERE/"pack_prebake.py"),
                str(out/"prebake_geometry.npz"),
                str(candidate),
                "--size",
                str(size),
                "--padding",
                str(padding)
            ]
        )
        b("bake", out/"prebake.blend", ["bake", out, candidate])
    elif packing == "native":
        b("bake", out/"prebake.blend", ["bake", out])
    else:
        raise ValueError("Unknown packing")
    result = finish(out/"raw", out/"finished", radius=12, levels=5)
    b("finalize", out/"stage.blend", ["finalize", out])
    export = audit(out, filename="runtime.glb")
    receipt = dict(status="structural_and_bake_pass", packing=packing,
        construction=json.loads((out/"construction.json").read_text()),
        coverage=result["coverage"], charts=result["charts"], uv=result["uv"],
        reassembly=json.loads((out/"reassembly.json").read_text()), export=export,
        visual_approval=False, unity_approval=False)
    (out/"asset-report.json").write_text(json.dumps(receipt, indent=2, allow_nan=False)+"\n")
    return receipt

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("manifest", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--blender", required=True)
    p.add_argument("--set", action="append", default=[], metavar="NAME=NUMBER")
    p.add_argument("--packing", choices=("native", "uvunwrap"), default="native")
    p.add_argument("--padding", type=int, default=4)
    p.add_argument("--threads", type=int, default=4)
    p.add_argument("--model-only", action="store_true", help="Build editable paired assemblies without UV or bake")
    a = p.parse_args()
    overrides = {k:float(v) for k, v in (s.split("=", 1) for s in a.set)}
    print(json.dumps(
        run(
            a.manifest,
            a.out,
            a.blender,
            overrides=overrides,
            packing=a.packing,
            padding=a.padding,
            threads=a.threads,
            model_only=a.model_only
        ),
        indent=2
    ))
