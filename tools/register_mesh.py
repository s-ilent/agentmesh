"""Rigidly align a metre mesh to a reference, without editing either input."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.registration import register,apply,landmark_pose
def read(path):
    m=json.loads(path.read_text())
    if m.get("schema")!=1 or m.get("units")!="m":raise ValueError("Expected metre triangle mesh")
    return m
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path);p.add_argument("target",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--max-distance-m",type=float,required=True);p.add_argument("--min-coverage",type=float,default=.98)
    p.add_argument("--samples",type=int,default=768);p.add_argument("--iterations",type=int,default=30)
    p.add_argument("--initial",type=Path,help="JSON rigid 4x4 source-to-target matrix")
    a=p.parse_args();s,t=read(a.source),read(a.target)
    m,r=register(s["vertices"],s["faces"],t["vertices"],t["faces"],max_distance_m=a.max_distance_m,
        min_coverage=a.min_coverage,samples=a.samples,iterations=a.iterations,initial=json.loads(a.initial.read_text()) if a.initial else None)
    a.out.mkdir(parents=True,exist_ok=False)
    mesh=dict(schema=1,units="m",vertices=apply(s["vertices"],m[:3,:3],m[:3,3]).tolist(),faces=s["faces"])
    (a.out/"aligned.json").write_text(json.dumps(mesh,separators=(",",":"),allow_nan=False))
    r["matrix"]=m.tolist()
    (a.out/"registration.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print(json.dumps(r,indent=2,allow_nan=False))
