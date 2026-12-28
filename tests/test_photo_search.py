import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np,trimesh
from PIL import Image,ImageDraw
from test_photo_review import fixture
from agentmesh.photo_review import seed_camera,visible_edges,search
from agentmesh.multiview import project
def image(p,f,azimuth):
    c=seed_camera(p,[640,480],azimuth_deg=azimuth,elevation_deg=25)
    pts,ids,_=visible_edges(p,f,c,spacing_px=.5,max_samples=6000);uv=project(c,pts)
    im=Image.new("RGB",(640,480),(40,44,47));d=ImageDraw.Draw(im)
    for i in np.unique(ids):d.line([tuple(q) for q in uv[ids==i]],fill=(210,214,220),width=2)
    return np.asarray(im)
def run():
    p,f=fixture();c,r,_=search(p,f,image(p,f,118),finalists=5)
    assert r["accepted_candidate"] and r["best_seed"]["azimuth_deg"]==120
    assert r["fresh_visibility"]["truncated_rms_px"]<1
    m=trimesh.creation.box(extents=[.12,.08,.055]);p,f=m.vertices,m.faces
    c,s,_=search(p,f,image(p,f,30),azimuths=[30,150,210,330],elevations=[25],finalists=4)
    assert s["ambiguous_view"] and not s["accepted_candidate"]
    return {"asymmetric":r,"symmetric":s}
if __name__=="__main__":print(json.dumps(run(),indent=2))
