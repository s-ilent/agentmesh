"""Negative Blender control: moving the donor away cannot pass coverage."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.atlas_pipeline import stage
from agentmesh.chartmesh import mesh_charts


def main(out):
    low = bpy.data.objects["LP"]
    high = bpy.data.objects["HP"]
    before = mesh_charts(low, "UV0")[0].copy()
    # The curved fixture is a small isolated assembly. Deliberately move
    # the entire donor well outside any allowed projection ray.
    high.location.x += 100
    bpy.context.view_layer.update()
    try:
        stage(low, high, out, size=128, extrusion=.002, ray=.006,
              align_raster=True)
    except ValueError as exc:
        if "Unprojected chart pixel centres" not in str(exc):
            raise
    else:
        raise AssertionError("Missing donor incorrectly passed")
    report = json.loads((out / "raster_alignment.json").read_text())
    assert report["projected_missing_on_receiver"] > 0, report
    assert report["attempts"] == 0 and report["offsets_px"] == {}, report
    assert np.array_equal(before, mesh_charts(low, "UV0")[0])
    assert not (out / "stage.json").exists()
    (out / "negative-control.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[sys.argv.index("--") + 1]))
