"""Joined lighting recesses and track assemblies, in metric Z-up coordinates."""
import math
from shapely.geometry import Point, Polygon
from agentmesh.service_plan import route_frame, strip, stations
from agentmesh.suspended_ceiling import diff, union

def plan(spec,bottom):
    kind=spec["kind"]
    if kind not in ("linear","cove","track"):
        raise ValueError("Unknown lighting assembly")
    if set(spec)-{"kind","points","width","depth","power_per_m","spot_watts","spots","color"}:
        raise ValueError("Unknown lighting assembly option")
    points,tangents,_=route_frame(spec["points"])
    width=spec.get("width",{"linear":.055,"cove":.34,"track":.045}[kind])
    depth=spec.get("depth",{"linear":.065,"cove":.18,"track":.043}[kind])
    ranges={"linear":(.035,.12,.045,.12),"cove":(.24,.65,.12,.30),"track":(.035,.08,.035,.07)}
    a,b,c,d=ranges[kind]
    if not a<=width<=b or not c<=depth<=d:raise ValueError("Invalid lighting section")
    if (kind=="track" and "power_per_m" in spec) or (kind!="track" and ("spots" in spec or "spot_watts" in spec)):
        raise ValueError("Light output must match assembly kind")
    power=spec.get("spot_watts",35.) if kind=="track" else spec.get("power_per_m",60. if kind=="cove" else 40.)
    color=spec.get("color",[1.,.87,.70])
    if not 0<power<=300 or len(color)!=3 or not all(0<=x<=1 for x in color):
        raise ValueError("Invalid light output")
    outer=strip(points,width)
    layers=[];lights=[];probes=[]
    def add(label,g,lo,hi,role):
        if g.is_empty or hi<=lo:raise ValueError("Degenerate lighting layer")
        layers.append((label,g,bottom+lo,bottom+hi,role))
    def area(label,p,q,z,wide,direction,watts):
        length=math.dist(p,q)
        if length<.04:return
        lights.append(dict(id=label,position=[(p[0]+q[0])/2,(p[1]+q[1])/2,bottom+z],
                           axis=[(q[0]-p[0])/length,(q[1]-p[1])/length],
                           size_m=[length-.012,wide],direction=direction,watts=watts,color=color))
    def sample(g,offset,role):
        p=g.representative_point();probes.append((p.x,p.y,bottom+offset,role))
    if kind=="linear":
        bore=outer.buffer(-.004,join_style="mitre")
        add("recess housing",diff(outer,bore),0,depth,"Frame")
        add("recessed diffuser",bore,.014,.019,"Light")
        add("housing back",bore,depth-.006,depth,"Frame")
        for i,(p,q) in enumerate(zip(points,points[1:])):
            area(f"linear {i+1}",p,q,.012,width-.012,"down",power*math.dist(p,q))
        sample(bore,.014,"Light")
    elif kind=="cove":
        cavity=outer.buffer(-.013,join_style="mitre")
        mouth=cavity.buffer(-.060,join_style="mitre")
        # Continuous opaque lip masks the upward-facing strip from below.
        shelf=diff(cavity,mouth)
        led_outer=cavity.buffer(-.012,join_style="mitre")
        led_inner=cavity.buffer(-.035,join_style="mitre")
        led=diff(led_outer,led_inner)
        if not shelf.covers(led):raise ValueError("Cove emitter does not seat on shelf")
        add("recess walls",diff(outer,cavity),0,depth,"Ceiling")
        add("concealing shelf",shelf,0,.023,"Ceiling")
        add("upward strip",led,.023,.029,"Light")
        add("reflector soffit",cavity,depth-.013,depth,"Ceiling")
        centerline=led_outer.buffer(-.0115,join_style="mitre")
        if centerline.geom_type!="Polygon" or centerline.is_empty:
            raise ValueError("Cove turn leaves no continuous emitter route")
        route=list(centerline.exterior.coords)
        for i,(p,q) in enumerate(zip(route,route[1:])):
            area(f"cove {i+1}",p,q,.031,.018,"up",power*math.dist(p,q))
        sample(mouth,depth-.013,"Ceiling")
        sample(led,0,"Ceiling")
    else:
        bore=outer.buffer(-.005,join_style="mitre")
        add("track channel",diff(outer,bore),-.035,.013,"Frame")
        add("track back",outer,.013,depth,"Frame")
        if len(points)!=2:raise ValueError("Track spots require a straight rail")
        u,v=tangents[0];length=math.dist(*points)
        spots=spec.get("spots",[.25,.75])
        if not spots or any(not .08<=f*length<=length-.08 for f in spots) or any(abs(a-b)*length<.12 for i,a in enumerate(spots) for b in spots[i+1:]):
            raise ValueError("Track spot crosses end or adjacent head")
        for i,f in enumerate(spots):
            x,y=points[0][0]+u*f*length,points[0][1]+v*f*length
            stem=Point(x,y).buffer(.009,quad_segs=8)
            head=Point(x,y).buffer(.038,quad_segs=12)
            lens=head.buffer(-.006)
            add(f"spot {i+1} adapter",stem,-.060,.013,"Frame")
            add(f"spot {i+1} housing",diff(head,lens),-.142,-.060,"Frame")
            add(f"spot {i+1} back",lens,-.071,-.060,"Frame")
            add(f"spot {i+1} lens",lens,-.137,-.132,"Light")
            lights.append(dict(id=f"spot {i+1}",position=[x,y,bottom-.139],axis=[u,v],
                               size_m=[.05,.05],direction="down",watts=power,color=color,spot=True))
            sample(lens,-.137,"Light")
    supports=[Point(x,y) for x,y,_,_ in stations(points,1.2,margin=.12)]
    if not supports:raise ValueError("Lighting route needs a support station")
    return dict(outer=outer,layers=layers,lights=lights,probes=probes,supports=supports,
                top=bottom+depth,kind=kind)
