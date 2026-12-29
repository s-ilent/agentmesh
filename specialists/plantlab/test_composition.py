import json, tempfile, unittest
from pathlib import Path
import numpy as np
import trimesh
from composition import compose, order, transform, rotation, isolate_organ
from plant import generate, envelope, bridge
from plant_mesh import load

class CompositionTests(unittest.TestCase):
 def test_dependency_order_and_rejection(self):
    self.assertEqual(order({'ivy':{'support':{'component':'wall'}},'wall':{}}),['wall','ivy'])
    with self.assertRaises(ValueError):order({'a':{'source':{'component':'b'}},'b':{'source':{'component':'a'}}})
    with self.assertRaises(ValueError):order({'a':{'source':{'component':'missing'}}})
 def test_treegen_native_leaf_on_eztree_skeleton(self):
    with tempfile.TemporaryDirectory() as t:
     d=Path(t)
     doc={'format':'plant-composition/1','components':{
       'leaves':{'source':{'component':'donor','kinds':['leaf'],'island':0,'anchor':0},'attach':{'component':'host','mode':'leaf_anchors','count':12,'size_mode':'native'}},
       'host':{'preset':{'engine':'eztree','species':'Bush 1','seed':42,'overrides':{'options':{'leaves':{'count':2}}}},'scale':.1,'include':['wood']},
       'donor':{'preset':{'engine':'treegen','species':'English Oak','seed':42},'lod':1,'emit':False}}}
     v=compose(doc,d,d/'scene')['inspection']
     self.assertEqual(v['components']['leaves']['attachment_count'],12)
     self.assertEqual(v['components']['leaves']['triangles'],24)
     self.assertGreater(v['components']['host']['anchor_counts']['leaf_anchors'],12)
     self.assertGreater(v['components']['donor']['anchor_counts']['leaf_anchors'],12)
     parts=load(d/'scene')[1];self.assertEqual(len(parts),2)
     donor=next(x for x in load(d/'scene/components/donor/native')[1] if x['kind']=='leaf')
     leaf=next(x for x in parts if x['kind']=='leaf')
     self.assertEqual(set(leaf['textures']),set(donor['textures']))
     for k in leaf['textures']:np.testing.assert_array_equal(leaf['textures'][k],donor['textures'][k])
     host=next(x for x in load(d/'scene/components/host/native')[1] if x['kind']=='wood')
     np.testing.assert_array_equal(host['position'],next(x for x in parts if x['kind']=='wood')['position'])
     glb=trimesh.load(d/'scene/plant.glb',force='scene',process=False)
     self.assertEqual(sum(len(m.faces) for m in glb.geometry.values()),v['triangles'])
 def test_surface_and_explicit_attachment(self):
    with tempfile.TemporaryDirectory() as t:
     d=Path(t);mesh=trimesh.creation.box([2,.2,2]);mesh.apply_translation([0,-.1,0]);mesh.export(d/'host.glb')
     doc={'format':'plant-composition/1','components':{
       'host':{'mesh':'host.glb','kind':'support'},
       'donor':{'preset':{'engine':'treegen','species':'Boston Fern','seed':42},'emit':False},
       'scatter':{'source':{'component':'donor'},'attach':{'component':'host','mode':'surface','count':3,'min_normal_y':.9,'align':'normal'}},
       'explicit':{'source':{'component':'donor'},'attach':{'component':'host','mode':'explicit','points':[{'position':[0,0,0]},{'position':[1,0,0]}]}}}}
     v=compose(doc,d,d/'scene')['inspection'];self.assertEqual(v['components']['scatter']['attachment_count'],3)
     a=json.loads((d/'scene/components/scatter/attachments.json').read_text())
     self.assertTrue(all(abs(x['position'][1])<1e-7 for x in a))
     self.assertEqual(v['components']['explicit']['attachment_count'],2)
 def test_support_chain(self):
    with tempfile.TemporaryDirectory() as t:
     d=Path(t);m=trimesh.creation.box([2,2,.2]);m.apply_translation([0,1,0]);m.export(d/'wall.glb')
     doc={'format':'plant-composition/1','components':{
       'vine':{'preset':{'engine':'vine','species':'Path-guided ivy','seed':42,'overrides':{
          'strokes':[[{'position':[-.6,.2,.1],'normal':[0,0,1]},{'position':[-.3,1.5,.1],'normal':[0,0,1]}]],
          'settings':{'extend':0,'branchDensity':2,'branchLength':.25}}},'support':{'component':'wall'}},
       'wall':{'mesh':'wall.glb','kind':'support'}}}
     r=compose(doc,d,d/'scene')['inspection'];self.assertEqual(r['order'],['wall','vine'])
     self.assertGreater(r['components']['vine']['triangles'],0)
     self.assertEqual(r['triangles'],sum(x['triangles'] for x in r['components'].values()))
     self.assertEqual(sum(x['kind']=='support' for x in r['parts']),1)
 def test_failure_cleanup(self):
    with tempfile.TemporaryDirectory() as t:
     d=Path(t)
     doc={'format':'plant-composition/1','components':{'missing':{'mesh':'no.glb'}}}
     with self.assertRaises(ValueError):compose(doc,d,d/'scene')
     self.assertFalse((d/'scene').exists())

if __name__=='__main__':unittest.main()
