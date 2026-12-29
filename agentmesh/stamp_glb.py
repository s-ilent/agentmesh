"""Surface-space stamps on one explicitly selected opaque GLB material.

Static untransformed mesh, indexed triangles, unique target UV0 atlas.
Other primitives remain unchanged and conservatively block projection,
including transparent geometry. Only target image buffer views are replaced.
"""
import copy, io, json, struct, hashlib
from pathlib import Path
import numpy as np
from PIL import Image
from .surface_stamps import apply_stamps


def _pick(items, index):
    if type(index) is not int or not 0 <= index < len(items):
        raise ValueError("Invalid GLB index")
    return items[index]


def _decode(raw, material_index):
    if len(raw) < 28 or struct.unpack_from("<4sII", raw) != (b"glTF", 2, len(raw)):
        raise ValueError("Expected GLB 2")
    n, kind = struct.unpack_from("<I4s", raw, 12)
    if kind != b"JSON" or 28+n > len(raw):
        raise ValueError("Invalid GLB JSON chunk")
    m, kind = struct.unpack_from("<I4s", raw, 20+n)
    if kind != b"BIN\0" or 28+n+m != len(raw):
        raise ValueError("Unexpected GLB chunks")
    doc = json.loads(raw[20:20+n])
    buf = raw[28+n:]
    nodes, meshes = doc.get("nodes", []), doc.get("meshes", [])
    materials = doc.get("materials", [])
    if (len(nodes) != 1 or len(meshes) != 1 or nodes[0].get("mesh") != 0
        or set(nodes[0])-{"mesh", "name", "extras"} or len(doc.get("buffers", [])) != 1
        or "uri" in doc["buffers"][0] or doc.get("animations") or doc.get("skins")
        or doc.get("extensionsRequired") or "weights" in meshes[0]):
        raise ValueError("Expected one untransformed static mesh")
    if not materials:
        raise ValueError("Expected explicit materials")
    if material_index is None:
        if len(materials) != 1:
            raise ValueError("Multiple materials: specify material_index explicitly")
        material_index = 0
    mat = _pick(materials, material_index)
    views = doc["bufferViews"]
    limit = doc["buffers"][0]["byteLength"]
    if type(limit) is not int or not 0 <= limit <= len(buf) <= limit+3:
        raise ValueError("Invalid GLB buffer length")

    def view(j):
        v = _pick(views, j)
        o, length = v.get("byteOffset", 0), v["byteLength"]
        if (v.get("buffer") != 0 or type(o) is not int or type(length) is not int
            or not 0 <= o <= o+length <= limit or v.get("extensions")):
            raise ValueError("Invalid or unsupported buffer view")
        return memoryview(buf)[o:o+length]

    # Validate all views before repacking, including untouched materials.
    for j in range(len(views)):
        view(j)

    def accessor(j):
        a = _pick(doc["accessors"], j)
        if "sparse" in a or a.get("normalized") or a.get("extensions"):
            raise ValueError("Unsupported accessor")
        widths = {"SCALAR":1, "VEC2":2, "VEC3":3, "VEC4":4}
        types = {5126:"<f4", 5123:"<u2", 5125:"<u4", 5121:"u1"}
        if a["type"] not in widths or a["componentType"] not in types:
            raise ValueError("Unsupported accessor type")
        width, dt = widths[a["type"]], np.dtype(types[a["componentType"]])
        v, data = _pick(views, a["bufferView"]), view(a["bufferView"])
        row = width*dt.itemsize
        stride, offset, count = v.get("byteStride", row), a.get("byteOffset", 0), a["count"]
        if (any(type(x) is not int for x in (stride, offset, count)) or count <= 0
            or stride < row or stride % dt.itemsize or offset < 0 or offset % dt.itemsize
            or offset+(count-1)*stride+row > len(data)):
            raise ValueError("Accessor exceeds buffer view")
        return np.ndarray((count,width), dtype=dt, buffer=data, offset=offset,
                          strides=(stride,dt.itemsize)).copy()

    required = {"POSITION","NORMAL","TANGENT","TEXCOORD_0","TEXCOORD_1"}
    pieces, face_pieces, blockers, ranges = [], [], [], []
    offset = first = 0
    for j, prim in enumerate(meshes[0]["primitives"]):
        if prim.get("mode",4) != 4 or "targets" in prim or prim.get("extensions"):
            raise ValueError("Expected static triangle primitives")
        owner = prim.get("material")
        _pick(materials, owner)
        attrs = prim["attributes"]
        pos = accessor(attrs["POSITION"])
        if pos.shape[1] != 3 or pos.dtype.kind != "f" or not np.isfinite(pos).all():
            raise ValueError("Invalid primitive positions")
        ix = accessor(prim["indices"])
        if ix.shape[1] != 1 or ix.dtype.kind != "u" or ix.size % 3 or np.any(ix >= len(pos)):
            raise ValueError("Invalid primitive indices")
        ix = ix.astype(np.int64).reshape(-1,3)
        if owner != material_index:
            blockers.append(pos[ix])
            continue
        if not required <= set(attrs):
            raise ValueError("Required target attributes missing")
        a = {k: accessor(v) for k,v in attrs.items()}
        if any(len(v) != len(pos) for v in a.values()) or (pieces and set(a) != set(pieces[0])):
            raise ValueError("Target primitives require matching attribute layouts")
        pieces.append(a)
        face_pieces.append(ix+offset)
        ranges.append(dict(primitive=j, first_face=first, face_count=len(ix)))
        first += len(ix)
        offset += len(pos)
    if not pieces:
        raise ValueError("Selected material has no primitives")
    attrs = {k:np.concatenate([a[k] for a in pieces]) for k in pieces[0]}
    faces = np.concatenate(face_pieces)
    extra = np.concatenate(blockers) if blockers else np.empty((0,3,3))

    pbr = mat["pbrMetallicRoughness"]
    tex = {"albedo":pbr["baseColorTexture"],"normal":mat["normalTexture"],
           "metallic_roughness":pbr["metallicRoughnessTexture"]}
    if (mat.get("alphaMode","OPAQUE") != "OPAQUE" or mat.get("extensions")
        or pbr.get("baseColorFactor",[1]*4) != [1]*4 or pbr.get("metallicFactor",1) != 1
        or pbr.get("roughnessFactor",1) != 1 or tex["normal"].get("scale",1) != 1):
        raise ValueError("Unsupported target material configuration")
    if "occlusionTexture" in mat:
        ao,mr = mat["occlusionTexture"],tex["metallic_roughness"]
        if (ao["index"] != mr["index"] or ao.get("texCoord",0) != mr.get("texCoord",0)
            or ao.get("extensions") != mr.get("extensions") or ao.get("strength",1) != 1
            or set(ao)-{"index","texCoord","extensions","strength"}):
            raise ValueError("AO must share the ORM texture and UV binding at unit strength")
    if "emissiveTexture" in mat:
        if mat.get("emissiveFactor",[0,0,0]) != [1,1,1]:
            raise ValueError("Expected unit emissive factor")
        tex["emissive"] = mat["emissiveTexture"]

    # Only standard material extensions with known texture-reference syntax.
    known = {"KHR_materials_ior","KHR_materials_transmission","KHR_materials_volume",
             "KHR_materials_specular","KHR_materials_clearcoat","KHR_materials_unlit",
             "KHR_materials_emissive_strength","KHR_texture_transform"}
    def references(value):
        if isinstance(value, dict):
            if set(value.get("extensions",{}))-known:
                raise ValueError("Unsupported GLB extension")
            for k,v in value.items():
                if k.endswith("Texture") and isinstance(v,dict) and "index" in v:
                    yield v["index"]
                yield from references(v)
        elif isinstance(value,list):
            for v in value:
                yield from references(v)
    list(references(doc))

    if any("uri" in image or "bufferView" not in image for image in doc["images"]):
        raise ValueError("Expected embedded images throughout GLB")
    images, maps, target_image_ids = {}, {}, set()
    target_tex = {t["index"] for t in tex.values()}
    for key,t in tex.items():
        if t.get("texCoord",0) != 0 or t.get("extensions"):
            raise ValueError("Expected UV0 without texture transforms")
        texture = _pick(doc["textures"], t["index"])
        img_id = texture["source"]
        img = _pick(doc["images"], img_id)
        if img.get("mimeType") != "image/png" or "uri" in img:
            raise ValueError("Expected embedded PNG")
        j = img["bufferView"]
        images[key] = j
        target_image_ids.add(img_id)
        with Image.open(io.BytesIO(view(j))) as im:
            if im.format != "PNG" or im.mode not in ("RGB","RGBA") or getattr(im,"n_frames",1) != 1:
                raise ValueError("Expected RGB(A) PNG")
            if im.mode == "RGBA" and np.any(np.asarray(im)[...,3] != 255):
                raise ValueError("Nonopaque target image")
            maps[key] = np.array(im.convert("RGB"))
    target_views = set(images.values())
    if len(target_views) != len(images) or target_views & {a.get("bufferView") for a in doc["accessors"]}:
        raise ValueError("Unexpected image view sharing")
    for j,t in enumerate(doc["textures"]):
        if j not in target_tex and t.get("source") in target_image_ids:
            raise ValueError("Target image shared by another texture")
    for j,m in enumerate(materials):
        if j != material_index and set(references(m)) & target_tex:
            raise ValueError("Target texture shared by another material")
    for j,img in enumerate(doc["images"]):
        if j not in target_image_ids and img.get("bufferView") in target_views:
            raise ValueError("Target image view shared by another image")
    for j in target_views:
        v = views[j]
        lo, hi = v.get("byteOffset",0), v.get("byteOffset",0)+v["byteLength"]
        for k,w in enumerate(views):
            if j == k:
                continue
            a,b = w.get("byteOffset",0),w.get("byteOffset",0)+w["byteLength"]
            if max(lo,a) < min(hi,b):
                raise ValueError("Target image overlaps another buffer view")
    return doc,buf,attrs,faces,images,maps,extra,material_index,ranges


