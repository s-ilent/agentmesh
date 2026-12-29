"""Generate permission masks from verified original atlas chart ownership."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
import numpy as np
from PIL import Image
from agentmesh.atlas import padding_map, apply_padding
from agentmesh.assembly import assembled_positions
from finish_atlas import sha, load_stage, padding_evidence, load_raw_maps, pack_orm


def _parts(build, arrays):
    """Map chart IDs to independently recorded assembly parts, if available."""
    with np.load(build / "raw/geometry.npz", allow_pickle=False) as g:
        if "assembly_offsets" not in g:
            return None
        offsets = g["assembly_offsets"]
    # Generic raw-stage users need not provide manifest-builder metadata.
    inputs = [build / "construction.json", build / "manifest.resolved.json"]
    if not all(p.is_file() for p in inputs):
        return None
    construction, manifest = [json.loads(p.read_text()) for p in inputs]
    names = [p["id"] for p in manifest["parts"]]
    if (not names or any(not isinstance(n, str) or not n for n in names)
            or len(set(names)) != len(names)):
        raise ValueError("Invalid manifest part identities")
    translations = construction["translations"]
    if set(translations) != {f"PART_{i}" for i in range(len(names))}:
        raise ValueError("Invalid construction part translations")
    delta = np.asarray([translations[f"PART_{i}"] for i in range(len(names))], dtype=np.float64)
    if delta.shape != (len(names), 3) or not np.isfinite(delta).all() or len(np.unique(delta, axis=0)) != len(names):
        raise ValueError("Ambiguous construction part translations")
    _, ids, vertices, positions = arrays
    assembled_positions(positions, vertices, offsets)
    tri_offsets = offsets[vertices[:, 0]]
    mapping = {tuple(v): n for v, n in zip(delta, names)}
    try:
        assigned = [mapping[tuple(v)] for v in tri_offsets]
    except KeyError as exc:
        raise ValueError("Stage triangle offsets do not match construction parts") from exc
    if set(assigned) != set(names):
        raise ValueError("Construction parts do not match stage")
    by_chart = {}
    for chart, name in zip(ids, assigned):
        by_chart.setdefault(int(chart), set()).add(name)
    return {"charts": by_chart, "names": names,
            "metadata_sha256": {p.name: sha(p) for p in inputs}}


def inspect(build, *, reservations=None, legacy_standard=False):
    """Validate original finished atlas and return verified owner map plus chart inventory.

    For old receipts the caller must provide the original reservation array or
    assert that standard nearest-seed padding was used. Reproducing saved map
    pixels is necessary but cannot establish historical ownership uniquely.
    """
    build = Path(build).resolve(strict=True)
    source, finished = build / "raw", build / "finished"
    stage, arrays, labels, hits, geo = load_stage(source)
    receipt = json.loads((finished / "finished.json").read_text())
    if receipt["schema"] != 1 or receipt["stage_sha256"] != sha(source / "stage.json"):
        raise ValueError("Finished receipt does not match original bake stage")
    if receipt["coverage"] != stage["coverage"] or receipt["uv"] != geo:
        raise ValueError("Finished receipt coverage or UV audit differs")
    radius = receipt["radius"]
    if type(radius) is not int or radius < 0:
        raise ValueError("Invalid recorded padding radius")
    original = receipt.get("padding_ownership")
    if legacy_standard and reservations is not None:
        raise ValueError("Choose legacy standard padding OR explicit reservations")
    if original is None and not legacy_standard and reservations is None:
        raise ValueError("Legacy receipt: confirm original standard padding with --legacy-standard, or supply the original --reservations")
    if original is not None and legacy_standard:
        raise ValueError("Legacy padding override is unnecessary for recorded ownership")
    mapping = padding_map(labels, hits, radius, reservations=reservations)
    evidence = padding_evidence(mapping, reservations)
    if original is not None and original != evidence:
        raise ValueError("Reconstructed padding mapping differs from recorded ownership")
    owner = mapping[0]
    if receipt["padded_pixels"] != int(((owner > 0) & (labels == 0)).sum()):
        raise ValueError("Reconstructed padding count differs from receipt")
    _, raw, bg, _ = load_raw_maps(source, stage, hits)
    corrected = apply_padding(raw, mapping, bg)
    corrected["metallic_roughness"] = pack_orm(corrected, "occlusion" in stage)
    expected = {name + ".png" for name in corrected}
    if set(receipt["textures"]) != expected:
        raise ValueError("Unexpected finished texture set")
    for name, pixels in corrected.items():
        path = finished / (name + ".png")
        if sha(path) != receipt["textures"][path.name]:
            raise ValueError("Finished texture digest mismatch: " + path.name)
        with Image.open(path) as im:
            if im.mode != "RGB" or not np.array_equal(np.asarray(im), pixels):
                raise ValueError("Finished texture cannot be reproduced: " + path.name)
    parts = _parts(build, arrays)
    def counts(values):
        keys, totals = np.unique(values, return_counts=True)
        return dict(zip(map(int, keys), map(int, totals)))

    interiors, owned_pixels, triangles = counts(labels), counts(owner), counts(arrays[1])
    rows = []
    for k, interior in interiors.items():
        if k == 0:
            continue
        owned = owned_pixels[k]
        row = {"id": k, "interior_pixels": interior, "padding_pixels": owned - interior,
               "owned_pixels": owned, "triangles": triangles[k]}
        if parts is not None:
            row["parts"] = sorted(parts["charts"][k])
        rows.append(row)
    report = {"schema": 1, "size": [labels.shape[1], labels.shape[0]], "padding_radius": radius,
              "stage_sha256": receipt["stage_sha256"], "finished_sha256": sha(finished / "finished.json"),
              "ownership_evidence": evidence, "ownership_recorded": original is not None,
              "finished_pixels_reproduced": True, "background_pixels": int((owner == 0).sum()),
              "charts": rows}
    if parts is not None:
        report["part_metadata_sha256"] = parts["metadata_sha256"]
    return labels, owner, report


def select(labels, owner, report, *, charts=(), parts=(), interior_only=False):
    """Select explicit whole charts; part requests must not grant shared charts."""
    chosen = set(charts)
    by_id = {r["id"]: r for r in report["charts"]}
    if any(type(k) is not int or k not in by_id for k in chosen):
        raise ValueError("Unknown chart ID")
    wanted = set(parts)
    if wanted:
        if not all("parts" in r for r in by_id.values()):
            raise ValueError("Original manifest/assembly part evidence is unavailable; use explicit charts")
        available = {n for r in by_id.values() for n in r["parts"]}
        if not wanted <= available:
            raise ValueError("Unknown part ID: " + ", ".join(sorted(wanted - available)))
        for k, row in by_id.items():
            assigned = set(row["parts"])
            if assigned & wanted:
                if not assigned <= wanted and k not in chosen:
                    raise ValueError(f"Chart {k} also belongs to unselected parts; select the whole chart explicitly")
                chosen.add(k)
    if not chosen:
        raise ValueError("Select at least one chart or part")
    mask = np.isin(labels if interior_only else owner, sorted(chosen))
    return mask, {"selected_charts": sorted(chosen), "requested_parts": sorted(wanted),
                  "interior_only": bool(interior_only), "allowed_pixels": int(mask.sum())}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("build", type=Path, help="Original build with raw/ and finished/ evidence")
    p.add_argument("output", type=Path, nargs="?", help="New binary PNG; omit to list charts")
    p.add_argument("--chart", type=int, action="append", default=[])
    p.add_argument("--part", action="append", default=[])
    p.add_argument("--interior-only", action="store_true")
    p.add_argument("--reservations", type=Path, help="Original reservation array (.npy), when used")
    p.add_argument("--legacy-standard", action="store_true", help="Assert a legacy bake used standard non-reserved padding")
    p.add_argument("--report", type=Path, help="New JSON receipt")
    a = p.parse_args()
    if not a.output and (a.chart or a.part or a.interior_only):
        p.error("Selection requires a new output PNG")
    if a.output and not (a.chart or a.part):
        p.error("Select --chart or --part")
    if a.output and a.output.suffix.lower() != ".png":
        p.error("Output must be a PNG")
    for path in (a.output, a.report):
        if path is not None and (path.exists() or path.is_symlink()):
            p.error("Refusing to overwrite " + str(path))
    if a.output and a.report and a.output.resolve() == a.report.resolve():
        p.error("Output and report must be different")
    try:
        reservations = np.load(a.reservations, allow_pickle=False) if a.reservations else None
        labels, owner, report = inspect(a.build, reservations=reservations, legacy_standard=a.legacy_standard)
        if a.output:
            mask, selection = select(labels, owner, report, charts=a.chart, parts=a.part, interior_only=a.interior_only)
            with a.output.open("xb") as stream:
                Image.fromarray(mask.astype(np.uint8) * 255).save(stream, format="PNG")
            report.update(selection, mask_sha256=sha(a.output))
        result = json.dumps(report, indent=2, allow_nan=False) + "\n"
        if a.report:
            with a.report.open("x", encoding="utf-8") as stream:
                stream.write(result)
        print(result, end="")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.exit(2, f"Chart mask error: {exc}\n")


if __name__ == "__main__":
    main()
