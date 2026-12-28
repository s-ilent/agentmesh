"""Synthetic calibration and analytic physical-feature sampling controls."""
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from agentmesh.reference_fit import calibrate, project, residuals, overlay_geometry
from agentmesh.detail_budget import patch_budget, atlas_lower_bound


def run():
    data = json.loads((ROOT / "examples/reference-fit.json").read_text())
    x, y = np.array(data["image_px"]), np.array(data["face_mm"])
    h = calibrate(x, y)
    error = float(np.max(np.linalg.norm(project(h, x) - y, axis=1)))
    assert error < 1e-8
    assert np.allclose(project(h, [[300, 200]]), [[0, 0]], atol=1e-8)
    try:
        calibrate([[0, 0], [1, 0], [2, 0], [3, 0]], [[0, 0], [1, 0], [2, 0], [3, 0]])
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted collinear points")
    ref = {"corner": y[0].tolist()}
    shifted = {"corner": (y[0] + [2, 0]).tolist()}
    assert not residuals(ref, shifted, {"corner": 1})["all_within_tolerance"]
    assert len(overlay_geometry(h, ref, shifted)["corner"]["model_px"]) == 2
    budgets = {}
    for mip in (2, 3):
        b = patch_budget([.008, .008], [{"id": "groove", "width_m": .001, "mip": mip, "min_texels": 1}], gutter_px=8)
        assert b["core_px"] == [32 * 2 ** (mip - 2)] * 2
        assert b["features"][0]["predicted_width_at_mip"] >= 1 - 1e-12
        budgets[str(mip)] = {"core_px": b["core_px"], "allocation_px": b["allocation_px"], "lower_bound_512": atlas_lower_bound([b] * 4, 512, 512)}
    return {"calibration_error_mm": error, "negative_controls": "pass", "synthetic_sampling_budgets": budgets}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
