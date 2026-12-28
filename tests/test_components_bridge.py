import sys,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
blender,out=sys.argv[1:]
subprocess.run([sys.executable,str(root/'am.py'),'components',str(root/'examples/manufactured-components.json'),out],check=True)
subprocess.run([blender,'-b','-t','4','--python-exit-code','1','-P',str(root/'tests/test_components_blender.py'),'--',out],check=True)
