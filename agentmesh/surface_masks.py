"""Geometry-driven masks for editable static meshes and PBR baking.
Edge distances are analytic in local metres (not interpolated vertex masks).
Curvature is a signed, mesh-dependent discrete estimate, not calibrated wear.
"""
import math
import numpy as np
import bpy,bmesh
from .materials import _node


def edge_segments(obj, *, angle_deg=25., side='convex', max_edges=128):
    if obj.type!='MESH' or obj.modifiers or not 0<angle_deg<180 or side not in ('convex','concave','both') or type(max_edges) is not int or not 1<=max_edges<=512:
        raise ValueError('Invalid static edge-mask settings')
    bm=bmesh.new()
    try:
        bm.from_mesh(obj.data);bm.normal_update()
        if any(not e.is_manifold or not e.is_contiguous for e in bm.edges):raise ValueError('Expected closed consistently wound mesh')
        result=[]
        for e in bm.edges:
            angle=e.calc_face_angle_signed()
            if abs(angle)<math.radians(angle_deg) or side=='convex' and angle<=0 or side=='concave' and angle>=0:continue
            a,b=[tuple(v.co) for v in e.verts]
            if np.linalg.norm(np.subtract(b,a))<=1e-9:raise ValueError('Collapsed feature edge')
            result.append(tuple(sorted((a,b))))
        result=sorted(result)
        if len(result)>max_edges:raise ValueError('Geometry mask edge budget exceeded')
        return result
    finally:bm.free()


def curvature(obj):
    """Signed integrated dihedral length divided by vertex area (1/m).
    Barycentric dual area; mesh-resolution dependent near sharp creases.
    """
    bm=bmesh.new()
    try:
        bm.from_mesh(obj.data);bm.normal_update();bm.verts.index_update()
        if any(not e.is_manifold or not e.is_contiguous for e in bm.edges):raise ValueError('Expected closed consistently wound mesh')
        area=np.zeros(len(bm.verts));integral=np.zeros_like(area)
        for face in bm.faces:
            for v in face.verts:area[v.index]+=face.calc_area()/len(face.verts)
        for e in bm.edges:
            val=e.calc_face_angle_signed()*e.calc_length()/4
            for v in e.verts:integral[v.index]+=val
        if np.any(area<=1e-16):raise ValueError('Degenerate curvature support')
        values=integral/area
        if not np.isfinite(values).all():raise ValueError('Invalid curvature field')
        return values
    finally:bm.free()


def _math(t,op,a,b=None):
    n=t.nodes.new('ShaderNodeMath');n.operation=op
    for i,x in enumerate((a,b)):
        if x is None:continue
        if isinstance(x,(int,float)):n.inputs[i].default_value=x
        else:t.links.new(x,n.inputs[i])
    return n.outputs[0]


def _vec(t,op,a,b):
    n=t.nodes.new('ShaderNodeVectorMath');n.operation=op
    for i,x in enumerate((a,b)):
        sock=n.inputs['Scale'] if op=='SCALE' and i==1 else n.inputs[i]
        if isinstance(x,(tuple,list,float,int)):sock.default_value=x
        else:t.links.new(x,sock)
    return n.outputs['Value'] if op in ('DOT_PRODUCT','DISTANCE') else n.outputs['Vector']


def _remap(t,x,lo,hi,to_min,to_max):
    n=t.nodes.new('ShaderNodeMapRange');n.clamp=True;n.interpolation_type='SMOOTHSTEP'
    n.inputs['From Min'].default_value=lo;n.inputs['From Max'].default_value=hi
    n.inputs['To Min'].default_value=to_min;n.inputs['To Max'].default_value=to_max
    t.links.new(x,n.inputs['Value']);return n.outputs['Result']


def create(tree,coord,obj,spec,prefix):
    """Return scalar socket for a geometry_edge, curvature, or height mask."""
    s=dict(spec);kind=s.pop('kind')
    if obj is None:raise ValueError('Geometry mask needs explicit source object')
    if kind=='geometry_edge':
        radius=float(s.pop('radius_m'));segments=edge_segments(obj,**s)
        if not math.isfinite(radius) or radius<=0:raise ValueError('Invalid edge mask radius')
        # Group keeps the host material readable; every segment contributes
        # exact finite-segment distance in the part-local coordinate frame.
        g=bpy.data.node_groups.new(prefix+' edge distance','ShaderNodeTree')
        g.interface.new_socket(name='Position',in_out='INPUT',socket_type='NodeSocketVector')
        g.interface.new_socket(name='Mask',in_out='OUTPUT',socket_type='NodeSocketFloat')
        x=g.nodes.new('NodeGroupInput').outputs['Position'];out=g.nodes.new('NodeGroupOutput')
        d=None
        for a,b in segments:
            ab=np.subtract(b,a);v=_vec(g,'SUBTRACT',x,a)
            dot=_vec(g,'DOT_PRODUCT',v,tuple(ab));t=_math(g,'MULTIPLY',dot,1/float(ab@ab))
            t=_math(g,'MINIMUM',_math(g,'MAXIMUM',t,0.),1.)
            closest=_vec(g,'ADD',a,_vec(g,'SCALE',tuple(ab),t))
            dist=_vec(g,'DISTANCE',x,closest);d=dist if d is None else _math(g,'MINIMUM',d,dist)
        if d is None:
            n=g.nodes.new('ShaderNodeValue');n.outputs[0].default_value=0.;mask=n.outputs[0]
        else:mask=_remap(g,d,0.,radius,1.,0.)
        g.links.new(mask,out.inputs['Mask']);node=_node(tree,'ShaderNodeGroup',prefix+' edge mask');node.node_tree=g
        tree.links.new(coord.outputs['Object'],node.inputs['Position']);return node.outputs['Mask']
    if kind=='curvature':
        side=s.pop('side','convex');lo=float(s.pop('min_per_m',0));hi=float(s.pop('max_per_m'))
        if s or side not in ('convex','concave','both') or not math.isfinite(lo+hi) or not 0<=lo<hi:raise ValueError('Invalid curvature range')
        name='am_signed_curvature';values=curvature(obj)
        attr=obj.data.attributes.get(name)
        if attr is None:attr=obj.data.attributes.new(name,'FLOAT','POINT')
        elif attr.domain!='POINT' or attr.data_type!='FLOAT':raise ValueError('Reserved curvature attribute collision')
        attr.data.foreach_set('value',values.astype(np.float32));obj.data.update()
        node=_node(tree,'ShaderNodeAttribute',prefix+' curvature');node.attribute_name=name
        v=node.outputs['Fac']
        if side=='concave':v=_math(tree,'MULTIPLY',v,-1.)
        elif side=='both':v=_math(tree,'ABSOLUTE',v)
        return _remap(tree,v,lo,hi,0.,1.)
    if kind=='height':
        axis=s.pop('axis','Z');lo=float(s.pop('min_m'));hi=float(s.pop('max_m'));invert=s.pop('invert',False)
        if s or axis not in ('X','Y','Z') or type(invert) is not bool or not math.isfinite(lo+hi) or lo>=hi:raise ValueError('Invalid height mask')
        n=_node(tree,'ShaderNodeSeparateXYZ',prefix+' height');tree.links.new(coord.outputs['Object'],n.inputs[0])
        return _remap(tree,n.outputs[axis],lo,hi,1. if invert else 0.,0. if invert else 1.)
    raise ValueError('Unknown geometry mask')
