"""Compare four independent panel-module builds (no project checkout required)."""
import json,sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agentmesh.orm import audit_packed_ao,load_glb

def pixels(path): return np.asarray(Image.open(path).convert("RGB"))
def payload(path):
    d,b=load_glb(path)
    def acc(i):
        a=d["accessors"][i];v=d["bufferViews"][a["bufferView"]]
        ofs=v.get("byteOffset",0)+a.get("byteOffset",0)
        dt=np.dtype({5126:"<f4",5125:"<u4",5123:"<u2",5121:"u1"}[a["componentType"]])
        dim={"SCALAR":1,"VEC2":2,"VEC3":3,"VEC4":4}[a["type"]]
        return np.ndarray((a["count"],dim),dtype=dt,buffer=b,offset=ofs,
            strides=(v.get("byteStride",dt.itemsize*dim),dt.itemsize)).copy()
    return [{k:acc(i) for k,i in {**p["attributes"],"indices":p["indices"]}.items()}
            for m in d["meshes"] for p in m["primitives"]]

def verify(root):
    base=root/"panel-module"
    reference=payload(base/"runtime.glb")
    results={}
    for name in ("panel-ao-isolated","panel-ao-moving","panel-ao-rigid"):
        d=root/name
        report=json.loads((d/"asset-report.json").read_text())
        current=payload(d/"runtime.glb")
        assert len(reference)==len(current)
        assert all(x.keys()==y.keys() and all(np.array_equal(x[k],y[k]) for k in x)
                   for x,y in zip(reference,current))
        assert all(np.array_equal(pixels(base/"finished"/(k+".png")),pixels(d/"finished"/(k+".png")))
                   for k in ("albedo","normal","roughness","metallic"))
        assert report["coverage"]["missing"]==0
        ao=json.loads((d/"raw/stage.json").read_text())["occlusion"]
        assert ao["lost"]==ao["gained"]==0
        audit=audit_packed_ao(d/"runtime.glb","AgentMesh finished atlas",
            d/"finished/metallic_roughness.png",base/"runtime.glb",True)
        assert audit["embedded_images"]==3
        results[name]=dict(coverage=report["coverage"],occlusion=ao,uv=report["uv"],audit=audit,
                           geometry_accessors_equal=True,other_channels_equal=True)
    # Existing atlas and triangle identities tell which pixels belong to each part.
    # Same single-member group must have the same measured AO in both control runs.
    with np.load(root/"panel-ao-moving"/"raw/geometry.npz",allow_pickle=False) as z:
        geom={k:z[k] for k in z.files}
    # For this panel fixture, chart triangles are tied to vertex offsets.
    from agentmesh.chartmesh import raster_charts
    offsets=geom["assembly_offsets"]
    construction=json.loads((root/"panel-ao-moving"/"construction.json").read_text())
    dial_offset=np.array(construction["translations"]["PART_2"])
    dial=(offsets[geom["vertices"][:,0]]==dial_offset).all(axis=1)
    # Rasterize all original charts with distinct masks, then restrict to occupied centres.
    dial_mask=raster_charts(geom["uv"][dial],geom["chart"][dial],512,512)>0
    iso=pixels(root/"panel-ao-isolated"/"raw/occlusion.png")
    moving=pixels(root/"panel-ao-moving"/"raw/occlusion.png")
    rigid=pixels(root/"panel-ao-rigid"/"raw/occlusion.png")
    assert np.array_equal(iso[dial_mask],moving[dial_mask])
    assert np.any(rigid[dial_mask,0]<iso[dial_mask,0])
    # No missing AO binding may pass the export audit.
    try:audit_packed_ao(base/"runtime.glb","AgentMesh finished atlas")
    except ValueError:pass
    else:raise AssertionError("No-AO baseline accepted")
    results["moving_control"]={"dial_texels":int(dial_mask.sum()),"identical_to_isolated":True,
        "rigid_dial_darkened":int((rigid[dial_mask,0]<iso[dial_mask,0]).sum())}
    return results

if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),indent=2))
