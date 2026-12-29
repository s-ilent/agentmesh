"""Dependency-ordered scene and organ composition. Uses existing generator adapters."""
import json, re, shutil, math
from pathlib import Path
import numpy as np
from plant_mesh import load, metrics, export_glb, import_mesh

def select(parts,kinds=None):
    chosen=[x for x in parts if kinds is None or x['kind'] in kinds]
    if not chosen:raise ValueError(f'No parts for selection {kinds}')
    return chosen

def write_parts(out,parts,engine='composition',recipe=None):
    out=Path(out);out.mkdir(exist_ok=True,parents=True);rows=[]
    for i,p in enumerate(parts):
        name=f'part{i:04d}'
        for k in ('position','normal','uv','index','color'):
            if p[k] is not None:np.asarray(p[k],dtype='<u4' if k=='index' else '<f4').tofile(out/f'{name}_{k}.bin')
        maps={}
        for k,arr in p['textures'].items():
            arr=np.asarray(arr,np.uint8);arr.tofile(out/f'{name}_tex_{k}.bin');maps[k]=[arr.shape[1],arr.shape[0]]
        rows.append(dict(name=name,kind=p['kind'],vertices=len(p['position']),triangles=len(p['index']),
            instances=p.get('instances',1),vertexColor=p['color'] is not None,maps=maps,alpha=p['alpha'],
            materialMode=p['materialMode'],baseColor=p['baseColor'],label=p.get('label',p['name'])))
    (out/'manifest.json').write_text(json.dumps(dict(engine=engine,recipe=recipe or {},lod=0,parts=rows),indent=2))
    return load(out)[1]

def dependencies(node):
    result=[]
    for key in ('source','support','attach'):
        value=node.get(key)
        if isinstance(value,dict) and 'component' in value:result.append(value['component'])
    return result

def order(nodes):
    done=[];visiting=set()
    def visit(k):
        if k in done:return
        if k in visiting:raise ValueError(f'Composition dependency cycle at {k}')
        if k not in nodes:raise ValueError(f'Unknown component {k}')
        visiting.add(k)
        for d in dependencies(nodes[k]):visit(d)
        visiting.remove(k);done.append(k)
    for k in nodes:visit(k)
    return done

def rotation(q):
    q=np.asarray(q,float)
    if q.shape!=(4,) or not np.isfinite(q).all() or np.linalg.norm(q)<1e-9:raise ValueError('Invalid quaternion')
    x,y,z,w=q/np.linalg.norm(q)
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])

def yaw_matrix(yaw):
    a=math.radians(float(yaw));return np.array([[math.cos(a),0,math.sin(a)],[0,1,0],[-math.sin(a),0,math.cos(a)]])

def transform(parts,placements):
    """Batch transformed instances per source part. Normals rotate, UV/material unchanged."""
    if not placements:raise ValueError('No attachment placements')
    if sum(len(p['index']) for p in parts)*len(placements)>2_000_000:raise ValueError('Component exceeds 2 million triangle budget; reduce instances or donor LOD')
    out=[]
    for p in parts:
        pos=[];norm=[]
        for origin,R,scale in placements:
            sc=np.broadcast_to(np.asarray(scale,float),(3,))
            pos.append((p['position']*sc)@R.T+origin)
            normal=(p['normal']/sc)@R.T
            norm.append(normal/np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-12))
        n=len(p['position']);N=len(placements)
        out.append(dict(p,position=np.concatenate(pos).astype('<f4'),normal=np.concatenate(norm).astype('<f4'),
            uv=np.tile(p['uv'],(N,1)),index=np.concatenate([p['index']+i*n for i in range(N)]).astype('<u4'),
            color=None if p['color'] is None else np.tile(p['color'],(N,1)),instances=p.get('instances',1)*N))
    return out

