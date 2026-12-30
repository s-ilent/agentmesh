"""Blender-side staging/attachment for the host atlas finisher.
Explicit isolated donor/target pairs only; the caller owns geometry correspondence.
"""
from pathlib import Path
import json, hashlib
import numpy as np
import bpy
from .chartmesh import mesh_charts, mesh_digest, raster_charts, missing_edge_diagnostics
from .core import select, mat, export_glb
from .materials import bake_channel

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def attachment_digest(obj):
    me = obj.data
    arrays = [np.asarray(obj.matrix_world, dtype=np.float64),
            np.array([tuple(n.vector) for n in me.corner_normals], dtype=np.float32),
            np.array([p.material_index for p in me.polygons], dtype=np.int32)]
    for layer in me.uv_layers:
        a = np.empty(len(me.loops)*2, np.float32)
        layer.data.foreach_get("uv", a)
        arrays.extend([np.frombuffer(layer.name.encode("utf8"), dtype=np.uint8), a])
    return mesh_digest(arrays)


def _raw(low, high, kind, path, uv_name, size, extrusion, ray, *, use_cage=False):
    target = low.data.materials[0]
    tree = target.node_tree
    scene = bpy.context.scene
    prior = (scene.render.engine, scene.cycles.device, scene.cycles.samples,
           low.data.uv_layers.active_index, tree.nodes.active)
    image = bpy.data.images.new(Path(path).stem, width=size, height=size, alpha=True)
    image.colorspace_settings.name = "Non-Color"
    image.generated_color = (0, 0, 0, 0)
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    tree.nodes.active = node
    try:
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 4
        low.data.uv_layers.active = low.data.uv_layers[uv_name]
        select(low, [high] if high is not None else [])
        kw = dict(type=kind, use_selected_to_active=high is not None, use_cage=use_cage, cage_extrusion=extrusion,
                max_ray_distance=ray, margin=0, use_clear=True, uv_layer=uv_name)
        if kind == "NORMAL":
            kw["normal_space"] = "TANGENT"
        bpy.ops.object.bake(**kw)
        a = np.empty(size*size*4, np.float32)
        image.pixels.foreach_get(a)
        image.filepath_raw = str(path)
        image.file_format = "PNG"
        image.save()
        return a.reshape(size, size, 4)[::-1].copy()
    finally:
        tree.nodes.remove(node)
        tree.nodes.active = prior[4]
        low.data.uv_layers.active_index = prior[3]
        scene.cycles.samples = prior[2]
        scene.cycles.device = prior[1]
        scene.render.engine = prior[0]
        bpy.data.images.remove(image)

def _white_coverage(low, high, path, uv_name, size, extrusion, ray, use_cage):
    """Measure a projected hit mask, or the receiver raster without projection."""
    obj = high if high is not None else low
    original = list(obj.data.materials)
    white = bpy.data.materials.new("AgentMesh measured hit")
    white.use_nodes = True
    tree = white.node_tree
    tree.nodes.clear()
    emit = tree.nodes.new("ShaderNodeEmission")
    emit.inputs[0].default_value = (1, 1, 1, 1)
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(emit.outputs[0], output.inputs["Surface"])
    try:
        for i in range(len(original)):
            obj.data.materials[i] = white
        return _raw(low, high, "EMIT", path, uv_name, size, extrusion, ray,
                    use_cage=use_cage if high is not None else False)[..., 0] > .5
    finally:
        for i, m in enumerate(original):
            obj.data.materials[i] = m
        bpy.data.materials.remove(white)


