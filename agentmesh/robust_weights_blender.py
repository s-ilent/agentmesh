"""Bridge aligned Blender parts to the original Robust Weight Transfer native API.

No new numerical solver. Upstream matching, connected-component diagnostics,
inpainting and optional smoothing are called directly from the official release.
"""
import importlib
import json
from pathlib import Path
import sys

import numpy as np

def load(runtime):
    root=Path(runtime).resolve(strict=True)
    receipt=json.loads((root/"receipt.json").read_text())
    if receipt["upstream_commit"]!="682ca2f09466b95370e70197322666f768e13887":
        raise ValueError("Unsupported Robust Weight Transfer release")
    package=(root/receipt["package"]).resolve(strict=True)
    if not package.is_relative_to(root):raise ValueError("Invalid package location")
    sys.path.insert(0,str(package))
    api=importlib.import_module("weighttransfer")
    if not Path(api.__file__).resolve().is_relative_to(package) or not api.available():
        raise RuntimeError("Original native backend unavailable: "+str(api.load_error))
    return api

def arrays(obj):
    m=obj.data
    m.calc_loop_triangles()
    v=np.array([tuple(obj.matrix_world @ v.co) for v in m.vertices],np.float32)
    f=np.array([tuple(t.vertices) for t in m.loop_triangles],np.int32)
    nmat=obj.matrix_world.to_3x3().inverted().transposed()
    n=np.array([tuple((nmat @ v.normal).normalized()) for v in m.vertices],np.float32)
    edges=np.array([tuple(e.vertices) for e in m.edges],np.int32)
    if not len(v) or not len(f) or not np.isfinite(v).all() or not np.isfinite(n).all():
        raise ValueError("Invalid mesh arrays")
    return v,f,n,edges

def source_weights(obj,rig):
    deform={b.name for b in rig.data.bones if b.use_deform}
    groups=[g for g in obj.vertex_groups if g.name in deform]
    lookup={g.index:i for i,g in enumerate(groups)}
    w=np.zeros((len(obj.data.vertices),len(groups)),np.float32)
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group in lookup:w[v.index,lookup[g.group]]=g.weight
    if not len(groups) or np.min(w.sum(axis=1))<=1e-8:raise ValueError("Unweighted source")
    return [g.name for g in groups],w/w.sum(axis=1,keepdims=True)

def solve(api,source,receiver,rig,*,distance,angle=45.,smooth_steps=10,
          reject_mask=None, max_influences=4):
    """Return weights and diagnostic arrays; do not change either mesh.

    Aligned rest pose. Receiver must have connected, nondegenerate surface
    topology (weld intentional seams on a separate working copy if necessary).
    Unanchored connected components are rejected rather than guessed.
    """
    if rig.data.pose_position!="REST":raise ValueError("Set the rig to REST")
    if distance<=0 or not 0<angle<=180 or max_influences<1 or smooth_steps<0:
        raise ValueError("Invalid transfer settings")
    v,f,n,_=arrays(source)
    q,g,m,e=arrays(receiver)
    names,w=source_weights(source,rig)
    matched,initial=api.find_matches_closest_surface(v,f,n,q,m,w,distance**2,angle,False)
    if reject_mask is not None:
        mask=np.asarray(reject_mask,dtype=bool)
        if mask.shape!=matched.shape:raise ValueError("Mask size mismatch")
        matched=matched & ~mask
        initial[~matched]=0
    labels,unanchored=api.diagnose_inpainting(q,g,matched,False)
    if np.any(unanchored):raise ValueError("Unanchored receiver vertices: "+str(int(unanchored.sum())))
    raw=api.inpaint(q,g,initial,matched,False)
    if not np.isfinite(raw).all():raise ValueError("Nonfinite inpaint result")
    anchor_error=float(np.max(np.abs(raw[matched]-initial[matched]))) if np.any(matched) else 0.
    if anchor_error>1e-4:raise ValueError("Inpaint changed fixed anchors")
    final=api.smooth_weights(q,raw,matched,e,smooth_steps,.2,distance) if smooth_steps else raw.copy()
    final=np.maximum(final,0)
    if not np.isfinite(final).all() or np.min(final.sum(axis=1))<=1e-8:
        raise ValueError("Invalid solved weights")
    final/=final.sum(axis=1,keepdims=True)
    discarded=np.zeros(len(final))
    if max_influences<final.shape[1]:
        idx=np.argsort(-final,axis=1,kind="stable")[:,max_influences:]
        rows=np.arange(len(final))[:,None]
        discarded=final[rows,idx].sum(axis=1)
        final[rows,idx]=0
    final/=final.sum(axis=1,keepdims=True)
    return names,final,{"matched":matched,"initial":initial,"raw":raw,"labels":labels,
        "anchor_error":anchor_error,"discarded":discarded,"edges":e}

def apply(receiver,rig,names,weights):
    """Replace only deform groups on the already independent receiver."""
    deform={b.name for b in rig.data.bones if b.use_deform}
    for group in list(receiver.vertex_groups):
        if group.name in deform:receiver.vertex_groups.remove(group)
    for i,name in enumerate(names):
        group=receiver.vertex_groups.new(name=name)
        for v in np.flatnonzero(weights[:,i]>1e-8):
            group.add([int(v)],float(weights[v,i]),"REPLACE")
    arm=receiver.modifiers.new("Transferred clothing weights","ARMATURE")
    arm.object=rig
    return arm
