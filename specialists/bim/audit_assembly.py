"""Actual IFC mesh cross-section intersection audit for prismatic components.

Legacy guard joints are classified explicitly; frame-wall overlap is rejected.
Nonprismatic stair handrails are excluded from this horizontal-prism audit.
"""
import json
from pathlib import Path
from collections import Counter
import numpy as np
import trimesh as tm
from build import cross_section, union, pieces
from shapely.geometry import shape

def facade_attachment(records):
    """Actual IFC section attachment checks, per connected facade piece.

    Sample each distinct prismatic height interval. Every connected section
    must meet a wall face along a positive-length contact, rather than float
    in front of a window. The regular intersection audit remains independent.
    """
    walls={}
    for row in records:
        if "Wall core" in row["name"] or "Wall finish" in row["name"]:
            walls.setdefault(row["level"],[]).append(
                tm.Trimesh(row["vertices"],row["faces"],process=False))
    samples={}
    failures=[]
    checked=0
    for row in records:
        if row["kind"]!="facade":continue
        mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
        zs=sorted(set(round(float(v),7) for v in mesh.vertices[:,2]))
        for lo,hi in zip(zs,zs[1:]):
            if hi-lo<1e-6:continue
            z=(lo+hi)/2
            key=(row["level"],round(z,7))
            if key not in samples:
                samples[key]=union(cross_section(m,z) for m in walls.get(row["level"],[]))
            backing=samples[key]
            section=cross_section(mesh,z)
            for p in pieces(section):
                checked+=1
                contact=p.intersection(backing.buffer(.00005)).area
                if contact<5e-7:
                    point=p.representative_point()
                    failures.append(dict(component=row["name"],guid=row["guid"],
                                         point=[point.x,point.y,z],contact_m2=contact))
    return dict(checked_sections=checked,unsupported=failures)

def assembly_contacts(records,contacts):
    """Verify vertical contacts on actual mesh sections just inside each face.

    A declared support patch must be present on BOTH mating solids at the
    same height. Unlike proximity alone this detects gaps and missing support.
    """
    by_guid={r["guid"]:r for r in records}
    cache={}
    failed=[]
    for c in contacts:
        patch=shape(c["polygon"])
        z=c["z"]
        lower=[by_guid[c["lower"]]] if c["lower"] else [
            r for r in records if r["level"]==c["level"] and
            r["name"].split(" | ",1)[-1].startswith(c["lower_prefix"])]
        upper=by_guid[c["upper"]]
        def cut(row,height):
            key=(row["guid"],round(height,7))
            if key not in cache:
                mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
                cache[key]=cross_section(mesh,height)
            return cache[key]
        below=union(cut(r,z-.0001) for r in lower)
        above=cut(upper,z+.0001)
        gap=max(patch.difference(below.buffer(1e-6)).area,
                patch.difference(above.buffer(1e-6)).area)
        # Boundaries must actually meet the intended datum, not merely
        # straddle a tiny sample interval from either side.
        upper_min=min(v[2] for v in upper["vertices"])
        touching=abs(upper_min-z)<2e-6 and any(
            abs(max(v[2] for v in row["vertices"])-z)<2e-6 for row in lower)
        if gap>1e-5 or not touching:
            failed.append(dict(upper=upper["name"],z=z,missing_area_m2=gap,datum_contact=touching))
    return dict(checked=len(contacts),failed=failed)

def audit(records,*,moving_guids=None,section_provider=None):
    active=[]
    counts=Counter()
    overlaps=[]
    samples={}
    triangle_bounds={}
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
            if moving_guids is not None and a["guid"] not in moving_guids and c["guid"] not in moving_guids:continue
            lo=np.maximum(b[0],d[0]);hi=np.minimum(b[1],d[1])
            if np.any(hi-lo<=2e-7):continue
            # Geometry produced by prism has horizontal breakpoints only.
            # Include every distinct breakpoint in the shared Z interval.
            def local_heights(row,mesh):
                if "welded metal frame" not in row["name"]:return mesh.vertices[:,2]
                key=row["guid"]
                if key not in triangle_bounds:
                    triangles=mesh.triangles
                    triangle_bounds[key]=(triangles.min(axis=1),triangles.max(axis=1),triangles[:,:,2])
                a0,b0,zs=triangle_bounds[key]
                match=np.all((b0[:,:2]>=lo[:2]-1e-7)&(a0[:,:2]<=hi[:2]+1e-7),axis=1)
                return zs[match].ravel()
            zs=sorted({round(float(z),7) for z in np.r_[local_heights(a,m),local_heights(c,n),lo[2],hi[2]]
                       if lo[2]-1e-7<=z<=hi[2]+1e-7})
            nonprismatic=any(r["kind"] in ("pitched_roof","service_pipe","fitout_curved","profile_guard","profile_trim","profile_frame") for r in (a,c))
            for low,high in zip(zs,zs[1:]):
                if high-low<1e-6:continue
                z=(low+high)/2
                def cut(r,mesh):
                    key=(r["guid"],round(z,7))
                    if key not in samples:
                        # Intersect each indexed edge once, for BOTH mating
                        # solids. Independently rounded face segments can
                        # lose wall holes at particular elevations.
                        if section_provider is not None:
                            samples[key]=section_provider(r,mesh,z)
                        else:
                            samples[key]=evaluated_section(mesh,z)
                    return samples[key]
                # Sloped roofs are sampled at three positions in each
                # breakpoint interval; unlike prismatic parts this is not
                # exhaustive continuous intersection certification.
                for fraction in ((.15,.5,.85) if nonprismatic else (.5,)):
                    z=low+(high-low)*fraction
                    if nonprismatic:
                        counts["sloped_roof_sections" if "pitched_roof" in (a["kind"],c["kind"]) else
                               "pipe_sections" if "service_pipe" in (a["kind"],c["kind"]) else
                               "profile_guard_sections" if "profile_guard" in (a["kind"],c["kind"]) else
                               "architectural_profile_sections" if any(q["kind"] in ("profile_trim","profile_frame") for q in (a,c)) else "curved_fitout_sections"]+=1
                    counts["tested_sections"]+=1
                    intersection=cut(a,m).intersection(cut(c,n))
                    area=intersection.area
                    if area<1e-6:continue
                    # No frame-wall overlap exemption. Seating must be a
                    # real cut in the rough opening, not concealed clipping.
                    allowed=(a["kind"]==c["kind"]=="guard")
                    p=intersection.representative_point()
                    item={"a":a["name"],"b":c["name"],"z_m":z,"area_m2":area,
                          "point":[p.x,p.y,z],"intentional":bool(allowed)}
                    counts["intended" if allowed else "unexpected"]+=1
                    overlaps.append(item)
    return {"counts":dict(counts),"overlaps":overlaps,"scope":"Prismatic actual mesh intersections; pitched roof, round service pipe, curved fitout and joined profile guard and architectural profile pairs sampled at three heights per interval; legacy guard joints permitted; frame-wall clipping rejected; joined guards have no overlap exemption; sloped stair waist excluded"}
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


