"""Compatibility entry point; implementation lives in tools/."""
import sys,runpy
from pathlib import Path
_impl=Path(__file__).resolve().parent/"tools"/"qualify_agentmesh.py"
sys.path.insert(0,str(_impl.parent))
if __name__=="__main__":
    runpy.run_path(str(_impl),run_name="__main__")
else:
    globals().update({k:v for k,v in runpy.run_path(str(_impl)).items() if not k.startswith("_")})
