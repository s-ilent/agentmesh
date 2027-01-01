"""Continuous, manufactured glazed guards using the shared junction sweep."""
import math
import numpy as np
import trimesh as tm
from shapely.geometry import Polygon,box
from shapely.affinity import translate
from agentmesh.curves import junction_sweep,connected_paths,junction_section_sweep
from agentmesh.architectural_detail import StairFrame
from build import prism

# Chamfered external corners and an actual open central glazing slot.
CHANNEL=[(-.032,-.030),(.032,-.030),(.035,-.027),(.035,.027),
         (.032,.030),(.018,.030),(.018,.004),(-.018,.004),
         (-.018,.030),(-.032,.030),(-.035,.027),(-.035,-.027)]
CAP=[(x,-y) for x,y in reversed(CHANNEL)]
def rect(w,h):return [(-w/2,0),(w/2,0),(w/2,h),(-w/2,h)]

def schedule(path,closed,*,post_half=.035,pitch=1.20):
    """One post centred on every physical junction, additional bay posts.

    A short connector between two close bends receives one joined post
    rather than two overlapping stiles and a sliver of glass.
    """
    p=np.asarray(path,float)
    if closed:p=np.r_[p,p[:1]]
    distances=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    total=distances[-1]
    delta=np.diff(p,axis=0);horizontal_length=np.linalg.norm(delta[:,:2],axis=1)
    tangent=delta[:,:2]/horizontal_length[:,None];scale=np.linalg.norm(delta,axis=1)/horizontal_length
    # Allocate each post from its own incident mitre reach. Straight and
    # slope-only transitions do not inherit the largest plan corner width.
    centers={}
    for i,x in enumerate(distances[:-1] if closed else distances):
        if not closed and i in (0,len(distances)-1):reach=0.;factor=scale[0 if i==0 else -1]
        else:
            a,b=tangent[i-1],tangent[i%len(tangent)]
            cs=float(np.clip(a@b,-1,1));reach=.035*math.sqrt((1-cs)/max(1e-8,1+cs))
            factor=max(scale[i-1],scale[i%len(scale)])
        centers[x]=max(post_half,reach*factor+.006)
    for a,b in zip(distances,distances[1:]):
        n=max(1,math.ceil((b-a)/pitch))
        for i in range(1,n):centers[a+(b-a)*i/n]=post_half
    if closed:
        start=-centers[0.];end=total+start
        spans=[(x-h,x+h) for x,h in sorted(centers.items())]
    else:
        start=0.;end=total
        spans=[(max(0.,x-h),min(total,x+h)) for x,h in sorted(centers.items())]
    merged=[]
    for a,b in spans:
        if merged and a-merged[-1][1]<.025:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    if closed and len(merged)>1 and end-merged[-1][1]<.025:
        merged[0]=(merged[-1][0]-total,merged[0][1]);merged.pop()
        start=merged[0][0];end=start+total
    def at(x):
        if closed:x=x%total
        i=min(len(p)-2,max(0,int(np.searchsorted(distances,x,side="right")-1)))
        return p[i]+(p[i+1]-p[i])*((x-distances[i])/(distances[i+1]-distances[i]))
    def section(a,b):
        stations=[a,b]
        for x in distances[1:-1]:
            for off in ((-total,0,total) if closed else (0,)):
                if a+1e-7<x+off<b-1e-7:stations.append(x+off)
        if closed:
            for x in (0.,total):
                if a+1e-7<x<b-1e-7:stations.append(x)
        return [at(x).tolist() for x in sorted(set(stations))]
    parts=[];cursor=start
    for a,b in merged:
        if a-cursor>.004:parts.append(("glass",section(cursor+.0015,a-.0015)))
        parts.append(("post",section(a,b)));cursor=b
    if end-cursor>.004:parts.append(("glass",section(cursor+.0015,end-.0015)))
    return parts

