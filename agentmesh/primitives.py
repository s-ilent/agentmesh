"""Native Blender 4.5 mechanical/architectural solid primitives, in metres."""
import math
import numpy as np
import bpy,bmesh
from .core import select,diagnostics

def positive(*xs):
    if any(not math.isfinite(x) or x<=0 for x in xs):raise ValueError("Expected positive dimensions")

def solid(name,verts,faces,*,smooth_faces=()):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob)
    try:
        for i in smooth_faces:mesh.polygons[i].use_smooth=True
        bm=bmesh.new();bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free();mesh.update()
        d=diagnostics(ob)
        if d["nonmanifold_edges"] or d["degenerate_faces"] or d["volume_m3"]<=0:raise ValueError("Invalid solid: "+str(d))
        return ob
    except Exception:
        bpy.data.objects.remove(ob,do_unlink=True)
        if mesh.users==0:bpy.data.meshes.remove(mesh)
        raise

def box(name,dimensions,*,bevel=0.,segments=1):
    x,y,z=dimensions;positive(x,y,z)
    if not 0<=bevel<min(dimensions)/2 or not 1<=segments<=32:raise ValueError("Invalid bevel")
    a,b,c=x/2,y/2,z/2
    o=solid(name,[(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)],
            [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    if bevel:
        select(o);m=o.modifiers.new("Physical edge bevel","BEVEL");m.width=bevel;m.segments=segments
        bpy.ops.object.modifier_apply(modifier=m.name)
        m=o.modifiers.new("Weighted surface normals","WEIGHTED_NORMAL");m.keep_sharp=True;bpy.ops.object.modifier_apply(modifier=m.name)
    return o

def lathe(name,profile,*,segments=32):
    """Closed (radius,z) cross-section, all radii >0. Hollow rings, bushings,
    stepped knobs, flanges. Profile is a simple polygon, closed implicitly."""
    from math import tau,cos,sin
    if type(segments) is not int or not 8<=segments<=256 or len(profile)<3:raise ValueError("Invalid lathe")
    for r,z in profile:
        positive(r)
        if not math.isfinite(z):raise ValueError("Invalid height")
    # Reject self-intersecting cross section via native planar edge tests.
    validate_polygon(profile)
    n=segments;m=len(profile)
    verts=[(r*cos(tau*i/n),r*sin(tau*i/n),z) for r,z in profile for i in range(n)]
    faces=[(j*n+i,j*n+(i+1)%n,((j+1)%m)*n+(i+1)%n,((j+1)%m)*n+i) for j in range(m) for i in range(n)]
    smooth=[j*n+i for j in range(m) if abs(profile[j][1]-profile[(j+1)%m][1])>1e-12 for i in range(n)]
    return solid(name,verts,faces,smooth_faces=smooth)

def cylinder(name,radius,depth,*,segments=32):
    positive(radius,depth)
    if type(segments) is not int or not 8<=segments<=256:raise ValueError("Invalid segments")
    n=segments;v=[(radius*math.cos(math.tau*i/n),radius*math.sin(math.tau*i/n),z) for z in (-depth/2,depth/2) for i in range(n)]
    return solid(name,v,[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],smooth_faces=range(2,n+2))

def validate_polygon(points):
    if len(points)<3 or len(set(map(tuple,points)))!=len(points) or any(len(p)!=2 or not all(math.isfinite(x) for x in p) for p in points):raise ValueError("Invalid profile")
    def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def intersects(a,b,c,d):
        # Inclusive tests, including collinear contact.
        def on(a,b,c):return abs(cross(a,b,c))<1e-15 and all(min(a[k],b[k])-1e-12<=c[k]<=max(a[k],b[k])+1e-12 for k in (0,1))
        return ((cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0)
                or any((on(a,b,c),on(a,b,d),on(c,d,a),on(c,d,b))))
    n=len(points)
    for i in range(n):
        for j in range(i+1,n):
            if j in (i,(i+1)%n) or (j+1)%n==i:continue
            if intersects(points[i],points[(i+1)%n],points[j],points[(j+1)%n]):raise ValueError("Self-intersecting profile")
    if abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(points,points[1:]+points[:1])))<1e-14:raise ValueError("Zero profile area")

