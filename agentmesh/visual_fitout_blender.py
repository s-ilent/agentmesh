"""Validate visual fixture mounts on a native scene and instance existing meshes.

The caller supplies verified receiver mesh objects in their mesh-local asset
coordinates. No mesh generation, cable routing, material edits or asset scaling.
"""
import math
from mathutils import Matrix, Vector


def verify_backing(scene, result, assets, accept, *, tolerance=.002):
    """Sample the full fixture footprint against the actual native host.

    accept(object, surface_record) is supplied by the consumer: e.g. permit
    opaque finish walls, never furniture or glazing. Returns failure records.
    A sampled check is not a continuous collision certificate.
    """
    import bpy
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    surfaces = {s["id"]: s for s in result["surfaces"]}
    failures = []
    for p in result["placements"]:
        s = surfaces[p["surface"]]
        a = assets[p["asset"]]
        w, h, _ = a["size"]
        m = Matrix(s["frame"])
        n = m.to_3x3() @ Vector((0, 0, 1))
        u, v = p["uv"]
        for x in (-w/2, 0, w/2):
            for y in (-h/2, 0, h/2):
                target = m @ Vector((u+x, v+y, 0))
                # Probe from just beyond the physical face; obstacles also
                # fail the expected-plane and accepted-host tests.
                distance = a["size"][2]+a.get("gap", .001)+.05
                hit, at, normal, _, ob, _ = scene.ray_cast(
                    dg, target+n*distance, -n, distance=distance+tolerance)
                if (not hit or (at-target).length>tolerance or
                        normal.dot(n)<.98 or not accept(ob, s)):
                    failures.append(dict(id=p["id"], surface=s["id"],
                                         point=list(target)))
                    break
            else:
                continue
            break
    return failures


def _rigid(matrix):
    m = Matrix(matrix)
    if (len(m) != 4 or len(m[0]) != 4 or
            any(not math.isfinite(v) for row in m for v in row) or
            any(abs(a-b)>1e-7 for a,b in zip(m[3], (0,0,0,1)))):
        raise ValueError("Invalid homogeneous placement transform")
    r = m.to_3x3()
    if abs(r.determinant()-1)>1e-6 or any(
            abs(a-b)>1e-6 for i,row in enumerate(r.transposed()@r)
            for a,b in zip(row, (int(j==i) for j in range(3)))):
        raise ValueError("Expected rigid transform, not scale or reflection")
    return m


def instantiate(scene, result, assets, prototypes, collection):
    """Create mesh-data-sharing instances; all input checks precede writes.

    The designated collection is owned by the caller. This is a one-shot
    operation into an empty collection; manual objects are never overwritten.
    The source socket describes the mount in mesh-local coordinates.
    """
    import bpy
    if collection.objects or collection.children:
        raise ValueError("Use an empty output collection")
    if collection.name not in {c.name for c in scene.collection.children_recursive}:
        raise ValueError("Output collection must belong to the host scene")
    prepared = []
    ids = [p["id"] for p in result["placements"]]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate placement identity")
    for p in result["placements"]:
        a = assets[p["asset"]]
        source = prototypes[p["asset"]]
        if source.type != "MESH" or source.modifiers or not source.data.vertices:
            raise ValueError("Expected a finished receiver mesh: "+p["asset"])
        socket = _rigid(a.get("socket", Matrix.Identity(4)))
        inv = socket.inverted()
        w, h, d = a["size"]
        limits = ((-w/2, w/2), (-h/2, h/2), (0, d))
        for v in source.data.vertices:
            q = inv @ v.co
            if any(not lo-1e-5 <= q[i] <= hi+1e-5 for i, (lo, hi) in enumerate(limits)):
                raise ValueError("Receiver exceeds declared mount envelope: "+p["asset"])
        pose = _rigid(p["matrix"])
        prepared.append((p, source, pose))
    placed = []
    try:
        for p, source, pose in prepared:
            ob = bpy.data.objects.new(p["id"], source.data)
            placed.append(ob)
            collection.objects.link(ob)
            ob.matrix_world = pose
            for src, dst in zip(source.material_slots, ob.material_slots):
                if src.link == "OBJECT":
                    dst.link = "OBJECT"
                    dst.material = src.material
            ob["visual_fitout_id"] = p["id"]
            ob["visual_fitout_asset"] = p["asset"]
            ob["visual_fitout_room"] = p["room"]
        return placed
    except Exception:
        for ob in placed:
            bpy.data.objects.remove(ob, do_unlink=True)
        raise
