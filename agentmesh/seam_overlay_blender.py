"""Import a host seam-overlay result as a separate explicit Blender mesh."""
import bpy,numpy as np,json
from pathlib import Path

def create(name,source,*,layer_name="UVMap"):
    """Host result contains 2D corner attributes interpreted as UV.
    Original target is not modified. No rig, material or other attribute
    assignment is inferred; target-parent barycentrics are in the JSON."""
    s=json.loads(Path(source).read_text()) if isinstance(source,(str,Path)) else source
    p=np.asarray(s["vertices"],float);f=np.asarray(s["faces"]);uv=np.asarray(s["corner_values"],float);c=np.asarray(s["chart"])
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or len(f)==0 or np.any(f<0) or np.any(f>=len(p)) or uv.shape!=(len(f),3,2) or not np.isfinite(uv).all() or c.shape!=(len(f),) or c.dtype.kind not in "iu" or np.any(c<-(2**31)) or np.any(c>=2**31):
        raise ValueError("Invalid UV overlay result")
    mesh=bpy.data.meshes.new(name);ob=None
    try:
        mesh.from_pydata(p.tolist(),[],f.tolist());mesh.update()
        if mesh.validate(verbose=False):raise ValueError("Overlay mesh required repair")
        layer=mesh.uv_layers.new(name=layer_name)
        chart=mesh.attributes.new("agentmesh_chart","INT","FACE")
        for i,face in enumerate(mesh.polygons):
            if tuple(face.vertices)!=tuple(f[i]):raise ValueError("Overlay face ordering changed")
            chart.data[i].value=int(c[i])
            for j,li in enumerate(face.loop_indices):layer.data[li].uv=tuple(uv[i,j])
        ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob)
        return ob
    except Exception:
        if ob is not None:bpy.data.objects.remove(ob,do_unlink=True)
        if mesh.users==0:bpy.data.meshes.remove(mesh)
        raise