def surface_anchors(parts,config):
    """Area-weighted surface placement, not inferred botanical junctions."""
    rng=np.random.default_rng(config.get('seed',42));count=int(config.get('count',1))
    if not 1<=count<=256:raise ValueError('Surface count must be 1..256')
    triangles=np.concatenate([p['position'][p['index']] for p in parts])
    cross=np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]);area=np.linalg.norm(cross,axis=1)
    normal=cross/np.maximum(area[:,None],1e-12)
    mask=area>1e-10
    if 'min_y' in config:mask&=(triangles[:,:,1].min(1)>=float(config['min_y']))
    if 'max_y' in config:mask&=(triangles[:,:,1].max(1)<=float(config['max_y']))
    if 'min_normal_y' in config:mask&=(normal[:,1]>=float(config['min_normal_y']))
    if not mask.any():raise ValueError('No surface triangles meet attachment filters')
    indices=np.flatnonzero(mask);choices=rng.choice(indices,size=count,p=area[indices]/area[indices].sum())
    uv=rng.random((count,2));uv[uv.sum(1)>1]=1-uv[uv.sum(1)>1]
    pts=triangles[choices,0]+uv[:,0,None]*(triangles[choices,1]-triangles[choices,0])+uv[:,1,None]*(triangles[choices,2]-triangles[choices,0])
    return [dict(position=p.tolist(),normal=n.tolist(),size=1) for p,n in zip(pts,normal[choices])]

def placements(anchors,config,parts):
    rng=np.random.default_rng(config.get('seed',42));mode=config.get('mode','surface')
    align=config.get('align','native' if mode=='leaf_anchors' else 'upright')
    stride=int(config.get('stride',1))
    if stride<1:raise ValueError('stride must be positive')
    anchors=anchors[::stride]
    if 'min_y' in config:anchors=[a for a in anchors if a['position'][1]>=config['min_y']]
    if 'max_y' in config:anchors=[a for a in anchors if a['position'][1]<=config['max_y']]
    if 'kind' in config:anchors=[a for a in anchors if a.get('kind')==config['kind']]
    count=int(config.get('count',len(anchors)))
    if count<1 or count>2048:raise ValueError('Attachment count must be 1..2048; use stride')
    if count<len(anchors):
        anchors=[anchors[i] for i in sorted(rng.choice(len(anchors),count,replace=False))]
    if not anchors:raise ValueError('No valid attachment points')
    size=float(config.get('scale',1));offset=float(config.get('offset',0))
    if not math.isfinite(size) or size<=0 or not math.isfinite(offset):raise ValueError('Invalid attachment scale/offset')
    if config.get('size_mode','fixed') not in ('fixed','native'):raise ValueError('size_mode must be fixed or native')
    native=config.get('size_mode','fixed')=='native'
    if native and mode!='leaf_anchors':raise ValueError('Native size mode is defined only for leaf anchors')
    dims=metrics(parts)['dimensions_xyz'];extent=dims[1]
    if native and extent<1e-8:raise ValueError('Organ must have positive +Y extent')
    result=[]
    for a in anchors:
        if align=='native':
            if 'quaternion' not in a:raise ValueError('Native orientation unavailable')
            R=rotation(a['quaternion'])
        elif align=='upright':R=yaw_matrix(rng.uniform(0,360))
        elif align=='normal':
            if 'normal' not in a:raise ValueError('Surface normal unavailable')
            y=np.array(a['normal']);helper=np.array([0,0,1]) if abs(y[2])<.95 else np.array([1,0,0])
            x=np.cross(y,helper);x/=np.linalg.norm(x);R=np.column_stack([x,y,np.cross(x,y)])
        else:raise ValueError('align must be native, upright or normal')
        origin=np.asarray(a['position'])+offset*R[:,1]
        factor=size*(a['size']/extent if native else 1)
        if native and 'width' in a and dims[0]>1e-8:
            factor=np.array([size*a['width']/dims[0],factor,factor])
        result.append((origin,R,factor))
    return result

