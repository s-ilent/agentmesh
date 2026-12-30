"""Native Blender assembly and pre-bake workflow. Explicit static opaque parts.

Editable source assemblies are separate from the exploded working meshes.
Dimensions and pivots use the manifest's units, no implicit project globals.
"""
import bpy, math, json
import numpy as np
from mathutils import Vector, Matrix
from pathlib import Path
from .manifest import resolve
from . import primitives
from .core import select, mat, triangulate, diagnostics, export_glb, uv_triangles
from .materials import material, add_surface_graphic
from .chartmesh import mesh_charts
from .atlas_pipeline import attachment_digest
from .atlas_pipeline import stage, attach
from .assembly import part_offsets

def _collection(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c

def _move(o, c):
    for old in list(o.users_collection):
        old.objects.unlink(o)
    c.objects.link(o)

def _place(o, row, parents, factor):
    o.parent = parents.get(row.get("parent"))
    o.location = tuple(x*factor for x in row["position"])
    o.rotation_euler = tuple(math.radians(x) for x in row["rotation_deg"])

def _mat(name, definition, ref=None, obj=None):
    definition = dict(definition)
    graph = definition.pop("graph", None)
    layers = definition.pop("layers", [])
    if "recipe" in definition:
        m = material(name, definition.pop("recipe"), reference=ref, **definition)
    else:
        m = mat(name, definition.pop("color"), definition.pop("roughness", .5), definition.pop("metallic", 0.))
    if graph is not None:
        from .nodegraph import make
        tree = m.node_tree
        bsdf = tree.nodes.get("Principled BSDF")
        group = tree.nodes.new("ShaderNodeGroup")
        group.node_tree = make(graph["spec"])
        for key, value in graph.get("inputs", {}).items():
            group.inputs[key].default_value = value
        if "position_input" in graph:
            coord = tree.nodes.get("Metric coordinates") or tree.nodes.new("ShaderNodeTexCoord")
            coord.name = "Metric coordinates"
            coord.object = ref
            tree.links.new(coord.outputs["Object"], group.inputs[graph["position_input"]])
        allowed = {"Base Color", "Roughness", "Metallic"}
        for target, output in graph.get("outputs", {}).items():
            if target not in allowed:
                raise ValueError("Unsupported bake graph output")
            tree.links.new(group.outputs[output], bsdf.inputs[target])
    if layers:
        from .material_layers import apply_layers
        apply_layers(m, layers, obj=obj)
    return m

def _bounds(objects):
    points = [o.matrix_world@Vector(c) for o in objects for c in o.bound_box]
    return [min(v[i] for v in points) for i in range(3)], [max(v[i] for v in points) for i in range(3)]

def _graphic(o, mat, row, source_root, factor):
    # Explicit axis-aligned planar artwork in part LOCAL coordinates.
    # The image can be an authored PNG; no text geometry or font fallback.
    d = row["graphic"]
    axis = d.get("axis", "z+")
    axes = {
        "z+":(0, 1, 2, 1),
        "z-":(0, 1, 2, -1),
        "y-":(0, 2, 1, -1),
        "y+":(0, 2, 1, 1),
        "x+":(1, 2, 0, 1),
        "x-":(1, 2, 0, -1)
    }
    u, v, n, sign = axes[axis]
    center = np.array(d["center"], float)*factor
    wh = np.array(d["size"], float)*factor
    if len(center) != 3 or wh.shape != (2,) or np.any(wh <= 0):
        raise ValueError("Invalid graphic footprint")
    path = (source_root/d["image"]).resolve()
    if not path.is_relative_to(source_root.resolve()):
        raise ValueError("Artwork must be relative to manifest")
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = "sRGB"
    im.pack()
    layer = o.data.uv_layers.new(name="Graphic")
    # Back/non-receiving faces use a zero-alpha border via CLIP extension.
    hit = 0
    for face in o.data.polygons:
        eligible = face.normal[n]*sign > .999 and all(abs(o.data.vertices[j].co[n]-center[n]) < 1e-6 for j in face.vertices)
        if eligible:
            hit += 1
        for li in face.loop_indices:
            co = o.data.vertices[o.data.loops[li].vertex_index].co
            layer.data[li].uv = ((co[u]-center[u])/wh[0]+.5, (co[v]-center[v])/wh[1]+.5) if eligible else (-2., -2.)
    if not hit:
        raise ValueError("Graphic has no explicit planar receiver")
    mix = add_surface_graphic(mat, im, "Graphic")
    mat.node_tree.nodes["Surface graphic"].extension = "CLIP"

def _shape(row, role, source_root):
    shape = row.get(role.lower()+"_shape", row["shape"])
    if shape["kind"] not in ("cad_mesh", "mesh_file"):
        return shape
    import hashlib
    path = (Path(source_root)/shape["file"]).resolve()
    if not path.is_relative_to(Path(source_root).resolve()):
        raise ValueError("CAD mesh path must be inside manifest folder")
    data = path.read_bytes()
    if "sha256" in shape and hashlib.sha256(data).hexdigest() != shape["sha256"]:
        raise ValueError("CAD mesh digest mismatch")
    mesh = json.loads(data)
    if mesh["schema"] != 1 or mesh["units"] != "m":
        raise ValueError("Invalid CAD mesh schema")
    return dict(kind="mesh_m", vertices=mesh["vertices"], faces=mesh["faces"])

def build(spec, source_root, *, overrides=None):
    """Build both independently authored LODs, with editable named group pivots."""
    resolved = resolve(spec, overrides)
    factor = .001 if resolved["units"] == "mm" else 1.
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    collections = {k:_collection(k) for k in ("HIGH", "LOW")}
    result = {}
    parents = {}
    for role, c in collections.items():
        ps = {}
        pending = list(resolved.get("groups", []))
        while pending:
            row = next(g for g in pending if g.get("parent") is None or g["parent"] in ps)
            pending.remove(row)
            o = bpy.data.objects.new(role+"."+row["id"], None)
            c.objects.link(o)
            o.empty_display_type = "PLAIN_AXES"
            o.empty_display_size = .03
            _place(o, row, ps, factor)
            ps[row["id"]] = o
        result[role] = {}
        parents[role] = ps
        for row in resolved["parts"]:
            o = primitives.build(role+"."+row["id"], _shape(row, role, source_root), factor=factor, high=role == "HIGH")
            _move(o, c)
            _place(o, row, ps, factor)
            definition = resolved["materials"][row["material"]]
            # Editable material coordinates follow local object coordinates.
            m = _mat(role+"."+row["id"], definition, obj=o)
            o.data.materials.append(m)
            if role == "HIGH" and row.get("graphic"):
                _graphic(o, m, row, Path(source_root), factor)
            o["agentmesh_part"] = row["id"]
            result[role][row["id"]] = o
    bpy.context.view_layer.update()
    # Optional editable tiled UVs, evaluated only after parent transforms.
    # Unique bake workflow still replaces receiver UVs as documented.
    metric_uv = []
    for row in resolved["parts"]:
        if "metric_uv" not in row:
            continue
        from .metric_uv import assign
        uv = dict(row["metric_uv"])
        uv["repeat_m"] = [float(x)*factor for x in uv.pop("repeat")]
        if "origin" in uv:
            uv["origin"] = [float(x)*factor for x in uv["origin"]]
        for role in ("HIGH", "LOW"):
            layer, report = assign(result[role][row["id"]], **uv)
            metric_uv.append(dict(part=row["id"], role=role, **report))
    low = list(result["LOW"].values())
    high = list(result["HIGH"].values())
    lo, hi = _bounds(low)
    hlo, hhi = _bounds(high)
    dims = [b-a for a, b in zip(lo, hi)]
    for axis, target in enumerate(resolved.get("expected_dimensions", [])):
        if target is not None and abs(dims[axis]-target*factor) > resolved.get("dimension_tolerance", .1)*factor:
            raise ValueError("Envelope dimension outside tolerance on axis "+str(axis))
    datums = {}
    for d in resolved.get("datums", []):
        if d["id"] in datums:
            raise ValueError("Duplicate datum")
        ob = result["LOW"].get(d["object"], parents["LOW"].get(d["object"]))
        if ob is None:
            raise ValueError("Unknown datum object")
        datums[d["id"]] = list(ob.matrix_world@Vector([x*factor for x in d["point"]]))
    measurements = []
    for m in resolved.get("measurements", []):
        a, b = np.asarray(datums[m["from"]]), np.asarray(datums[m["to"]])
        actual = float(np.linalg.norm(b-a)) if "axis" not in m else abs(float((b-a)[int(m["axis"])]))
        expected = float(m["value"])*factor
        tolerance = float(m["tolerance"])*factor
        if tolerance < 0 or not math.isfinite(tolerance+expected):
            raise ValueError("Invalid measurement")
        if abs(actual-expected) > tolerance:
            raise ValueError("Datum measurement outside tolerance: "+m["id"])
        measurements.append(dict(
            id=m["id"],
            actual_m=actual,
            expected_m=expected,
            tolerance_m=tolerance,
            evidence=m.get("evidence", "design")
        ))
    receipt = dict(id=resolved["id"], units=resolved["units"], resolved_parameters=resolved["resolved_parameters"],
        parts=[dict(id=r["id"], parent=r.get("parent"), position=r["position"], rotation_deg=r["rotation_deg"],
             high=diagnostics(result["HIGH"][r["id"]]), low=diagnostics(result["LOW"][r["id"]])) for r in resolved["parts"]],
        bounds_m=[lo, hi], dimensions_m=dims, donor_bounds_m=[hlo, hhi],
        metric_uv=metric_uv, reference=resolved.get("reference", {}), datums_m=datums, measurements=measurements, dimensions_gate=True)
    for row in receipt["parts"]:
        for role in ("high", "low"):
            d = row[role]
            if d["nonmanifold_edges"] or d["degenerate_faces"] or d["volume_m3"] <= 0:
                raise ValueError("Invalid part "+row["id"])
    return resolved, result, collections, receipt

def model_only(spec, source_root, out, *, overrides=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Expected empty model output directory")
    resolved, parts, collections, receipt = build(spec, source_root, overrides=overrides)
    collections["HIGH"].hide_render = True
    collections["HIGH"].hide_viewport = True
    (out/"manifest.resolved.json").write_text(json.dumps(resolved, indent=2, allow_nan=False))
    receipt["status"] = "editable_construction_pass"
    receipt["bake_qualified"] = False
    (out/"construction.json").write_text(json.dumps(receipt, indent=2, allow_nan=False))
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"editable.blend"))
    return receipt

