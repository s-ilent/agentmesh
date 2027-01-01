"""Metric finish-layout recipes on explicit clear BIM spans.

These are non-structural detail schedules, not a replacement spatial model.
The calling project retains its existing wall/slab ownership, material and
fixture tools. Coordinates are metres, Z-up; boxes have disjoint butt joints.
"""
from dataclasses import dataclass
from math import ceil, isfinite, cos, sin, radians

@dataclass(frozen=True)
class Piece:
    name: str
    bounds: tuple
    role: str
    @property
    def center(self):
        return tuple((self.bounds[i]+self.bounds[i+3])/2 for i in range(3))
    @property
    def size(self):
        return tuple(self.bounds[i+3]-self.bounds[i] for i in range(3))

def piece(name, bounds, role):
    if len(bounds)!=6 or not all(isfinite(x) for x in bounds) or any(bounds[i+3]<=bounds[i] for i in range(3)):
        raise ValueError(f'{name}: invalid metric box {bounds}')
    return Piece(name,tuple(bounds),role)

def fit_courses(start,end,pitch,*,count=None):
    """Balance nominal pitch across the actual span, with no thin end cuts."""
    if not all(isfinite(x) for x in (start,end,pitch)) or end<=start or pitch<=0:
        raise ValueError('Invalid span or nominal pitch')
    n=max(1,round((end-start)/pitch)) if count is None else count
    if isinstance(n,bool) or not isinstance(n,int) or n<=0:
        raise ValueError('Positive integral course count required')
    return tuple(start+(end-start)*i/n for i in range(n+1))

def clipping_grid(rect,pitch,*,reveal=0.,openings=()):
    """Planar panel schedule; split true apertures, nothing spans their void.

    rect and openings: (u0,v0,u1,v1). Use with metric UVs or panel solids.
    Skirting follows the same clipped wall runs via the consuming trim sweep.
    """
    x,y,X,Y=rect;u=fit_courses(x,X,pitch[0]);v=fit_courses(y,Y,pitch[1])
    if reveal<0 or reveal>=min(u[1]-u[0],v[1]-v[0]):raise ValueError('Invalid panel reveal')
    for a,b in zip(u,u[1:]):
        for c,d in zip(v,v[1:]):
            parts=[(a+reveal/2,c+reveal/2,b-reveal/2,d-reveal/2)]
            for q in openings:
                next_parts=[]
                for r in parts:next_parts.extend(subtract_rect(r,q))
                parts=next_parts
            yield from parts

def subtract_rect(rect,cut):
    a,b,c,d=rect; e,f,g,h=cut
    l,r=max(a,e),min(c,g); t,u=max(b,f),min(d,h)
    if r<=l or u<=t:return [rect]
    return [q for q in [(a,b,l,d),(r,b,c,d),(l,b,r,t),(l,u,r,d)]
            if q[2]-q[0]>1e-8 and q[3]-q[1]>1e-8]

def jamb_frame(span,sill,head,width,*,head_height=None,threshold=False,mullions=()):
    """Face rectangles outside a declared clear opening, disjoint butt joints.

    Mullions are explicit glazing divisions (never silently added to doors).
    """
    a,b=span
    head_height=width if head_height is None else head_height
    if b<=a or head<=sill or width<=0 or head_height<=0:raise ValueError('Invalid opening')
    out=[('jamb',(a-width,sill,a,head)),('jamb',(b,sill,b+width,head)),
         ('head',(a-width,head,b+width,head+head_height))]
    if threshold:out.append(('threshold',(a-width,sill-width,b+width,sill)))
    for x in sorted(mullions):
        if not a<x-width/2<x+width/2<b:raise ValueError('Mullion outside clear glazing')
        out.append(('mullion',(x-width/2,sill,x+width/2,head)))
    return out

