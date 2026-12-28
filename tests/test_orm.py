"""Host-only regression for packed geometric AO."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from agentmesh.orm import merge_packed_occlusion

class PackedAOTests(unittest.TestCase):
    def test_merge_and_gate(self):
        labels=np.zeros((16,16),np.int32);labels[4:12,4:12]=1
        hits=labels>0
        orm=np.full((16,16,3),255,np.uint8);orm[...,1]=137;orm[...,2]=63
        raw=np.zeros_like(orm);raw[hits]=[127,255,255]
        merged=merge_packed_occlusion(orm,raw,hits,labels,2)
        self.assertTrue(np.array_equal(orm[...,1:],merged[...,1:]))
        self.assertTrue(np.all(merged[...,0][hits]==127))
        bad=raw.copy();bad[5,5,1]=0
        with self.assertRaises(ValueError):
            merge_packed_occlusion(orm,bad,hits,labels,2)
        bad=raw.copy();bad[0,0,1]=255
        with self.assertRaises(ValueError):
            merge_packed_occlusion(orm,bad,hits,labels,2)

if __name__=="__main__":unittest.main()