def _align_raster(low, high, folder, uv_name, size, extrusion, ray, use_cage,
                  arrays, labels, valid):
    """Nudge only charts with independently confirmed raster-only misses.

    A direct white receiver bake distinguishes rasterization from a missed
    donor ray. Never waive a donor miss or fabricate a projected sample.
    Each candidate is re-rasterized and genuinely projected. The host
    continuous UV audit and zero-miss coverage gate still apply.
    """
    missing = (labels > 0)&~valid
    path = folder/"coverage.png"
    direct_path = folder/"receiver_raster.png"
    direct = _white_coverage(low, None, direct_path, uv_name, size, 0, ray, False)
    direct_path.unlink()
    real_missing = missing&direct
    report = dict(original_expected=int((labels > 0).sum()),
                original_missing=int(missing.sum()),
                receiver_raster_missing=int((missing&~direct).sum()),
                projected_missing_on_receiver=int(real_missing.sum()),
                attempts=0, offsets_px={})
    if real_missing.any():
        return arrays, labels, valid, report
    # Map original triangle-chart IDs to actual loop UVs. Move whole
    # charts only; no per-triangle distortions, topology or UV1 edits.
    layer = low.data.uv_layers[uv_name]
    original = np.empty(len(layer.data)*2, np.float32)
    layer.data.foreach_get("uv", original)
    original = original.reshape(-1, 2)
    loop_chart = np.zeros(len(layer.data), np.int32)
    for tri, chart in zip(low.data.loop_triangles, arrays[1]):
        loop_chart[list(tri.loops)] = chart
    if np.any(loop_chart == 0):
        raise ValueError("Unassigned receiver loop")
    pending = set(map(int, np.unique(labels[missing])))
    accepted = {}
    original_png = path.read_bytes()
    success = False
    def set_uv(values):
        layer.data.foreach_set("uv", values.ravel())
        low.data.update()
        bpy.context.view_layer.update()
    try:
        # Bounded deterministic subtexel translations. Never increase
        # projection distances or adjust the expected coverage threshold.
        for dx, dy in ((.125, .125), (-.125, .125), (.125, -.125), (-.125, -.125),
                      (.25, 0), (0, .25), (-.25, 0), (0, -.25), (.25, .25), (-.25, -.25)):
            shifts = {**accepted, **{k:(dx, dy) for k in pending}}
            candidate = original.copy()
            for k, delta in shifts.items():
                candidate[loop_chart == k] += np.asarray(delta, np.float32)/size
            if np.any((candidate < 0)|(candidate > 1)):
                continue
            set_uv(candidate)
            trial = mesh_charts(low, uv_name)
            try:
                trial_labels = raster_charts(trial[0], trial[1], size, size)
            except ValueError:
                continue
            trial_hits = _white_coverage(low, high, path, uv_name, size, extrusion, ray, use_cage)
            report["attempts"] += 1
            failed = set(map(int, np.unique(trial_labels[(trial_labels > 0)&~trial_hits])))
            if failed-pending:
                # A previously good chart must not acquire a miss.
                continue
            for k in pending-failed:
                accepted[k] = shifts[k]
            pending = failed
            if not pending:
                success = True
                report["offsets_px"] = {str(k):list(v) for k, v in sorted(accepted.items())}
                return trial, trial_labels, trial_hits, report
        return arrays, labels, valid, report
    finally:
        if not success:
            set_uv(original)
            path.write_bytes(original_png)


def stage(
    low,
    high,
    folder,
    *,
    uv_name="UV0",
    size=512,
    extrusion=.004,
    ray=.008,
    assembly_offsets=None,
    occlusion=None,
    use_cage=False,
    align_raster=False
):
    """Write raw zero-margin bakes and geometry-derived coverage evidence.
    Existing nonempty output directories are refused. Run host finish before export."""
    if (low == high or low.data == high.data or low.type != "MESH" or high.type != "MESH"
        or len(low.data.materials) != 1 or low.data.materials[0] is None
        or not low.data.materials[0].use_nodes or low.data.materials[0] in list(high.data.materials)
        or not high.data.materials or any(m is None for m in high.data.materials)):
        raise ValueError("Expected isolated donor and distinct single-material target")
    if size < 16 or size&(size-1):
        raise ValueError("Expected power-of-two atlas size")
    if not np.isfinite([extrusion, ray]).all() or extrusion < 0 or ray <= 0:
        raise ValueError("Invalid projection settings")
    if type(use_cage) is not bool or type(align_raster) is not bool:
        raise ValueError("Expected boolean bake options")
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise ValueError("Use a new empty stage directory")
    arrays = mesh_charts(low, uv_name)
    labels = raster_charts(arrays[0], arrays[1], size, size)
    valid = _white_coverage(low, high, folder/"coverage.png", uv_name, size, extrusion, ray, use_cage)
    alignment = None
    if align_raster and np.any((labels > 0)&~valid):
        arrays, labels, valid, alignment = _align_raster(
            low, high, folder, uv_name, size, extrusion, ray, use_cage, arrays, labels, valid)
        (folder/"raster_alignment.json").write_text(json.dumps(alignment, indent=2))
    extra = {}
    if assembly_offsets is not None:
        from .assembly import assembled_positions
        d = np.asarray(assembly_offsets, dtype=np.float64)
        assembled_positions(arrays[3], arrays[2], d)
        extra["assembly_offsets"] = d
    np.savez_compressed(folder/"geometry.npz", uv=arrays[0], chart=arrays[1],
                        vertices=arrays[2], positions=arrays[3], labels=labels, **extra)
    np.save(folder/"hits.npy", valid)
    missing = (labels > 0)&~valid
    preliminary = dict(expected=int((labels > 0).sum()), hits=int(((labels > 0)&valid).sum()),
                     missing=int(missing.sum()), missing_by_chart={str(int(k)):int((missing&(labels == k)).sum()) for k in np.unique(labels[missing])})
    (folder/"coverage.json").write_text(json.dumps(preliminary, indent=2))
    if missing.any():
        (folder/"missing_diagnostics.json").write_text(json.dumps(
            missing_edge_diagnostics(arrays[0], arrays[1], labels, valid),
            indent=2
        ))
        raise ValueError(f"Unprojected chart pixel centres: {preliminary}")
    for channel, name in [("Base Color", "albedo"), ("Roughness", "roughness"), ("Metallic", "metallic")]:
        img = bake_channel(
            low,
            high,
            channel,
            folder/(name+".png"),
            uv_name=uv_name,
            size=size,
            margin=0,
            extrusion=extrusion,
            ray=ray,
            use_cage=use_cage
        )
        if not img.users:
            bpy.data.images.remove(img)
    _raw(low, high, "NORMAL", folder/"normal.png", uv_name, size, extrusion, ray, use_cage=use_cage)
    ao_report = None
    if occlusion is not None:
        from .occlusion import bake_exploded_ao
        raw, ao_report = bake_exploded_ao(low, high, folder/"occlusion.png", size=size,
                    extrusion=extrusion, ray=ray, uv_name=uv_name, use_cage=use_cage, **occlusion)
        ao_hit = raw[..., 1] > .5
        lost = int((valid&~ao_hit).sum())
        gained = int((ao_hit&~valid).sum())
        if lost or gained:
            raise ValueError(f"AO projection changed: {lost} lost, {gained} gained")
        ao_report.update(previous_hits=int(valid.sum()), ao_hits=int(ao_hit.sum()), lost=lost, gained=gained)
    files = ["geometry.npz", "hits.npy", "coverage.json", "albedo.png", "roughness.png", "metallic.png", "normal.png"]
    if ao_report is not None:
        files.append("occlusion.png")
    meta = dict(schema=1, uv_name=uv_name, size=size, mesh_sha256=mesh_digest(arrays),
              files={n:sha(folder/n) for n in files}, coverage=preliminary, attachment_sha256=attachment_digest(low))
    if alignment is not None:
        meta["raster_alignment"] = alignment
    if use_cage:
        meta["use_cage"] = True
    if ao_report is not None:
        meta["occlusion"] = ao_report
    (folder/"stage.json").write_text(json.dumps(meta, indent=2))
    return meta

