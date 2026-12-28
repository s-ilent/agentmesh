"""Procedural construction adapters. Metres, Blender 4.5 LTS, object mode.
External upstream sources stay in an independently provisioned directory.
"""
import os, sys, math, importlib
from pathlib import Path
import bpy, bmesh
from mathutils import Vector
from .core import select, diagnostics

def _path(name, suffix):
    p=Path(os.environ["AGENTMESH_CONSTRUCTION_SRC"])/name/suffix
    if not p.is_dir(): raise RuntimeError(f"Missing pinned dependency: {p}")
    if str(p) not in sys.path: sys.path.insert(0,str(p))
    return p

def _addon(name,suffix,module,operator):
    _path(name,suffix)
    mod=importlib.import_module(module)
    cat,op=operator.split(".")
    try: getattr(getattr(bpy.ops,cat),op).get_rna_type()
    except (RuntimeError, KeyError): mod.register()
    return mod

def _positive(*values):
    if not all(math.isfinite(v) and v>0 for v in values): raise ValueError("Expected finite positive dimensions")

def box(name, dims, location=(0,0,0), material=None):
    _positive(*dims)
    bpy.ops.mesh.primitive_cube_add(size=1,location=location)
    o=bpy.context.object; o.name=name
    for v in o.data.vertices:
        for i,d in enumerate(dims): v.co[i]*=d
    o.data.update()
    if material: o.data.materials.append(material)
    return o

def bolt_donor(name, *, diameter, length, head_diameter, head_height, pitch, minor_diameter, location=(0,0,0), material=None, segments=36):
    """Cap-head Allen screw: full geometric donor, NOT a runtime asset.
    Location is the bottom tip. Dimensions use metres; BoltFactory uses mm.
    """
    _positive(diameter,length,head_diameter,head_height,pitch,minor_diameter)
    if minor_diameter>=diameter or head_diameter<=diameter or pitch>=length or segments!=36:
        raise ValueError("Invalid bolt proportions or unsupported resolution: only 36 segments qualified")
    if not math.isclose(bpy.context.scene.unit_settings.scale_length,1):
        raise ValueError("Scene must use 1 Blender unit per metre")
    _addon("BoltFactory","BoltFactory","source","mesh.bolt_add")
    kw=dict(bf_Model_Type='bf_Model_Bolt',bf_Head_Type='bf_Head_Cap',
        bf_Bit_Type='bf_Bit_Allen',bf_Shank_Length=0,bf_Shank_Dia=diameter*1000,
        bf_Major_Dia=diameter*1000,bf_Minor_Dia=minor_diameter*1000,
        bf_Pitch=pitch*1000,bf_Thread_Length=length*1000,
        bf_Cap_Head_Dia=head_diameter*1000,bf_Cap_Head_Height=head_height*1000,
        bf_Allen_Bit_Depth=head_height*450,bf_Allen_Bit_Flat_Distance=head_diameter*450,
        bf_Div_Count=segments,location=location)
    if bpy.ops.mesh.bolt_add(**kw)!={'FINISHED'}: raise RuntimeError("BoltFactory failed")
    o=bpy.context.object; o.name=name
    d=diagnostics(o)
    if d["nonmanifold_edges"] or d["degenerate_faces"] or d["volume_m3"]<=0:
        mesh=o.data; bpy.data.objects.remove(o,do_unlink=True)
        if mesh.users==0: bpy.data.meshes.remove(mesh)
        raise RuntimeError(f"BoltFactory generated invalid donor: {d}")
    if material: o.data.materials.append(material)
    return o

def screw_runtime(name, *, diameter, height, top, material=None, segments=12):
    """Visible head proxy only; no thread or printed detail geometry.
    top is the upper surface centre in metres. Pair with a separately positioned donor.
    """
    _positive(diameter,height)
    if segments<8: raise ValueError("At least 8 radial segments")
    bpy.ops.mesh.primitive_cylinder_add(vertices=segments,radius=diameter/2,depth=height,
        location=(top[0],top[1],top[2]-height/2))
    o=bpy.context.object;o.name=name
    if material: o.data.materials.append(material)
    return o