def ceiling_bays(rect, top, *, pitch=(1.5,1.4), count=None, beam_width=.14,
                 depth=.20,recess=.075,reveal=.008,panel_depth=.025,
                 services=()):
    """Shallow clad ceiling bays below a real soffit, not an open coffer grid.

    rect is the actual covered XY rectangle. top is support undersurface.
    The paired fascia/cross rails meet with disjoint ends. Infill panels sit
    behind the lower beam datum by recess. Selected service bays receive a
    closed shallow recess, framed grille and slats; no hidden open void.
    Fixture placement is a separate existing receiver at each Bay center
    and mounting plane. Do not put a light in a service bay.
    """
    x,y,X,Y=rect
    n,m=count or (None,None)
    us=fit_courses(x,X,pitch[0],count=n);vs=fit_courses(y,Y,pitch[1],count=m)
    if not (0<recess<depth and 0<panel_depth<=depth-recess and 0<reveal<beam_width/3):
        raise ValueError('Invalid shallow ceiling section')
    if min(us[1]-us[0],vs[1]-vs[0])<=2*beam_width:raise ValueError('Beam consumes bay')
    bottom=top-depth; inset=bottom+recess
    services=set(map(tuple,services));out=[];bays=[]
    def slab(name,r,lo,hi,role):
        out.append(piece(name,(r[0],r[1],lo,r[2],r[3],hi),role))
    rails=[(x,x+beam_width)]+[(u-beam_width/2,u+beam_width/2) for u in us[1:-1]]+[(X-beam_width,X)]
    cross=[(y,y+beam_width)]+[(v-beam_width/2,v+beam_width/2) for v in vs[1:-1]]+[(Y-beam_width,Y)]
    for a,b in rails:slab('clad longitudinal rail',(a,y,b,Y),bottom,top,'beam')
    for j,(a,b) in enumerate(zip(rails,rails[1:])):
        for c,d in cross:slab('butt-ended transverse rail',(a[1],c,b[0],d),bottom,top,'beam')
        for k,(c,d) in enumerate(zip(cross,cross[1:])):
            # Backing closes the entire bay including reveals, with butt joints
            # at beam sides (no overlapping hidden volumes or coplanar faces).
            slab('reveal backing',(a[1],c[1],b[0],d[0]),inset+panel_depth,top,'backing')
            region=(a[1]+reveal,c[1]+reveal,b[0]-reveal,d[0]-reveal)
            l,t,r,u=region;cx=(l+r)/2;cy=(t+u)/2
            service=(j,k) in services
            bays.append({'index':(j,k),'rect':region,'center':(cx,cy,inset),'service':service})
            if not service:
                slab('acoustic infill',region,inset,inset+panel_depth,'panel');continue
            w=min(.54,(r-l)*.70);h=min(.30,(u-t)*.65)
            aperture=(cx-w/2,cy-h/2,cx+w/2,cy+h/2)
            for q in subtract_rect(region,aperture):
                slab('service surround',q,inset,inset+panel_depth,'panel')
            border=min(.018,w/8,h/8);A,B,C,D=aperture
            # Frame lies against panel; blade recess is shallow with back plate.
            for q in ((A,B,A+border,D),(C-border,B,C,D),
                      (A+border,B,C-border,B+border),(A+border,D-border,C-border,D)):
                slab('vent perimeter',q,inset-.004,inset+panel_depth,'metal')
            slab('vent recessed back plate',(A+border,B+border,C-border,D-border),
                 inset+panel_depth-.004,inset+panel_depth,'backing')
            rows=max(3,round((h-2*border)/.032));step=(h-2*border)/rows
            for i in range(rows):
                yy=B+border+(i+.5)*step
                slab('vent blade',(A+border,yy-step*.25,C-border,yy+step*.25),
                     inset+.008,inset+.014,'metal')
    if services!={b['index'] for b in bays if b['service']}:raise ValueError('Service bay outside ceiling')
    return out,bays

def fitted_tile_coordinate(value,start,end,pitch,phase=0):
    """Use whole courses to meet real wall/column corners on a grout line."""
    courses=fit_courses(start,end,pitch)
    return phase+(value-start)/(end-start)*(len(courses)-1)


