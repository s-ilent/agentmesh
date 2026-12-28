import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.photo_review_blender import capture,render
a=sys.argv[sys.argv.index("--")+1:]
cfg=json.loads(Path(a[1]).read_text())
if a[0]=="capture":capture(cfg,a[2])
elif a[0]=="render":render(cfg,json.loads(Path(a[2]).read_text()),a[3])
else:raise ValueError("Unknown photo review operation")