def attach(low, stage_folder, finished_folder, *, lightmap_uv="UV1"):
    """Attach host-certified textures only after checking stage and output hashes,
    UV topology, triangle vertex identities and local positions.
    For exploded bake fixtures attach before unexplode; no geometry mutation here."""
    stage_folder = Path(stage_folder)
    finished_folder = Path(finished_folder)
    meta = json.loads((stage_folder/"stage.json").read_text())
    manifest = json.loads((finished_folder/"finished.json").read_text())
    if manifest["stage_sha256"] != sha(stage_folder/"stage.json"):
        raise ValueError("Mismatched stage")
    if mesh_digest(mesh_charts(low, meta["uv_name"])) != meta["mesh_sha256"]:
        raise ValueError("Mesh changed after bake")
    names = (
        "albedo",
        "normal",
        "roughness",
        "metallic",
        "metallic_roughness"
    )+(("occlusion",) if "occlusion" in meta else ())
    if ("occlusion" in manifest) != ("occlusion" in meta):
        raise ValueError("AO stage/finish mismatch")
    if set(manifest["textures"]) != set(n+".png" for n in names):
        raise ValueError("Unexpected texture set")
    for n, d in manifest["textures"].items():
        if sha(finished_folder/n) != d:
            raise ValueError(f"Texture digest mismatch: {n}")
    if len(low.data.materials) != 1:
        raise ValueError("Expected one target slot")
    if lightmap_uv is not None and lightmap_uv not in low.data.uv_layers:
        raise ValueError("Missing lightmap UV")
    if len(low.data.uv_layers) != (2 if lightmap_uv is not None else 1) or low.data.uv_layers[0].name != meta["uv_name"]:
        raise ValueError("Expected exactly UV0 followed by optional lightmap UV")
    material = atlas_material(finished_folder, meta["uv_name"], occlusion="occlusion" in meta)
    low.data.materials[0] = material
    low.data.uv_layers.active = low.data.uv_layers[meta["uv_name"]]
    low.data.uv_layers[meta["uv_name"]].active_render = True
    return material


def atlas_material(finished_folder, uv_name, *, occlusion=False):
    """Build a new material with explicit atlas UV selection; no mesh mutation."""
    finished_folder = Path(finished_folder)
    material = mat("AgentMesh finished atlas", (.5, .5, .5))
    tree = material.node_tree
    bs = tree.nodes.get("Principled BSDF")
    uv = tree.nodes.new("ShaderNodeUVMap")
    uv.uv_map = uv_name
    for n in ("albedo", "normal", "metallic_roughness"):
        image = bpy.data.images.load(str((finished_folder/(n+".png")).resolve()), check_existing=False)
        image.colorspace_settings.name = "sRGB" if n == "albedo" else "Non-Color"
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        tree.links.new(uv.outputs["UV"], tex.inputs["Vector"])
        if n == "normal":
            norm = tree.nodes.new("ShaderNodeNormalMap")
            norm.uv_map = uv_name
            tree.links.new(tex.outputs["Color"], norm.inputs["Color"])
            tree.links.new(norm.outputs["Normal"], bs.inputs["Normal"])
        elif n == "metallic_roughness":
            sep = tree.nodes.new("ShaderNodeSeparateColor")
            sep.mode = "RGB"
            tree.links.new(tex.outputs["Color"], sep.inputs["Color"])
            tree.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
            tree.links.new(sep.outputs["Blue"], bs.inputs["Metallic"])
            if occlusion:
                from .occlusion import connect_packed_occlusion
                connect_packed_occlusion(tree, sep.outputs["Red"])
        else:
            tree.links.new(tex.outputs["Color"], bs.inputs["Base Color"])
    return material
