"""Actual IFC mesh cross-section intersection audit for prismatic components.

Intended door frame overlay and guard rail joints are classified explicitly.
Nonprismatic stair handrails are excluded from this horizontal-prism audit.
"""
import json
from pathlib import Path
from collections import Counter
import numpy as np
import trimesh as tm
from build import cross_section

def audit(records):
    active=[]
    counts=Counter()
    overlaps=[]
    samples={}
    # AABB broadphase on evaluated mesh coordinates, not recipe bounds.
    for r in records:
        if any(key in r["name"] for key in ("handrail","stepped waist","sloped balustrade")):
            counts["nonprismatic_excluded"]+=1
            continue
        mesh=tm.Trimesh(r["vertices"],r["faces"],process=False)
        active.append((r,mesh,mesh.bounds))
    active.sort(key=lambda x:x[2][0,0])
    for i,(a,m,b) in enumerate(active):
        for c,n,d in active[i+1:]:
            if d[0,0]>=b[1,0]-2e-7:break
            lo=np.maximum(b[0],d[0]);hi=np.minimum(b[1],d[1])
            if np.any(hi-lo<=2e-7):continue
            # Geometry produced by prism has horizontal breakpoints only.
            # Include every distinct breakpoint in the shared Z interval.
            zs=sorted({round(float(z),7) for z in np.r_[m.vertices[:,2],n.vertices[:,2],lo[2],hi[2]]
                       if lo[2]-1e-7<=z<=hi[2]+1e-7})
            for low,high in zip(zs,zs[1:]):
                if high-low<1e-6:continue
                z=(low+high)/2
                def cut(r,mesh):
                    key=(r["guid"],round(z,7))
                    if key not in samples:samples[key]=cross_section(mesh,z)
                    return samples[key]
                counts["tested_sections"]+=1
                intersection=cut(a,m).intersection(cut(c,n))
                area=intersection.area
                if area<1e-6:continue
                # Door frame overlays intentionally seat on wall skins.
                def frame(r):
                    return r["material"]=="Frame" and any(x in r["name"] for x in (" jamb "," head "))
                def wall(r):
                    return "Wall core" in r["name"] or "Wall finish" in r["name"]
                allowed=(frame(a) and wall(c)) or (frame(c) and wall(a))
                allowed=allowed or (a["kind"]==c["kind"]=="guard")
                # Glass guard at the stair landing connects to the continuous
                # railing. Log contacts rather than certify guard fabrication.
                p=intersection.representative_point()
                item={"a":a["name"],"b":c["name"],"z_m":z,"area_m2":area,
                      "point":[p.x,p.y,z],"intentional":bool(allowed)}
                counts["intended" if allowed else "unexpected"]+=1
                overlaps.append(item)
    return {"counts":dict(counts),"overlaps":overlaps,"scope":"Prismatic actual mesh intersections; door frame seating and guard joints explicitly permitted; sloped stair body and guard components excluded"}
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--strict",action="store_true",help="Exit nonzero on unexpected intersections")
    args=parser.parse_args()
    root=args.output
    result=audit(json.loads((root/"meshes.json").read_text()))
    (root/"intersections.json").write_text(json.dumps(result,indent=2))
    print(json.dumps({"intersection_audit":result["counts"],"unexpected_examples":[p for p in result["overlaps"] if not p["intentional"]][:15]},indent=2))
    if args.strict and result["counts"].get("unexpected",0):
        raise SystemExit("Unexpected assembly intersections")
