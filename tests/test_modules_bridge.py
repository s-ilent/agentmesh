import sys,json,subprocess
from pathlib import Path
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from agentmesh.texture_tiles import export
blender,out=sys.argv[1:];out=Path(out);out.mkdir(parents=True,exist_ok=False)
spec=json.loads((root/'examples/texture-brushed.json').read_text());spec['period_m']=[.25,.25]
export(spec,out/'texture')
p=subprocess.run([blender,'-b','-t','4','--python-exit-code','1','-P',str(root/'tests/test_modules_blender.py'),'--',str(out)],capture_output=True,text=True)
print(p.stdout);print(p.stderr);assert p.returncode==0
for key in ('albedo','normal','metallic_roughness'):
    a=np.asarray(Image.open(out/'texture'/f'{key}.png').convert('RGB'));b=np.asarray(Image.open(out/f'{key}-embedded.png').convert('RGB'));assert np.array_equal(a,b),key
print('Embedded PBR pixels match source exactly.')
