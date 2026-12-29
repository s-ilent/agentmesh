"""Build and run the original Khronos glTF Validator from the verified source."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

COMMIT = "40a561dad1bfaee4f1adbcb3d0fb0718fdf6b200"
DART = "2.19.6"

def paths():
    root = Path(os.environ["AGENTMESH_UPSTREAM_SRC"]).resolve(strict=True)
    source = (root / "glTF-Validator/glTF-Validator").resolve(strict=True)
    if not source.is_relative_to(root) or not (source / "pubspec.yaml").is_file():
        raise ValueError("Provision pinned glTF-Validator source first")
    return source, root.parent / "runtime/gltf-validator"

def install(dart, offline):
    source, runtime = paths()
    dart = Path(dart).expanduser().resolve(strict=True)
    version = subprocess.check_output([str(dart), "--version"], text=True, stderr=subprocess.STDOUT).strip()
    if not re.search(r"\bDart SDK version: " + re.escape(DART) + r"\b", version):
        raise ValueError("Use Dart " + DART + " (the upstream CI version): " + version)
    runtime.parent.mkdir(parents=True, exist_ok=True)
    runtime.mkdir(exist_ok=False)
    try:
        stage = runtime / "source"
        shutil.copytree(source, stage)
        env = os.environ.copy()
        env["DART_SUPPRESS_ANALYTICS"] = "true"
        # Honor an explicitly provided PUB_CACHE for offline provisioning.
        env.setdefault("PUB_CACHE", str(runtime / "pub-cache"))
        subprocess.run([str(dart), "pub", "get", *(["--offline"] if offline else [])],
                       cwd=stage, env=env, check=True)
        binary = runtime / "gltf_validator"
        subprocess.run([str(dart), "compile", "exe", "bin/gltf_validator.dart", "-o", str(binary)],
                       cwd=stage, env=env, check=True)
        receipt = {"source_commit": COMMIT, "dart": version,
                   "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                   "pubspec_lock": (stage / "pubspec.lock").read_text()}
        (runtime / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(binary)
    except BaseException:
        shutil.rmtree(runtime)
        raise

def validate(asset, report, warnings_as_errors=False):
    _, runtime = paths()
    receipt = json.loads((runtime / "receipt.json").read_text())
    binary = runtime / "gltf_validator"
    if receipt["source_commit"] != COMMIT or hashlib.sha256(binary.read_bytes()).hexdigest() != receipt["binary_sha256"]:
        raise ValueError("Validator runtime no longer matches its receipt")
    asset = Path(asset).resolve(strict=True)
    if not asset.is_file() or asset.suffix.lower() != ".glb":
        raise ValueError("Supply a self-contained GLB file")
    report = Path(report).absolute()
    if report.exists() or report.is_symlink():
        raise FileExistsError(report)
    proc = subprocess.run([str(binary), "--stdout", "--validate-resources", str(asset)],
                          text=True, capture_output=True, timeout=120)
    try:
        data = json.loads(proc.stdout)
        issues = data["issues"]
        errors, warnings = issues["numErrors"], issues["numWarnings"]
        if type(errors) is not int or type(warnings) is not int or errors < 0 or warnings < 0:
            raise ValueError("Invalid validator counts")
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("Invalid upstream validation report: " + proc.stderr.strip()) from exc
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open("x") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    print(json.dumps({"asset": asset.name, "errors": errors, "warnings": warnings,
                      "report": str(report), "returncode": proc.returncode}))
    if proc.returncode or errors or (warnings_as_errors and warnings):
        return 1
    return 0

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    i = sub.add_parser("install")
    i.add_argument("--dart", required=True, help="Path to Dart 2.19.6 executable")
    g = i.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch", action="store_true")
    g.add_argument("--offline", action="store_true")
    v = sub.add_parser("validate")
    v.add_argument("asset")
    v.add_argument("--report", required=True)
    v.add_argument("--warnings-as-errors", action="store_true")
    a = p.parse_args()
    if a.mode == "install":
        install(a.dart, a.offline)
    else:
        raise SystemExit(validate(a.asset, a.report, a.warnings_as_errors))

if __name__ == "__main__":
    main()
