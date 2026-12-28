import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np,trimesh
from PIL import Image,ImageDraw
from agentmesh.photo_review import seed_camera,visible_edges,match
from agentmesh.multiview import project
def fixture():
    a=trimesh.creation.box(extents=[.12,.08,.055])
    b=trimesh.creation.box(extents=[.032,.035,.023],transform=trimesh.transformations.translation_matrix([-.027,0,.039]))
    m=trimesh.util.concatenate([a,b]);return m.vertices,m.faces
def run():
    p,f=fixture()
    true=seed_camera(p,[640,480],azimuth_deg=28,elevation_deg=20,focal_px=730)
    pts,ids,_=visible_edges(p,f,true,spacing_px=.5,max_samples=6000)
    uv=project(true,pts)
    im=Image.new("RGB",(640,480),(40,44,47));d=ImageDraw.Draw(im)
    for i in np.unique(ids):
        d.line([tuple(q) for q in uv[ids==i]],fill=(210,214,220),width=2)
    initial=seed_camera(p,[640,480],azimuth_deg=25,elevation_deg=17,focal_px=730,fill=.68)
    cam,r,diag=match(p,f,np.asarray(im),initial)
    assert r["accepted_candidate"] and r["refined_holdout"]["truncated_rms_px"]<1
    assert r["refined_holdout"]["truncated_rms_px"]<r["initial_holdout"]["truncated_rms_px"]*.3
    negative=False
    try:match(p,f,np.zeros((480,640,3),np.uint8),initial)
    except ValueError:negative=True
    assert negative
    return dict(**r,blank_image_rejected=True)
if __name__=="__main__":print(json.dumps(run(),indent=2))
