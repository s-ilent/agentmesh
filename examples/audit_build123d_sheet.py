"""Independently audit actual GLB tessellation in metres with Trimesh."""
import json
import sys
from pathlib import Path
import numpy as np
import trimesh
import ezdxf
root=Path(sys.argv[1])
report=json.loads((root/"report.json").read_text())
audit={}
for name in ("initial","refined"):
    scene=trimesh.load_scene(root/(name+".glb"),process=False)
    m=scene.to_mesh()
    m.merge_vertices(merge_tex=True,merge_norm=True)
    assert m.is_volume and len(m.split())==1 and m.area_faces.min()>1e-14
    expected=report[name]["volume_mm3"]*1e-9
    relative=abs(m.volume-expected)/expected
    assert relative<.01,(m.volume,expected)
    # glTF up-axis conversion may permute axes; compare sorted dimensions.
    span=np.ptp(np.asarray(report[name]["bounds_mm"]),axis=0)*.001
    assert np.allclose(sorted(m.extents),sorted(span),atol=1e-4,rtol=0),(m.extents,span)
    doc=ezdxf.readfile(root/(name+".dxf"))
    assert doc.units==4
    model=doc.modelspace()
    cuts=[e for e in model if e.dxf.layer=="cut"]
    bends=[e for e in model if e.dxf.layer in ("bend_up","bend_down")]
    assert cuts and len(bends)==len(report[name]["bends"])
    assert all(e.dxftype()=="LINE" for e in bends)
    actual=sorted((e.dxf.end-e.dxf.start).magnitude for e in bends)
    expected=sorted(r["line_length_mm"] for r in report[name]["bends"])
    assert np.allclose(actual,expected,atol=1e-5,rtol=0)
    audit[name]={"dxf_cut_entities":len(cuts),"dxf_bend_lines":len(bends),"triangles":len(m.faces),"vertices":len(m.vertices),"volume_mm3":float(m.volume*1e9),
                 "relative_volume_error":float(relative),"extent_m":m.extents.tolist(),"closed":True}
(root/"mesh-audit.json").write_text(json.dumps(audit,indent=2)+"\n")
print(json.dumps(audit,indent=2))
