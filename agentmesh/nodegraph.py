"""Small declarative, typed Blender 4.5 node-group authoring interface.

Supports geometry, shader and compositor groups. Use exact socket names or
identifiers; ambiguous names fail. The input is trusted modelling source, not
a script execution format. No eval, arbitrary Python callbacks or global addon.
"""
import bpy
from copy import deepcopy

TREES={"geometry":"GeometryNodeTree","shader":"ShaderNodeTree","compositor":"CompositorNodeTree"}
PROPERTIES={"operation","data_type","input_type","mode","domain","noise_dimensions",
            "blend_type","vector_type","clamp","use_clamp","transform_space",
            "distribution","interpolation_type","mapping","rotation_type",
            "use_clamp","use_normalize","component","axis","pivot_axis"}

def socket(collection,key):
    # Names are ergonomic; exact identifiers disambiguate overloaded sockets.
    available=[s for s in collection if getattr(s,"enabled",True) and not getattr(s,"is_unavailable",False)]
    if type(key) is int:
        if key<0 or key>=len(available):raise ValueError("Socket index outside enabled socket list")
        return available[key]
    byid=[s for s in available if s.identifier==key]
    byname=[s for s in available if s.name==key]
    if len(byid)==1:return byid[0]
    if len(byname)==1:return byname[0]
    raise ValueError("Missing or ambiguous socket: "+str(key))

