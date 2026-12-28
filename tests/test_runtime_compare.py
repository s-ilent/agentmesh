"""Host-only GLB preservation controls, including storage-only repacking."""
import copy
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentmesh.runtime_compare import compare_runtime


def png(rgb):
    f = io.BytesIO()
    Image.fromarray(np.full((4, 4, 3), rgb, np.uint8)).save(f, format="PNG")
    return f.getvalue()


def fixture():
    # Interleaved POSITION and NORMAL, indexed single triangle.
    positions = [[0., 0., 0., 0., 0., 1.], [1., 0., 0., 0., 0., 1.], [0., 1., 0., 0., 0., 1.]]
    payloads = [np.asarray(positions, dtype="<f4").tobytes(),
                np.asarray([[0.,0.], [1.,0.], [0.,1.]], dtype="<f4").tobytes(),
                np.asarray([[.1,.1], [.8,.1], [.1,.8]], dtype="<f4").tobytes(),
                np.asarray([0,1,2], dtype="<u2").tobytes(),
                png((100,120,140)), png((128,128,255)), png((255,200,30))]
    accessors = [
        dict(bufferView=0, componentType=5126, count=3, type="VEC3"),
        dict(bufferView=0, byteOffset=12, componentType=5126, count=3, type="VEC3"),
        dict(bufferView=1, componentType=5126, count=3, type="VEC2"),
        dict(bufferView=2, componentType=5126, count=3, type="VEC2"),
        dict(bufferView=3, componentType=5123, count=3, type="SCALAR")]
    views = [{"buffer":0} for _ in payloads]
    views[0]["byteStride"] = 24
    doc = dict(asset={"version":"2.0"}, buffers=[{}], bufferViews=views,
        accessors=accessors, scenes=[{"nodes":[0]}], scene=0, nodes=[{"mesh":0}],
        meshes=[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1,"TEXCOORD_0":2,"TEXCOORD_1":3},
                                 "indices":4,"material":0}]}],
        images=[dict(name=n, mimeType="image/png", bufferView=4+i)
                for i,n in enumerate(("albedo","normal","orm"))],
        textures=[{"source":i} for i in range(3)],
        materials=[{"name":"panel","normalTexture":{"index":1},
            "pbrMetallicRoughness":{"baseColorTexture":{"index":0},"metallicRoughnessTexture":{"index":2}}}])
    return doc, payloads


def write(path, doc, payloads, gap=0):
    doc = copy.deepcopy(doc)
    data = bytearray()
    for view, payload in zip(doc["bufferViews"], payloads):
        data.extend(b"\0" * ((-len(data)) % 4 + gap))
        view.update(byteOffset=len(data), byteLength=len(payload))
        data.extend(payload)
    data.extend(b"\0" * (-len(data) % 4))
    doc["buffers"][0]["byteLength"] = len(data)
    js = json.dumps(doc).encode()
    js += b" " * (-len(js) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28+len(js)+len(data)) +
                     struct.pack("<I4s", len(js), b"JSON") + js +
                     struct.pack("<I4s", len(data), b"BIN\0") + data)


class RuntimeCompareTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.a = Path(self.temp.name)/"a.glb"
        self.b = Path(self.temp.name)/"b.glb"
        self.doc, self.payloads = fixture()
        write(self.a, self.doc, self.payloads)

    def compare(self, **kwargs):
        write(self.b, self.doc, self.payloads)
        return compare_runtime(self.a, self.b, **kwargs)

    def test_exact_and_storage_repack(self):
        write(self.b,self.doc,self.payloads,gap=8)
        self.assertNotEqual(self.a.read_bytes(),self.b.read_bytes())
        self.assertTrue(compare_runtime(self.a,self.b)["passed"])

    def test_reordered_images_and_textures(self):
        self.doc["images"].reverse()
        self.doc["textures"] = [{"source":2},{"source":1},{"source":0}]
        self.assertTrue(self.compare()["passed"])

    def test_position_normal_uv_and_index_changes(self):
        for slot, offset, key in [(0,0,"POSITION"),(0,12,"NORMAL"),(1,0,"TEXCOORD_0"),(2,0,"TEXCOORD_1"),(3,0,None)]:
            with self.subTest(key=key):
                self.doc,self.payloads=fixture()
                data=bytearray(self.payloads[slot]);data[offset]^=1
                self.payloads[slot]=bytes(data)
                result=self.compare()
                self.assertFalse(result["passed"])
                change=result["changed_primitives"][0]
                self.assertTrue(change["indices_changed"] if key is None else key in change["attributes"])

    def test_node_and_material_changes(self):
        self.doc["nodes"][0]["translation"]=[1,0,0]
        self.assertFalse(self.compare()["checks"]["scene"])
        self.doc,self.payloads=fixture()
        self.doc["materials"][0]["pbrMetallicRoughness"]["roughnessFactor"]=.6
        self.assertFalse(self.compare()["checks"]["materials"])

    def test_image_channel_exception(self):
        self.payloads[4]=png((200,120,140))
        self.assertFalse(self.compare()["passed"])
        self.assertTrue(self.compare(allow_images={"albedo":"R"})["passed"])
        self.assertFalse(self.compare(allow_images={"albedo":"G"})["passed"])

    def test_ao_allowance(self):
        self.doc["materials"][0]["occlusionTexture"]={"index":2}
        self.payloads[6]=png((100,200,30))
        self.assertFalse(self.compare()["passed"])
        self.assertTrue(self.compare(allow_ao=True)["passed"])
        self.payloads[6]=png((100,201,30))
        self.assertFalse(self.compare(allow_ao=True)["passed"])

    def test_bad_ao_uv_strength_and_binding(self):
        for binding in ({"index":2,"texCoord":1},{"index":2,"strength":.5},{"index":0}):
            with self.subTest(binding=binding):
                self.doc,self.payloads=fixture()
                self.doc["materials"][0]["occlusionTexture"]=binding
                self.assertFalse(self.compare(allow_ao=True)["passed"])

    def test_shared_non_orm_image(self):
        self.doc["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]={"index":2}
        write(self.a,self.doc,self.payloads)
        self.doc["materials"][0]["occlusionTexture"]={"index":2}
        self.payloads[6]=png((100,200,30))
        self.assertFalse(self.compare(allow_ao=True)["passed"])

    def test_sparse_and_skin_unsupported(self):
        for change in ("skin","sparse"):
            self.doc,self.payloads=fixture()
            if change=="skin": self.doc["skins"]=[{"joints":[0]}]
            else: self.doc["accessors"][0]["sparse"]={}
            with self.assertRaises(ValueError):
                self.compare()

    def test_invalid_accessor_bounds(self):
        self.doc["accessors"][0]["count"]=1000
        with self.assertRaises(ValueError):
            self.compare()

    def test_unapproved_image_name(self):
        with self.assertRaises(ValueError):
            self.compare(allow_images={"missing":"R"})


if __name__ == "__main__":
    unittest.main()