@dataclass(frozen=True)
class StairFrame:
    """Metric local stair coordinates: +u climbs, +v is left of travel.

    Heading is counterclockwise in the world XY plane from +X.
    Use one frame for mesh geometry, slab openings, landing and clearance.
    """
    origin: tuple
    heading_deg: float = 0.0

    def __post_init__(self):
        if len(self.origin)!=2 or not all(isfinite(x) for x in (*self.origin,self.heading_deg)):
            raise ValueError("Invalid stair frame")

    @property
    def axes(self):
        a=radians(self.heading_deg % 360)
        return round(cos(a),15),round(sin(a),15)

    @property
    def affine(self):
        c,s=self.axes
        return (c,-s,s,c,*self.origin)

    def xy(self,u,v):
        c,s=self.axes
        x,y=self.origin
        return (x+c*u-s*v,y+s*u+c*v)


def switchback_layout(frame, run, width, rise, *, gap=.24, landing_depth=None):
    """Resolve two opposed flights, turning platform and upper slab opening.

    Run is the horizontal travel of EACH flight. Both flights have equal
    risers; the intermediate platform is one half-storey above the base.
    Rectangles and edge pairs are in the supplied frame's local XY.
    """
    landing_depth=width+.20 if landing_depth is None else landing_depth
    if not all(isfinite(v) for v in (run,width,rise,gap,landing_depth)):
        raise ValueError("Nonfinite switchback dimension")
    count=ceil(rise/.36)
    if rise<=0 or width<1.1 or gap<.18 or landing_depth<width+.12 or count<3 or run/count<.25:
        raise ValueError("Switchback tread, width, gap or landing insufficient")
    total=2*width+gap
    return dict(
        flights=[
            dict(origin=frame.origin,heading_deg=frame.heading_deg,run=run,width=width,
                 steps=count,rise=rise/2,base_offset=0.),
            dict(origin=frame.xy(run,total),heading_deg=frame.heading_deg+180,
                 run=run,width=width,steps=count,rise=rise/2,base_offset=rise/2)],
        landing=(run,-.09,run+landing_depth,total+.09),
        hole=(0.,-.09,run+landing_depth,total+.09),
        clearance=(-1.15,-.18,run+landing_depth+.18,total+.18),
        landing_guards=[((run+.08,-.045),(run+landing_depth-.045,-.045)),
                        ((run+landing_depth-.045,-.045),(run+landing_depth-.045,total+.045)),
                        ((run+landing_depth-.045,total+.045),(run+.08,total+.045))],
        upper_guards=[((0.,-.09),(run+landing_depth,-.09)),
                      ((run+landing_depth,-.09),(run+landing_depth,total+.09)),
                      ((run+landing_depth,total+.09),(0.,total+.09)),
                      ((0.,-.09),(0.,width+gap-.09))],
        turn_samples=[(run+landing_depth/2,total*i/8) for i in range(1,8)])


def glazing_grid(length,sill,head,width,pitch,*,transoms=(),opaque_base=False):
    """Butt-jointed frame and panel rectangles in the aperture's own plane.

    Transoms are distances above the sill, not world elevations. Opaque base
    substitutes an infill panel below the first transom without changing the
    structural opening. No overlapping frame intersections or hidden panes.
    """
    if not all(isfinite(v) for v in (length,sill,head,width,pitch,*transoms)) or min(length,width,pitch)<=0:
        raise ValueError("Invalid glazing dimensions")
    n=max(1,ceil(length/pitch))
    div=[length*i/n for i in range(n+1)]
    cuts=[sill+v for v in transoms]
    if cuts!=sorted(set(cuts)) or (opaque_base and not cuts):
        raise ValueError("Ordered unique transoms required for opaque base")
    rows=[sill+width]+[v for c in cuts for v in (c-width/2,c+width/2)]+[head-width]
    if length/n<=2*width+.05 or any(b-a<.05 for a,b in zip(rows[::2],rows[1::2])):
        raise ValueError("Glazing panel too small")
    out=jamb_frame((width,length-width),sill+width,head-width,width,
                   threshold=True,mullions=div[1:-1])
    for i,(a,b) in enumerate(zip(div,div[1:])):
        left=a+(width if i==0 else width/2)
        right=b-(width if i==n-1 else width/2)
        for c in cuts:
            out.append(("transom",(left,c-width/2,right,c+width/2)))
        for j,(lo,hi) in enumerate(zip(rows[::2],rows[1::2])):
            out.append(("spandrel" if opaque_base and j==0 else "pane",(left,lo,right,hi)))
    return out


