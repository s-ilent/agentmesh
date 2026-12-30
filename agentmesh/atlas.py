"""Host atlas postprocessing; arrays use top-left origin, UVs use Blender bottom-left.
No packing, UV relocation, texture rotation or inferred chart equivalence.
Optional explicit physical-to-storage IDs support externally certified reuse.
"""
import numpy as np
from scipy.ndimage import distance_transform_edt

def padding_map(charts, valid, radius, reservations=None):
    """Return (owner, source_y, source_x). 0=background; positive chart ID.
    valid is measured projection coverage, NOT inferred from colour/alpha.
    Optional reservations: 0=unassigned (not fillable), positive=allowed chart.
    All occupied chart centres must have valid hits. Nearest Euclidean seed,
    ties as defined by pinned SciPy EDT, same mapping for every channel.
    """
    c = np.asarray(charts)
    v = np.asarray(valid, dtype=bool)
    if c.ndim != 2 or c.shape != v.shape or c.dtype.kind not in "iu" or np.any(c < 0):
        raise ValueError("Invalid chart/coverage raster")
    if not isinstance(radius, (int, np.integer)) or radius < 0:
        raise ValueError("Invalid radius")
    if np.any((c > 0)&~v):
        raise ValueError("Missing projection hits in chart interiors")
    if not np.any(c > 0):
        raise ValueError("No chart seeds")
    r = None if reservations is None else np.asarray(reservations)
    if r is not None and (r.shape != c.shape or r.dtype.kind not in "iu" or np.any(r < 0) or np.any((c > 0)&(r != c))):
        raise ValueError("Invalid chart reservations")
    sy, sx = np.indices(c.shape, dtype=np.int32)
    owner = c.copy()
    if r is None:
        d, idx = distance_transform_edt(c == 0, return_indices=True)
        fill = (c == 0)&(d <= radius)
        sy[fill] = idx[0][fill]
        sx[fill] = idx[1][fill]
        owner[fill] = c[sy[fill], sx[fill]]
    else:
        for k in np.unique(r):
            if k == 0:
                continue
            ys, xs = np.where(r == k)
            y0, y1 = ys.min(), ys.max()+1
            x0, x1 = xs.min(), xs.max()+1
            sl = np.s_[y0:y1, x0:x1]
            seeds = c[sl] == k
            if not seeds.any():
                raise ValueError(f"Reservation {k} has no seeds")
            d, idx = distance_transform_edt(~seeds, return_indices=True)
            fill = (r[sl] == k)&(c[sl] == 0)&(d <= radius)
            sy[sl][fill] = idx[0][fill]+y0
            sx[sl][fill] = idx[1][fill]+x0
            owner[sl][fill] = k
    return owner, sy, sx

def apply_padding(channels, mapping, background):
    """Copy original channel values without resampling, discard all native padding.
    Explicit neutral background per channel. Accept HxW or HxWxC arrays.
    """
    owner, sy, sx = mapping
    if set(channels) != set(background):
        raise ValueError("Background required per channel")
    result = {}
    for k, a in channels.items():
        a = np.asarray(a)
        if a.shape[:2] != owner.shape or a.ndim not in (2, 3):
            raise ValueError(f"Invalid shape for {k}")
        covered = owner > 0
        if not np.isfinite(a[sy[covered], sx[covered]]).all():
            raise ValueError("Nonfinite channel input")
        out = np.empty_like(a)
        out[:] = background[k]
        out[covered] = a[sy[covered], sx[covered]]
        result[k] = out
    return result

def srgb_decode(a):
    return np.where(a <= .04045, a/12.92, ((a+.055)/1.055)**2.4)

def _normalize(a):
    norm = np.linalg.norm(a, axis=-1, keepdims=True)
    return np.divide(a, norm, out=np.zeros_like(a), where=norm > 1e-12)

