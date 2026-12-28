
# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from agentmesh.surface_tiles import generate
if __name__=="__main__":
    p=argparse.ArgumentParser(description="Generate closed surface-conforming relief tiles from an authored UV chart")
    p.add_argument("spec",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--recipe",help="Also generate an editable assembly manifest using this material recipe")
    p.add_argument("--combined",action="store_true",help="Use one combined mesh instead of individual parts in manifest")
    a=p.parse_args()
    s=json.loads(a.spec.read_text())
    tiles,r=generate(s["vertices_m"],s["faces"],s["uv"],**s.get("pattern",{}))
    a.out.mkdir(parents=True,exist_ok=False);r["pieces"]=[]
    vertices=[];faces=[]
    for i,t in enumerate(tiles):
        filename=f"tile-{i:04d}.json"
        (a.out/filename).write_text(json.dumps(t,separators=(",",":"),allow_nan=False))
        r["pieces"].append({"file":filename,"grid":t["grid"],"triangle_count":t["triangle_count"]})
        faces.extend([[v+len(vertices) for v in f] for f in t["faces"]]);vertices.extend(t["vertices"])
    (a.out/"combined.json").write_text(json.dumps(dict(schema=1,units="m",vertices=vertices,faces=faces),separators=(",",":"),allow_nan=False))
    if a.recipe:
        parts=[dict(id="relief",shape=dict(kind="mesh_file",file="combined.json"),material="tile")] if a.combined else [
            dict(id=f"tile{i:04d}",shape=dict(kind="mesh_file",file=row["file"]),material="tile")
            for i,row in enumerate(r["pieces"])]
        manifest=dict(schema=1,id="surface-relief",units="m",parameters={},
            reference={"status":"design","note":"Generated from authored carrier UV chart"},
            materials={"tile":{"recipe":a.recipe}},parts=parts)
        (a.out/"manifest.json").write_text(json.dumps(manifest,indent=2,allow_nan=False)+"\n")
    (a.out/"tile-report.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    print(json.dumps(r,indent=2))