def isolate_organ(part,island,frame):
    """Explicit indexed connected island, transformed into native leaf-local coordinates."""
    faces=part['index'];N=len(part['position'])
    # Union-find over indexed vertices, ordered by first vertex in each island.
    parent=np.arange(N)
    def find(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]];x=parent[x]
        return int(x)
    for a,b,c in faces:
        ra,rb,rc=find(a),find(b),find(c)
        parent[rb]=ra;parent[rc]=ra
    labels=np.array([find(i) for i in range(N)])
    roots,first=np.unique(labels,return_index=True);used=set(labels[faces[:,0]].tolist())
    roots=[int(roots[i]) for i in np.argsort(first) if roots[i] in used]
    if not isinstance(island,int) or not 0<=island<len(roots):raise ValueError(f'Island index out of range (0..{len(roots)-1})')
    f=faces[labels[faces[:,0]]==roots[island]];ids,ix=np.unique(f.reshape(-1),return_inverse=True)
    R=rotation(frame['quaternion']);local=(part['position'][ids]-frame['position'])@R
    length=float(frame['size']);width=float(frame.get('width',length))
    lo=local.min(0);hi=local.max(0)
    if length<=0 or width<=0 or lo[1]<-.4*length or lo[1]>.4*length or hi[1]<.35*length or hi[1]>1.6*length or max(abs(lo[0]),abs(hi[0]))>width*1.2:
        raise ValueError('Selected island does not agree with native anchor; choose matching island/frame')
    return dict(part,kind='leaf',position=local.astype('<f4'),normal=(part['normal'][ids]@R).astype('<f4'),
                uv=part['uv'][ids],index=ix.reshape(-1,3).astype('<u4'),
                color=None if part['color'] is None else part['color'][ids],instances=1)

