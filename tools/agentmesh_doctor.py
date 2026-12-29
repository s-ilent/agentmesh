"""Report available AgentMesh dependencies and Blender runtime.

Does not install, download, or claim runtime qualification from imports.
"""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import argparse,importlib,importlib.metadata,platform,sys,json,subprocess,os,shutil
from pathlib import Path

MODULES={
 "numpy":("numpy","core host"),
 "scipy":("scipy","core host"),
 "shapely":("shapely","core host; >=2.1 for CDT"),
 "trimesh":("trimesh","core host"),
 "PIL":("Pillow","core host"),
 "cv2":("opencv-python-headless","optional multi-view reference"),
 "cadquery":("cadquery","optional CAD"),
 "uvunwrap":("uvunwrap","optional preferred UV packing"),
 "coacd":("coacd","unqualified external backend candidate"),
 "py_straight_skeleton":("py_straight_skeleton","unqualified external backend candidate")
}
def backend_files():
    """Check explicit dependency locations without importing arbitrary addon code."""
    def files(var, relative=(), executable=False):
        value = os.environ.get(var)
        p = Path(value).expanduser() if value else None
        missing = [r for r in relative if p is None or not (p / r).exists()]
        present = bool(p and (p.is_dir() if relative else p.is_file()) and not missing)
        if executable:
            present = present and os.access(p, os.X_OK)
        return {"env": var, "path": str(p) if p else None, "files_present": present,
                "missing": missing, "execution_qualified": False}
    from agentmesh.toolkits import status
    from agentmesh.coacd_cli import availability as coacd_availability
    from agentmesh.solvespace import availability as solvespace_availability
    return {
        "solvespace": solvespace_availability(),
        "coacd-cli": coacd_availability(),
        **status(),
        "pipeline": files("AGENTMESH_PIPELINE_SRC", ("pipeline/build.py", "pipeline/export.py")),
        "construction": files("AGENTMESH_CONSTRUCTION_SRC", (
            "OmooNodes/OmooNodes/src/omoonodes", "BoltFactory/BoltFactory/source",
            "tissue/tissue", "simple_collider/simple_collider", "NodeToPython/NodeToPython/NodeToPython")),
        "manifold": files("AGENTMESH_BOOLEAN", executable=True),
        "meshoptimizer": files("AGENTMESH_MESHOPT"),
        "xatlas": files("AGENTMESH_XATLAS", executable=True),
        "gltf_validator": {**files("AGENTMESH_GLTF_VALIDATOR", ("package.json",)),
                           "node": shutil.which("node")},
    }


def inspect(blender=None):
    data={}
    for module,(dist,role) in MODULES.items():
        r={"distribution":dist,"role":role,"importable":False}
        try:
            m=importlib.import_module(module);r["importable"]=True
            try:r["version"]=importlib.metadata.version(dist)
            except importlib.metadata.PackageNotFoundError:r["version"]=getattr(m,"__version__",None)
            if module=="shapely":
                r["required_api"]=hasattr(m,"constrained_delaunay_triangles")
        except Exception as e:r["error"]=f"{type(e).__name__}: {e}"
        data[module]=r
    core=[k for k,v in MODULES.items() if v[1].startswith("core host")]
    ok=all(data[k]["importable"] for k in core) and data["shapely"].get("required_api",False)
    report=dict(python=sys.version.split()[0],executable=sys.executable,platform=platform.platform(),modules=data,core_host_ready=ok,
                runtime_qualification=False,blender=None,backends=backend_files())
    if blender:
        try:
            p=subprocess.run([str(blender),"--version"],capture_output=True,text=True,timeout=20)
            report["blender"]={"path":str(blender),"exit_code":p.returncode,"version":p.stdout.splitlines()[0] if p.stdout else None}
            report["blender"]["is_4_5"]=p.returncode==0 and p.stdout.startswith("Blender 4.5.")
        except Exception as e:report["blender"]={"path":str(blender),"error":str(e),"is_4_5":False}
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--blender");p.add_argument("--report",type=Path);p.add_argument("--require",action="append",choices=list(backend_files()),default=[]);a=p.parse_args()
    r=inspect(a.blender)
    r["missing_required_backends"]=[name for name in a.require if not r["backends"][name]["files_present"] or name=="gltf_validator" and not r["backends"][name]["node"]]
    if a.report:
        with a.report.open("x") as f:json.dump(r,f,indent=2,allow_nan=False)
    print(json.dumps(r,indent=2,allow_nan=False))
    if not r["core_host_ready"] or r["missing_required_backends"] or a.blender and not r["blender"]["is_4_5"]:raise SystemExit(2)
