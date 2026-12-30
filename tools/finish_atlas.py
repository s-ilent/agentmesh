"""Host stage: validate raw evidence, correct padding, audit and write PNGs."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path:
        _sys.path.insert(0, str(_dir))

from pathlib import Path
import sys, json, hashlib, argparse
import numpy as np
from PIL import Image
from agentmesh.atlas import padding_map, apply_padding, paired_audit
from agentmesh.chartmesh import raster_charts, mesh_digest, pixel_samples
from agentmesh.host import uv_audit

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load_stage(source):
    """Verify the original raw bake and return its chart raster, coverage and UV audit."""
    source = Path(source)
    stage = json.loads((source/"stage.json").read_text())
    files = {"geometry.npz", "hits.npy", "coverage.json", "albedo.png", "roughness.png", "metallic.png", "normal.png"}
    has_ao = "occlusion" in stage
    if has_ao:
        files.add("occlusion.png")
    if stage["schema"] != 1 or set(stage["files"]) != files:
        raise ValueError("Invalid stage manifest")
    for n, d in stage["files"].items():
        if sha(source/n) != d:
            raise ValueError("Stage digest mismatch: "+n)
    size = stage["size"]
    with np.load(source/"geometry.npz", allow_pickle=False) as g:
        arrays = [g[k] for k in ("uv", "chart", "vertices", "positions")]
        labels = g["labels"]
    if mesh_digest(arrays) != stage["mesh_sha256"]:
        raise ValueError("Geometry digest mismatch")
    if not np.array_equal(labels, raster_charts(arrays[0], arrays[1], size, size)):
        raise ValueError("Chart raster does not match source geometry")
    geo = uv_audit(arrays[0].tolist())
    if any(geo[k] for k in ("overlap_pairs", "degenerate", "outside")):
        raise ValueError(f"Invalid continuous UV geometry: {geo}")
    hits = np.load(source/"hits.npy", allow_pickle=False)
    if hits.dtype != np.bool_:
        raise ValueError("Expected boolean measured hits")
    return stage, arrays, labels, hits, geo


def padding_evidence(mapping, reservations):
    """Identify the actual owner/seed mapping, including reservation policy."""
    return dict(algorithm="chart-edt-v1", mapping_sha256=mesh_digest(mapping),
                reservations_sha256=None if reservations is None else mesh_digest([np.asarray(reservations)]))



def load_raw_maps(source, stage, hits):
    source = Path(source)
    has_ao = "occlusion" in stage
    names = ("albedo", "normal", "roughness", "metallic")
    raw = {n:np.asarray(Image.open(source/(n+".png")).convert("RGB")) for n in names}
    bg = dict(albedo=(0, 0, 0), normal=(128, 128, 255), roughness=(128, 128, 128), metallic=(0, 0, 0))
    sem = dict(albedo="srgb", normal="normal", roughness="linear", metallic="linear")
    if has_ao:
        a = np.asarray(Image.open(source/"occlusion.png").convert("RGB"))
        if not np.array_equal(a[..., 1] > 127, hits):
            raise ValueError("AO hit mask differs from original coverage")
        names += ("occlusion",)
        raw["occlusion"] = np.repeat(a[..., 0:1], 3, axis=2)
        bg["occlusion"] = (255, 255, 255)
        sem["occlusion"] = "linear"
    return names, raw, bg, sem


def pack_orm(corrected, has_ao):
    packed = np.empty_like(corrected["roughness"])
    packed[..., 0] = corrected["occlusion"][..., 0] if has_ao else 255
    packed[..., 1] = corrected["roughness"][..., 0]
    packed[..., 2] = corrected["metallic"][..., 0]
    return packed


def finish(source, dest, radius=12, levels=5, reservations=None):
    source, dest = Path(source), Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Use a fresh output directory")
    stage, arrays, labels, hits, geo = load_stage(source)
    has_ao = "occlusion" in stage
    mapping = padding_map(labels, hits, radius, reservations=reservations)
    names, raw, bg, sem = load_raw_maps(source, stage, hits)
    corrected = apply_padding(raw, mapping, bg)
    # Neutralize unspecified raw background for the baseline: only raw valid
    # chart texels are meaningful. Compare no-padding with deterministic padding.
    baseline = {k:np.where((labels > 0)[..., None], v, np.array(bg[k], dtype=v.dtype)) for k, v in raw.items()}
    ids, uv = pixel_samples(labels)
    audit = paired_audit(baseline, corrected, sem,
                       labels, mapping[0], ids, uv, uv, levels=levels)
    interior = labels > 0
    for k in names:
        if not np.array_equal(raw[k][interior], corrected[k][interior]):
            raise AssertionError("Chart interior modified")
    dest.mkdir(parents=True, exist_ok=True)
    for k in names:
        Image.fromarray(corrected[k]).save(dest/(k+".png"))
    packed = pack_orm(corrected, has_ao)
    Image.fromarray(packed).save(dest/"metallic_roughness.png")
    report = dict(schema=1, stage_sha256=sha(source/"stage.json"), radius=radius,
                textures={k+".png":sha(dest/(k+".png")) for k in (*names, "metallic_roughness")},
                padding_ownership=padding_evidence(mapping, reservations),
                coverage=stage["coverage"], uv=geo, charts=int(len(np.unique(ids))),
                padded_pixels=int(((mapping[0] > 0)&~interior).sum()), audit=audit)
    if has_ao:
        report["occlusion"] = stage["occlusion"]
    (dest/"finished.json").write_text(json.dumps(report, indent=2))
    return report

if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("source")
    a.add_argument("dest")
    a.add_argument("--radius", type=int, default=12)
    a.add_argument("--levels", type=int, default=5)
    a.add_argument("--reservations", type=Path)
    args = a.parse_args()
    r = finish(
        args.source,
        args.dest,
        args.radius,
        args.levels,
        np.load(args.reservations, allow_pickle=False) if args.reservations else None
    )
    print(json.dumps({k:v for k, v in r.items() if k != "audit"}, indent=2))