def repeat_group():
    """OmooNodes-authored reusable Geometry Nodes group, input mesh repeated along a line."""
    _path("OmooNodes","OmooNodes/src")
    from omoonodes.builder import CustomGeometryGroup
    from omoonodes.nodes.geometry import MeshLine,InstanceOnPoints,RealizeInstances
    class Repeat(CustomGeometryGroup):
        _name="AgentMesh_RepeatLine_v1"
        def _build_group(self,tree):
            geom=tree.inputs.geometry("Geometry")
            count=tree.inputs.integer("Count", 2)
            step=tree.inputs.vector("Step",(0.01,0,0))
            result=tree.outputs.geometry("Geometry")
            line=MeshLine.offset(count=count,offset=step)
            instances=InstanceOnPoints(points=line,instance=geom)
            RealizeInstances(geometry=instances) >> result
    return Repeat.create_group()

def repeat_mesh(obj,count,step, *, apply=False):
    if not isinstance(count,int) or not 1<=count<=4096: raise ValueError("Invalid instance count")
    if len(step)!=3 or not all(math.isfinite(x) for x in step) or (count>1 and Vector(step).length==0):
        raise ValueError("Invalid repeat offset")
    select(obj)
    group=repeat_group()
    mod=obj.modifiers.new("AgentMesh repeat","NODES");mod.node_group=group
    for s in group.interface.items_tree:
        if s.item_type=="SOCKET" and s.in_out=="INPUT":
            if s.name=="Count": mod[s.identifier]=count
            if s.name=="Step": mod[s.identifier]=step
    obj.update_tag()
    if apply: bpy.ops.object.modifier_apply(modifier=mod.name)
    return obj

def dual_pattern(obj):
    """Tissue dual topology on a COPY; caller decides which surfaces need physical relief."""
    _addon("tissue","", "tissue","object.dual_mesh")
    cp=obj.copy();cp.data=obj.data.copy();cp.name=obj.name+"_dual"
    bpy.context.collection.objects.link(cp);select(cp)
    if bpy.ops.object.dual_mesh()!={'FINISHED'}: raise RuntimeError("Tissue dual failed")
    return bpy.context.object

def enclosing_sphere(objects):
    """Deterministic Simple Collider enclosing sphere over evaluated world-space vertices."""
    import random
    _path("simple_collider","")
    from simple_collider.collider_shapes.add_bounding_sphere import _welzl
    dg=bpy.context.evaluated_depsgraph_get()
    pts=[]
    for obj in objects:
        e=obj.evaluated_get(dg)
        mesh=e.to_mesh()
        try: pts.extend(e.matrix_world@v.co for v in mesh.vertices)
        finally: e.to_mesh_clear()
    if not pts: raise ValueError("No input vertices")
    # Upstream absolute tolerances are scale-dependent; normalize to a unit-scale point cloud.
    lo=Vector(tuple(min(v[i] for v in pts) for i in range(3)))
    hi=Vector(tuple(max(v[i] for v in pts) for i in range(3)))
    origin=(lo+hi)/2; scale=(hi-lo).length
    if scale==0: return origin,0.0
    normalized=[(p-origin)/scale for p in pts]
    state=random.getstate()
    try:
        random.seed(0); center,radius=_welzl(normalized)
    finally: random.setstate(state)
    center=origin+center*scale
    # Ensure containment even for upstream approximate/degenerate solutions.
    radius=max(radius*scale,max((p-center).length for p in pts))
    return center,radius

def export_node_source(group, output, name):
    """NodeToPython export; output must be an empty temporary directory."""
    p=Path(output);p.mkdir(parents=True,exist_ok=True)
    if any(p.iterdir()): raise ValueError("Export output directory must be empty")
    _addon("NodeToPython","NodeToPython","NodeToPython","ntp.export")
    scene=bpy.context.scene;slots=scene.ntp_geometry_node_group_slots
    slots.clear();slots.add().node_tree=group
    opts=scene.ntp_options;opts.mode="ADDON";opts.name=name;opts.dir_path=str(p.resolve())
    if bpy.ops.ntp.export()!={'FINISHED'}: raise RuntimeError("Node export failed")
    results=list(p.glob("*.zip"))
    if len(results)!=1: raise RuntimeError("Expected one exported source archive")
    return results[0]