def _copy_world(o, offset, group, *, donor=False):
    cp = o.copy()
    cp.data = o.data.copy()
    bpy.context.scene.collection.objects.link(cp)
    cp.parent = None
    cp.matrix_world = Matrix.Translation(Vector(offset))@o.matrix_world
    cp.name = ("Donor." if donor else "Receiver.")+o["agentmesh_part"]
    # Stable per-part reference for metric procedural materials before join.
    if donor:
        ref = bpy.data.objects.new("Mapping."+o["agentmesh_part"], None)
        bpy.context.scene.collection.objects.link(ref)
        ref.matrix_world = cp.matrix_world.copy()
        for i, m in enumerate(cp.data.materials):
            m = m.copy()
            cp.data.materials[i] = m
            node = m.node_tree.nodes.get("Metric coordinates")
            if node:
                node.object = ref
    for vg in list(cp.vertex_groups):
        cp.vertex_groups.remove(vg)
    vg = cp.vertex_groups.new(name=group)
    vg.add(list(range(len(cp.data.vertices))), 1, "REPLACE")
    select(cp)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return cp

def _join(objects, name):
    select(objects[0], objects[1:])
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    triangulate(o)
    return o

def _unwrap(o, name, margin):
    layer = o.data.uv_layers.new(name=name)
    o.data.uv_layers.active = layer
    select(o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")
    return layer

def prepare(spec, source_root, out, overrides=None, *, construct_only=False):
    out = Path(out)
    resolved, parts, collections, receipt = build(spec, source_root, overrides=overrides)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Expected empty output directory")
    (out/"manifest.resolved.json").write_text(json.dumps(resolved, indent=2, allow_nan=False))
    collections["HIGH"].hide_render = True
    collections["HIGH"].hide_viewport = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"editable.blend"))
    collections["HIGH"].hide_viewport = False
    settings = resolved.get("bake", {})
    size = int(settings.get("size", 512))
    extrusion = float(settings.get("extrusion_m", .002))
    ray = float(settings.get("ray_m", .006))
    use_cage = settings.get("use_cage", False)
    if type(use_cage) is not bool:
        raise ValueError("bake.use_cage must be boolean")
    if extrusion < 0 or ray <= 0 or not math.isfinite(extrusion+ray):
        raise ValueError("Invalid projection settings")
    # Explode whole paired parts, preserving local physical material coordinates.
    # Separation is based on entire assembly AABB, not a magic unit distance.
    spacing = max(receipt["dimensions_m"]+[(b-a) for a, b in zip(*receipt["donor_bounds_m"])])+4*(ray+extrusion)
    lows = []
    highs = []
    translations = {}
    for i, row in enumerate(resolved["parts"]):
        group = f"PART_{i}"
        offset = (i*spacing, 0., 0.)
        translations[group] = [-x for x in offset]
        lows.append(_copy_world(parts["LOW"][row["id"]], offset, group))
        highs.append(_copy_world(parts["HIGH"][row["id"]], offset, group, donor=True))
    for c in collections.values():
        c.hide_viewport = True
        c.hide_render = True
    low = _join(lows, "LP")
    high = _join(highs, "HP")
    # One runtime opaque atlas. Authored replaceable materials can use separate
    # assembly jobs; never silently flatten glass or animated parts.
    for u in list(low.data.uv_layers):
        low.data.uv_layers.remove(u)
    low.data.materials.clear()
    low.data.materials.append(mat("Runtime atlas", (.5, .5, .5)))
    for p in low.data.polygons:
        p.material_index = 0
    _unwrap(low, "UV0", float(settings.get("uv_margin", .025)))
    _unwrap(low, "UV1", .018)
    low.data.uv_layers.active = low.data.uv_layers["UV0"]
    low.data.uv_layers["UV0"].active_render = True
    offsets = part_offsets(low, translations)
    receipt.update(runtime=diagnostics(low), donor=diagnostics(high), translations=translations,
                   bake_settings=dict(size=size, extrusion_m=extrusion, ray_m=ray, use_cage=use_cage))
    (out/"construction.json").write_text(json.dumps(receipt, indent=2, allow_nan=False))
    # Save an explicit pre-bake source to permit host UV improvements.
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"prebake.blend"))
    a = mesh_charts(low, "UV0")
    np.savez_compressed(out/"prebake_geometry.npz", uv=a[0], chart=a[1], vertices=a[2], positions=a[3])
    if not construct_only:
        bake(out)
    return receipt

