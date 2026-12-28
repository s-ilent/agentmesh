import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from agentmesh.visual_compare import compare,overlay
def run():
    a=np.zeros((100,120),bool);a[20:80,30:90]=True;a[40:60,50:70]=False
    r,m=compare(a,a,limits={"min_iou":1,"max_boundary_p95_px":0})
    assert r["passes"] and r["iou"]==1
    b=np.roll(a,5,axis=1);r,m=compare(a,b,limits={"min_iou":.95,"max_boundary_p95_px":2})
    assert not r["passes"] and r["centroid_shift_px"]==5
    assert r["missing_pixels"]==r["extra_pixels"]==400
    c=a.copy();c[40:60,50:70]=True
    h,_=compare(a,c)
    assert h["extra_pixels"]==400 and h["largest_error_regions"][0]["bbox_xyxy"]==[50,40,70,60]
    v=np.ones_like(a);v[38:62,48:72]=False
    j,_=compare(a,c,valid=v,limits={"min_iou":1,"max_boundary_p95_px":0})
    assert j["passes"] and j["excluded_pixels"]==576
    im=overlay(m);assert im.shape==(100,120,3) and im.dtype==np.uint8
    negatives=[]
    for name,fn in [("empty",lambda:compare(a,np.zeros_like(a))),("wrong shape",lambda:compare(a,a[:20])),("bad limit",lambda:compare(a,a,limits={"min_iou":1.1}))]:
        try:fn()
        except ValueError as e:negatives.append(dict(test=name,reason=str(e)))
        else:raise AssertionError(name)
    return dict(shift=r,missing_aperture=h,excluded_occlusion=j,negative_controls=negatives)
if __name__=="__main__":print(json.dumps(run(),indent=2))
