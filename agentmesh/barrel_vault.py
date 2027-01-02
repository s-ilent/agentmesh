"""Faceted circular barrel vault schedules in metric local coordinates.

Flat panes occupy chordal facets, while the cross-vault ribs follow the
whole arch as one continuous section. Longitudinal rails share the same
section stations and never intersect the transverse ribs.
"""
import math
from bisect import bisect_right


def plan(length, width, eave, depth, wall, *, spring_angle=48.,
         frame_width=.065, mullion_pitch=1.4, slope_pitch=1.0,
         glass_depth=.024, closure_pitch=1.4):
    values=(length,width,eave,depth,wall,spring_angle,frame_width,
            mullion_pitch,slope_pitch,glass_depth,closure_pitch)
    if not all(math.isfinite(v) for v in values) or not (
            1.5<=length<=60 and 1.5<=width<=40 and .06<=wall<min(length,width)/4
            and 15<=spring_angle<=70 and .045<=frame_width<=.12
            and .5<=mullion_pitch<=2.4 and .5<=slope_pitch<=2.4
            and .012<=glass_depth<=.04 and glass_depth+.012<depth
            and .5<=closure_pitch<=2.4 and eave>2*frame_width+.15):
        raise ValueError('Invalid barrel vault dimensions')
    L,W=length/2,width/2
    theta=math.radians(spring_angle); radius=W/math.sin(theta)
    count=max(4,math.ceil(2*radius*theta/slope_pitch))
    count+=count%2
    if count>80:raise ValueError('Too many vault facets')
    stations=[(radius*math.sin(a),eave+radius*(math.cos(a)-math.cos(theta)))
              for a in (-theta+2*theta*i/count for i in range(count+1))]
    stations[0]=(-W,eave);stations[-1]=(W,eave)
    facets=[]
    for i,((a,z),(b,Z)) in enumerate(zip(stations,stations[1:])):
        scale=math.hypot(b-a,Z-z)/(b-a)
        # Rails at the springing lines seat over the deck closure; shared
        # intermediate rails reserve half a face width on each facet.
        low=a+(wall if i==0 else frame_width/2/scale)
        high=b-(wall if i==count-1 else frame_width/2/scale)
        if high-low<.14:raise ValueError('Vault facet consumed by frame or bearing')
        facets.append(dict(a=a,b=b,z=z,Z=Z,low=low,high=high,scale=scale))
    n=max(1,math.ceil((length-2*wall)/mullion_pitch))
    cuts=[-L+wall+(length-2*wall)*i/n for i in range(n+1)]
    bays=[(a+(frame_width/2 if i else 0),b-(frame_width/2 if i<n-1 else 0))
          for i,(a,b) in enumerate(zip(cuts,cuts[1:]))]
    if any(b-a<.14 for a,b in bays):raise ValueError('Vault bay too short')
    ribs=[(-L,bays[0][0])]+[(a[1],b[0]) for a,b in zip(bays,bays[1:])]+[(bays[-1][1],L)]
    return dict(stations=stations,facets=facets,bays=bays,ribs=ribs,
                radius=radius,width=frame_width,glass=glass_depth,
                depth=depth,closure_pitch=closure_pitch)


def height(schedule,v):
    points=schedule['stations']
    if v<points[0][0]-1e-6 or v>points[-1][0]+1e-6:
        raise ValueError('Vault coordinate outside span')
    i=max(0,min(len(points)-2,bisect_right([p[0] for p in points],v)-1))
    a,z=points[i];b,Z=points[i+1]
    return z+(Z-z)*max(0.,min(1.,(v-a)/(b-a)))
