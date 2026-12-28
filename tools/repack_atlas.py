"""Produce opt-in candidate files from an existing verified AgentMesh bake stage.
Does not alter the source stage, original finished atlas, Blender mesh or UV1.
Candidate outputs are not accepted by the normal attach() path.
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
from agentmesh.chartmesh import mesh_digest
from agentmesh.repack import repack

CHANNELS=("albedo","normal","roughness","metallic")
BG=dict(albedo=(0,0,0),normal=(128,128,255),roughness=(128,128,128),metallic=(0,0,0))
SEM=dict(albedo="srgb",normal="normal",roughness="linear",metallic="linear")

def load_stage(source):
    source=Path(source);meta=json.loads((source/"stage.json").read_text())
    if "occlusion" in meta:raise ValueError("Post-bake chart reuse does not support AO stages; repack before bake")
    expected={"geometry.npz","hits.npy","coverage.json",*(n+".png" for n in CHANNELS)}
    if meta["schema"]!=1 or set(meta["files"])!=expected:raise ValueError("Unexpected stage files")
    for n,d in meta["files"].items():
        if sha(source/n)!=d:raise ValueError("Stage digest mismatch: "+n)
    with np.load(source/"geometry.npz",allow_pickle=False) as g:
        arrays=[g[k] for k in ("uv","chart","vertices","positions")]
        labels=g["labels"]
    if mesh_digest(arrays)!=meta["mesh_sha256"]:raise ValueError("Mesh digest mismatch")
    hits=np.load(source/"hits.npy",allow_pickle=False)
    if hits.dtype!=np.bool_:raise ValueError("Expected measured boolean hit mask")
    if labels.shape!=(meta["size"],meta["size"]):raise ValueError("Size mismatch")
    channels={n:np.asarray(Image.open(source/(n+".png")).convert("RGB")) for n in CHANNELS}
    return arrays,labels,hits,channels

def locality_positions(source,arrays):
    source=Path(source)
    meta=json.loads((source/"stage.json").read_text())
    if sha(source/"geometry.npz")!=meta["files"]["geometry.npz"]:raise ValueError("Geometry digest mismatch")
    with np.load(source/"geometry.npz",allow_pickle=False) as g:
        if "assembly_offsets" not in g:return arrays[3]
        from agentmesh.assembly import assembled_positions
        return assembled_positions(arrays[3],arrays[2],g["assembly_offsets"])

def candidate(source,dest,families,**kwargs):
    source,dest=Path(source),Path(dest)
    if dest.exists() and any(dest.iterdir()):raise ValueError("Use new destination")
    arrays,labels,hits,channels=load_stage(source)
    uv,out,report=repack(arrays[0],arrays[1],labels,hits,channels,BG,SEM,families,vertices=arrays[2],positions=locality_positions(source,arrays),**kwargs)
    dest.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(dest/"candidate_uv0.npz",uv=uv,chart=arrays[1],vertices=arrays[2],positions=arrays[3])
    for k,a in out.items():Image.fromarray(a).save(dest/(k+".png"))
    mr=np.full_like(out["roughness"],255);mr[...,1]=out["roughness"][...,0];mr[...,2]=out["metallic"][...,0]
    Image.fromarray(mr).save(dest/"metallic_roughness.png")
    report.update(schema=2,status="candidate_only",families=families,settings=kwargs,stage_sha256=sha(source/"stage.json"),
                  files={f.name:sha(f) for f in sorted(dest.iterdir())})
    (dest/"candidate.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    return report

if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("source");ap.add_argument("dest")
    ap.add_argument("families",help="JSON mapping physical chart ID to family")
    ap.add_argument("--padding",type=int,default=2);ap.add_argument("--levels",type=int,default=5)
    ap.add_argument("--mode",choices=("family","size","hierarchy"),default="family")
    ap.add_argument("--no-reuse",action="store_true");ap.add_argument("--reserved-only",action="store_true")
    ap.add_argument("--subgroup-size",type=int,default=8);ap.add_argument("--beam-width",type=int,default=32)
    ap.add_argument("--content-weight",type=float,default=.5)
    ap.add_argument("--edge-weight",type=float,default=.5)
    a=ap.parse_args()
    fam={int(k):v for k,v in json.loads(Path(a.families).read_text()).items()}
    candidate(a.source,a.dest,fam,padding=a.padding,levels=a.levels,mode=a.mode,
              reuse=not a.no_reuse,extend_padding=not a.reserved_only,subgroup_size=a.subgroup_size,beam_width=a.beam_width,content_weight=a.content_weight,edge_weight=a.edge_weight)