def evaluated_section(mesh,z):
    from agentmesh.profiles import indexed_mesh_section
    section=indexed_mesh_section(mesh,z)
    return cross_section(mesh,z) if section is None else section


def audit_door_motion(records):
    """Test the actual IFC-derived moving solids at intermediate poses.

    Static/static pairs are already tested by the normal assembly audit.
    Broadphase includes the whole building, not just the nominal jamb.
    Each door moves independently; other doors retain the authored pose.
    """
    groups={}
    for row in records:
        meta=row.get("door_motion")
        if meta:groups.setdefault(meta.get("group",meta["id"]),[]).append(row)
    if not groups:return dict(doors=0,poses=0,tested_sections=0,failed=[])
    bounds={r["guid"]:np.array([np.min(r["vertices"],axis=0),np.max(r["vertices"],axis=0)]) for r in records}
    checked=0;poses=0;failed=[]
    from shapely.affinity import affine_transform
    from functools import lru_cache
    by_guid={r["guid"]:r for r in records}

    # Door motions preserve elevation. Slice the actual open-pose mesh
    # once at each requested height, then transform the planar section.
    # Static geometry is also shared across poses. The original audit
    # still chooses the exact same height intervals and fractions.
    @lru_cache(maxsize=128)
    def source_mesh(guid):
        row=by_guid[guid]
        return tm.Trimesh(row["vertices"],row["faces"],process=False)

    @lru_cache(maxsize=8192)
    def source_section(guid,z):
        return evaluated_section(source_mesh(guid),z)

    for name,rows in groups.items():
        moving={r["guid"] for r in rows}
        fractions={.25,.5,.75,1.}
        for row in rows:
            meta=row["door_motion"]
            if meta.get("kind")=="path":
                fractions.update((a[0]+b[0])/2 for a,b in zip(meta["keys"],meta["keys"][1:]) if abs(a[3]-b[3])>1e-8)
        for f in sorted(fractions):
            posed=[];extent=[];transforms={}
            for row in rows:
                meta=row["door_motion"]
                mesh=tm.Trimesh(row["vertices"],row["faces"],process=False)
                from agentmesh.articulation import motion_pose
                position,angle=motion_pose(meta,f)
                transform=tm.transformations.rotation_matrix(angle,[0,0,1],point=meta["pivot"])
                transform[:3,3]+=np.asarray(position)-meta["pivot"]
                if not np.allclose(transform[2],(0.,0.,1.,0.),atol=1e-10):
                    raise ValueError("Door motion must preserve elevation for section reuse")
                mesh.apply_transform(transform)
                transforms[row["guid"]]=[transform[0,0],transform[0,1],transform[1,0],
                                        transform[1,1],transform[0,3],transform[1,3]]
                posed.append(dict(row,vertices=mesh.vertices.tolist()))
                extent.append(mesh.bounds)
            low=np.min([q[0] for q in extent],axis=0);high=np.max([q[1] for q in extent],axis=0)
            near=[row for row in records if row["guid"] not in moving and
                  np.all(bounds[row["guid"]][0]<high+1e-7) and np.all(bounds[row["guid"]][1]>low-1e-7)]
            def section_provider(row,mesh,z):
                guid=row["guid"]
                section=source_section(guid,z)
                return affine_transform(section,transforms[guid]) if guid in transforms else section
            result=audit([*near,*posed],moving_guids=moving,section_provider=section_provider)
            checked+=result["counts"].get("tested_sections",0);poses+=1
            if result["counts"].get("unexpected",0):
                failed.append(dict(door=name,closed_fraction=f,overlaps=result["overlaps"]))
    return dict(doors=len(groups),poses=poses,tested_sections=checked,failed=failed)
