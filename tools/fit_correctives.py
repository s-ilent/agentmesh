"""Fit explicit scalar pose corrective shapes using captured linear skinning."""
import sys,json,argparse,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.corrective import train
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('settings',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    s=json.loads(a.source.read_text());cfg=json.loads(a.settings.read_text())
    if s.get('schema')!=1 or s.get('units')!='m':raise ValueError('Expected metric pose capture')
    bank,r=train(s['vertices'],s['faces'],s['weights'],s['poses'],**cfg)
    r['source_sha256']=hashlib.sha256(a.source.read_bytes()).hexdigest()
    a.out.mkdir(parents=True,exist_ok=False)
    dest=a.out/'correctives.json';dest.write_text(json.dumps(bank,separators=(',',':'),allow_nan=False))
    r['bank_sha256']=hashlib.sha256(dest.read_bytes()).hexdigest()
    (a.out/'corrective-report.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');print(json.dumps(r,indent=2))
