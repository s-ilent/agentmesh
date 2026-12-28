"""Execute existing upstream-toolkit smoke fixtures in isolated processes."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.toolkits import status

DIRECT = {
    "OmooNodes": "evaluated geometry-node array",
    "BoltFactory": "hex, cap and pan bolt geometry",
    "tissue": "dual mesh",
    "simple_collider": "enclosing sphere",
    "NodeToPython": "registration only; no export roundtrip",
    "uv-toolkit": "seams, islands, density, transform and overlap; packer rejected",
}
SPECIAL = {
    "CurioMesh": ("test_curiomesh_agent.py", "separate quad retopology receiver", ("retopology.blend",)),
    "ucupaint": ("test_ucupaint_material.py", "masked PBR layer and five baked maps",
                 ("layered-material.blend", "color.png", "metallic.png", "roughness.png", "height.png", "normal.png")),
    "LKS_Baker": ("test_lks_baker_host.py", "CPU map operations; no addon registration", ()),
}
NAMES = (*DIRECT, *SPECIAL)


def run(out, blender=None, *, toolkits=None, timeout=180):
    """Probe selected sources, retaining individual success/failure receipts.

    With no explicit selection, missing optional sources are skipped; a
    requested missing source fails. Registration-only results are labelled.
    """
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Expected a positive timeout")
    selected = list(dict.fromkeys(toolkits if toolkits is not None else NAMES))
    if not selected or set(selected) - set(NAMES):
        raise ValueError("Expected known toolkit names")
    sources = status()
    if not blender and any(n != "LKS_Baker" and sources[n]["files_present"] for n in selected):
        raise ValueError("--blender is required for selected Blender toolkits")
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    results = {}
    base = dict(os.environ)
    base.pop("LD_PRELOAD", None)
    for name in selected:
        scope = DIRECT[name] if name in DIRECT else SPECIAL[name][1]
        row = dict(scope=scope, files_present=sources[name]["files_present"],
                   execution_qualified=False)
        results[name] = row
        if not row["files_present"]:
            row.update(status="missing" if toolkits is not None else "skipped_unprovisioned",
                       error=sources[name].get("error", "Source path missing"))
            continue
        dest = out / name
        if name in DIRECT:
            script, artifacts = "test_direct_toolkits.py", ()
        else:
            script, _, artifacts = SPECIAL[name]
        env = base.copy()
        if name == "LKS_Baker":
            cmd = [sys.executable, *(["-S"] if sys.flags.no_site else []),
                   str(ROOT / "tests" / script), str(dest)]
        else:
            # Separate Blender user resource directories per probe. Do not
            # depend on the caller's startup scene, addons or preferences.
            for resource in ("CONFIG", "SCRIPTS", "DATAFILES"):
                p = out / "user" / name / resource.lower()
                p.mkdir(parents=True)
                env["BLENDER_USER_" + resource] = str(p)
            cmd = [str(blender), "-b", "--factory-startup", "-t", "4",
                   "--python-exit-code", "1", "-P", str(ROOT / "tests" / script),
                   "--", str(dest)]
            if name in DIRECT:
                cmd += ["--only", name]
        log = out / (name + ".log")
        start = time.monotonic()
        try:
            with log.open("w", encoding="utf-8") as stream:
                try:
                    code = subprocess.run(cmd, cwd=ROOT, env=env, stdout=stream,
                                          stderr=subprocess.STDOUT, timeout=timeout).returncode
                except subprocess.TimeoutExpired:
                    stream.write("\nProbe timed out.\n")
                    code = -1
                except OSError as exc:
                    stream.write(f"\nProbe launch failed: {exc}\n")
                    code = -2
            row.update(exit_code=code, log=log.name, elapsed_s=round(time.monotonic() - start, 3))
            if code:
                raise ValueError("Probe command failed; inspect log")
            required = ("report.json", *artifacts)
            if any(not (dest / p).is_file() or not (dest / p).stat().st_size for p in required):
                raise ValueError("Probe output is missing or empty")
            receipt = json.loads((dest / "report.json").read_text(encoding="utf-8"))
            if name in DIRECT:
                if set(receipt["toolkits"]) != {name}:
                    raise ValueError("Unexpected toolkit receipt")
                receipt = receipt["toolkits"][name]
            if not isinstance(receipt, dict) or not receipt:
                raise ValueError("Empty probe receipt")
            row.update(status="passed", receipt=str(Path(name) / "report.json"),
                       execution_qualified=name != "NodeToPython",
                       registration_checked=name == "NodeToPython")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            row.update(status="failed", error=str(exc))
    passed = sum(r["status"] == "passed" for r in results.values())
    result = dict(schema=1, scope="selected existing upstream smoke fixtures only",
                  all_pass=passed > 0 and all(r["status"] in ("passed", "skipped_unprovisioned")
                                              for r in results.values()),
                  passed=passed, results=results, independent_agent_qualification=False)
    (out / "probe.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--blender")
    p.add_argument("--toolkit", choices=NAMES, action="append")
    p.add_argument("--timeout", type=float, default=180)
    args = p.parse_args()
    result = run(args.out, args.blender, toolkits=args.toolkit, timeout=args.timeout)
    print(json.dumps(result, indent=2))
    if not result["all_pass"]:
        raise SystemExit(2)
