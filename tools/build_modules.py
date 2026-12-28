"""Generate an editable measured modular panel assembly manifest."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.modules import panel_array
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('spec',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    m,r=panel_array(json.loads(a.spec.read_text()));a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'manifest.json').write_text(json.dumps(m,indent=2,allow_nan=False)+'\n')
    (a.out/'measurement-report.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n')
    print(json.dumps(r,indent=2,allow_nan=False))