def _decode(a, kind):
    a = np.asarray(a)
    if a.ndim == 2:
        a = a[..., None]
    if a.ndim != 3 or a.dtype.kind not in "uif":
        raise ValueError("Invalid channel")
    a = a.astype(np.float32)/(np.iinfo(a.dtype).max if a.dtype.kind == "u" else 1)
    if not np.isfinite(a).all() or np.any((a < 0)|(a > 1)):
        raise ValueError("Expected UNORM or [0,1] float")
    if kind == "srgb":
        if a.shape[-1] != 3:
            raise ValueError("sRGB requires RGB")
        return srgb_decode(a)
    if kind == "normal":
        if a.shape[-1] != 3:
            raise ValueError("Normal requires RGB")
        return _normalize(a*2-1)
    if kind != "linear":
        raise ValueError("Unknown channel semantics")
    return a

def _blocks(a):
    h, w = a.shape[:2]
    if h%2 or w%2:
        raise ValueError("Even dimensions required for each mip step")
    return a.reshape(h//2, 2, w//2, 2, *a.shape[2:])

def _sample_indices(shape, uv):
    h, w = shape[:2]
    xy = uv*np.array([w, h])-0.5
    x = xy[:, 0]
    y = h-1-xy[:, 1]
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx = x-x0
    fy = y-y0
    return [(np.clip(y0+dy, 0, h-1), np.clip(x0+dx, 0, w-1),
             (fy if dy else 1-fy)*(fx if dx else 1-fx)) for dy in (0, 1) for dx in (0, 1)]

def _sample(a, uv):
    return sum(a[y, x]*weight[:, None] for y, x, weight in _sample_indices(a.shape, uv))

def _err(a, b, kind):
    if kind == "normal":
        a = _normalize(a)
        b = _normalize(b)
        # atan2 stable for small angles; invalid cancellation is worst case.
        d = np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b), axis=1),
                                 np.sum(a*b, axis=1)))
        return np.where((np.linalg.norm(a, axis=1) < .5)|(np.linalg.norm(b, axis=1) < .5), 180, d)
    return np.mean(np.abs(a-b), axis=1)

def _stats(e, ids, families):
    charts = {str(int(k)):float(e[ids == k].mean()) for k in np.unique(ids)}
    fam = {}
    if families:
        for k, v in charts.items():
            fam.setdefault(families[int(k)], []).append(v)
    return dict(mean=float(e.mean()), p95=float(np.quantile(e, .95)), max=float(e.max()),
                chart_mean=float(np.mean(list(charts.values()))),
                worst_chart_mean=max(charts.values()), chart_means=charts,
                family_means={k:float(np.mean(v)) for k, v in fam.items()})

def _ownership(owner, ids, uv, levels, physical=None):
    # min/max positive chart IDs + background presence encode any foreign support;
    # unlike a majority-label mip, a single foreign texel cannot disappear.
    sentinel = np.iinfo(np.int64).max
    mx = owner.astype(np.int64)
    mn = np.where(mx > 0, mx, np.int64(sentinel))
    bg = owner == 0
    reports = []
    for level in range(levels+1):
        foreign = np.zeros(len(ids), bool)
        background = foreign.copy()
        for y, x, w in _sample_indices(mx.shape, uv):
            nz = w > 1e-12
            foreign |= nz&(((mn[y, x] != sentinel)&(mn[y, x] != ids))|((mx[y, x] > 0)&(mx[y, x] != ids)))
            background |= nz&bg[y, x]
        reports.append(dict(foreign_samples=int(foreign.sum()),
            foreign_charts=int(len(np.unique((ids if physical is None else physical)[foreign]))), background_samples=int(background.sum()),
            samples=len(ids)))
        if level < levels:
            mn = _blocks(mn).min(axis=(1, 3))
            mx = _blocks(mx).max(axis=(1, 3))
            bg = _blocks(bg).any(axis=(1, 3))
    return reports