def facade_surround(length,sill,head,width,projection,sill_projection):
    """Window surround schedule in (along wall, outward depth, height).

    All members start at the outside wall face (depth zero); the sill
    projects farther than the jambs. Butt joints do not overlap the glazing
    or each other. Transform into the resolved wall frame in the receiver.
    """
    if not all(isfinite(v) for v in (length,sill,head,width,projection,sill_projection)):
        raise ValueError("Nonfinite facade surround dimensions")
    if min(length,width,projection)>0 and head>sill and sill_projection>=projection:
        out=[]
        for role,(u,z,U,Z) in jamb_frame((0,length),sill,head,width,threshold=True):
            depth=sill_projection if role=="threshold" else projection
            out.append(piece("sill ledge" if role=="threshold" else "surround "+role,
                             (u,0,z,U,depth,Z),"trim"))
        return out
    raise ValueError("Invalid facade surround dimensions")


def pilaster_courses(width,projection,bottom,top,*,end_height=.14,flare=.045):
    """Three butt-jointed projecting blocks: plinth, shaft and capital.

    Local x is along the wall, y projects outside it, z is elevation.
    Decorative pilasters are not structural columns or engineered supports.
    """
    if not all(isfinite(v) for v in (width,projection,bottom,top,end_height,flare)):
        raise ValueError("Nonfinite pilaster dimensions")
    if min(width,projection,end_height,flare)<=0 or top-bottom<=2*end_height:
        raise ValueError("Invalid pilaster section")
    a=width/2
    return [
        piece("base",(-a-flare,0,bottom,a+flare,projection+flare,bottom+end_height),"pier"),
        piece("shaft",(-a,0,bottom+end_height,a,projection,top-end_height),"pier"),
        piece("capital",(-a-flare,0,top-end_height,a+flare,projection+flare,top),"pier"),
    ]


def post_beam_layout(span, column_size, beam_width, beam_depth, height):
    """Two posts and a beam in a local frame; span is centre-to-centre.

    Parts butt at the underside of the beam. Base datum is zero.
    Geometry is a configurable architectural assembly, not structural sizing.
    """
    if not all(isfinite(v) for v in (span,column_size,beam_width,beam_depth,height)):
        raise ValueError("Nonfinite post/beam dimensions")
    if (column_size<=0 or beam_width<=0 or beam_depth<=0 or
            span<column_size+.50 or height-beam_depth<2.15):
        raise ValueError("Insufficient column span or beam headroom")
    c=column_size/2; w=beam_width/2; top=height-beam_depth
    return [
        piece("column A",(-c,-c,0,c,c,top),"column"),
        piece("column B",(span-c,-c,0,span+c,c,top),"column"),
        piece("beam",(-c,-w,top,span+c,w,height),"beam"),
    ]


