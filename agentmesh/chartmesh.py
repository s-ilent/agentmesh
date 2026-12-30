"""Deterministic UV chart topology and pixel-centre rasterization.
No inference of reusable content, no packing, no mutation of Blender meshes.
"""
import numpy as np
import hashlib

def mesh_charts(obj, uv_name):
    """Extract ordered triangle loops and chart IDs joined only by shared mesh
    edges whose endpoint UVs match exactly. Stable for unchanged topology.
    Reject evaluated/modifier-dependent meshes; apply modifiers first."""
    if obj.type != "MESH" or obj.modifiers:
        raise ValueError("Expected explicit mesh with no modifiers")
    me = obj.data
    me.calc_loop_triangles()
    layer = me.uv_layers[uv_name].data
    parent = list(range(len(me.polygons)))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    def union(a, b):
        a, b = root(a), root(b)
        if a != b:
            parent[max(a, b)] = min(a, b)
    edges = {}
    for poly in me.polygons:
        ls = list(poly.loop_indices)
        for i, j in zip(ls, ls[1:]+ls[:1]):
            vi, vj = me.loops[i].vertex_index, me.loops[j].vertex_index
            u, v = tuple(layer[i].uv), tuple(layer[j].uv)
            if vi > vj:
                vi, vj, u, v = vj, vi, v, u
            key = (vi, vj, u, v)
            if key in edges:
                union(poly.index, edges[key])
            else:
                edges[key] = poly.index
    roots = sorted(set(root(i) for i in range(len(parent))))
    ids = {r:i+1 for i, r in enumerate(roots)}
    uv = np.array([[tuple(layer[i].uv) for i in t.loops] for t in me.loop_triangles], dtype=np.float64)
    charts = np.array([ids[root(t.polygon_index)] for t in me.loop_triangles], dtype=np.int32)
    vertices = np.array([tuple(t.vertices) for t in me.loop_triangles], dtype=np.int32)
    positions = np.array([tuple(v.co) for v in me.vertices], dtype=np.float64)
    return uv, charts, vertices, positions

def mesh_digest(arrays):
    h = hashlib.sha256()
    for a in arrays:
        a = np.ascontiguousarray(a)
        h.update(str(a.shape).encode()+str(a.dtype).encode()+b"\x00")
        h.update(a.tobytes())
    return h.hexdigest()

def raster_charts(uv, ids, width, height, *, require_all=True):
    """Return positive chart labels at pixel centres (top-left origin).
    Inclusive triangle edges; shared edges within one chart are harmless.
    Reject conflicting chart centres and zero-area/out-of-range triangles.
    This is not a continuous UV overlap certificate; run the host UV audit too."""
    uv = np.asarray(uv, dtype=np.float64)
    ids = np.asarray(ids)
    if (uv.ndim != 3 or uv.shape[1:] != (3, 2) or ids.shape != (len(uv),)
        or ids.dtype.kind not in "iu" or not len(ids) or np.any(ids <= 0)
        or not np.isfinite(uv).all() or np.any((uv < 0)|(uv > 1))
        or not isinstance(width, int) or not isinstance(height, int) or min(width, height) < 1):
        raise ValueError("Invalid UV triangles, IDs or dimensions")
    if np.max(ids) > np.iinfo(np.int32).max:
        raise ValueError("Chart ID overflow")
    labels = np.zeros((height, width), np.int32)
    for t, k in zip(uv, ids):
        a, b, c = t*[width, height]
        area = (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        if abs(area) < 1e-12:
            raise ValueError("Degenerate UV triangle")
        x0, y0 = np.maximum(0, np.floor(np.min([a, b, c], axis=0)).astype(int))
        x1, y1 = np.minimum([width, height], np.ceil(np.max([a, b, c], axis=0)).astype(int))
        if x0 >= x1 or y0 >= y1:
            continue
        x, y = np.meshgrid(np.arange(x0, x1)+.5, np.arange(y0, y1)+.5)
        def edge(a, b):
            return (b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0])
        e = [edge(a, b), edge(b, c), edge(c, a)]
        hit = np.logical_and.reduce([v*np.sign(area) >= -1e-10 for v in e])
        sub = labels[y0:y1, x0:x1]
        if np.any(hit&(sub != 0)&(sub != k)):
            raise ValueError("Conflicting chart labels at texel centres")
        sub[hit] = k
    absent = np.setdiff1d(np.unique(ids), np.unique(labels))
    if require_all and len(absent):
        raise ValueError(f"Charts with no pixel centre: {absent.tolist()}")
    return labels[::-1].copy()

def pixel_samples(labels):
    """One deterministic sample at each chart pixel centre in Blender UV space."""
    y, x = np.where(labels > 0)
    h, w = labels.shape
    return labels[y, x], np.column_stack(((x+.5)/w, 1-(y+.5)/h))


def missing_edge_diagnostics(uv, ids, labels, hits, *, limit=32):
    """Inspect up to limit missing centres. Distance is to a supporting
    triangle edge line, not proof of a Blender rasterization mismatch.
    Never changes hit masks or relaxes the coverage gate."""
    labels = np.asarray(labels)
    hits = np.asarray(hits)
    if labels.shape != hits.shape:
        raise ValueError("Shape mismatch")
    h, w = labels.shape
    uv = np.asarray(uv, dtype=float)*[w, h]
    ids = np.asarray(ids)
    missing = np.argwhere((labels > 0)&~hits.astype(bool))
    records = []
    for y, x in missing[:limit]:
        pt = np.array([x+.5, h-y-.5])
        k = int(labels[y, x])
        candidates = []
        for i in np.flatnonzero(ids == k):
            t = uv[i]
            a, b, c = t
            z = np.linalg.solve(np.column_stack([b-a, c-a]), pt-a)
            bary = np.r_[1-z.sum(), z]
            if bary.min() < -1e-9:
                continue
            edges = np.roll(t, -1, axis=0)-t
            off = pt-t
            ds = np.abs(edges[:, 0]*off[:, 1]-edges[:, 1]*off[:, 0])/np.linalg.norm(edges, axis=1)
            candidates.append(dict(triangle=int(i), edge_line_distance_px=float(ds.min()),
                                   barycentric=bary.tolist()))
        records.append(dict(row=int(y), column=int(x), chart=k, triangles=candidates))
    return dict(missing=int(len(missing)), reported=len(records), records=records)
