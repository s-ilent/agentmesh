"""Strict preservation comparison of static, embedded-image GLB exports.

Not a glTF validator or geometric correspondence solver. Vertex, primitive
and node ordering must remain stable; storage offsets and texture ordering
may differ. Unsupported representations fail closed.
"""
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

from .orm import load_glb

_COMPONENTS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2",
               5125: "<u4", 5126: "<f4"}
_WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
_EXTENSIONS = {"KHR_texture_transform", "KHR_materials_ior",
               "KHR_materials_transmission", "KHR_materials_volume",
               "KHR_materials_specular", "KHR_materials_clearcoat",
               "KHR_materials_emissive_strength", "KHR_materials_unlit"}


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _key(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _pick(items, index, label):
    if type(index) is not int or not 0 <= index < len(items):
        raise ValueError("Invalid " + label + " index")
    return items[index]


def _view(doc, data, index):
    view = _pick(doc["bufferViews"], index, "bufferView")
    offset = view.get("byteOffset", 0)
    size = view["byteLength"]
    if view.get("buffer") != 0 or type(offset) is not int or type(size) is not int or not 0 <= offset <= offset + size <= doc["buffers"][0]["byteLength"] <= len(data):
        raise ValueError("Invalid embedded bufferView")
    return view, memoryview(data)[offset:offset + size]


def _accessor(doc, data, index):
    accessor = _pick(doc["accessors"], index, "accessor")
    if "sparse" in accessor or "bufferView" not in accessor:
        raise ValueError("Sparse or implicit accessors are unsupported")
    if accessor["componentType"] not in _COMPONENTS or accessor["type"] not in _WIDTHS:
        raise ValueError("Unsupported accessor component or shape")
    view, buf = _view(doc, data, accessor["bufferView"])
    dtype = np.dtype(_COMPONENTS[accessor["componentType"]])
    count, width = accessor["count"], _WIDTHS[accessor["type"]]
    row = dtype.itemsize * width
    stride, offset = view.get("byteStride", row), accessor.get("byteOffset", 0)
    if (type(count) is not int or count <= 0 or type(stride) is not int or
            stride < row or stride % dtype.itemsize or type(offset) is not int or
            offset < 0 or offset % dtype.itemsize or offset + (count - 1) * stride + row > len(buf)):
        raise ValueError("Accessor exceeds its bufferView or has invalid stride")
    values = np.ndarray((count, width), dtype=dtype, buffer=buf,
                        offset=offset, strides=(stride, dtype.itemsize))
    meta = {k: v for k, v in accessor.items() if k not in {"bufferView", "byteOffset"}}
    return {"metadata": meta, "sha256": _digest(values.tobytes(order="C"))}


def _snapshot(path):
    doc, data = load_glb(path)
    if len(doc.get("buffers", [])) != 1 or "uri" in doc["buffers"][0]:
        raise ValueError("Expected a single embedded GLB buffer")
    if doc.get("animations") or doc.get("skins"):
        raise ValueError("Animated or skinned assets are unsupported")
    def check_extensions(value):
        if isinstance(value, dict):
            if set(value.get("extensions", {})) - _EXTENSIONS:
                raise ValueError("Unsupported glTF extension")
            for child in value.values():
                check_extensions(child)
        elif isinstance(value, list):
            for child in value:
                check_extensions(child)
    if (set(doc.get("extensionsUsed", [])) | set(doc.get("extensionsRequired", []))) - _EXTENSIONS:
        raise ValueError("Unsupported glTF extension")
    check_extensions(doc)

    images = {}
    names = []
    for image in doc.get("images", []):
        name = image.get("name")
        if not isinstance(name, str) or not name or name in images:
            raise ValueError("Images require unique nonempty names")
        if "uri" in image or image.get("mimeType") not in ("image/png", "image/jpeg"):
            raise ValueError("Expected embedded PNG or JPEG images")
        _, data_view = _view(doc, data, image["bufferView"])
        raw = bytes(data_view)
        with Image.open(io.BytesIO(raw)) as im:
            if im.format != {"image/png": "PNG", "image/jpeg": "JPEG"}[image["mimeType"]] or getattr(im, "n_frames", 1) != 1:
                raise ValueError("Image type does not match declared MIME or is animated")
            pixels = np.array(im)
            mode = im.mode
            info = dict(im.info)
        images[name] = {"metadata": {k: v for k, v in image.items() if k != "bufferView"},
                        "encoded_sha256": _digest(raw), "mode": mode,
                        "info": info, "pixels": pixels}
        names.append(name)

    samplers = doc.get("samplers", [])
    textures = []
    for tex in doc.get("textures", []):
        descriptor = {k: v for k, v in tex.items() if k not in ("source", "sampler")}
        descriptor["source"] = _pick(names, tex["source"], "image")
        descriptor["sampler"] = _pick(samplers, tex["sampler"], "sampler") if "sampler" in tex else {}
        textures.append(descriptor)

    def binding(info):
        return {**info, "index": _pick(textures, info["index"], "texture")}

    def material(value):
        if isinstance(value, dict):
            result = {}
            for key, child in value.items():
                if key.endswith("Texture") and isinstance(child, dict) and "index" in child:
                    result[key] = binding(child)
                else:
                    result[key] = material(child)
            return result
        if isinstance(value, list):
            return [material(child) for child in value]
        return value

    accessors = [_accessor(doc, data, i) for i in range(len(doc.get("accessors", [])))]
    meshes = []
    for mesh in doc.get("meshes", []):
        if "weights" in mesh:
            raise ValueError("Morph targets are unsupported")
        prims = []
        for prim in mesh["primitives"]:
            if prim.get("mode", 4) != 4 or "targets" in prim:
                raise ValueError("Expected static triangle primitives")
            row = {k: v for k, v in prim.items() if k not in ("attributes", "indices")}
            row["attributes"] = {k: _pick(accessors, i, "attribute accessor") for k, i in prim["attributes"].items()}
            if "indices" in prim:
                row["indices"] = _pick(accessors, prim["indices"], "index accessor")
            prims.append(row)
        meshes.append({**mesh, "primitives": prims})
    remaining = {k: v for k, v in doc.items() if k not in
                 ("asset", "buffers", "bufferViews", "accessors", "meshes",
                  "materials", "textures", "images", "samplers")}
    ao_shared_index = []
    for m in doc.get("materials", []):
        mr = m.get("pbrMetallicRoughness", {}).get("metallicRoughnessTexture")
        ao = m.get("occlusionTexture")
        ao_shared_index.append(bool(ao and mr and ao["index"] == mr["index"]))
    return {"meshes": meshes, "accessors": sorted(map(_key, accessors)),
            "scene": remaining, "asset": {k:v for k,v in doc["asset"].items() if k != "generator"},
            "materials": [material(m) for m in doc.get("materials", [])],
            "textures": sorted(map(_key, textures)), "samplers": sorted(map(_key, samplers)),
            "images": images, "ao_shared_index": ao_shared_index}


def _image_diff(a, b):
    x, y = a["pixels"], b["pixels"]
    equal_metadata = a["metadata"] == b["metadata"] and a["mode"] == b["mode"] and a["info"] == b["info"] and x.shape == y.shape and x.dtype == y.dtype
    diff = {"encoded_equal": a["encoded_sha256"] == b["encoded_sha256"],
            "metadata_equal": equal_metadata, "before_shape": list(x.shape),
            "after_shape": list(y.shape), "changed_channels": None}
    if equal_metadata and a["mode"] in ("RGB", "RGBA") and x.dtype == np.uint8:
        diff["changed_channels"] = {k: int(np.count_nonzero(x[..., i] != y[..., i]))
                                    for i, k in enumerate(a["mode"])}
    diff["pixels_equal"] = x.dtype == y.dtype and np.array_equal(x, y)
    return diff


def _read_mask(path, shape):
    """Explicit top-left binary permission mask; never infer from a diff."""
    raw = Path(path).read_bytes()
    with Image.open(io.BytesIO(raw)) as im:
        if im.format != "PNG" or im.mode not in ("1", "L") or getattr(im, "n_frames", 1) != 1:
            raise ValueError("Expected a single-frame binary grayscale PNG mask")
        if im.size != (shape[1], shape[0]):
            raise ValueError("Permission mask dimensions differ from image")
        values = np.asarray(im.convert("L"))
    if np.any((values != 0) & (values != 255)):
        raise ValueError("Permission mask must contain only black and white")
    mask = values == 255
    if not mask.any():
        raise ValueError("Permission mask is empty")
    return mask, {"sha256": _digest(raw), "size": [shape[1], shape[0]],
                  "allowed_pixels": int(mask.sum())}


def _change_bounds(changed):
    ys, xs = np.where(changed)
    if not len(xs):
        return None
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def compare_runtime(before, after, *, allow_images=None, allow_ao=False, image_masks=None):
    """Compare finished static GLBs, with optional explicit image-channel exceptions.

    Without exceptions all image bytes must match. Allowed image edits use
    exact image names and RGB(A) channel strings; metadata and every other
    channel remain unchanged. AO permits only a new/revised binding sharing
    the candidate ORM texture, UV set and transform, and its red-channel edit.
    image_masks maps image names to independent binary PNG permission masks.
    A mask restricts existing channel permissions; it never grants permission.
    """
    a, b = _snapshot(before), _snapshot(after)
    allowed = dict(allow_images or {})
    if any(not isinstance(v, str) or not v or set(v) - set("RGBA") for v in allowed.values()):
        raise ValueError("Allowed channels must be RGB or RGBA subsets")
    if set(allowed) - (set(a["images"]) & set(b["images"])):
        raise ValueError("Allowed image name does not exist in both exports")

    masks = dict(image_masks or {})
    if set(masks) - (set(a["images"]) & set(b["images"])):
        raise ValueError("Masked image name does not exist in both exports")
    issues = []
    checks = {}
    for key in ("scene", "asset", "accessors", "meshes", "textures", "samplers"):
        checks[key] = a[key] == b[key]
        if not checks[key]:
            issues.append(f"{key} differ")
    changed_primitives = []
    for i, (m, n) in enumerate(zip(a["meshes"], b["meshes"])):
        for j, (p, q) in enumerate(zip(m["primitives"], n["primitives"])):
            attrs = sorted(k for k in set(p["attributes"]) | set(q["attributes"])
                           if p["attributes"].get(k) != q["attributes"].get(k))
            if attrs or p.get("indices") != q.get("indices"):
                changed_primitives.append({"mesh": i, "primitive": j, "attributes": attrs,
                                           "indices_changed": p.get("indices") != q.get("indices")})
    ma, mb = a["materials"], b["materials"]
    ao_bindings = []
    if allow_ao:
        # An image shared with an albedo/normal/other material slot cannot
        # automatically be granted red-channel edits.
        def roles(value):
            if isinstance(value, dict):
                for k, v in value.items():
                    if k.endswith("Texture") and isinstance(v, dict) and "index" in v:
                        yield k, v["index"]["source"]
                    else:
                        yield from roles(v)
            elif isinstance(value, list):
                for v in value:
                    yield from roles(v)
        non_orm = {image for m in mb + ma for role, image in roles(m)
                   if role not in ("metallicRoughnessTexture", "occlusionTexture")}
        for i, (old, new) in enumerate(zip(ma, mb)):
            mr = new.get("pbrMetallicRoughness", {}).get("metallicRoughnessTexture")
            ao = new.get("occlusionTexture")
            if not ao:
                continue
            if (not mr or not b["ao_shared_index"][i] or ao["index"] != mr["index"]
                    or ao.get("texCoord", 0) != mr.get("texCoord", 0)
                    or ao.get("extensions") != mr.get("extensions")
                    or set(ao) - {"index", "texCoord", "extensions", "strength"}
                    or ao.get("strength", 1) != 1):
                issues.append(f"material {i}: AO must share ORM image/sampler/UV/transform at strength 1")
                continue
            name = mr["index"]["source"]
            if name in non_orm:
                issues.append(f"material {i}: ORM image {name!r} is also used for a non-ORM slot")
                continue
            allowed[name] = "".join(sorted(set(allowed.get(name, "") + "R")))
            old.pop("occlusionTexture", None)
            new.pop("occlusionTexture")
            ao_bindings.append({"material": i, "image": name})
    checks["materials"] = ma == mb and (allow_ao or a["ao_shared_index"] == b["ao_shared_index"])
    if not checks["materials"]:
        issues.append("material definitions or texture bindings differ")
    if set(a["images"]) != set(b["images"]):
        issues.append("image names/count differ")
    if set(masks) - set(allowed):
        raise ValueError("Permission mask requires an explicit image-channel or valid AO allowance")
    images = {}
    for name in sorted(set(a["images"]) & set(b["images"])):
        diff = _image_diff(a["images"][name], b["images"][name])
        channels = allowed.get(name, "")
        if channels and (a["images"][name]["mode"] not in ("RGB", "RGBA") or
                         set(channels) - set(a["images"][name]["mode"])):
            issues.append(f"image {name!r}: requested channels unavailable")
        permitted = diff["encoded_equal"] and diff["metadata_equal"]
        if channels and diff["metadata_equal"] and diff["changed_channels"] is not None:
            permitted = all(k in channels or count == 0 for k, count in diff["changed_channels"].items())
        if name in masks:
            x, y = a["images"][name]["pixels"], b["images"][name]["pixels"]
            mask, evidence = _read_mask(masks[name], x.shape)
            if diff["changed_channels"] is not None:
                changed = x != y
                outside = changed & ~mask[..., None]
                evidence["outside_changed_channels"] = {
                    k: int(np.count_nonzero(outside[..., i]))
                    for i, k in enumerate(a["images"][name]["mode"])}
                evidence["outside_changed_pixels"] = int(np.any(outside, axis=2).sum())
                evidence["changed_bounds_xyxy"] = _change_bounds(np.any(changed, axis=2))
                if evidence["outside_changed_pixels"]:
                    permitted = False
                    issues.append(f"image {name!r}: pixels changed outside permission mask")
            else:
                permitted = False
            diff["permission_mask"] = evidence
        diff["allowed_channels"] = channels
        diff["accepted"] = permitted
        images[name] = diff
        if not permitted:
            issues.append(f"image {name!r}: bytes or unapproved channels/metadata differ")
    return {"schema": 1, "scope": "ordered static embedded GLB preservation; not visual or runtime approval",
            "passed": not issues, "checks": checks, "changed_primitives": changed_primitives,
            "images": images, "ao_bindings": ao_bindings, "violations": issues,
            "before": str(Path(before)), "after": str(Path(after)),
            "before_sha256": _digest(Path(before).read_bytes()),
            "after_sha256": _digest(Path(after).read_bytes())}