def welded_frame(path,closed,bottom,top):
    # Post intervals must extend beyond the full mitre reach, even on a
    # slope. This avoids folding the channel at a section change.
    route=np.asarray(path,float)
    p=np.r_[route,route[:1]] if closed else route
    delta=np.diff(p,axis=0);length=np.linalg.norm(delta,axis=1)
    distances=np.r_[0.,np.cumsum(length)];total=distances[-1]
    parts=schedule(path,closed,post_half=.023)
    def station(q):
        along=np.clip(np.sum((np.asarray(q)-p[:-1])*delta,axis=1)/length**2,0,1)
        near=p[:-1]+delta*along[:,None]
        i=int(np.argmin(np.linalg.norm(near-q,axis=1)))
        if np.linalg.norm(near[i]-q)>1e-7:raise ValueError("Post station outside guard route")
        return float(distances[i]+along[i]*length[i])
    spans=[]
    for role,segment in parts:
        if role!="post":continue
        a,b=station(segment[0]),station(segment[-1])
        if closed and b<a:spans.extend([(a,total),(0,b)])
        else:spans.append((a,b))
    endcap=min(.008,total*.1)
    ends=[] if closed else [endcap,total-endcap]
    ticks=sorted(set(round(float(v),8) for v in [*distances,*ends,*[v for pair in spans for v in pair]]))
    def point(s):
        i=min(len(length)-1,max(0,int(np.searchsorted(distances,s,side="right")-1)))
        return (p[i]+delta[i]*np.clip((s-distances[i])/length[i],0,1)).tolist()
    active=[{0,1,2} if any(a-1e-7<(l+r)/2<b+1e-7 for a,b in spans) else {0,1}
            for l,r in zip(ticks,ticks[1:])]
    station_path=[point(s) for s in (ticks[:-1] if closed else ticks)]
    fields=[translate(Polygon(CHANNEL),yoff=bottom),translate(Polygon(CAP),yoff=top),
            box(-.014,bottom+.004,.014,top-.004)]
    if not closed:
        # Fill only the open channel slots at the exposed rail ends.
        # The cap is welded by the shared section arrangement, not laid
        # over the end of an existing solid.
        fields.extend([box(-.018,bottom+.004,.018,bottom+.030),
                       box(-.018,top-.030,.018,top-.004)])
        for i,(L,H) in enumerate(zip(ticks,ticks[1:])):
            if (L+H)/2<endcap or (L+H)/2>total-endcap:active[i].update((3,4))
    data=junction_section_sweep(station_path,fields,active,closed=closed)
    return data,parts

