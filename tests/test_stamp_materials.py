"""Exercise the existing stamp adapter with material-local face IDs and blockers."""
import copy, io, json, struct, sys, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"tests"))
from test_surface_stamps import quad
from agentmesh.stamp_glb import read, write, _decode
from agentmesh.surface_stamps import Stamp, ink_rectangle
from agentmesh.assembly import assembled_positions


def pack(doc, buf):
    buf=bytearray(buf);buf.extend(b"\0"*(-len(buf)%4))
    doc["buffers"][0]["byteLength"]=len(buf)
    js=json.dumps(doc,separators=(",",":")).encode();js+=b" "*(-len(js)%4)
    return (struct.pack("<4sII",b"glTF",2,28+len(js)+len(buf))+
            struct.pack("<I4s",len(js),b"JSON")+js+struct.pack("<I4s",len(buf),b"BIN\0")+buf)


def add_view(doc, buf, raw, target=None):
    buf.extend(b"\0"*(-len(buf)%4));offset=len(buf);buf.extend(raw)
    view=dict(buffer=0,byteOffset=offset,byteLength=len(raw))
    if target is not None:view["target"]=target
    doc["bufferViews"].append(view)
    return len(doc["bufferViews"])-1


def add_accessor(doc,buf,values,component,kind,target=None):
    view=add_view(doc,buf,values.tobytes(),target)
    a=dict(bufferView=view,componentType=component,count=len(values),type=kind)
    doc["accessors"].append(a)
    return len(doc["accessors"])-1


def fixture(*, front=False):
    p,i,uv,n,t,maps=quad()
    # A second material's geometry is either harmless or directly in front.
    doc=dict(asset={"version":"2.0"},buffers=[{}],bufferViews=[],accessors=[],
             meshes=[{"primitives":[]}],nodes=[{"mesh":0}],scenes=[{"nodes":[0]}],scene=0,
             textures=[],images=[],materials=[])
    b=bytearray()
    attrs={k:add_accessor(doc,b,np.asarray(v,dtype="<f4"),5126,s,34962)
           for k,v,s in (("POSITION",p,"VEC3"),("NORMAL",n,"VEC3"),("TANGENT",t,"VEC4"),
                         ("TEXCOORD_0",uv,"VEC2"),("TEXCOORD_1",uv,"VEC2"))}
    for row in i:
        doc["meshes"][0]["primitives"].append(dict(attributes=attrs,material=0,
             indices=add_accessor(doc,b,np.asarray(row,dtype="<u2"),5123,"SCALAR",34963)))
    # Preserve deliberately nonuniform AO and metallic bytes.
    maps["metallic_roughness"][...,0]=np.arange(128,dtype=np.uint8)[None,:]
    maps["metallic_roughness"][...,2]=np.arange(64,dtype=np.uint8)[:,None]
    for name, pixels in [*maps.items(),("other",np.full((8,8,3),127,np.uint8))]:
        f=io.BytesIO();Image.fromarray(pixels).save(f,format="PNG")
        j=add_view(doc,b,f.getvalue())
        doc["images"].append(dict(name=name,bufferView=j,mimeType="image/png"))
        doc["textures"].append(dict(source=len(doc["images"])-1))
    doc["materials"]=[dict(pbrMetallicRoughness=dict(baseColorTexture={"index":0},metallicRoughnessTexture={"index":2}),
                            normalTexture={"index":1},occlusionTexture={"index":2}),
                      dict(alphaMode="BLEND",pbrMetallicRoughness=dict(baseColorTexture={"index":3}))]
    p2=p+([0,0,.001] if front else [.05,0,0])
    pa=add_accessor(doc,b,p2.astype("<f4"),5126,"VEC3",34962)
    ia=add_accessor(doc,b,i.astype("<u2").reshape(-1),5123,"SCALAR",34963)
    doc["meshes"][0]["primitives"].append(dict(attributes={"POSITION":pa},material=1,indices=ia))
    return doc,b