def extrude(name,outline,depth):
    """Simple concave XY profile extruded symmetrically along Z."""
    positive(depth);outline=list(map(tuple,outline));validate_polygon(outline)
    n=len(outline);verts=[(*p,z) for z in (-depth/2,depth/2) for p in outline]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return solid(name,verts,faces)

def rectangular_tube(name,width,height,depth,wall):
    """Hollow rectangular frame, opening along local Z; true aperture."""
    positive(width,height,depth,wall)
    if 2*wall>=min(width,height):raise ValueError("Wall closes aperture")
    outer=[(-width/2,-height/2),(width/2,-height/2),(width/2,height/2),(-width/2,height/2)]
    a,b=width/2-wall,height/2-wall;inner=[(-a,-b),(a,-b),(a,b),(-a,b)]
    verts=[(*p,z) for z in (-depth/2,depth/2) for loop in (outer,inner) for p in loop]
    faces=[]
    for i in range(4):
        j=(i+1)%4
        faces.extend([(i,j,j+8,i+8),(4+i,12+i,12+j,4+j),(i,4+i,4+j,j),(8+i,8+j,12+j,12+i)])
    return solid(name,verts,faces)

def roof(name,width,length,rise,*,style="hip"):
    """Closed rectangular roof volume, ridge parallel to local Y.
    Hip uses equal slopes on all four faces; square hips have one apex.
    Gable is an extruded triangular section. No general polygon skeleton."""
    positive(width,length,rise)
    x,y=width/2,length/2
    if style=="gable":
        v=[(-x,-y,0),(x,-y,0),(x,y,0),(-x,y,0),(0,-y,rise),(0,y,rise)]
        f=[(0,3,2,1),(0,1,4),(3,5,2),(0,4,5,3),(1,2,5,4)]
    elif style=="hip":
        if length<width:raise ValueError("Hip ridge axis Y requires length >= width; rotate the part")
        v=[(-x,-y,0),(x,-y,0),(x,y,0),(-x,y,0)]
        if abs(y-x)<=1e-10:
            v.append((0,0,rise));f=[(0,3,2,1)]+[(i,(i+1)%4,4) for i in range(4)]
        else:
            v.extend([(0,-y+x,rise),(0,y-x,rise)])
            f=[(0,3,2,1),(0,1,4),(3,5,2),(0,4,5,3),(1,2,5,4)]
    else:raise ValueError("Expected gable or hip")
    return solid(name,v,f)

def socket_fastener(name,shaft_radius,shaft_length,head_radius,head_height,socket_apothem,socket_depth,*,head_bevel=0.,segments=24):
    """One closed unthreaded socket-head fastener, head seat at local Z=0.
    True recessed hex socket, no thread geometry or mechanical rating.
    """
    positive(shaft_radius,shaft_length,head_radius,head_height,socket_apothem,socket_depth)
    if type(segments) is not int or not 12<=segments<=252 or segments%6 or not shaft_radius<head_radius or not 0<socket_depth<head_height or not 0<=head_bevel<head_height/2 or socket_apothem/math.cos(math.pi/6)>=head_radius-head_bevel:
        raise ValueError("Invalid socket fastener dimensions")
    n=segments;angles=np.arange(n)*math.tau/n
    # Regular hex with a corner at theta=0, sampled uniformly by angle.
    hex_r=socket_apothem/np.cos((angles%(math.pi/3))-math.pi/6)
    rings=[(shaft_radius,-shaft_length),(shaft_radius,0.),(head_radius,0.)]
    if head_bevel:rings.append((head_radius,head_height-head_bevel))
    rings.extend([(head_radius-head_bevel,head_height),(hex_r,head_height),(hex_r,head_height-socket_depth)])
    v=[]
    for r,z in rings:v.extend(np.column_stack([r*np.cos(angles),r*np.sin(angles),np.full(n,z)]).tolist())
    f=[tuple(reversed(range(n)))];smooth=[]
    for k in range(len(rings)-1):
        for i in range(n):
            if k==0 or k==2 or head_bevel and k==3:smooth.append(len(f))
            j=(i+1)%n;f.append((k*n+i,k*n+j,(k+1)*n+j,(k+1)*n+i))
    f.append(tuple(range((len(rings)-1)*n,len(rings)*n)))
    return solid(name,v,f,smooth_faces=smooth)

