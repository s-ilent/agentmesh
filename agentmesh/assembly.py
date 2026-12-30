"""Explicit translation-only assembled-space mapping for exploded bake stages."""
import numpy as np

def assembled_positions(positions, vertices, offsets):
    p = np.asarray(positions, dtype=np.float64)
    v = np.asarray(vertices)
    d = np.asarray(offsets, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3 or d.shape != p.shape or not np.isfinite(d).all():
        raise ValueError("Expected finite per-vertex inverse explode translations")
    if v.ndim != 2 or v.shape[1] != 3 or v.dtype.kind not in "iu" or np.any(v < 0) or np.any(v >= len(p)):
        raise ValueError("Invalid triangle vertex indices")
    if not np.array_equal(d[v], np.broadcast_to(d[v][:, :1], (len(v), 3, 3))):
        raise ValueError("Assembly mapping must translate each connected surface rigidly")
    result = p+d
    if not np.isfinite(result).all():
        raise ValueError("Invalid assembled positions")
    return result

def part_offsets(obj, translations, prefix="PART_"):
    """Map explicit part names to inverse explode offsets in mesh-local metres."""
    if not translations or any(not k.startswith(prefix) for k in translations):
        raise ValueError("Expected explicit part translation map")
    result = []
    seen = set()
    for v in obj.data.vertices:
        names = [obj.vertex_groups[g.group].name for g in v.groups if obj.vertex_groups[g.group].name.startswith(prefix) and g.weight > 0]
        if len(names) != 1 or names[0] not in translations:
            raise ValueError("Missing or ambiguous part identity")
        seen.add(names[0])
        result.append(translations[names[0]])
    if seen != set(translations):
        raise ValueError("Unused part translation")
    return np.asarray(result, dtype=np.float64)
