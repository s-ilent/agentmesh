"""Refine the upstream wood material and export both graphs through Godot."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from material_maker import run_export, upstream

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("out", type=Path)
p.add_argument("--size", type=int, default=512)
p.add_argument("--godot", type=Path)
a = p.parse_args()
out = a.out.resolve()
out.mkdir(parents=True, exist_ok=False)
_, project = upstream()
original = project / "material_maker/examples/wood.ptex"
data = json.loads(original.read_text())
# Edit the original graph's actual Perlin node parameters; keep its
# connections, warp, palette and normal generation intact.
nodes = {node["name"]: node for node in data["nodes"]}
for name in ("perlin_0", "perlin_2"):
    node = nodes[name]
    assert node["type"] == "perlin"
    node["parameters"]["scale_x"] *= 2
variant = out / "fine_wood.ptex"
variant.write_text(json.dumps(data, indent=2) + "\n")
for graph, dest in ((original, out / "original"), (variant, out / "refined")):
    prefix = graph.stem
    run_export(graph, dest, size=a.size, godot=a.godot, xvfb=True,
               expect=[prefix + suffix for suffix in ("_albedo.png", "_normal.png", "_rough.exr")])

# Decode actual image data rather than trusting an exit code or file hash.
from PIL import Image
import numpy as np
def rgb(path):
    with Image.open(path) as im:
        assert im.size == (a.size, a.size), (path, im.size)
        return np.asarray(im.convert("RGB"))
report = {}
for channel in ("albedo", "normal"):
    old = rgb(out / "original/maps" / ("wood_" + channel + ".png"))
    new = rgb(out / "refined/maps" / ("fine_wood_" + channel + ".png"))
    change = float(np.mean(np.abs(old.astype(float) - new.astype(float))))
    assert old.std(axis=(0, 1)).max() > 1 and new.std(axis=(0, 1)).max() > 1, channel
    assert change > .1, (channel, change)
    report[channel] = {"mean_absolute_pixel_change": change}
(out / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
