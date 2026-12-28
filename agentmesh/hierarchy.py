"""Hierarchical, translation-only rectangular packing.

Morton keys use original atlas chart centres, not inferred 3D proximity.
Each subgroup is contiguous within an exclusive family rectangle. The bounded
search is heuristic: no-fit means no layout found, not a proof of infeasibility.
"""
import math

def morton(x,y):
    if min(x,y)<0: raise ValueError("Negative Morton coordinate")
    code=0
    for i in range(max(x.bit_length(),y.bit_length())):
        code|=((x>>i)&1)<<(2*i)
        code|=((y>>i)&1)<<(2*i+1)
    return code

def _split(free,x,y,a,b):
    new=[]
    for X,Y,W,H in free:
        R,B=X+W,Y+H
        if x>=R or x+a<=X or y>=B or y+b<=Y:
            new.append((X,Y,W,H));continue
        if x>X:new.append((X,Y,x-X,H))
        if x+a<R:new.append((x+a,Y,R-x-a,H))
        if y>Y:new.append((X,Y,W,y-Y))
        if y+b<B:new.append((X,y+b,W,B-y-b))
    new=sorted(set(new))
    return [r for r in new if not any(r!=s and s[0]<=r[0] and s[1]<=r[1]
             and s[0]+s[2]>=r[0]+r[2] and s[1]+s[3]>=r[1]+r[3] for s in new)]

def _options(free,a,b):
    return sorted({(min(W-a,H-b),max(W-a,H-b),y,x)
                   for x,y,W,H in free if a<=W and b<=H})

def _fixed(items,width,height):
    free=[(0,0,width,height)]; pos={}
    for key,a,b in items:
        options=_options(free,a,b)
        if not options:return None
        _,_,y,x=options[0];pos[key]=(x,y)
        free=_split(free,x,y,a,b)
    return pos

def _widths(items,width):
    area=sum(a*b for _,a,b in items)
    low=max(a for _,a,b in items)
    candidates={low,width,min(width,sum(a for _,a,b in items))}
    for ratio in (.45,.6,.75,.9,1.,1.15,1.4,1.8,2.4,3.):
        candidates.add(max(low,min(width,math.ceil(math.sqrt(area)*ratio))))
    return sorted(v for v in candidates if low<=v<=width)

def _shapes(items,width,height):
    """Return nondominated fixed-orientation block shapes with local placements."""
    out={}
    for W in _widths(items,width):
        pos=_fixed(items,W,height)
        if pos is None:continue
        a=max(pos[k][0]+w for k,w,h in items)
        b=max(pos[k][1]+h for k,w,h in items)
        out.setdefault((a,b),(a,b,pos))
    return [v for (a,b),v in sorted(out.items())
            if not any((x,y)!=(a,b) and x<=a and y<=b for x,y in out)]

def _select(shapes,ratio):
    return min(shapes,key=lambda q:(q[0]*q[1]*(1+.2*abs(math.log(q[0]/q[1]/ratio))),
                                     q[0]*q[1],q[0],q[1]))

def _block_options(groups,width,height):
    """Pack subgroup shapes into a family; retain a bounded aspect portfolio."""
    choices={}
    for ratio in (.45,.75,1.,1.5,2.2,4.):
        chosen={k:_select(shapes,ratio) for k,shapes in groups}
        items=[(k,chosen[k][0],chosen[k][1]) for k,_ in groups]
        for ordering in (items,sorted(items,key=lambda q:(-max(q[1:]),-q[1]*q[2],q[0]))):
            for a,b,pos in _shapes(ordering,width,height):
                leaves={};sub={}
                for k,(x,y) in pos.items():
                    w,h,local=chosen[k];sub[k]=(x,y,w,h)
                    for chart,(u,v) in local.items():leaves[chart]=(x+u,y+v)
                choices.setdefault((a,b),(a,b,leaves,sub))
    frontier=[v for (a,b),v in sorted(choices.items())
              if not any((x,y)!=(a,b) and x<=a and y<=b for x,y in choices)]
    return frontier

