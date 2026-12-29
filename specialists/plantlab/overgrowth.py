
"""Overgrowth C API adapter. User supplies source archive; no upstream source is redistributed."""
import ctypes as C, os, sys, json, re, math, subprocess, zipfile, hashlib
from pathlib import Path
import numpy as np
import trimesh
ROOT=Path(__file__).resolve().parent
def install(archive,dest):
    dest=Path(dest); dest.mkdir(parents=True,exist_ok=True)
    source=dest/'plants-main'
    if not source.exists():
        with zipfile.ZipFile(archive) as z:
            for m in z.infolist():
                p=Path(m.filename)
                if p.is_absolute() or '..' in p.parts or p.parts[0]!='plants-main':raise ValueError('Unexpected archive path')
            z.extractall(dest)
    if sys.platform=='win32':raise RuntimeError('Native setup currently supports Linux/macOS with C++17 compiler, or supply a compiled library via OVERGROWTH_LIB')
    lib=dest/('libovergrowth.dylib' if sys.platform=='darwin' else 'libovergrowth.so')
    cmd=[os.environ.get('CXX','c++'),'-std=c++17','-O2','-dynamiclib' if sys.platform=='darwin' else '-shared','-fPIC','-I',str(source/'core/include'),*map(str,sorted((source/'core/src').glob('*.cpp'))),'-o',str(lib)]
    subprocess.run(cmd,check=True,timeout=120)
    return str(lib)