def make(spec,*,groups=None):
    groups={} if groups is None else groups
    kind=spec["kind"];name=spec["name"]
    if kind not in TREES:raise ValueError("Unsupported tree kind")
    tree=bpy.data.node_groups.new(name,TREES[kind])
    try:
        for side,key in (("INPUT","inputs"),("OUTPUT","outputs")):
            seen=set()
            for s in spec.get(key,[]):
                if s["name"] in seen:raise ValueError("Duplicate interface socket")
                seen.add(s["name"])
                item=tree.interface.new_socket(name=s["name"],in_out=side,socket_type=s["type"])
                if "default" in s:item.default_value=s["default"]
                if "min" in s:item.min_value=s["min"]
                if "max" in s:item.max_value=s["max"]
                if "description" in s:item.description=s["description"]
        nodes={"in":tree.nodes.new("NodeGroupInput"),"out":tree.nodes.new("NodeGroupOutput")}
        nodes["in"].location=(-440,0);nodes["out"].location=(440,0)
        for i,row in enumerate(spec.get("nodes",[])):
            key=row["id"]
            if key in nodes:raise ValueError("Duplicate node ID")
            n=tree.nodes.new(row["type"]);n.name=key;n.label=row.get("label",key);nodes[key]=n
            n.location=tuple(row.get("location",(-180+(i%3)*200,-220*(i//3))))
            if "group" in row:
                ref=groups[row["group"]]
                if ref.bl_idname!=tree.bl_idname or not hasattr(n,"node_tree"):
                    raise ValueError("Incompatible nested group")
                n.node_tree=ref
            if set(row.get("properties",{}))-PROPERTIES:raise ValueError("Unsupported node property")
            for prop,value in row.get("properties",{}).items():setattr(n,prop,value)
            defaults=row.get("defaults",{})
            for k,v in (defaults.items() if isinstance(defaults,dict) else defaults):
                socket(n.inputs,k).default_value=v
        linked=set()
        for src,port,dst,target in spec.get("links",[]):
            a=socket(nodes[src].outputs,port);b=socket(nodes[dst].inputs,target)
            identity=(dst,b.identifier)
            if identity in linked and not b.is_multi_input:raise ValueError("Multiple links to single input")
            linked.add(identity)
            link=tree.links.new(a,b)
            if not link.is_valid:raise ValueError("Invalid node connection")
        # Reject cycles, unused required output sockets, invalid links.
        graph={k:[] for k in nodes}
        for src,_,dst,_ in spec.get("links",[]):graph[src].append(dst)
        visiting=set();done=set()
        def visit(k):
            if k in visiting:raise ValueError("Node graph cycle")
            if k in done:return
            visiting.add(k)
            for j in graph[k]:visit(j)
            visiting.remove(k);done.add(k)
        for k in graph:visit(k)
        for s in nodes["out"].inputs:
            if s.bl_idname!="NodeSocketVirtual" and not s.is_linked:raise ValueError("Unconnected output "+s.name)
        tree["agentmesh_graph_kind"]=kind
        import json
        tree["agentmesh_graph_spec"]=json.dumps(spec,allow_nan=False)
        return tree
    except Exception:
        bpy.data.node_groups.remove(tree);raise

def modifier(obj,tree,values=None):
    if tree.bl_idname!="GeometryNodeTree":raise ValueError("Expected geometry group")
    m=obj.modifiers.new(tree.name,"NODES");m.node_group=tree
    try:
        sockets={s.name:s for s in tree.interface.items_tree if s.item_type=="SOCKET" and s.in_out=="INPUT"}
        for k,v in (values or {}).items():
            if k not in sockets or sockets[k].socket_type=="NodeSocketGeometry":raise ValueError("Unknown modifier input: "+k)
            m[sockets[k].identifier]=v
        obj.update_tag()
        return m
    except Exception:
        obj.modifiers.remove(m);raise

def array_group(name="AM linear array"):
    return make(dict(kind="geometry",name=name,
        inputs=[dict(name="Geometry",type="NodeSocketGeometry"),dict(name="Count",type="NodeSocketInt",default=3,min=1,max=4096),
                dict(name="Step",type="NodeSocketVector",default=(.1,0,0))],
        outputs=[dict(name="Geometry",type="NodeSocketGeometry")],
        nodes=[dict(id="line",type="GeometryNodeMeshLine",properties={"mode":"OFFSET"}),
               dict(id="instance",type="GeometryNodeInstanceOnPoints"),
               dict(id="realize",type="GeometryNodeRealizeInstances")],
        links=[["in","Count","line","Count"],["in","Step","line","Offset"],["line","Mesh","instance","Points"],
               ["in","Geometry","instance","Instance"],["instance","Instances","realize","Geometry"],
               ["realize","Geometry","out","Geometry"]]))

def grid_instances(name="AM grid instances"):
    """Reusable planar pattern; count and spacing are independently editable."""
    return make(dict(kind="geometry",name=name,
        inputs=[dict(name="Geometry",type="NodeSocketGeometry"),
                dict(name="Columns",type="NodeSocketInt",default=4,min=2,max=256),
                dict(name="Rows",type="NodeSocketInt",default=3,min=2,max=256),
                dict(name="Width",type="NodeSocketFloat",default=.6,min=.001),
                dict(name="Height",type="NodeSocketFloat",default=.4,min=.001)],
        outputs=[dict(name="Geometry",type="NodeSocketGeometry")],
        nodes=[dict(id="grid",type="GeometryNodeMeshGrid"),dict(id="instance",type="GeometryNodeInstanceOnPoints"),
               dict(id="realize",type="GeometryNodeRealizeInstances")],
        links=[["in","Columns","grid","Vertices X"],["in","Rows","grid","Vertices Y"],
               ["in","Width","grid","Size X"],["in","Height","grid","Size Y"],
               ["grid","Mesh","instance","Points"],["in","Geometry","instance","Instance"],
               ["instance","Instances","realize","Geometry"],["realize","Geometry","out","Geometry"]]))

def grain_group(name="AM metric grain"):
    """Reusable shader mask with metre-based period and anisotropic axes."""
    return make(dict(kind="shader",name=name,
        inputs=[dict(name="Position",type="NodeSocketVector"),dict(name="Frequency",type="NodeSocketVector",default=(50,1000,1000))],
        outputs=[dict(name="Mask",type="NodeSocketFloat")],
        nodes=[dict(id="scale",type="ShaderNodeVectorMath",properties={"operation":"MULTIPLY"}),
               dict(id="noise",type="ShaderNodeTexNoise",properties={"noise_dimensions":"3D"},defaults={"Scale":1.,"Detail":2.})],
        links=[["in","Position","scale",0],["in","Frequency","scale",1],["scale","Vector","noise","Vector"],["noise","Fac","out","Mask"]]))
