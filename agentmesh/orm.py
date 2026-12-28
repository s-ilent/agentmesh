"""Host-side packed AO validation and channel-safe merging; no Blender imports."""
import json,struct,io
from pathlib import Path
import numpy as np
from PIL import Image

def merge_packed_occlusion(orm, raw, hits, labels, radius=8):
    """Return padded ORM array, preserve G/B exactly; raw G is the hit marker.
    All occupied centres must have measured hits (same strict atlas policy).
    """
    from .atlas import padding_map,apply_padding
    orm=np.asarray(orm);raw=np.asarray(raw);hits=np.asarray(hits);labels=np.asarray(labels)
    if orm.dtype!=np.uint8 or raw.dtype!=np.uint8 or orm.shape!=raw.shape or orm.ndim!=3 or orm.shape[2]!=3:
        raise ValueError("Expected same-sized RGB byte atlases")
    if hits.dtype!=np.bool_ or hits.shape!=orm.shape[:2] or labels.shape!=hits.shape:
        raise ValueError("Invalid coverage/labels")
    if not np.array_equal(raw[...,1]>127,hits):
        raise ValueError("AO hit mask differs from original coverage")
    m=padding_map(labels,hits,radius)
    result=orm.copy()
    result[...,0]=apply_padding({"ao":raw[...,0]},m,{"ao":255})["ao"]
    return result

def load_glb(path):
    data=Path(path).read_bytes()
    magic,version,length=struct.unpack_from("<4sII",data)
    if (magic,version,length)!=(b"glTF",2,len(data)):raise ValueError("Invalid GLB header")
    n,kind=struct.unpack_from("<I4s",data,12)
    if kind!=b"JSON":raise ValueError("Missing JSON chunk")
    doc=json.loads(data[20:20+n]);size,kind=struct.unpack_from("<I4s",data,20+n)
    if kind!=b"BIN\0" or 28+n+size!=len(data):raise ValueError("Invalid BIN chunk")
    return doc,data[28+n:]

def _material(doc,name):
    matches=[m for m in doc["materials"] if m.get("name")==name]
    if len(matches)!=1:raise ValueError("Expected exactly one material: "+name)
    return matches[0]

def _pixels(doc,data,info):
    image=doc["images"][doc["textures"][info["index"]]["source"]]
    view=doc["bufferViews"][image["bufferView"]]
    a=view.get("byteOffset",0);b=a+view["byteLength"]
    if view.get("buffer",0)!=0 or not 0<=a<b<=len(data):raise ValueError("Invalid image buffer")
    return np.asarray(Image.open(io.BytesIO(data[a:b])).convert("RGB"))

def audit_packed_ao(path,name,expected_orm=None,baseline=None,require_signal=False):
    """Check actual embedded image and shared texture/UV/transform binding."""
    doc,data=load_glb(path);m=_material(doc,name)
    mr=m["pbrMetallicRoughness"]["metallicRoughnessTexture"];ao=m.get("occlusionTexture")
    if (not ao or ao["index"]!=mr["index"] or ao.get("texCoord",0)!=mr.get("texCoord",0)
        or ao.get("extensions")!=mr.get("extensions")):
        raise ValueError("AO and metallic/roughness must share texture, UV and transform")
    rgb=_pixels(doc,data,ao)
    if expected_orm is not None and not np.array_equal(rgb,np.asarray(Image.open(expected_orm).convert("RGB"))):
        raise ValueError("Exported ORM pixels differ from atlas")
    if baseline is not None:
        d,b=load_glb(baseline);old=_material(d,name)["pbrMetallicRoughness"]["metallicRoughnessTexture"]
        if not np.array_equal(rgb[...,1:],_pixels(d,b,old)[...,1:]):
            raise ValueError("AO edit changed G/B")
    red=rgb[...,0]
    if require_signal and red.min()==red.max():raise ValueError("Expected nonuniform AO")
    return dict(material=name,texture=ao["index"],uv_set=ao.get("texCoord",0),
                size=[rgb.shape[1],rgb.shape[0]],embedded_images=len(doc["images"]),
                red_min=int(red.min()),red_max=int(red.max()),
                red_nonwhite_pixels=int((red!=255).sum()),
                exact_orm_pixels_checked=expected_orm is not None,
                baseline_gb_checked=baseline is not None)
