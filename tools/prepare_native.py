"""Offline provision of pinned source archives, no global installation."""

# Package-local import paths (also works in background Blender).
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parents[1]
for _dir in (_ROOT, _ROOT / "tools", _ROOT / "tests"):
    if str(_dir) not in _sys.path: _sys.path.insert(0, str(_dir))

import sys, zipfile, tarfile, io, hashlib, subprocess, json
from pathlib import Path
PINS={
 "manifold":("manifold-c87cff308adb.tar.gz","102a98793fdf32c3cc4b28e0da1ce667d8aab80f32f247bc2f58a4413bd596da","c87cff308adb0a5d7386f5444871daaaf68b1c52"),
 "meshoptimizer":("meshoptimizer-67a14bf48459.tar.gz","2f2c464067b6096f803c5c3f58f999b3b3fd2e2c5ddcc09b1f0992db49432f2f","67a14bf4845963b35b67f857234ab3baf62260d9")}
def build(acquisition, dst, jobs=4):
    dst=Path(dst).resolve();dst.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(acquisition) as z:
        for name,(archive,sha,commit) in PINS.items():
            raw=z.read("quarantine/"+archive)
            if hashlib.sha256(raw).hexdigest()!=sha: raise ValueError("digest mismatch: "+name)
            if (dst/name).exists(): raise FileExistsError("Use a fresh workspace: "+str(dst/name))
            with tarfile.open(fileobj=io.BytesIO(raw)) as t: t.extractall(dst,filter="data")
    m=dst/"manifold"; o=dst/"meshoptimizer"
    def run(*args): subprocess.run([str(a) for a in args],check=True)
    run("cmake","-S",m,"-B",m/"build","-G","Ninja","-DCMAKE_BUILD_TYPE=Release","-DMANIFOLD_PAR=OFF","-DMANIFOLD_TEST=OFF","-DMANIFOLD_CBIND=OFF","-DMANIFOLD_PYBIND=OFF","-DMANIFOLD_JSBIND=OFF","-DMANIFOLD_DOWNLOADS=OFF","-DMANIFOLD_USE_BUILTIN_TBB=OFF","-DMANIFOLD_USE_BUILTIN_NANOBIND=OFF","-DBUILD_SHARED_LIBS=OFF")
    run("cmake","--build",m/"build","-j",jobs)
    run("cmake","-S",o,"-B",o/"build","-G","Ninja","-DCMAKE_BUILD_TYPE=Release","-DMESHOPT_BUILD_SHARED_LIBS=ON")
    run("cmake","--build",o/"build","-j",jobs)
    run("c++","-std=c++17","-O2","-I",m/"include",_ROOT/"native/boolean.cpp",m/"build/src/libmanifold.a","-pthread","-o",dst/"agentmesh-boolean")
    return {"AGENTMESH_BOOLEAN":str(dst/"agentmesh-boolean"),"AGENTMESH_MESHOPT":str(o/"build/libmeshoptimizer.so")}
if __name__=="__main__": print(json.dumps(build(*sys.argv[1:3]),indent=2))