def canopy_layout(length, *, width_margin=.80, depth=2.8, setback=.30,
                  column_size=.20, height=2.90, beam_depth=.22, roof_depth=.10):
    """Independent four-post canopy: local +v points outside the wall.

    All parts butt vertically. The approach slab reaches the wall datum,
    while the overhead structure stands clear of projecting facade details.
    """
    values=(length,width_margin,depth,setback,column_size,height,beam_depth,roof_depth)
    if not all(isfinite(v) for v in values) or min(values)<=0:
        raise ValueError("Invalid canopy dimensions")
    underside=height-beam_depth-roof_depth
    if (width_margin<column_size+.15 or depth-setback<4*column_size or
            underside<2.25):
        raise ValueError("Canopy cannot preserve entrance clearance")
    x0,x1=-width_margin,length+width_margin
    c=column_size/2
    xs=(x0+c+.12,x1-c-.12)
    ys=(setback+c+.12,depth-c-.12)
    if xs[0]+c>=0 or xs[1]-c<=length:
        raise ValueError("Canopy posts obstruct doorway span")
    parts=[]
    for j,y in enumerate(ys):
        for i,x in enumerate(xs):
            parts.append(piece(f"column {j+1}-{i+1}",(x-c,y-c,0,x+c,y+c,underside),"column"))
        parts.append(piece(f"beam {j+1}",(x0,y-c,underside,x1,y+c,height-roof_depth),"beam"))
    parts.append(piece("roof",(x0,setback,height-roof_depth,x1,depth,height),"roof"))
    return dict(parts=parts,apron=(x0-.10,0,x1+.10,depth+.15),
                approach_samples=[(length*f,v) for f in (.2,.5,.8)
                                  for v in (setback/2,(setback+depth)/2,depth-.1)])


def gable_roof_section(width, pitch_deg, eave_height, skin_depth):
    """Closed gable datum over a rectangular deck; ridge on local v=0.

    Heights are vertical metres above the retained roof deck. This is an
    architectural roof shell schedule, not a rafter/load or drainage design.
    """
    from math import tan
    if not all(isfinite(v) for v in (width,pitch_deg,eave_height,skin_depth)):
        raise ValueError("Nonfinite roof section")
    if width<1.0 or not 5<=pitch_deg<=60 or not .10<=eave_height<=2.5 or not .025<=skin_depth<=.40:
        raise ValueError("Invalid gable roof section")
    slope=tan(radians(pitch_deg))
    return dict(half_width=width/2,slope=slope,eave_height=eave_height,
                skin_depth=skin_depth,ridge_height=eave_height+width/2*slope)


def gable_height(section,v):
    if abs(v)>section["half_width"]+1e-6:
        raise ValueError("Roof coordinate outside section")
    return section["eave_height"]+max(0,section["half_width"]-abs(v))*section["slope"]


def skylight_courses(rect, frame_width, mullion_pitch):
    """Disjoint frame and glazing rectangles in roof plan coordinates.

    rect is (u0,v0,u1,v1) in horizontal projection, not along-slope
    distance. The receiver lifts each rectangle to the common roof plane.
    """
    x,y,X,Y=rect
    if not all(isfinite(v) for v in (*rect,frame_width,mullion_pitch)):
        raise ValueError("Nonfinite skylight dimensions")
    if min(frame_width,mullion_pitch)<=0 or min(X-x,Y-y)<=2*frame_width+.10:
        raise ValueError("Skylight opening too small")
    n=max(1,ceil((X-x)/mullion_pitch))
    u=[x+(X-x)*i/n for i in range(n+1)]
    if u[1]-u[0]<=2*frame_width+.05:
        raise ValueError("Skylight mullion consumes glazing")
    parts=[("frame",(x,y,X,y+frame_width)),("frame",(x,Y-frame_width,X,Y)),
           ("frame",(x,y+frame_width,x+frame_width,Y-frame_width)),
           ("frame",(X-frame_width,y+frame_width,X,Y-frame_width))]
    for q in u[1:-1]:
        parts.append(("frame",(q-frame_width/2,y+frame_width,q+frame_width/2,Y-frame_width)))
    for i,(a,b) in enumerate(zip(u,u[1:])):
        parts.append(("glass",(a+(frame_width if i==0 else frame_width/2),y+frame_width,
                               b-(frame_width if i==n-1 else frame_width/2),Y-frame_width)))
    return parts