class Native:
    def __init__(self):
        dest=Path(os.environ.get('PLANT_ENGINES',str(ROOT/'engines')))
        lib=Path(os.environ.get('OVERGROWTH_LIB',str(dest/('libovergrowth.dylib' if sys.platform=='darwin' else 'libovergrowth.so'))))
        if not lib.is_file():raise RuntimeError('Overgrowth not installed: run python overgrowth.py install plants-main.zip')
        self.lib=C.CDLL(str(lib.resolve()))
        I=C.c_int; P=C.c_void_p; F=C.c_float; U=C.c_uint32
        def fn(n,a,r):
            f=getattr(self.lib,'plants_'+n);f.argtypes=a;f.restype=r;setattr(self,n,f)
        fn('create',[],P);fn('destroy',[P],None);fn('param_count',[],I);fn('param_name',[I],C.c_char_p)
        for k in ['default','min','max']:fn('param_'+k,[I],F)
        fn('set_param',[P,I,F],None);fn('get_param',[P,I],F)
        fn('set_host',[P,P,I,P,I,P],None);fn('grow_on_host',[P,U],I)
        fn('make_bush',[P,U,I,F],I);fn('make_tree',[P,U,F,I,F],I);fn('make_grass',[P,U],I)
        fn('lod_count',[],I);fn('stat',[P,I],I)
        for k in ['vertex_count','index_count']:fn('mesh_'+k,[P,I],I)
        for k,dt in [('positions',F),('normals',C.c_int8),('shade',C.c_uint8),('aux',C.c_uint8),('indices',U)]:fn('mesh_'+k,[P,I],C.POINTER(dt))
        self.schema={self.param_name(i).decode():dict(id=i,default=self.param_default(i),min=self.param_min(i),max=self.param_max(i)) for i in range(self.param_count())}
    def params(self,ctx,params):
        for k,v in params.items():
            if k not in self.schema:raise ValueError('Unknown Overgrowth parameter '+k)
            s=self.schema[k]
            if not isinstance(v,(float,int)) or not math.isfinite(v) or not s['min']-1e-7<=v<=s['max']+1e-7:raise ValueError('Parameter outside native range: '+k)
            self.set_param(ctx,s['id'],v)
    def read(self,ctx,lod):
        n=self.mesh_vertex_count(ctx,lod);f=self.mesh_index_count(ctx,lod)
        if n==0 or f==0:raise ValueError(f'Empty native LOD {lod}')
        def a(k,count,cols):return np.ctypeslib.as_array(getattr(self,'mesh_'+k)(ctx,lod),shape=(count*cols,)).copy().reshape(count,cols)
        return dict(position=a('positions',n,3),normal=a('normals',n,4),shade=a('shade',n,4),aux=a('aux',n,4),index=a('indices',f//3,3))
SPEC={'Ivy on host':('host',None),'Overgrown host':('host',None),'Round bush':('bush',0),'Tall bush':('bush',1),'Spreading bush':('bush',2),'Flowering bush':('bush',3),'Round tree':('tree',0),'Oak':('tree',1),'Grass tuft':('grass',None)}
def bridge(action,data):
    if action=='list':return [{'key':s,'name':s,'mode':v[0]} for s,v in SPEC.items()]
    s=data['species']
    if s not in SPEC:raise ValueError('Unknown Overgrowth species')
    n=Native(); mode,style=SPEC[s]
    params={k:v['default'] for k,v in n.schema.items()}
    if s=='Ivy on host':params.update({'bush.count':0,'tree.count':0,'tree.groundCount':0})
    recipe={'species':s,'seed':data.get('seed',42),'params':params,'size':1.,'crowding':0.,'host':{'include':'','tag_rules':[{'pattern':'window|glass|door','tag':'noGrow'},{'pattern':'ground|terrain','tag':'ground'}],'ground_margin':0.}}
    if action=='recipe':return recipe
    if action=='inspect':return {'recipe':recipe,'parameters':n.schema,'mode':mode,'lods':4,'note':'host mode needs Y-up metres; automatic root selection'}
    raise ValueError('Unknown action '+action)
TAGS={'solid':0,'ground':1,'noGrow':2}
def host_mesh(file,settings):
    scene=trimesh.load(file,force='scene',process=False); verts=[];faces=[];tags=[]; report=[];context=trimesh.Scene();offset=0
    include=re.compile(settings.get('include',''),re.I)
    rules=[(re.compile(r['pattern'],re.I),TAGS[r['tag']]) for r in settings.get('tag_rules',[])]
    for node in scene.graph.nodes_geometry:
        mat,g=scene.graph[node]; mesh=scene.geometry[g].copy()
        name=str(node)+' '+str(g)+' '+str(getattr(getattr(mesh.visual,'material',None),'name',''))
        if not include.search(name):continue
        mesh.apply_transform(mat)
        if not len(mesh.faces):continue
        tag=next((tag for pattern,tag in rules if pattern.search(name)),0)
        verts.append(np.asarray(mesh.vertices));faces.append(np.asarray(mesh.faces)+offset);tags.append(np.full(len(mesh.faces),tag,np.uint8));offset+=len(mesh.vertices)
        context.add_geometry(mesh,node_name=str(node))
        report.append(dict(node=str(node),material=str(getattr(getattr(mesh.visual,'material',None),'name','')),tag=list(TAGS)[tag],triangles=len(mesh.faces)))
    if not faces:raise ValueError('No selected host triangles')
    margin=float(settings.get('ground_margin',0))
    if margin<0 or not math.isfinite(margin):raise ValueError('Invalid ground_margin')
    if margin:
        p=np.concatenate(verts);lo=p.min(0);hi=p.max(0);x0,y,z0=lo-[margin,0,margin];x1,_,z1=hi+[margin,0,margin]
        g=np.array([[x0,y,z0],[x0,y,z1],[x1,y,z1],[x1,y,z0]]);f=np.array([[0,1,2],[0,2,3]])
        verts.append(g);faces.append(f+offset);tags.append(np.ones(2,np.uint8))
        ground=trimesh.Trimesh(g,f,process=False);ground.visual.face_colors=[180,165,135,255];context.add_geometry(ground,node_name='generated_ground')
        report.append(dict(node='generated_ground',tag='ground',triangles=2))
    p=np.ascontiguousarray(np.concatenate(verts),dtype=np.float32);f=np.ascontiguousarray(np.concatenate(faces),dtype=np.uint32);t=np.ascontiguousarray(np.concatenate(tags),dtype=np.uint8)
    if not np.isfinite(p).all():raise ValueError('Invalid host positions')
    return p,f,t,report,context
COLORS=['#6f5c43','#4f9e4c','#5aa64e','#6cae4c','#f7f4ea','#f2c94c','#e49a36','#438f45','#7d6a56','#3b7a3d']
LEAF={1,2,4,5,7,9}
def leaf_texture(mat):
    # Match upstream leafInside; texture coordinate 0 = x=-.6 or y=-.1.
    # Boundary pixels stay transparent, including padded tips, to avoid UV wrap artefacts.
    y,x=np.meshgrid(np.linspace(-.1,1.1,256),np.linspace(-.6,.6,256),indexing='ij');x=np.abs(x);yc=np.clip(y,0,1)
    gauss=lambda a,m,s:np.exp(-((a-m)/s)**2)
    if mat==1:w=.40*gauss(y,.12,.15)+.48*gauss(y,.42,.16)+.22*gauss(y,.72,.16);inside=np.minimum(w-x,y+.06-.12*gauss(x,0,.1))
    else:
        if mat==9:w=.42*np.sqrt(np.maximum(np.sin(np.pi*yc**1.25),0))*(1-.5*(.5-.5*np.cos(8*np.pi*yc))**3)
        elif mat in (4,5):w=.30*np.maximum(np.sin(np.pi*yc),0)**.55
        else:w=.30*np.maximum(np.sin(np.pi*yc),0)**.75*(1-.25*yc)
        inside=np.minimum(w-x,np.minimum(y,1-y))
    a=np.full((256,256,4),255,np.uint8);a[:,:,3]=np.clip(.5+inside*210,0,1)*255
    return a
def write_buffers(raw,out,recipe,lod,stats,place):
    out=Path(out);np.savez_compressed(out/'native_streams.npz',**raw)
    p=raw['position'];n=raw['normal'][:,:3].astype(np.float32)/127
    a=math.radians(place['yaw']);rot=np.array([[math.cos(a),0,math.sin(a)],[0,1,0],[-math.sin(a),0,math.cos(a)]])
    p=(p@rot.T*place['scale']+place['origin']).astype('<f4');n=(n@rot.T).astype('<f4')
    sh=raw['shade'];aux=raw['aux'];f=raw['index'];partlist=[]
    # split leaf hulls from opaque puffs of same native material
    mats=aux[:,3];isleaf=(sh[:,3]<252)&np.isin(mats,list(LEAF))
    for mat in np.unique(mats):
        for masked in [False,True]:
            sel=(mats[f[:,0]]==mat)&(isleaf[f[:,0]]==masked)
            if not sel.any():continue
            faces=f[sel];ids,ix=np.unique(faces.reshape(-1),return_inverse=True);ix=ix.reshape(-1,3).astype('<u4')
            name=f'mat{mat}_'+('leaf' if masked else 'solid')
            uv=np.zeros((len(ids),2),'<f4')
            if masked:
                uv[:,0]=raw['normal'][ids,3]/254.+.5;uv[:,1]=sh[ids,3]/250.
                uv=np.clip(uv,1e-5,1-1e-5)
            hex=COLORS[int(mat)];col=np.array([int(hex[i:i+2],16)/255 for i in (1,3,5)])**2.2
            value=.5+sh[ids,1]/255.;ao=.5+.5*sh[ids,2]/255.
            # Approximate native shade attributes; original toon lighting and hue shift are not baked.
            color=np.clip(col[None,:]*(value*ao)[:,None],0,1).astype('<f4')
            maps={}
            if masked:leaf_texture(int(mat)).tofile(out/f'{name}_tex_albedo.bin');maps={'albedo':[256,256]}
            for k,v in {'position':p[ids],'normal':n[ids],'uv':uv,'color':color,'index':ix}.items():v.tofile(out/f'{name}_{k}.bin')
            partlist.append(dict(name=name,kind='leaf' if masked or mat in LEAF or mat==3 else 'wood',vertices=len(ids),triangles=len(ix),instances=1,maps=maps,alpha=.5 if masked else 0,vertexColor=True,materialMode='native palette + static shader approximation',baseColor=[1,1,1,1]))
    (out/'manifest.json').write_text(json.dumps(dict(engine='overgrowth',recipe=recipe,lod=lod,parts=partlist,stats=stats),indent=2))
def generate(recipe,lod,out,place,host=None):
    if lod not in range(4):raise ValueError('Overgrowth LOD must be 0..3')
    mode,style=SPEC[recipe['species']];seed=recipe['seed'];size=float(recipe.get('size',1));crowding=float(recipe.get('crowding',0))
    if not isinstance(seed,int) or not 0<=seed<=2**32-1 or not math.isfinite(size) or size<=0 or not 0<=crowding<=1:raise ValueError('Invalid seed, size or crowding')
    if mode=='host' and not host:raise ValueError('Host growth requires --support-mesh')
    if mode!='host' and host:raise ValueError('Use Ivy on host or Overgrown host with support mesh')
    if mode=='host' and (place['origin']!=[0,0,0] or place['yaw']!=0 or place['scale']!=1):raise ValueError('Host geometry already in world coordinates; transform host before growth')
    n=Native();ctx=n.create()
    try:
        n.params(ctx,recipe.get('params',{}));report=[]
        if mode=='host':
            p,f,t,report,context=host_mesh(host,recipe.get('host',{}));n.set_host(ctx,p.ctypes.data,len(p),f.ctypes.data,f.size,t.ctypes.data);n.grow_on_host(ctx,seed)
            context.export(str(Path(out)/'selected_host.glb'))
        elif mode=='bush':n.make_bush(ctx,seed,style,size)
        elif mode=='tree':n.make_tree(ctx,seed,size,style,crowding)
        else:n.make_grass(ctx,seed)
        stats={k:n.stat(ctx,i) for i,k in enumerate(['nodes','stems','leaves','flowers','clumps','blades','climbers','bushes','trees'])}
        stats['lodTriangles']=[n.mesh_index_count(ctx,i)//3 for i in range(4)]
        stats['support']={'mode':'native-surface-growth','tags':report} if host else None
        write_buffers(n.read(ctx,lod),out,recipe,lod,stats,place)
        return stats
    finally:n.destroy(ctx)
if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[1]!='install':raise SystemExit('Usage: python overgrowth.py install plants-main.zip')
    print(install(sys.argv[2],os.environ.get('PLANT_ENGINES',str(ROOT/'engines'))))
