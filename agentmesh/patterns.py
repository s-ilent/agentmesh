"""Editable reusable Geometry Nodes surface pattern generators."""
from .nodegraph import make

def face_instances(name="AM face aligned motifs"):
    """Instance an external object on mesh-face centres, align local Z to
    face normal, scale uniformly, and optionally realize via downstream node.
    No automatic motif sizing or intersection guarantee."""
    return make(dict(kind="geometry",name=name,
        inputs=[dict(name="Geometry",type="NodeSocketGeometry"),
                dict(name="Motif",type="NodeSocketObject"),
                dict(name="Scale",type="NodeSocketVector",default=(1,1,1))],
        outputs=[dict(name="Geometry",type="NodeSocketGeometry")],
        nodes=[dict(id="points",type="GeometryNodeMeshToPoints",properties={"mode":"FACES"}),
               dict(id="normal",type="GeometryNodeInputNormal"),
               dict(id="store",type="GeometryNodeStoreNamedAttribute",properties={"data_type":"FLOAT_VECTOR","domain":"FACE"},defaults={"Name":"agentmesh_pattern_face_normal"}),
               dict(id="read",type="GeometryNodeInputNamedAttribute",properties={"data_type":"FLOAT_VECTOR"},defaults={"Name":"agentmesh_pattern_face_normal"}),
               dict(id="align",type="FunctionNodeAlignRotationToVector",properties={"axis":"Z"}),
               dict(id="object",type="GeometryNodeObjectInfo",defaults={"As Instance":True}),
               dict(id="instance",type="GeometryNodeInstanceOnPoints"),
               dict(id="realize",type="GeometryNodeRealizeInstances")],
        links=[["in","Geometry","store","Geometry"],["normal","Normal","store","Value"],
               ["store","Geometry","points","Mesh"],["read","Attribute","align","Vector"],
               ["in","Motif","object","Object"],["points","Points","instance","Points"],
               ["object","Geometry","instance","Instance"],["align","Rotation","instance","Rotation"],
               ["in","Scale","instance","Scale"],["instance","Instances","realize","Geometry"],
               ["realize","Geometry","out","Geometry"]]))

def radial_instances(name="AM radial array"):
    """Array of evenly spaced points around Z, with radial local X axis.
    Mesh circle supplies the positions; local tangent frame uses position."""
    return make(dict(kind="geometry",name=name,
        inputs=[dict(name="Geometry",type="NodeSocketGeometry"),
                dict(name="Count",type="NodeSocketInt",default=8,min=3,max=1024),
                dict(name="Radius",type="NodeSocketFloat",default=.1,min=.0001)],
        outputs=[dict(name="Geometry",type="NodeSocketGeometry")],
        nodes=[dict(id="circle",type="GeometryNodeMeshCircle"),
               dict(id="position",type="GeometryNodeInputPosition"),
               dict(id="align",type="FunctionNodeAlignRotationToVector",properties={"axis":"X"}),
               dict(id="instance",type="GeometryNodeInstanceOnPoints"),
               dict(id="realize",type="GeometryNodeRealizeInstances")],
        links=[["in","Count","circle","Vertices"],["in","Radius","circle","Radius"],
               ["circle","Mesh","instance","Points"],["position","Position","align","Vector"],
               ["align","Rotation","instance","Rotation"],["in","Geometry","instance","Instance"],
               ["instance","Instances","realize","Geometry"],["realize","Geometry","out","Geometry"]]))

def wire_lattice(name="AM wire lattice"):
    """Editable tubes along mesh edges. Output is separate/intersecting
    strands at junctions, not a welded watertight union."""
    return make(dict(kind="geometry",name=name,
        inputs=[dict(name="Geometry",type="NodeSocketGeometry"),
                dict(name="Radius",type="NodeSocketFloat",default=.002,min=.00001),
                dict(name="Sides",type="NodeSocketInt",default=8,min=3,max=64)],
        outputs=[dict(name="Geometry",type="NodeSocketGeometry")],
        nodes=[dict(id="edges",type="GeometryNodeMeshToCurve"),
               dict(id="profile",type="GeometryNodeCurvePrimitiveCircle"),
               dict(id="tube",type="GeometryNodeCurveToMesh",defaults={"Fill Caps":True})],
        links=[["in","Geometry","edges","Mesh"],["in","Radius","profile","Radius"],
               ["in","Sides","profile","Resolution"],["edges","Curve","tube","Curve"],
               ["profile","Curve","tube","Profile Curve"],["tube","Mesh","out","Geometry"]]))