def compose(document,base,out):
    from plant import generate,get_spec,envelope,bridge,save,merge
    from support import placement
    document=json.loads(json.dumps(document));base=Path(base).resolve();out=Path(out).resolve()
    if document.get('format')!='plant-composition/1':raise ValueError('Expected plant-composition/1')
    nodes=document.get('components')
    if not isinstance(nodes,dict) or not 1<=len(nodes)<=64:raise ValueError('Supply 1..64 named components')
    for k,n in nodes.items():
        if not re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,47}',k) or not isinstance(n,dict):raise ValueError('Invalid component name or definition')
        if sum(x in n for x in ('recipe','mesh','source','preset'))!=1:raise ValueError(f'{k}: exactly one recipe, preset, mesh or source required')
        if 'attach' in n and (not isinstance(n['attach'],dict) or 'component' not in n['attach']):raise ValueError(f'{k}: attach requires component')
        if 'attach' in n and 'support' in n:raise ValueError(f'{k}: attachment and support chaining are separate operations')
    sequence=order(nodes)
    if out.exists():raise FileExistsError(f'Output exists: {out}')
    out.mkdir(parents=True)
    built={};report={};emitted=[]
    def file(path):
        q=(base/Path(path)).resolve()
        if not q.is_file():raise ValueError(f'Missing input {q}')
        return q
    def ref(value):
        return select(built[value['component']]['parts'],value.get('kinds'))
    def support(value,folder):
        if isinstance(value,str):return file(value)
        selected=ref(value);path=folder/'host.glb';export_glb(selected,path);return path
    try:
        for k in sequence:
            n=nodes[k];folder=out/'components'/k;folder.mkdir(parents=True)
            anchors={};parts=None
            place=placement(n.get('origin',[0,0,0]),n.get('yaw',0),n.get('scale',1))
            attached=n.get('attach')
            if attached and place!=dict(origin=[0,0,0],yaw=0,scale=1):raise ValueError('Use attach.scale/offset/align for attached components, not component placement')
            generated='recipe' in n or 'preset' in n
            if generated:
                if 'preset' in n:
                    pr=n['preset'];spec=envelope(pr['engine'],bridge(pr['engine'],'recipe',{'species':pr['species'],'seed':pr.get('seed',42)}))
                    spec['recipe']=merge(spec['recipe'],pr.get('overrides',{}))
                else:
                    spec=get_spec(file(n['recipe'])) if isinstance(n['recipe'],str) else n['recipe']
                    if spec.get('format')!='plant-toolkit/1':raise ValueError('Invalid inline recipe')
                host=support(n['support'],folder) if 'support' in n else None
                result=generate(spec,folder/'native',int(n.get('lod',0)),file(n['leaf']) if n.get('leaf') else None,file(n['bark']) if n.get('bark') else None,
                    place['origin'],place['yaw'],place['scale'],bool(n.get('show_support',False)),host)
                parts=load(folder/'native')[1]
                if n.get('emit_support'):
                    if host:raise ValueError('Emit an imported/generated host once as its own component, not via emit_support')
                    ctx=folder/'native'/'context'
                    if not ctx.exists():raise ValueError('No generated support; enable show_support on a trellis recipe')
                    parts+=load(ctx)[1]
                ap=folder/'native'/'anchors.json'
                if ap.exists():anchors=json.loads(ap.read_text())
                save(folder/'effective_recipe.json',json.loads((folder/'native'/'plant.json').read_text()))
            elif 'mesh' in n:
                if 'support' in n:raise ValueError('Mesh components cannot grow on a support')
                import_mesh(file(n['mesh']),folder/'imported',n.get('up','y'));parts=load(folder/'imported')[1]
                if 'kind' in n:parts=[dict(p,kind=n['kind']) for p in parts]
            else:
                if 'support' in n:raise ValueError('Source components cannot grow on a support')
                parts=ref(n['source'])
                if 'island' in n['source']:
                    if len(parts)!=1:raise ValueError('Organ isolation requires exactly one selected mesh part')
                    frames=built[n['source']['component']]['anchors'].get('leaf_anchors',[])
                    anchor=n['source'].get('anchor',n['source']['island'])
                    if not isinstance(anchor,int) or not 0<=anchor<len(frames):raise ValueError('Native leaf anchor out of range')
                    parts=[isolate_organ(parts[0],n['source']['island'],frames[anchor])]
            parts=select(parts,n.get('include'))
            attachment_count=0
            if attached:
                target=built[attached['component']];mode=attached.get('mode','surface')
                if mode=='surface':points=surface_anchors(select(target['parts'],attached.get('kinds')),attached)
                elif mode in ('leaf_anchors','branch_tips','branch_junctions'):
                    points=target['anchors'].get(mode)
                    if points is None:raise ValueError(f'{mode} unavailable from {attached["component"]}; native EZ-Tree or supported TreeGen leaf frames only')
                elif mode=='explicit':points=attached['points']
                else:raise ValueError('Unknown attachment mode '+mode)
                xforms=placements(points,attached,parts);attachment_count=len(xforms)
                save(folder/'attachments.json',[dict(position=o.tolist(),rotation=R.tolist(),scale=np.asarray(s).tolist()) for o,R,s in xforms])
                parts=transform(parts,xforms);anchors={}
            elif not generated:
                parts=transform(parts,[(np.asarray(place['origin']),yaw_matrix(place['yaw']),place['scale'])])
            # Component-local material replacement retains native UVs; no automatic atlas remapping.
            for kind,path in n.get('materials',{}).items():
                from PIL import Image
                tex=np.asarray(Image.open(file(path)).convert('RGBA'))[::-1].copy()
                if not any(p['kind']==kind for p in parts):raise ValueError('No material slot '+kind)
                parts=[dict(p,textures={'albedo':tex},materialMode='user-supplied composition texture') if p['kind']==kind else p for p in parts]
            parts=[dict(x,label=k+'/'+x.get('label',x['name'])) for x in parts]
            built[k]={'parts':parts,'anchors':anchors}
            row=metrics(parts);row.update(emit=n.get('emit',True),dependencies=dependencies(n),attachment_count=attachment_count,
                 anchor_counts={key:len(v) for key,v in anchors.items()})
            report[k]=row
            if row['emit']:emitted.extend(parts)
            if sum(len(x['index']) for x in emitted)>4_000_000:raise ValueError('Scene exceeds 4 million triangle budget')
            if n.get('export_component'):export_glb(parts,folder/'component.glb')
        if not emitted:raise ValueError('No emitted components')
        emitted=write_parts(out,emitted,recipe=document)
        export_glb(emitted,out/'plant.glb')
        save(out/'composition.json',document)
        info=metrics(emitted);info.update(engine='composition',order=sequence,components=report,
            note='Static meshes, native LOD selected per component; no cross-engine wind or animation.')
        save(out/'inspection.json',info)
        return dict(directory=str(out),glb=str(out/'plant.glb'),inspection=info)
    except Exception:
        shutil.rmtree(out);raise
