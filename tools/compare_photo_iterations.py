import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.photo_iterations import compare
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("previous","current","reference","out"):p.add_argument(name,type=Path)
    p.add_argument("--max-crops",type=int,default=6)
    a=p.parse_args();print(json.dumps(compare(a.previous,a.current,a.reference,a.out,max_crops=a.max_crops),indent=2))
