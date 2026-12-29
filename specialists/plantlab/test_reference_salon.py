"""Regression tests for variable-count ring and native bead reconstruction."""
import tempfile,sys,unittest,os,json,struct
from pathlib import Path
import numpy as np
from programming import preset,run_native
from plant_mesh import load,export_glb
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'examples/authoring'))
from reference_salon import ring_grid,extract
from reference_organs import edge_groups

class Salon(unittest.TestCase):
    def test_ten_sided_ring_and_bead(self):
        a=np.linspace(0,2*np.pi,11)
        p=np.array([[r*np.cos(t),y,r*np.sin(t)] for y,r in [(0,.1),(1,.05)] for t in a])
        uv=np.array([[u,v] for v in [.2,.8] for u in np.linspace(.1,.3,11)])
        o=ring_grid(dict(position=p,uv=uv),np.arange(len(p)))
        self.assertEqual((o['rows'],o['cols']),(1,10))
        self.assertTrue(np.allclose(o['rings'][0][0],o['rings'][0][-1]))
        b=dict(kind='bead',rows=5,cols=10,centre=[2,1,3],radius=[.1,.15,.12],
               uv_min=[.1,.2],uv_max=[.4,.6],ripple=.04)
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/'native'
            spec=preset('treegen','Prayer Plant',42,height=1,spread=1,detail='closeup',resolution=128)
            info=run_native(ROOT/'examples/authoring/reconstruct_organs.mjs',spec,dest,{'organs':[o,b]})
            self.assertEqual(info['triangles'],120)
            part=load(dest)[1][0]
            self.assertTrue(np.allclose(part['position'][:22],np.array(o['rings']).reshape(-1,3),atol=1e-5))
            self.assertTrue(np.allclose(part['uv'][:22],np.array(o['uv_rings']).reshape(-1,2),atol=1e-6))
            q=part['position'][22:]
            self.assertAlmostEqual(q[:,1].min(),.85,places=5)
            self.assertAlmostEqual(q[:,1].max(),1.15,places=5)
            self.assertTrue(np.all(part['uv'][22:] >= [.1,.2]))
            self.assertTrue(np.all(part['uv'][22:] <= [.4,.6]))

    @unittest.skipUnless(os.environ.get("PLANT_SALON_REFERENCE"),
                         "Set PLANT_SALON_REFERENCE to the imported original salon")
    def test_preserve_authored_roses(self):
        source=load(os.environ["PLANT_SALON_REFERENCE"])[1][0]
        specimens=extract(source,True)
        self.assertEqual(sum(s['counts'].get('blooms',0) for s in specimens),70)
        self.assertEqual(sum(s['counts'].get('buds',0) for s in specimens),70)
        self.assertEqual(sum(len(s['flowers']['index']) for s in specimens if s['flowers'] is not None),40600)
        self.assertEqual(sum(o['kind']=='bead' for s in specimens for o in s['organs']),4)
        for sp in specimens:
            if sp['flowers'] is None:continue
            roses=dict(sp['flowers'],kind='flower')
            with tempfile.TemporaryDirectory() as d:
                path=Path(d)/'flowers.glb';export_glb([roses],path)
                raw=path.read_bytes();length=struct.unpack_from('<I',raw,12)[0]
                doc=json.loads(raw[20:20+length]);buf=raw[28+length:]
                prim=doc['meshes'][0]['primitives'][0]
                self.assertTrue(doc['materials'][0]['doubleSided'])
                for ai,arr in [(prim['attributes']['POSITION'],roses['position']),
                               (prim['attributes']['NORMAL'],roses['normal']),
                               (prim['attributes']['TEXCOORD_0'],roses['uv']),
                               (prim['indices'],roses['index'])]:
                    v=doc['bufferViews'][doc['accessors'][ai]['bufferView']]
                    self.assertEqual(buf[v['byteOffset']:v['byteOffset']+v['byteLength']],
                                     arr.astype('<u4' if ai==prim['indices'] else '<f4').tobytes())
