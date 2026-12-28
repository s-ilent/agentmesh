"""Evaluate hierarchical candidates on a verified existing bake stage."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,json
from pathlib import Path
from repack_atlas import load_stage,BG,SEM,locality_positions
from agentmesh.repack import sweep_hierarchy

def main():
    p=argparse.ArgumentParser();p.add_argument("source");p.add_argument("families");p.add_argument("report")
    p.add_argument("--padding",type=int,default=2);p.add_argument("--levels",type=int,default=5)
    p.add_argument("--subgroup-sizes",type=int,nargs="+",default=[2,4,8,16])
    p.add_argument("--beam-width",type=int,default=32)
    p.add_argument("--content-weight",type=float,default=.5)
    p.add_argument("--edge-weight",type=float,default=.5)
    a=p.parse_args()
    g,l,h,c=load_stage(a.source)
    f={int(k):v for k,v in json.loads(Path(a.families).read_text()).items()}
    r=sweep_hierarchy(g[0],g[1],l,h,c,BG,SEM,f,padding=a.padding,levels=a.levels,
                      subgroup_sizes=a.subgroup_sizes,beam_width=a.beam_width,vertices=g[2],positions=locality_positions(a.source,g),content_weight=a.content_weight,edge_weight=a.edge_weight)
    with Path(a.report).open("x") as out:json.dump(r,out,indent=2,allow_nan=False)
if __name__=="__main__":main()