def hierarchical_pack(rects,aliases,width,height,pad,*,subgroup_size=8,beam_width=32,descriptors=None,content_weight=.5):
    """Return (chart positions, metadata), or (None, diagnostic) on no fit.

    No rotation, rescaling, or alias changes. Subgroups contain consecutive
    Morton-ranked canonical charts of one family; ordering is not a guarantee
    of monotone spatial Morton order after rectangle packing.
    """
    if not isinstance(subgroup_size,int) or subgroup_size<1 or beam_width<1:
        raise ValueError("Invalid hierarchy settings")
    groups={};dims={}
    for k,q in sorted(rects.items()):
        if aliases[k]!=k:continue
        groups.setdefault(q["family"],[]).append(k)
        dims[k]=(q["X"]-q["x"]+2*pad,q["Y"]-q["y"]+2*pad)
    portfolios={};members={}
    for fam,keys in sorted(groups.items()):
        keys.sort(key=lambda k:(morton(rects[k]["x"]+rects[k]["X"],rects[k]["y"]+rects[k]["Y"]),k))
        if descriptors is None:
            chunks=[keys[i:i+subgroup_size] for i in range(0,len(keys),subgroup_size)]
        else:
            from .locality import chunks as group_chunks
            chunks=group_chunks(keys,descriptors,subgroup_size,content_weight)
        members[fam]=chunks
        sub=[]
        for i,chunk in enumerate(chunks):
            opts=_shapes([(k,*dims[k]) for k in chunk],width,height)
            if not opts:return None,{"reason":"subgroup_no_fit","family":fam,"subgroup":i}
            sub.append((i,opts))
        opts=_block_options(sub,width,height)
        if not opts:return None,{"reason":"family_no_fit","family":fam}
        portfolios[fam]=opts
    order=sorted(groups,key=lambda f:(-sum(dims[k][0]*dims[k][1] for k in groups[f]),f))
    # Each state retains its free rectangles and concrete placements. Expand
    # all shape options, and up to three BSSF positions, with stable tie breaks.
    states=[([(0,0,width,height)],{},0)]
    for fam in order:
        next_states=[]
        for free,placed,area in states:
            for option in portfolios[fam]:
                a,b=option[:2]
                for _,_,y,x in _options(free,a,b)[:3]:
                    new=_split(free,x,y,a,b)
                    record={**placed,fam:(x,y,option)}
                    used=area+a*b
                    largest=max((w*h for _,_,w,h in new),default=0)
                    extent_x=max(xx+oo[0] for xx,yy,oo in record.values())
                    extent_y=max(yy+oo[1] for xx,yy,oo in record.values())
                    score=(used,-largest,extent_x*extent_y,len(new),tuple((f,xx,yy,oo[0],oo[1]) for f,(xx,yy,oo) in sorted(record.items())))
                    next_states.append((score,new,record,used))
        if not next_states:return None,{"reason":"atlas_no_fit","family":fam,"beam_width":beam_width}
        next_states.sort(key=lambda s:s[0])
        states=[];seen=set()
        for _,free,record,used in next_states:
            signature=tuple(free)
            if signature in seen:continue
            seen.add(signature);states.append((free,record,used))
            if len(states)>=beam_width:break
    _,placed,_=states[0]
    result={};blocks={}
    for fam,(x,y,(w,h,leaves,sub)) in sorted(placed.items()):
        blocks[fam]={"rect":[x,y,w,h],"subgroups":[]}
        for j,(a,b,W,H) in sorted(sub.items()):
            blocks[fam]["subgroups"].append({"rect":[x+a,y+b,W,H],"charts":members[fam][j]})
        for k,(a,b) in leaves.items():result[k]=(x+a+pad,y+b+pad)
    return result,{"blocks":blocks,"subgroup_size":subgroup_size,"beam_width":beam_width,
                   "family_area":sum(b["rect"][2]*b["rect"][3] for b in blocks.values()),
                   "padded_chart_area":sum(a*b for a,b in dims.values()),
                   "morton_basis":"mesh-space area-weighted centroid" if descriptors is not None else "source atlas bounding-box centres (twice integer pixel coordinate)", "content_weight":content_weight if descriptors is not None else None}