def mark():
    return Stamp("rule",(.014,.006,0),(1.,0.,0.),(0.,1.,0.),(.004,.001),(0,1),
                 ink_rectangle(.008,.002,[.01]*3,roughness=.8))


def assert_preserved(before,after,selected=0):
    a,buf,attrs,faces,images,maps,*_=_decode(before.read_bytes(),selected)
    b,data,attrs2,faces2,images2,maps2,*_=_decode(after.read_bytes(),selected)
    assert images==images2 and np.array_equal(faces,faces2)
    assert all(np.array_equal(attrs[k],attrs2[k]) for k in attrs)
    assert np.array_equal(maps["metallic_roughness"][...,[0,2]],maps2["metallic_roughness"][...,[0,2]])
    assert np.array_equal(maps["normal"],maps2["normal"])
    for j,(v,w) in enumerate(zip(a["bufferViews"],b["bufferViews"])):
        if j not in images.values():
            o,q=v.get("byteOffset",0),w.get("byteOffset",0)
            assert buf[o:o+v["byteLength"]]==data[q:q+w["byteLength"]]
        v.pop("byteOffset",None);w.pop("byteOffset",None)
        if j in images.values():v.pop("byteLength");w.pop("byteLength")
    a["buffers"][0].pop("byteLength");b["buffers"][0].pop("byteLength")
    assert a==b
    return {k:np.count_nonzero(maps[k]!=maps2[k],axis=(0,1)).tolist() for k in maps}


class MultiMaterialTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.src=Path(tmp.name)/"before.glb";self.dst=Path(tmp.name)/"after.glb"
    def save(self,doc,b):self.src.write_bytes(pack(doc,b))

    def test_selected_primitives_and_other_images(self):
        doc,b=fixture();self.save(doc,b)
        with self.assertRaisesRegex(ValueError,"specify material_index"):read(self.src)
        with self.assertRaisesRegex(ValueError,"specify material_index"):write(self.src,self.dst,[mark()])
        r=write(self.src,self.dst,[mark()],material_index=0,supersample=8,gutter=4)
        self.assertEqual(r["primitive_face_ranges"],[dict(primitive=0,first_face=0,face_count=1),
                                                    dict(primitive=1,first_face=1,face_count=1)])
        self.assertEqual(r["other_primitive_blocker_triangles"],2)
        delta=assert_preserved(self.src,self.dst)
        self.assertGreater(delta["albedo"][0],0)
        self.assertGreater(delta["metallic_roughness"][1],0)
        self.assertEqual(delta["metallic_roughness"][::2],[0,0])

    def test_other_material_blocks(self):
        doc,b=fixture(front=True);self.save(doc,b)
        with self.assertRaisesRegex(ValueError,"blocked by external face"):
            write(self.src,self.dst,[mark()],material_index=0)
        self.assertFalse(self.dst.exists())

    def test_shared_texture_or_image_rejected(self):
        for alias in (False,True):
            with self.subTest(alias=alias):
                doc,b=fixture()
                if alias:doc["textures"].append({"source":0})
                doc["materials"][1]["pbrMetallicRoughness"]["baseColorTexture"]["index"]=4 if alias else 0
                self.save(doc,b)
                with self.assertRaisesRegex(ValueError,"shared"):
                    write(self.src,self.dst,[mark()],material_index=0)
                self.assertFalse(self.dst.exists())

    def test_image_view_alias_rejected(self):
        doc,b=fixture()
        doc["images"][3]["bufferView"]=doc["images"][0]["bufferView"]
        self.save(doc,b)
        with self.assertRaisesRegex(ValueError,"view shared"):write(self.src,self.dst,[mark()],material_index=0)
        self.assertFalse(self.dst.exists())

    def test_bounds_and_material_selection(self):
        doc,b=fixture();self.save(doc,b)
        with self.assertRaises(ValueError):read(self.src,material_index=9)
        doc["accessors"][0]["count"]=100000
        self.save(doc,b)
        with self.assertRaisesRegex(ValueError,"exceeds buffer view"):read(self.src,material_index=0)

    def test_single_material_default(self):
        doc,b=fixture()
        doc["meshes"][0]["primitives"]=doc["meshes"][0]["primitives"][:2]
        doc["materials"]=doc["materials"][:1]
        self.save(doc,b)
        r=write(self.src,self.dst,[mark()])
        self.assertEqual(r["material_index"],0)
        self.assertEqual(r["other_primitive_blocker_triangles"],0)
        assert_preserved(self.src,self.dst)