def read(path, *, material_index=None):
    """Return existing six-tuple for selected material, with flattened face IDs."""
    return _decode(Path(path).read_bytes(), material_index)[:6]


def geometry_hash(doc,buf,images):
    h=hashlib.sha256()
    for j,v in enumerate(doc["bufferViews"]):
        if j in images.values():
            continue
        o=v.get("byteOffset",0);h.update(buf[o:o+v["byteLength"]])
    return h.hexdigest()


def write(source,destination,stamps,*,material_index=None,**kwargs):
    src,dest=Path(source),Path(destination)
    if src.resolve()==dest.resolve() or dest.exists():
        raise ValueError("Use a new output path")
    source_bytes=src.read_bytes()
    doc,buf,a,i,images,maps,extra,selected,ranges=_decode(source_bytes,material_index)
    primitive_blockers=len(extra)
    supplied=kwargs.pop("blockers",None)
    if supplied is not None:
        extra=np.concatenate((extra,np.asarray(supplied,float)))
    out,report=apply_stamps(a["POSITION"],i,a["TEXCOORD_0"],a["NORMAL"],a["TANGENT"],maps,stamps,blockers=extra,**kwargs)
    if not np.array_equal(out["metallic_roughness"][...,0],maps["metallic_roughness"][...,0]):
        raise AssertionError("AO channel changed")
    new=copy.deepcopy(doc);bb=bytearray();rev={v:k for k,v in images.items()}
    for j,v in enumerate(new["bufferViews"]):
        o=v.get("byteOffset",0);piece=buf[o:o+v["byteLength"]]
        if j in rev:
            key=rev[j]
            if not np.array_equal(maps[key],out[key]):
                with Image.open(io.BytesIO(piece)) as original:
                    if original.info:
                        raise ValueError("Cannot rewrite PNG with ancillary metadata")
                    pixels=out[key]
                    if original.mode=="RGBA":
                        pixels=np.dstack((pixels,np.asarray(original)[...,3]))
                f=io.BytesIO();Image.fromarray(pixels).save(f,format="PNG");piece=f.getvalue()
        bb.extend(b"\0"*((-len(bb))%4));v["byteOffset"]=len(bb);v["byteLength"]=len(piece);bb.extend(piece)
    bb.extend(b"\0"*((-len(bb))%4));new["buffers"][0]["byteLength"]=len(bb)
    js=json.dumps(new,separators=(",",":")).encode();js+=b" "*((-len(js))%4)
    data=struct.pack("<4sII",b"glTF",2,28+len(js)+len(bb))+struct.pack("<I4s",len(js),b"JSON")+js+struct.pack("<I4s",len(bb),b"BIN\0")+bb
    before=geometry_hash(doc,buf,images);after=geometry_hash(new,bb,images)
    if before!=after:
        raise AssertionError("Non-target buffer bytes changed")
    d,b,aa,ii,im,mm,_,_,rr=_decode(data,selected)
    if (rr!=ranges or not np.array_equal(i,ii) or not all(np.array_equal(v,aa[k]) for k,v in a.items())
        or not all(np.array_equal(v,mm[k]) for k,v in out.items())):
        raise AssertionError("Re-import differs")
    with dest.open("xb") as f:
        f.write(data)
    report.update(triangles=len(i),geometry_sha256=before,geometry_byte_identical=True,
                  uv1_exact=True,embedded_maps_exact=True,ao_red_exact=True,
                  source_sha256=hashlib.sha256(source_bytes).hexdigest(),output_sha256=hashlib.sha256(data).hexdigest(),
                  material_index=selected,primitive_face_ranges=ranges,other_primitive_blocker_triangles=primitive_blockers,
                  external_blocker_triangles=len(extra)-primitive_blockers,
                  non_target_buffer_views_exact=True)
    return report
