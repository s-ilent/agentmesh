"""Recover a convex sharp parent using explicit planar support triangles."""
import sys,argparse,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.bevel_recovery import recover
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("spec",type=Path);p.add_argument("out",type=Path);a=p.parse_args()
    s=json.loads(a.spec.read_text())
    mesh,r=recover(s["vertices_m"],s["faces"],s["support_faces"],max_expansion_m=s.get("max_expansion_m",.01),tolerance_m=s.get("tolerance_m",1e-7))
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/"parent.json").write_text(json.dumps(mesh,separators=(",",":"),allow_nan=False))
    (a.out/"report.json").write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print(json.dumps(r,indent=2))
