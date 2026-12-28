"""Matched reference/render sheets and localized edge-disagreement crops."""
from PIL import Image,ImageDraw
import numpy as np

def make(reference,render,diagnostics,out,*,crop_size=160,max_crops=6,manual_crops=()):
    if reference.size!=render.size:raise ValueError("Matched images must share exact dimensions")
    if type(crop_size)!=int or not 32<=crop_size<=1024 or type(max_crops)!=int or not 0<=max_crops<=12:raise ValueError("Invalid crop settings")
    w,h=reference.size;ref=reference.convert("RGB");ren=render.convert("RGB")
    uv=np.asarray(diagnostics["points_px"]);res=np.asarray(diagnostics["residual_px"])
    im=ref.copy();d=ImageDraw.Draw(im)
    # Dots avoid drawing occluded segments across gaps.
    for (x,y),r in zip(uv,res):
        if 0<=x<w and 0<=y<h:d.ellipse((x-1,y-1,x+1,y+1),fill=(80,235,210) if r<=3 else (255,150,45))
    im.save(out/"edge-overlay.png")
    # Reference detail edges that lack a nearby sampled model edge.
    # These may be texture, highlights, noise or background, not geometry.
    from scipy.ndimage import distance_transform_edt
    projected=np.zeros((h,w),bool)
    xy=np.floor(uv).astype(int);inside=(xy[:,0]>=0)&(xy[:,0]<w)&(xy[:,1]>=0)&(xy[:,1]<h)
    xy=xy[inside];projected[xy[:,1],xy[:,0]]=True
    reference_edges=diagnostics["reference_edges"]
    region=np.zeros((h,w),bool)
    if len(xy):
        lo=np.maximum(xy.min(0)-3,0);hi=np.minimum(xy.max(0)+4,[w,h])
        region[lo[1]:hi[1],lo[0]:hi[0]]=True
    unexplained=reference_edges&region&(distance_transform_edt(~projected)>5)
    detail_hint=np.array(im);detail_hint[unexplained]=[240,110,210]
    Image.fromarray(detail_hint).save(out/"reference-detail-hints.png")
    def pair(a,b,label):
        z=Image.new("RGB",(a.width+b.width, a.height+24),(24,26,30))
        z.paste(a,(0,24));z.paste(b,(a.width,24))
        dd=ImageDraw.Draw(z);dd.text((7,5),"Reference "+label,fill="white");dd.text((a.width+7,5),"Model "+label,fill="white")
        return z
    pair(ref,ren,"").save(out/"side-by-side.png")
    # Group high residual samples into nonoverlapping image tiles;
    # choose tiles with the largest mean capped discrepancy (>=3 points).
    boxes=[];tile={}
    for (x,y),r in zip(uv,res):
        if 0<=x<w and 0<=y<h:tile.setdefault((int(x)//crop_size,int(y)//crop_size),[]).append(float(r))
    # Include tiles containing reference-only detail even if no model
    # edge was sampled there. This helps expose omitted labels or recesses.
    hint_counts={}
    yy,xx=np.nonzero(unexplained)
    for x,y in zip(xx,yy):hint_counts[(int(x)//crop_size,int(y)//crop_size)]=hint_counts.get((int(x)//crop_size,int(y)//crop_size),0)+1
    keys=set(tile)|set(hint_counts)
    rank=sorted(keys,key=lambda k:(-(np.mean(np.minimum(tile.get(k,[0]),20))+min(8,hint_counts.get(k,0)/15)),k))
    for box in manual_crops:
        if len(box)!=4 or any(type(x)!=int for x in box) or not 0<=box[0]<box[2]<=w or not 0<=box[1]<box[3]<=h:raise ValueError("Invalid manual crop")
        boxes.append((tuple(box),None,"manual"))
    for x,y in rank:
        if len(boxes)>=max_crops+len(manual_crops):break
        if len(tile.get((x,y),[]))<3 and hint_counts.get((x,y),0)<8:continue
        box=(x*crop_size,y*crop_size,min(w,(x+1)*crop_size),min(h,(y+1)*crop_size))
        boxes.append((box,float(np.mean(tile[x,y])) if (x,y) in tile else None,"edge/detail hint"))
    rows=[]
    for i,(box,score,kind) in enumerate(boxes):
        a,b=ref.crop(box),ren.crop(box)
        # Same enlargement for both images, no geometric warp.
        scale=max(1,min(3,320//max(a.size)))
        a=a.resize((a.width*scale,a.height*scale),Image.Resampling.LANCZOS)
        b=b.resize(a.size,Image.Resampling.LANCZOS)
        name=f"detail-{i:02d}.png";pair(a,b,str(i+1)).save(out/name)
        rows.append(dict(file=name,bbox_xyxy=list(box),mean_edge_residual_px=score,selection=kind,reference_only_hint_pixels=int(unexplained[box[1]:box[3],box[0]:box[2]].sum())))
    return rows
