"""Run Blender export -> host fitting CLI -> Blender copy qualification."""
import sys,json,subprocess
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
from test_nonrigid import fixture
if __name__=='__main__':
    blender,folder=sys.argv[1:];folder=Path(folder);folder.mkdir(exist_ok=False,parents=True)
    cmd=[blender,'-b','-t','4','--python-exit-code','1','-P',str(ROOT/'tests/test_nonrigid_blender.py'),'--']
    subprocess.run(cmd+['export',str(folder)],check=True)
    p,f,t,g,s=fixture();t+=np.array([.01,.02,.03]);(folder/'target.json').write_text(json.dumps(dict(schema=1,units='m',vertices=t.tolist(),faces=g.tolist())))
    (folder/'settings.json').write_text(json.dumps(s))
    subprocess.run([sys.executable,str(ROOT/'am.py'),'fit',str(folder/'source.json'),str(folder/'target.json'),str(folder/'settings.json'),str(folder/'fit')],check=True)
    subprocess.run(cmd+['apply',str(folder)],check=True)
