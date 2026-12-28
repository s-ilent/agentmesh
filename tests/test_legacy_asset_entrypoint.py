"""Legacy native entry-point contract used by production furniture callers.

Usage: python tests/test_legacy_asset_entrypoint.py BLENDER OUT
"""
import json, os, subprocess, sys
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[1]
blender, out = sys.argv[1], Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=False)
manifest = root / "examples" / "layered-panel.json"
env = os.environ.copy()
env.pop("LD_PRELOAD", None)

def run(script, mode, destination):
    return subprocess.run(
        [blender, "-b", "-t", "4", "--python-exit-code", "1",
         "-P", str(root / script), "--", mode, str(manifest),
         str(destination), "{}"], env=env,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        timeout=120)

for script, name in [("asset_blender.py", "legacy"),
                     ("tools/asset_blender.py", "canonical")]:
    p = run(script, "construct", out / name)
    (out / (name + ".log")).write_text(p.stdout)
    assert p.returncode == 0, p.stdout
    assert (out / name / "prebake.blend").is_file()
    assert (out / name / "editable.blend").is_file()

for name in ("construction.json", "manifest.resolved.json"):
    assert json.loads((out / "legacy" / name).read_text()) == json.loads(
        (out / "canonical" / name).read_text()), name
with np.load(out / "legacy/prebake_geometry.npz", allow_pickle=False) as a, \
     np.load(out / "canonical/prebake_geometry.npz", allow_pickle=False) as b:
    assert set(a.files) == set(b.files)
    assert all(np.array_equal(a[k], b[k]) for k in a.files)

bad = run("asset_blender.py", "invalid-test-mode", out / "invalid")
assert bad.returncode != 0 and "invalid-test-mode" in bad.stdout, bad.stdout
assert not (out / "invalid").exists()
print("RESULT", json.dumps({"construction_receipt_identical": True,
    "resolved_manifest_identical": True, "prebake_geometry_identical": True,
    "invalid_mode_exit": bad.returncode}))