def bake(out, *, candidate=None):
    out = Path(out)
    low = bpy.data.objects["LP"]
    high = bpy.data.objects["HP"]
    receipt = json.loads((out/"construction.json").read_text())
    if candidate is not None:
        from .uv_apply import apply_prebake
        result = apply_prebake(low, candidate, pre_bake=True)
        (out/"packing-applied.json").write_text(json.dumps(result, indent=2))
    settings = receipt["bake_settings"]
    offsets = part_offsets(low, receipt["translations"])
    spec = json.loads((out/"manifest.resolved.json").read_text())
    config = spec.get("bake", {}).get("occlusion")
    ao = None
    if config is not None:
        if not isinstance(config, dict) or set(config)-{"groups", "distance_m", "samples"}:
            raise ValueError("bake.occlusion requires groups, distance_m, samples")
        names = [p["id"] for p in spec["parts"]]
        ao = dict(names=names, translations=receipt["translations"],
                groups=config.get("groups", [names]), distance_m=config["distance_m"],
                samples=config.get("samples", 64))
    stage(low, high, out/"raw", size=settings["size"], extrusion=settings["extrusion_m"], ray=settings["ray_m"], assembly_offsets=offsets, occlusion=ao,
          use_cage=settings.get("use_cage", False), align_raster=candidate is None)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"stage.blend"))