def _build(name,shape,*,factor=1.,high=False):
    kind=shape["kind"]
    def length(k):return float(shape[k])*factor
    n=int(shape.get("high_segments" if high else "low_segments",64 if high else 24))
    if kind=="socket_fastener":return socket_fastener(name,*[length(k) for k in ("shaft_radius","shaft_length","head_radius","head_height","socket_apothem","socket_depth")],head_bevel=float(shape.get("head_bevel",0))*factor,segments=n)
    if kind=="box":return box(name,[float(x)*factor for x in shape["dimensions"]],bevel=float(shape.get("bevel",0))*factor,segments=int(shape.get("high_bevel_segments" if high else "low_bevel_segments",4 if high else 1)))
    if kind=="cylinder":return cylinder(name,length("radius"),length("depth"),segments=n)
    if kind=="lathe":return lathe(name,[(r*factor,z*factor) for r,z in shape["profile"]],segments=n)
    if kind=="extrude":return extrude(name,[(x*factor,y*factor) for x,y in shape["outline"]],length("depth"))
    if kind in ("cushion","piping"):
        from .softgoods import cushion_mesh,piping_mesh
        rings=int(shape.get("high_rings" if high else "low_rings",12 if high else 5))
        v,f,rim=cushion_mesh(length("width"),length("depth"),length("thickness"),
            roundness=float(shape.get("roundness",4.)),fullness=float(shape.get("fullness",1.5)),
            segments=n,rings=rings)
        if kind=="piping":v,f=piping_mesh(v[rim],length("radius"),sides=int(shape.get("high_sides" if high else "low_sides",12 if high else 8)))
        return solid(name,v.tolist(),f,smooth_faces=range(len(f)))
    if kind=="roof":return roof(name,length("width"),length("length"),length("rise"),style=shape.get("style","hip"))
    if kind=="rectangular_tube":return rectangular_tube(name,*[length(k) for k in ("width","height","depth","wall")])
    if kind in ("sweep","cable"):
        from . import curves
        path=shape["path"]
        if isinstance(path,dict):
            mode=path["kind"]
            if mode=="bezier":path=curves.bezier(np.asarray(path["control"],float)*factor,int(path.get("samples",32)))
            elif mode=="catenary":path=curves.catenary(np.asarray(path["start"])*factor,np.asarray(path["end"])*factor,path["sag"]*factor,int(path.get("samples",32)))
            elif mode=="helix":path=curves.helix(path["radius"]*factor,path["pitch"]*factor,path["turns"],samples_per_turn=int(path.get("samples_per_turn",32)))
            else:raise ValueError("Unknown path kind")
        else:path=np.asarray(path,float)*factor
        if kind=="cable":
            radius=length("radius");positive(radius)
            profile=[(radius*math.cos(math.tau*i/n),radius*math.sin(math.tau*i/n)) for i in range(n)]
        else:profile=[(x*factor,y*factor) for x,y in shape["profile"]]
        validate_polygon(profile)
        v,f=curves.sweep_mesh(path,profile,up=shape.get("up"),scales=shape.get("scales"))
        return solid(name,v.tolist(),f,smooth_faces=range(2,len(f)) if kind=="cable" else ())
    if kind=="smooth_loft":
        from .surfacing import profile_loft
        sections=np.asarray(shape["sections"],float).copy();sections[:,:5]*=factor
        v,f,_=profile_loft(sections,segments=n,steps_per_span=int(shape.get("high_steps" if high else "low_steps",8 if high else 3)))
        return solid(name,v.tolist(),f,smooth_faces=range(2,len(f)))
    if kind=="patch_strip":
        from .patch_network import join,shell
        nets,_=join(np.asarray(shape["nets"],float)*factor,mode=shape.get("mode","c1"),
                    max_edit_m=float(shape.get("max_edit",.02/factor))*factor)
        count=int(shape.get("high_segments" if high else "low_segments",24 if high else 8))
        v,f,_=shell(nets,length("thickness"),u_segments=count,v_segments=count,mode=shape.get("mode","c1"))
        return solid(name,v.tolist(),f,smooth_faces=range(len(f)))
    if kind=="coons_shell":
        from .surfacing import patch_shell
        rails={k:np.asarray(v,float)*factor for k,v in shape["rails"].items()}
        count=int(shape.get("high_segments" if high else "low_segments",24 if high else 8))
        v,f,_=patch_shell(rails,length("thickness"),u_segments=count,v_segments=count)
        return solid(name,v.tolist(),f,smooth_faces=range(len(f)))
    if kind=="branch_skin":
        from .subdivision import branch_cage,freeze_branch
        o=branch_cage(name+".skeleton",np.asarray(shape["vertices"],float)*factor,shape["edges"],
                      np.asarray(shape["radii"],float)*factor,root=int(shape.get("root",0)),
                      levels=int(shape.get("high_levels" if high else "low_levels",3 if high else 1)))
        try:
            result,_=freeze_branch(o,name=name)
            return result
        finally:
            me=o.data;bpy.data.objects.remove(o,do_unlink=True)
            if me.users==0:bpy.data.meshes.remove(me)
    if kind=="subdivision_cage":
        from .subdivision import cage,freeze
        o=cage(name+".cage",(np.asarray(shape["vertices"],float)*factor).tolist(),shape["faces"],
               levels=int(shape.get("high_levels" if high else "low_levels",3 if high else 1)),creases=shape.get("creases",[]))
        try:
            result,_=freeze(o,name=name)
            return result
        finally:
            me=o.data;bpy.data.objects.remove(o,do_unlink=True)
            if me.users==0:bpy.data.meshes.remove(me)
    if kind=="mesh_m":
        # Explicit metre mesh, e.g. independently tessellated CAD solid.
        return solid(name,shape["vertices"],shape["faces"])
    if kind=="loft":
        from .curves import loft_mesh
        v,f=loft_mesh(np.asarray(shape["sections"],float)*factor)
        return solid(name,v.tolist(),f)
    raise ValueError("Unknown primitive "+str(kind))

def build(name,shape,*,factor=1.,high=False):
    """Build an opaque solid with optional local-coordinate subtractive cutters.
    Cutters are actual openings, never decorative graphics. The resulting
    shape must remain a closed, positively oriented manifold."""
    from .core import boolean
    o=_build(name,shape,factor=factor,high=high)
    for i,c in enumerate(shape.get("cuts",[])):
        cutter=_build(name+".cutter",c["shape"],factor=factor,high=high)
        cutter.location=tuple(float(x)*factor for x in c.get("position",[0,0,0]))
        cutter.rotation_euler=tuple(math.radians(float(x)) for x in c.get("rotation_deg",[0,0,0]))
        bpy.context.view_layer.update()
        boolean(o,cutter)
    d=diagnostics(o)
    if d["nonmanifold_edges"] or d["degenerate_faces"] or d["volume_m3"]<=0:raise ValueError("Invalid cut solid: "+name)
    return o