def receive(B,recipe,z,identity):
    results=recipe["joined_guard_result"]=[];reviews=recipe["rail_reviews"]=[]
    def emit(name,path,profile,role,*,closed=False,upright=False):
        data=junction_sweep(path,profile,closed=closed,upright=upright,mitre_limit=2.5)
        mesh=tm.Trimesh(data["vertices"],data["faces"],process=False)
        obj=B.add(identity(name),"IfcMember" if role=="Frame" else "IfcBuildingElementProxy",
                  None,0,0,z,"profile_guard",role,meshes=[mesh])
        B.products[obj.GlobalId]["profile_uv"]={k:data[k] for k in
                         ("vertices","uv","ring_size","closed","end_u","perimeter","contours")}
        return data
    def shifted(path,delta):return [[x,y,Z+delta] for x,y,Z in path]
    def guard(name,path,*,closed=False,bottom=.23,top=1.10,curb=False,feet=(),exit_curb=None):
        # A single common path defines the cap, bottom channel and infill.
        # Keep channel slots gravity-aligned along the entire spatial run.
        # Transporting a normal frame around compound stair turns can roll
        # the slot away from its upright glazing/post and expose the cavity.
        # Vertical section heights are deliberate; planar mitres are shared.
        lower=junction_sweep(shifted(path,bottom),CHANNEL,closed=closed,upright=True,mitre_limit=2.5)
        route=shifted(lower["path"],-bottom)
        data,parts=welded_frame(route,closed,bottom,top)
        metal=tm.Trimesh(data["vertices"],data["faces"],process=False)
        obj=B.add(identity(name+" welded metal frame"),"IfcMember",None,0,0,z,"profile_guard","Frame",meshes=[metal])
        B.products[obj.GlobalId]["profile_uv"]={k:data[k] for k in
                 ("uv","ring_size","closed","end_u","perimeter","contours","edge_uv")}
        B.products[obj.GlobalId]["profile_uv"]["vertices"]=data["uv_vertices"]
        # Sample the actual uninterrupted outer web, which must face up
        # on the top channel even after compound slope/plan transitions.
        samples=recipe.setdefault("rail_web_samples",[])
        points=np.asarray(route)
        if closed:points=np.r_[points,points[:1]]
        for p,q in zip(points,points[1:]):
            mid=(p+q)*.5
            samples.append(dict(name=name,origin=[mid[0],mid[1],mid[2]+top+.06],
                                direction=[0,0,-1],distance=.045,
                                target=[mid[0],mid[1],mid[2]+top+.030]))
        posts=0;panels=0
        for role,segment in parts:
            if role=="post":posts+=1;continue
            inset=.006
            emit(name+" glazing",shifted(segment,bottom+inset),rect(.018,top-bottom-2*inset),"Glass",upright=True)
            from agentmesh.assembly_hardware import rail_seal
            gasket=rail_seal()
            emit(name+" lower glazing gasket",shifted(segment,bottom),gasket,"GlazingSeal",upright=True)
            emit(name+" upper glazing gasket",shifted(segment,top),
                 [(x,-y) for x,y in reversed(gasket)],"GlazingSeal",upright=True)
            panels+=1
        if curb:
            emit(name+" joined curb",route,rect(.11,bottom-.030),"Concrete",closed=closed,upright=True)
        if exit_curb:
            emit(name+" upper perimeter curb",exit_curb,rect(.11,bottom-.030),"Concrete",upright=True)
        for i,(x,y,floor,center,dx,dy,slope) in enumerate(feet):
            # Exact sloped bearing face below the channel; foot is centred
            # on a tread rather than spanning the riser.
            n=(-dy,dx);points=[(x+dx*u+n[0]*v,y+dy*u+n[1]*v)
                               for u,v in ((-.022,-.02),(.022,-.02),(.022,.02),(-.022,.02))]
            mesh=prism(Polygon(points),0,1)
            under=center+bottom-.030
            mesh.vertices=[(X,Y,floor+(under+slope*((X-x)*dx+(Y-y)*dy)-floor)*f)
                           for X,Y,f in mesh.vertices]
            if not mesh.is_watertight or mesh.volume<=0:raise ValueError("Invalid guard support")
            B.add(identity(name+" support"),"IfcMember",None,0,0,z,"profile_guard","Frame",meshes=[mesh])
        results.append(dict(name=name,closed=closed,path=route,posts=posts,panels=panels,
                            supports=len(feet),junctions=lower["junctions"],connectors=lower["connectors"],
                            max_mitre=lower["max_mitre"],max_join_error_m=lower["max_join_error_m"],
                            connected_upper_exit=bool(exit_curb),welded_metal=True,metal_triangles=len(metal.faces),
                            glazing_gaskets=2*panels,end_caps=0 if closed else 4,
                            max_post_span_m=max(sum(math.dist(a,b) for a,b in zip(p,p[1:]))
                                                for role,p in parts if role=="post")))
    stairs=recipe.get("stairs",[])
    # Switchback flights share their authored intermediate landing. They
    # are paired by the original layout and base offset, not visual proximity.
    i=0
    while i<len(stairs):
        s=stairs[i];frame=StairFrame(tuple(s["origin"]),s.get("heading_deg",0))
        run=s["run"];width=s["width"];rise=s["rise"];count=s["steps"]
        going=run/count;step=rise/count;slope=rise/run;base=z+s.get("base_offset",0.)
        def xyz(x,y,Z):return [*frame.xy(x,y),Z]
        def feet_for(flight,side):
            f=StairFrame(tuple(flight["origin"]),flight.get("heading_deg",0))
            run=flight["run"];rise=flight["rise"];count=flight["steps"];base=z+flight.get("base_offset",0.)
            dx,dy=f.axes
            return [(*f.xy((j+.5)*run/count,side),base+(j+1)*rise/count,
                     base+(j+.5)*rise/count,dx,dy,rise/run)
                    for j in sorted(set([*range(0,count,3),count-1]))]
        if s.get("layout")=="switchback" and i+1<len(stairs):
            second=stairs[i+1];gap=s.get("gap",.24);total=2*width+gap
            depth=s.get("landing_depth",width+.20);landing_z=base+rise
            start=going*.5;end=run+depth-.055
            runs=[];supports=[]
            for label,y,Y,xcorner in (("outer",.045,total-.045,end),
                                      ("inner",width-.045,width+gap+.045,run+.12)):
                path=[xyz(start,y,base+start*slope),xyz(run,y,landing_z),
                      xyz(xcorner,y,landing_z),xyz(xcorner,Y,landing_z),
                      xyz(run,Y,landing_z),xyz(start,Y,base+2*rise-start*slope)]
                feet=feet_for(s,y)+feet_for(second,total-Y)
                dx,dy=frame.axes
                for v in (y,Y):
                    feet.append((*frame.xy(xcorner,v),landing_z,landing_z,dx,dy,0.))
                runs.append(path);supports.extend(feet)
            exit=s.get("exit_guard")
            if exit:
                upper=base+2*rise
                path=runs[0]+[[x,y,upper] for x,y in exit["path"]]+runs[1][::-1]
                guard(s["name"].rsplit(" flight ",1)[0]+" continuous guard",path,feet=supports,
                      exit_curb=[[x,y,upper] for x,y in exit["curb"]])
                reviews.append(dict(name="rail-upper-exit",eye=xyz(-.95,total*.76,upper+1.55),
                                    target=xyz(.02,total-.045,upper+.65),lens=37))
            else:
                for label,path in zip(("outer","inner"),runs):
                    guard(s["name"].rsplit(" flight ",1)[0]+" "+label+" guard",path,
                          feet=supports[:len(supports)//2] if label=="outer" else supports[len(supports)//2:])
            reviews.extend([
                dict(name="rail-plan-corner",eye=xyz(run+.64,.80,landing_z+1.48),
                     target=xyz(end,.045,landing_z+.72),lens=38),
                dict(name="rail-slope-transition",eye=xyz(run+.72,.76,landing_z+1.42),
                     target=xyz(run,.045,landing_z+.72),lens=42),
                dict(name="rail-inner-junction",eye=xyz(run+depth-.35,total*.5,landing_z+1.45),
                     target=xyz(run+.10,width+gap*.5,landing_z+.72),lens=40)])
            i+=2
        else:
            start=going*.5
            exit=s.get("exit_guard")
            if exit:
                upper=base+rise
                path=[xyz(start,.045,base+start*slope)]+[[x,y,upper] for x,y in exit["path"]]+[xyz(start,width-.045,base+start*slope)]
                guard(s["name"]+" continuous guard",path,feet=feet_for(s,.045)+feet_for(s,width-.045),
                      exit_curb=[[x,y,upper] for x,y in exit["curb"]])
                reviews.append(dict(name="rail-upper-exit",eye=xyz(run+.95,width*.55,upper+1.55),
                                    target=xyz(run,.045,upper+.65),lens=37))
            else:
                for side in (.045,width-.045):
                    path=[xyz(start,side,base+start*slope),xyz(run,side,base+rise),xyz(run+.16,side,base+rise)]
                    guard(s["name"]+" flight guard",path,feet=feet_for(s,side))
            reviews.append(dict(name="rail-slope-transition",
                                eye=xyz(run+.70,width*.60,base+rise+1.45),
                                target=xyz(run,.045,base+rise+.72),lens=38))
            i+=1
    def edge_key(e):return tuple(sorted(tuple(round(v,7) for v in p) for p in e))
    emitted={edge_key(e) for e in recipe.get("joined_exit_edges",[])}
    remaining=[e for e in recipe.get("guards",[]) if edge_key(e) not in emitted]
    for i,(path,closed) in enumerate(connected_paths(remaining)):
        guard("Upper guard run "+str(i+1),[[x,y,z] for x,y in path],
              closed=closed,bottom=.12,top=1.11,curb=True)