def panel_control(folder,dest):
    """Use the existing baked panel; split its case into two primitives, no modelling."""
    doc,b,attrs,faces,_,_=read(folder/"runtime.glb")
    tri=attrs["POSITION"][faces]
    with np.load(folder/"raw/geometry.npz",allow_pickle=False) as g:
        pos=assembled_positions(g["positions"],g["vertices"],g["assembly_offsets"])
        pos=pos[:,[0,2,1]]*[1,1,-1]
        def key(t):return tuple(sorted(map(tuple,np.rint(t*1e6).astype(int))))
        case_keys={key(pos[t]) for t in g["vertices"] if np.all(g["assembly_offsets"][t]==0)}
    case=np.array([i for i,t in enumerate(tri) if key(t) in case_keys])
    assert len(case)==44
    other=np.setdiff1d(np.arange(len(faces)),case)
    b=bytearray(b);old=doc["meshes"][0]["primitives"][0]
    prims=[]
    for rows,mat in ((case[:22],0),(case[22:],0),(other,1)):
        idx=faces[rows].astype("<u2").reshape(-1)
        ai=add_accessor(doc,b,idx,5123,"SCALAR",34963)
        doc["accessors"][ai].update(min=[int(idx.min())],max=[int(idx.max())])
        prims.append({**old,"indices":ai,"material":mat})
    doc["meshes"][0]["primitives"]=prims
    # Give the untouched control assembly its own byte-identical image copies.
    copies={}
    for j,t in enumerate(list(doc["textures"])):
        im=copy.deepcopy(doc["images"][t["source"]]);v=doc["bufferViews"][im["bufferView"]]
        off=v.get("byteOffset",0);im["bufferView"]=add_view(doc,b,bytes(b[off:off+v["byteLength"]]))
        im["name"]=im.get("name","texture")+"-controls"
        doc["images"].append(im);doc["textures"].append({**t,"source":len(doc["images"])-1})
        copies[j]=len(doc["textures"])-1
    mat=copy.deepcopy(doc["materials"][0]);mat["name"]="Control assembly"
    for t in (mat["normalTexture"],mat["occlusionTexture"],mat["pbrMetallicRoughness"]["baseColorTexture"],
              mat["pbrMetallicRoughness"]["metallicRoughnessTexture"]):
        t["index"]=copies[t["index"]]
    doc["materials"].append(mat)
    dest.mkdir(parents=True,exist_ok=False)
    src=dest/"multi.glb";dst=dest/"multi-stamped.glb";src.write_bytes(pack(doc,b))
    _,_,a,i,_,_=read(src,material_index=0)
    tri=a["POSITION"][i];n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);n/=np.linalg.norm(n,axis=1)[:,None]
    ids=tuple(map(int,np.where((np.max(abs(tri[:,:,1]-.006),axis=1)<2e-6)&(n[:,1]>.999))[0]))
    s=Stamp("edge-mark",(-.05,.006,-.0425),(1,0,0),(0,0,-1),(.008,.0015),ids,
            ink_rectangle(.016,.003,[.7,.3,.06],roughness=.31))
    r=write(src,dst,[s],material_index=0,supersample=8,gutter=12)
    r["changed_channels"]=assert_preserved(src,dst)
    assert r["changed_channels"]=={"albedo":[312,312,312],"normal":[0,0,0],"metallic_roughness":[0,312,0]}
    return r


if __name__=="__main__":
    if len(sys.argv)==3:
        print(json.dumps(panel_control(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
    else:
        unittest.main()
