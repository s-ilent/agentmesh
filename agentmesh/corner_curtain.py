"""Metric multi-plane curtain infill: joined rails, shared corner posts and fins."""
import math
from shapely.geometry import LineString, box
from shapely.affinity import affine_transform
from agentmesh.curves import junction_sweep


def plan(points, height, *, width=.065, depth=.14, glass=.028, pitch=1.35,
         transoms=(), opaque_rows=(), fins=0., outward=1):
    """Schedule butt-seated rigid members on an open XY polyline.

    Coordinates are metres; Z is local to the storey. Each horizontal rail
    is a single mitred mesh. Corner posts occupy both incident legs and
    stop at the rail shoulders. Infill and gasket rings seat between posts.
    """
    pts=[tuple(p) for p in points]
    if (len(pts)<2 or any(len(p)!=2 for p in pts) or
            not all(math.isfinite(v) for p in pts for v in p)):
        raise ValueError("Invalid curtain path")
    path=LineString(pts)
    if not path.is_simple or path.is_ring:
        raise ValueError("Curtain path must be simple and open")
    if (not 2.1<=height<=6.0 or not .045<=width<=.12 or not .08<=depth<=.25
            or not .012<=glass<=depth-.02 or not .5<=pitch<=2.4
            or not 0<=fins<=.6 or outward not in (-1,1)):
        raise ValueError("Unsupported curtain dimensions")
    lengths=[math.dist(a,b) for a,b in zip(pts,pts[1:])]
    if min(lengths)<.65:raise ValueError("Curtain leg too short")
    tangents=[((b[0]-a[0])/L,(b[1]-a[1])/L) for a,b,L in zip(pts,pts[1:],lengths)]
    transoms=list(transoms)
    if transoms!=sorted(set(transoms)) or any(not math.isfinite(z) for z in transoms):
        raise ValueError("Transoms must be finite, unique and ordered")
    bands=[(0.,width)]+[(z-width/2,z+width/2) for z in transoms]+[(height-width,height)]
    rows=[(a[1],b[0]) for a,b in zip(bands,bands[1:])]
    if any(b-a<.15 for a,b in rows):raise ValueError("Curtain row too short")
    if any(type(i) is not int or not 0<=i<len(rows) for i in opaque_rows):
        raise ValueError("Invalid spandrel row")
    # Corner shoulders clear both oblique frame faces, even at acute turns.
    shoulders=[width]
    corners=[]
    for i,(u,v) in enumerate(zip(tangents,tangents[1:]),1):
        cosine=max(-1.,min(1.,u[0]*v[0]+u[1]*v[1]))
        if cosine<-.5 or cosine>1-1e-8:
            raise ValueError("Curtain corner must turn by >0 and <=120 degrees")
        s=max(width/2,depth/2*math.sqrt((1-cosine)/(1+cosine))+.01)
        shoulders.append(s)
        x,y=pts[i]
        corners.append(LineString([(x-u[0]*s,y-u[1]*s),(x,y),(x+v[0]*s,y+v[1]*s)])
                       .buffer(depth/2,cap_style="flat",join_style="mitre"))
    shoulders.append(width)
    rails=[(f"rail-{i+1}",junction_sweep([(*p,a) for p in pts],
                [(-depth/2,0),(depth/2,0),(depth/2,b-a),(-depth/2,b-a)],
                upright=True,join="mitre",mitre_limit=2.5)) for i,(a,b) in enumerate(bands)]
    parts=[];panes=[];samples=[]
    for i,(p,q,L,(u,v)) in enumerate(zip(pts,pts[1:],lengths,tangents)):
        x,y=p
        transform=[u,-v,v,u,x,y]
        def field(a,b,c,d):return affine_transform(box(a,b,c,d),transform)
        n=math.ceil(L/pitch); stations=[L*j/n for j in range(n+1)]
        for j,s in enumerate(stations):
            if j==0 and i!=0 or j==n and i!=len(lengths)-1:continue
            a,b=(0.,width) if j==0 else (L-width,L) if j==n else (s-width/2,s+width/2)
            for k,(lo,hi) in enumerate(rows):
                parts.append((f"leg-{i+1}-post-{j+1}-row-{k+1}",field(a,-depth/2,b,depth/2),lo,hi,"Frame"))
            if fins and 0<j<n:
                a,b=s-width*.30,s+width*.30
                c,d=sorted((outward*depth/2,outward*(depth/2+fins)))
                parts.append((f"leg-{i+1}-fin-{j+1}",field(a,c,b,d),width,height-width,"SolarShade"))
        for j,(a,b) in enumerate(zip(stations,stations[1:])):
            a+=shoulders[i] if j==0 else width/2
            b-=shoulders[i+1] if j==n-1 else width/2
            if b-a<.20:raise ValueError("Curtain bay consumed by corner or post")
            for k,(lo,hi) in enumerate(rows):
                role="Spandrel" if k in opaque_rows else "Glass"
                key=f"leg-{i+1}-bay-{j+1}-row-{k+1}"
                panes.append((key,transform,(a,lo,b,hi),role))
                px=x+u*(a+b)/2;py=y+v*(a+b)/2
                nx,ny=-v*outward,u*outward
                samples.append(dict(name=key,origin=[px+nx*(depth/2+.02),py+ny*(depth/2+.02),(lo+hi)/2],
                                    direction=[-nx,-ny,0],distance=depth+.04,expected=role))
    for i,g in enumerate(corners):
        for k,(lo,hi) in enumerate(rows):
            parts.append((f"corner-{i+1}-post-row-{k+1}",g,lo,hi,"Frame"))
    return dict(path=path,rails=rails,parts=parts,panes=panes,samples=samples,
                corners=len(corners),rows=len(rows),depth=depth,glass=glass)
