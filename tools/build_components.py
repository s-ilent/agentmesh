"""Generate a dimensional assembly and reusable local profile mesh files."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.components import build
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('spec',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    m,meshes,r=build(json.loads(a.spec.read_text()));a.out.mkdir(parents=True,exist_ok=False);(a.out/'meshes').mkdir()
    for name,mesh in meshes.items():(a.out/'meshes'/name).write_text(json.dumps(mesh,separators=(',',':'),allow_nan=False))
    (a.out/'manifest.json').write_text(json.dumps(m,indent=2,allow_nan=False)+'\n')
    (a.out/'component-report.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    print(json.dumps(r,indent=2,allow_nan=False))
