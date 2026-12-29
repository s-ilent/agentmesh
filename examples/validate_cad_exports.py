"""Validate actual build123d exports and a deliberately corrupted binary accessor."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("assets", nargs="+", type=Path)
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=False)
root = Path(__file__).resolve().parents[1]

def validate(asset, name):
    report = a.out / (name + ".json")
    proc = subprocess.run([sys.executable, str(root / "am.py"), "gltf-validator", "validate",
                           str(asset), "--report", str(report)])
    data = json.loads(report.read_text())
    issues = data["issues"]
    return proc.returncode, issues, data.get("info", {})

summary = {}
for asset in a.assets:
    code, issues, info = validate(asset, asset.stem)
    summary[asset.name] = {"returncode": code, "errors": issues["numErrors"],
                           "warnings": issues["numWarnings"], "messages": issues["messages"],
                           "info": info}

# Keep JSON, length, geometry layout and image payloads untouched. Inject NaN
# into the first actual float POSITION accessor in a COPY of an exported GLB.
data = bytearray(a.assets[0].read_bytes())
n, kind = struct.unpack_from("<I4s", data, 12)
assert kind == b"JSON"
doc = json.loads(data[20:20+n])
bin_length, bin_type = struct.unpack_from("<I4s", data, 20+n)
assert bin_type == b"BIN\x00"
position = doc["accessors"][doc["meshes"][0]["primitives"][0]["attributes"]["POSITION"]]
view = doc["bufferViews"][position["bufferView"]]
assert position["componentType"] == 5126 and view["buffer"] == 0
offset = 28+n+view.get("byteOffset",0)+position.get("byteOffset",0)
assert offset+4 <= 28+n+bin_length
struct.pack_into("<f", data, offset, float("nan"))
bad = a.out / "invalid-position.glb"
bad.write_bytes(data)
code, issues, _ = validate(bad, "invalid-position")
assert code != 0 and issues["numErrors"] > 0
assert any(m["code"] == "ACCESSOR_INVALID_FLOAT" for m in issues["messages"]), issues
summary["negative_control"] = {"returncode": code, "errors": issues["numErrors"],
                               "codes": sorted({m["code"] for m in issues["messages"]})}
(a.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
# Real files may have upstream defects; preserve reports and fail the gate.
assert all(summary[x.name]["errors"] == 0 for x in a.assets), "Actual CAD exports failed Khronos validation"
