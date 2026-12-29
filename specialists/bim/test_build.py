"""Optional real IFC integration smoke test. Run with pinned Homemaker path."""
import copy, json, sys, tempfile
from pathlib import Path
from build import build
here=Path(__file__).resolve().parent
recipe=json.loads((here/"examples/two_rooms.json").read_text())
home=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)
    build(recipe, root/"valid", home)
    r=json.loads((root/"valid/validation.json").read_text())
    assert r["cells"]==3 and r["shared_faces"]==2 and r["ifc_voids"]==12 and len(r["walkable_connections"])==3
    for i in range(3):
        bad=copy.deepcopy(recipe)
        if i==0: bad["rooms"][1]["vertices"][0][0]=4
        elif i==1: bad["apertures"][0]["segment"]=[[4,1.2],[4,2.8]]
        else: bad["apertures"].append(dict(bad["apertures"][0],name="Overlap"))
        try: build(bad,root/f"invalid-{i}",home)
        except ValueError:pass
        else: raise AssertionError(f"Invalid recipe {i} accepted")
print("Actual IFC smoke test and three invalid-recipe checks passed")