def finalize(out):
    out = Path(out)
    low = bpy.data.objects["LP"]
    high = bpy.data.objects["HP"]
    stage_receipt = json.loads((out/"raw/stage.json").read_text())
    if attachment_digest(low) != stage_receipt["attachment_sha256"]:
        raise ValueError("Receiver attachment state changed")
    attach(low, out/"raw", out/"finished")
    with np.load(out/"raw/geometry.npz", allow_pickle=False) as g:
        offsets = g["assembly_offsets"]
    if len(offsets) != len(low.data.vertices):
        raise ValueError("Assembly offset mismatch")
    def attributes(mesh):
        mesh.calc_tangents(uvmap="UV0")
        n = np.array([tuple(x.vector) for x in mesh.corner_normals])
        t = np.array([tuple(x.tangent) for x in mesh.loops])
        sign = np.array([x.bitangent_sign for x in mesh.loops])
        return n, t, sign
    n, t, sign = attributes(low.data)
    uv0 = uv_triangles(low, "UV0")
    uv1 = uv_triangles(low, "UV1")
    old = low.data.copy()
    low.data = old
    for v, d in zip(old.vertices, offsets):
        v.co += Vector(d)
    old.update()
    bpy.context.view_layer.update()
    n2, t2, sign2 = attributes(old)
    normal_delta = float(np.linalg.norm(n-n2, axis=1).max())
    tangent_delta = float(np.linalg.norm(t-t2, axis=1).max())
    if (
        not np.array_equal(sign, sign2)
        or max(normal_delta, tangent_delta) > .002
        or uv0 != uv_triangles(low, "UV0")
        or uv1 != uv_triangles(low, "UV1")
    ):
        raise ValueError("Reassembly changed UVs or tangent frame")
    receipt = json.loads((out/"construction.json").read_text())
    actual = np.array(_bounds([low]))
    expected = np.array(receipt["bounds_m"])
    bounds_error = float(np.max(abs(actual-expected)))
    if bounds_error > 1e-5:
        raise ValueError("Reassembled bounds changed")
    (out/"reassembly.json").write_text(json.dumps(dict(max_bound_error_m=bounds_error, max_corner_normal_delta=normal_delta,
        max_tangent_delta=tangent_delta, uv0_uv1_exact=True, tangent_signs_exact=True), indent=2))
    high.hide_render = True
    high.hide_set(True)
    for image in bpy.data.images:
        if image.source == "FILE" and not image.packed_file and image.has_data:
            image.pack()
    # Export only the assembled receiver, retaining original pivot at origin.
    (out/"export-metrics.json").write_text(json.dumps(dict(uv1=uv_triangles(low, "UV1"), uv0=uv_triangles(low, "UV0"),
        bounds_m=_bounds([low]), runtime=diagnostics(low)), indent=2))
    export_glb([low], out/"runtime.glb")
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"runtime.blend"))
    return diagnostics(low)
