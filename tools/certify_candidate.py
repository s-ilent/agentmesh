"""Host certification of candidate data by deterministic replay from the original bake.
Local trusted pipeline evidence, NOT a cryptographic signature or renderer approval.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image
from finish_atlas import sha
from repack_atlas import load_stage,BG,SEM,CHANNELS,locality_positions
from agentmesh.repack import repack

def certify(source,dest):
    source,dest=Path(source),Path(dest)
    arrays,labels,hits,channels=load_stage(source)
    m=json.loads((dest/"candidate.json").read_text())
    names={"candidate_uv0.npz",*(n+".png" for n in CHANNELS),"metallic_roughness.png"}
    if m["schema"]!=2 or m["status"]!="candidate_only" or m["stage_sha256"]!=sha(source/"stage.json") or set(m["files"])!=names:
        raise ValueError("Unexpected candidate manifest")
    for n,d in m["files"].items():
        if sha(dest/n)!=d:raise ValueError("Candidate digest mismatch: "+n)
    families={int(k):v for k,v in m["families"].items()}
    settings=m["settings"]
    uv,out,report=repack(arrays[0],arrays[1],labels,hits,channels,BG,SEM,families,vertices=arrays[2],positions=locality_positions(source,arrays),**settings)
    with np.load(dest/"candidate_uv0.npz",allow_pickle=False) as g:
        if set(g.files)!={"uv","chart","vertices","positions"}:raise ValueError("Unexpected arrays")
        for n,a in zip(("uv","chart","vertices","positions"),[uv,*arrays[1:]]):
            if not np.array_equal(g[n],a):raise ValueError("Replayed array differs: "+n)
    for n,a in out.items():
        if not np.array_equal(np.asarray(Image.open(dest/(n+".png")).convert("RGB")),a):
            raise ValueError("Replayed texture differs: "+n)
    mr=np.full_like(out["roughness"],255);mr[...,1]=out["roughness"][...,0];mr[...,2]=out["metallic"][...,0]
    if not np.array_equal(np.asarray(Image.open(dest/"metallic_roughness.png").convert("RGB")),mr):
        raise ValueError("Invalid packed channels")
    # Compare JSON-normalized values including aliases and all measured audit fields.
    normalized=json.loads(json.dumps(report,allow_nan=False))
    for k,v in normalized.items():
        if m.get(k)!=v:raise ValueError("Replayed report differs: "+k)
    proof=dict(schema=1,status="replayed_candidate_only",stage_sha256=m["stage_sha256"],
               candidate_sha256=sha(dest/"candidate.json"),files=m["files"],
               physical_charts=report["physical_charts"],storage_charts=report["storage_charts"],
               aliases=report["aliases"],renderer_approval=False)
    with (dest/"certificate.json").open("x") as f:json.dump(proof,f,indent=2,allow_nan=False)
    return proof

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("source");p.add_argument("candidate")
    a=p.parse_args();print(certify(a.source,a.candidate))
