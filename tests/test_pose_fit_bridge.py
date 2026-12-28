import sys,subprocess,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
blender,out=sys.argv[1:3]
script=ROOT/'tests/test_pose_fit_blender.py'
for cmd in ([blender,'-b','-t','4','--python-exit-code','1','-P',str(script),'--','capture',out], [sys.executable,*(['-S'] if sys.flags.no_site else []),str(ROOT/'am.py'),'pose-fit',str(Path(out)/'source.json'),str(Path(out)/'settings.json'),str(Path(out)/'fit')], [blender,'-b','-t','4','--python-exit-code','1','-P',str(script),'--','apply',out]):
    subprocess.run(cmd,check=True,timeout=120)
