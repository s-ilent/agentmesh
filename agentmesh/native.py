"""Optional native backends. Never loads a library from an implicit search path."""
import os, ctypes as C, subprocess, math
from pathlib import Path
import numpy as np

def _path(env):
    p=Path(os.environ[env]).resolve(strict=True)
    if not p.is_file(): raise ValueError(env+" must name an explicit file")
    return str(p)

def boolean_arrays(a,b,operation="DIFFERENCE",timeout=60):
    """Inputs: (positions, triangle indices, per-triangle original polygon IDs).
    Output: (positions, triangle indices, source side, source face ID, backside, volume).
    No attributes are silently projected.
    """
    if operation not in ("DIFFERENCE","UNION","INTERSECT"): raise ValueError(operation)
    lines=[operation]
    for v,t,f in (a,b):
        v=np.asarray(v,float);t=np.asarray(t);f=np.asarray(f)
        if v.ndim!=2 or v.shape[1]!=3 or t.ndim!=2 or t.shape[1]!=3 or f.shape!=(len(t),) or not np.isfinite(v).all() or not np.issubdtype(t.dtype,np.integer) or not np.issubdtype(f.dtype,np.integer) or (t<0).any() or (t>=len(v)).any() or (f<0).any() or (f>2147483647).any(): raise ValueError("invalid solid arrays")
        lines.append(f"{len(v)} {len(t)}")
        lines.extend(" ".join(format(x,".17g") for x in row) for row in v)
        lines.extend(" ".join(str(int(x)) for x in (*tri,face)) for tri,face in zip(t,f))
    r=subprocess.run([_path("AGENTMESH_BOOLEAN")],input="\n".join(lines)+"\n",text=True,capture_output=True,timeout=timeout,check=False)
    if r.returncode: raise RuntimeError("Manifold bridge: "+r.stderr.strip())
    lines=r.stdout.splitlines(); nv,nf,vol=lines[0].split();nv,nf=int(nv),int(nf)
    if len(lines)!=1+nv+nf: raise RuntimeError("truncated boolean output")
    v=np.array([list(map(float,line.split())) for line in lines[1:1+nv]],float).reshape(-1,3)
    t=np.array([list(map(int,line.split())) for line in lines[1+nv:]],np.int64).reshape(-1,6)
    if not np.isfinite(v).all() or not math.isfinite(float(vol)) or (t[:,:3]<0).any() or (t[:,:3]>=nv).any() or not np.isin(t[:,3],(0,1)).all():raise RuntimeError("invalid boolean output")
    return v,t[:,:3],t[:,3],t[:,4],t[:,5].astype(bool),float(vol)

def simplify_arrays(positions, indices, attributes, weights, locks, ratio=.5, max_error_m=.0001):
    """Return original vertex indices, never moves vertices. Absolute error is
    meshoptimizer's combined metric, not a certified Hausdorff distance."""
    pos=np.ascontiguousarray(positions,np.float32);ix0=np.asarray(indices);attr=np.ascontiguousarray(attributes,np.float32)
    w=np.ascontiguousarray(weights,np.float32);lk0=np.asarray(locks)
    if (pos.ndim!=2 or pos.shape[1]!=3 or len(pos)==0 or ix0.size%3 or not np.issubdtype(ix0.dtype,np.integer) or (ix0<0).any() or (ix0>=len(pos)).any() or attr.ndim!=2 or attr.shape[0]!=len(pos) or w.shape!=(attr.shape[1],) or not 1<=len(w)<=32 or lk0.shape!=(len(pos),) or not np.isin(lk0,(0,1)).all() or not all(np.isfinite(a).all() for a in (pos,attr,w)) or (w<0).any() or not 0<ratio<=1 or not math.isfinite(max_error_m) or max_error_m<0):raise ValueError("invalid simplify arrays")
    ix=np.ascontiguousarray(ix0,np.uint32).reshape(-1);lk=np.ascontiguousarray(lk0,np.uint8)
    if len(ix)==0:return ix.reshape(-1,3),0.
    lib=C.CDLL(_path("AGENTMESH_MESHOPT"))
    F=C.POINTER(C.c_float);U=C.POINTER(C.c_uint);B=C.POINTER(C.c_ubyte);S=C.c_size_t
    fn=lib.meshopt_simplifyWithAttributes
    fn.argtypes=[U,U,S,F,S,S,F,S,F,S,B,S,C.c_float,C.c_uint,F];fn.restype=S
    out=np.empty_like(ix);err=C.c_float()
    ptr=lambda a,t:a.ctypes.data_as(t)
    target=max(3,int(len(ix)//3*ratio)*3)
    n=fn(ptr(out,U),ptr(ix,U),len(ix),ptr(pos,F),len(pos),12,ptr(attr,F),attr.strides[0],ptr(w,F),len(w),ptr(lk,B),target,max_error_m,5,C.byref(err))
    if n>len(ix) or n%3 or (out[:n]>=len(pos)).any() or not math.isfinite(err.value):raise RuntimeError("invalid simplify result")
    # Cache optimization is a pure triangle reorder.
    optimized=np.empty(n,np.uint32)
    cache=lib.meshopt_optimizeVertexCache;cache.argtypes=[U,U,S,S];cache.restype=None
    if n:cache(ptr(optimized,U),ptr(out,U),n,len(pos))
    return optimized.reshape(-1,3),float(err.value)
