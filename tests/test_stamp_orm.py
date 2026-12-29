"""Packed-ORM stamp regression: independent scalar padding and real GLB adapter."""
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
sys.path.insert(0, str(ROOT / 'tests'))
from test_surface_stamps import quad
from agentmesh.surface_stamps import Stamp, apply_stamps, ink_rectangle
from agentmesh.stamp_glb import read, write


def fixture(path, *, bad_ao=False, rgba=False, metadata=False):
    p, i, uv, n, t, maps = quad()
    # Deliberately different protected bytes in the original gutter.
    maps['metallic_roughness'][...,0] = (np.arange(128, dtype=np.uint8)[None,:] + np.arange(64, dtype=np.uint8)[:,None])
    maps['metallic_roughness'][...,2] = np.arange(64, dtype=np.uint8)[:,None]
    maps['metallic_roughness'][...,1] = 64 + np.arange(64, dtype=np.uint8)[:,None]
    values = [p,n,t,uv,uv,i.reshape(-1)]
    widths = ['VEC3','VEC3','VEC4','VEC2','VEC2','SCALAR']
    payloads = [np.asarray(a, dtype='<u2' if k == 5 else '<f4').tobytes()
                for k,a in enumerate(values)]
    accessors = [dict(bufferView=k,componentType=5123 if k==5 else 5126,
                      count=len(a),type=widths[k]) for k,a in enumerate(values)]
    for name in ('albedo','normal','metallic_roughness'):
        pixels = maps[name]
        if rgba:
            pixels = np.dstack((pixels,np.full(pixels.shape[:2],255,np.uint8)))
        stream = io.BytesIO()
        Image.fromarray(pixels).save(stream,format='PNG',**({'dpi':(72,72)} if metadata else {}))
        payloads.append(stream.getvalue())
    views=[]; data=bytearray()
    for raw in payloads:
        data.extend(b'\0' * (-len(data)%4));views.append(dict(buffer=0,byteOffset=len(data),byteLength=len(raw)));data.extend(raw)
    data.extend(b'\0' * (-len(data)%4))
    doc=dict(asset={'version':'2.0'},buffers=[{'byteLength':len(data)}],bufferViews=views,accessors=accessors,
             scenes=[{'nodes':[0]}],scene=0,nodes=[{'mesh':0}],
             meshes=[{'primitives':[{'attributes':dict(zip(('POSITION','NORMAL','TANGENT','TEXCOORD_0','TEXCOORD_1'),range(5))), 'indices':5,'material':0}]}],
             images=[dict(name=name,mimeType='image/png',bufferView=6+k) for k,name in enumerate(('albedo','normal','metallic_roughness'))],
             textures=[{'source':k} for k in range(3)],materials=[{'normalTexture':{'index':1},
                 'pbrMetallicRoughness':{'baseColorTexture':{'index':0},'metallicRoughnessTexture':{'index':2}},
                 'occlusionTexture':{'index':0 if bad_ao else 2}}])
    js=json.dumps(doc).encode();js+=b' ' * (-len(js)%4)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(js)+len(data))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(data),b'BIN\0')+data)
    return maps


def stamp(**fields):
    return Stamp('edge rule',(.014,.0005,0),(1.,0.,0.),(0.,1.,0.),(.004,.00049),(0,1),
                 ink_rectangle(.008,.00098,[.01]*3,**fields))


class PackedStampTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.source=Path(tmp.name)/'before.glb';self.dest=Path(tmp.name)/'after.glb'

    def test_roughness_and_metallic_independent_gutters(self):
        p,i,uv,n,t,maps=quad()
        maps['metallic_roughness'][...,0]=(np.arange(128,dtype=np.uint8)[None,:]+np.arange(64,dtype=np.uint8)[:,None])
        maps['metallic_roughness'][...,2]=np.arange(64,dtype=np.uint8)[:,None]
        maps['metallic_roughness'][...,1]=64+np.arange(64,dtype=np.uint8)[:,None]
        for field,j in [('roughness',1),('metallic',2)]:
            with self.subTest(field=field):
                out,report=apply_stamps(p,i,uv,n,t,maps,[stamp(**{field:.8})],supersample=8,gutter=4)
                self.assertGreater(report['updated_gutter_by_map']['metallic_roughness'],0)
                self.assertTrue(np.any(out['metallic_roughness'][...,j]!=maps['metallic_roughness'][...,j]))
                for k in set(range(3))-{j}:
                    self.assertTrue(np.array_equal(out['metallic_roughness'][...,k],maps['metallic_roughness'][...,k]))
                self.assertTrue(np.array_equal(out['normal'],maps['normal']))

    def test_glb_shared_ao_and_rgba_preserved(self):
        for rgba in (False,True):
            with self.subTest(rgba=rgba):
                before=fixture(self.source,rgba=rgba)
                result=write(self.source,self.dest,[stamp(roughness=.8)],supersample=8,gutter=4)
                self.assertTrue(result['ao_red_exact'] and result['geometry_byte_identical'])
                old,_,_,_,_,_=read(self.source);new,data,_,_,_,maps=read(self.dest)
                self.assertEqual(old['materials'],new['materials'])
                self.assertTrue(np.array_equal(maps['metallic_roughness'][...,[0,2]],before['metallic_roughness'][...,[0,2]]))
                for image in new['images']:
                    view=new['bufferViews'][image['bufferView']];offset=view['byteOffset']
                    with Image.open(io.BytesIO(data[offset:offset+view['byteLength']])) as im:
                        self.assertEqual(im.mode,'RGBA' if rgba else 'RGB')
                        if rgba:self.assertTrue(np.all(np.asarray(im)[...,3]==255))
                self.dest.unlink()

    def test_nonshared_ao_rejected(self):
        fixture(self.source,bad_ao=True)
        with self.assertRaisesRegex(ValueError,'AO must share'):
            write(self.source,self.dest,[stamp(roughness=.8)])
        self.assertFalse(self.dest.exists())

    def test_metadata_not_silently_discarded(self):
        fixture(self.source,metadata=True)
        with self.assertRaisesRegex(ValueError,'ancillary metadata'):
            write(self.source,self.dest,[stamp(roughness=.8)])
        self.assertFalse(self.dest.exists())


if __name__=='__main__':unittest.main()
