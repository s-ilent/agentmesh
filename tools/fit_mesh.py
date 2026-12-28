"""Fit a locally aligned mesh to another surface while retaining indexing."""
import argparse,json,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.nonrigid import fit

def read(path):
    d=json.loads(path.read_text())
    if d.get('schema')!=1 or d.get('units')!='m':raise ValueError('Expected metre triangle mesh')
    return d

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('target',type=Path);p.add_argument('settings',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();s,t=read(a.source),read(a.target);cfg=json.loads(a.settings.read_text())
    if 'handles' in cfg:cfg['handles']={int(k):v for k,v in cfg['handles'].items()}
    q,r=fit(s['vertices'],s['faces'],t['vertices'],t['faces'],**cfg)
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'fitted.json').write_text(json.dumps(dict(schema=1,units='m',vertices=q.tolist(),faces=s['faces']),separators=(',',':'),allow_nan=False))
    r['source_sha256']=hashlib.sha256(a.source.read_bytes()).hexdigest();r['target_sha256']=hashlib.sha256(a.target.read_bytes()).hexdigest()
    (a.out/'fit-report.json').write_text(json.dumps(r,indent=2,allow_nan=False)+'\n');print(json.dumps(r,indent=2,allow_nan=False))