def stair_exit_guard(frame, run, width, *, layout="straight", gap=.24, landing_depth=None):
    """Continuous horizontal route connecting the upper flight edges.

    The offset returns sit on the landing beyond the slab opening.
    The curb begins 35 mm beyond the slope break. The switchback
    route runs from the outer to the inner ascending side.
    """
    if layout=="switchback":
        depth=width+.20 if landing_depth is None else landing_depth
        total=2*width+gap;end=run+depth
        path=[(0,total-.045),(-.16,total-.045),(-.16,total+.09),
              (end,total+.09),(end,-.09),(0,-.09),(0,width+gap-.09),
              (-.16,width+gap-.09),(-.16,width+gap+.045),(0,width+gap+.045)]
        curb=[(-.035,total-.045),*path[1:-1],(-.035,width+gap+.045)]
    elif layout=="straight":
        path=[(run,.045),(run+.16,.045),(run+.16,-.09),
              (-.10,-.09),(-.10,width+.09),(run+.16,width+.09),
              (run+.16,width-.045),(run,width-.045)]
        curb=[(run+.035,.045),*path[1:-1],(run+.035,width-.045)]
    else:raise ValueError("Unknown stair exit layout")
    return dict(path=[frame.xy(*p) for p in path],curb=[frame.xy(*p) for p in curb])


def door_rough_opening(segment,head,width):
    """Preserve the specified clear span; reserve actual jamb/head material."""
    import math
    (x,y),(X,Y)=segment
    L=math.hypot(X-x,Y-y)
    if L<=0 or width<=0 or head<=0:raise ValueError("Invalid door opening")
    u,v=(X-x)/L,(Y-y)/L
    return [(x-u*width,y-v*width),(X+u*width,Y+v*width)],head+width


def seated_door_frame(segment,sill,head,width,depth):
    """One U-shaped solid, mitred header corners, exact rough opening."""
    import math
    from agentmesh.curves import junction_sweep
    (x,y),(X,Y)=segment
    L=math.hypot(X-x,Y-y);u,v=(X-x)/L,(Y-y)/L
    def point(s,z):return (x+u*s,y+v*s,z)
    path=[point(-width/2,sill),point(-width/2,head+width/2),
          point(L+width/2,head+width/2),point(L+width/2,sill)]
    profile=[(-width/2,-depth/2),(width/2,-depth/2),(width/2,depth/2),(-width/2,depth/2)]
    return junction_sweep(path,profile,up=(v,-u,0),join="mitre")


def welded_glazing_grid(schedule,depth,bevel,*,seat_depth=0.,rebate=0.):
    """Reuse the established butt-jointed schedule as one connected solid."""
    import shapely as sh
    from shapely.geometry import box
    from agentmesh.profiles import rectangular_grid_extrusion
    metal=[sh.set_precision(box(*r),1e-9) for role,r in schedule if role not in ("pane","spandrel")]
    panels=[sh.set_precision(box(*r),1e-9) for role,r in schedule if role in ("pane","spandrel")]
    frame=sh.union_all(metal,grid_size=1e-9).simplify(0)
    if frame.geom_type!="Polygon" or len(frame.interiors)!=len(panels):
        raise ValueError("Frame is disconnected or loses a glazing aperture")
    if abs(sum(g.area for g in metal)-frame.area)>1e-8:
        raise ValueError("Overlapping frame schedule")
    envelope=box(*frame.bounds)
    if frame.intersection(sh.union_all(panels)).area>1e-8 or envelope.symmetric_difference(sh.union_all([frame,*panels])).area>1e-8:
        raise ValueError("Glazing schedule does not tile opening")
    data=rectangular_grid_extrusion(frame,depth,bevel,seat_depth=seat_depth,rebate=rebate)
    return data,frame


def door_pull_profile(face,center,lo,hi,*,reach=.018,radius=.006):
    """A continuous U pull with real clearance behind its grip.

    Local X is normal to the leaf, Y runs along the leaf, Z is up.
    Both end faces seat on the metal stile without penetrating it.
    """
    import math
    from agentmesh.curves import junction_sweep
    if not 0<radius<reach/2 or hi-lo<reach*4:raise ValueError("Invalid pull dimensions")
    path=[(face,center,lo),(face-reach,center,lo),(face-reach,center,hi),(face,center,hi)]
    profile=[(radius*math.cos(2*math.pi*i/16),radius*math.sin(2*math.pi*i/16)) for i in range(16)]
    return junction_sweep(path,profile,up=(0,1,0),join="mitre")