def paired_audit(previous, repacked, semantics, previous_owner, repacked_owner,
                 chart_ids, previous_uv, repacked_uv, levels=4, families=None, owner_ids=None):
    """Same physical sample IDs/ordering, two atlas UV mappings.
    UVs must already be in the same tangent frame; no automatic normal rotations.
    Compare both to previous level 0, plus direct layout delta at each mip.
    Optional owner_ids=[previous_storage_ids,repacked_storage_ids] per sample;\n    physical IDs still determine chart-weighted statistics.\n    CPU box + clamp/bilinear model; not Unity compression/anisotropy.
    """
    ids = np.asarray(chart_ids)
    uv = [np.asarray(previous_uv, dtype=float), np.asarray(repacked_uv, dtype=float)]
    owners = [np.asarray(previous_owner), np.asarray(repacked_owner)]
    if ids.ndim != 1 or ids.dtype.kind not in "iu" or len(ids) == 0 or np.any(ids <= 0):
        raise ValueError("Need positive physical sample chart IDs")
    if not isinstance(levels, int) or levels < 0:
        raise ValueError("Invalid mip count")
    if set(previous) != set(repacked) or set(previous) != set(semantics):
        raise ValueError("Channel mismatch")
    if not previous:
        raise ValueError("No channels")
    expected = [ids, ids] if owner_ids is None else [np.asarray(x) for x in owner_ids]
    if len(expected) != 2 or any(x.shape != ids.shape or x.dtype.kind not in "iu" or np.any(x <= 0) for x in expected):
        raise ValueError("Invalid physical-to-storage ownership mapping")
    for o, u, wanted in zip(owners, uv, expected):
        if o.ndim != 2 or o.dtype.kind not in "iu" or np.any(o < 0):
            raise ValueError("Invalid owner map")
        if u.shape != (len(ids), 2) or not np.isfinite(u).all() or np.any((u < 0)|(u > 1)):
            raise ValueError("Invalid paired UVs")
        if any(s%(2**levels) for s in o.shape):
            raise ValueError("Dimensions must divide by mip scale")
        h, w = o.shape
        yy = np.clip(np.floor((1-u[:, 1])*h).astype(int), 0, h-1)
        xx = np.clip(np.floor(u[:, 0]*w).astype(int), 0, w-1)
        if not np.array_equal(o[yy, xx], wanted):
            raise ValueError("Sample/owner mismatch")
    if families and not set(map(int, np.unique(ids))).issubset(families):
        raise ValueError("Missing family")
    ownership = [_ownership(o, k, u, levels, ids) for o, k, u in zip(owners, expected, uv)]
    report = [dict(mip=i, previous_resolution=[owners[0].shape[1]//2**i, owners[0].shape[0]//2**i],
                 repacked_resolution=[owners[1].shape[1]//2**i, owners[1].shape[0]//2**i],
                 ownership=dict(previous=ownership[0][i], repacked=ownership[1][i]), channels={})
            for i in range(levels+1)]
    for k, kind in semantics.items():
        a, b = _decode(previous[k], kind), _decode(repacked[k], kind)
        if a.shape[:2] != owners[0].shape or b.shape[:2] != owners[1].shape or a.shape[2] != b.shape[2]:
            raise ValueError("Texture/owner mismatch")
        ref = _sample(a, uv[0])
        for i, entry in enumerate(report):
            pa, pb = _sample(a, uv[0]), _sample(b, uv[1])
            entry["channels"][k] = dict(previous=_stats(_err(pa, ref, kind), ids, families),
                repacked=_stats(_err(pb, ref, kind), ids, families),
                layout_delta=_stats(_err(pa, pb, kind), ids, families))
            if i < levels:
                a = _blocks(a).mean(axis=(1, 3))
                b = _blocks(b).mean(axis=(1, 3))
    return dict(method="Paired physical UV samples; linear-light colour, linear data, vector normals; box and bilinear clamp",
                samples=len(ids), charts=len(np.unique(ids)), levels=report)
