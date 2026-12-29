
import {readFileSync,writeFileSync,mkdirSync,existsSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
const [engine,engineRoot,action,arg,out]=process.argv.slice(2);
const dir=resolve(engineRoot,{'treegen':'ProcThreeTree-main','seedthree':'SeedThree-main','eztree':'ez-tree-main'}[engine]);
const imp=(p)=>import(pathToFileURL(join(dir,p)));
const req=createRequire(join(dir,'package.json'));
const T=await imp('node_modules/three/build/'+(engine==='seedthree'?'three.webgpu.js':'three.module.js'));
const api=await imp(engine==='treegen'?'src/index.js':engine==='seedthree'?'src/api/seedthree.js':'src/lib/tree.js');
const presets=engine==='eztree'?(await imp('src/lib/presets/index.js')).TreePreset:null;
const input=JSON.parse(action==='program' && arg.startsWith('@') ? readFileSync(arg.slice(1),'utf8') : arg);
function merge(a,b){if(!b||typeof b!=='object'||Array.isArray(b))return b;const x={...a};for(const [k,v] of Object.entries(b)){if(['__proto__','constructor','prototype'].includes(k))throw Error('Invalid recipe key');x[k]=v&&typeof v==='object'&&!Array.isArray(v)?merge(x[k],v):v;}return x;}
function catalog(){
 if(engine==='treegen')return api.speciesCatalog.map(x=>({key:x.name,name:x.name,kind:x.kind,latin:api.assetCatalog.find(a=>a.name===x.name)?.botanicalName??x.latin??x.botanical??null}));
 if(engine==='seedthree')return api.listSpecies();
 return Object.keys(presets).map(key=>({key,name:key}));
}
function checkSpecies(s){if(!catalog().some(x=>x.key===s))throw Error('Unknown species: '+s);}
function register(r){
 if(engine==='seedthree'&&r.definition){
  const {key,base,overrides}=r.definition;
  checkSpecies(base);if(api.SPECIES[key])throw Error('Custom key collides with stock species: '+key);
  api.SPECIES[key]=merge(api.SPECIES[base],overrides);
 }
}
function recipe(s,seed){
 checkSpecies(s);
 if(engine==='treegen')return api.rules({species:s,seed,detail:'balanced',resolution:256});
 if(engine==='seedthree')return {species:s,seed,controls:{...api.defaultControls(s),seed}};
 return {species:s,options:{...structuredClone(presets[s]),seed}};
}
function inspect(s){
 checkSpecies(s);
 if(engine==='treegen')return {recipe:api.rules({species:s,seed:42}),limits:api.limits,plantLimits:api.plantLimits,options:Object.fromEntries(Object.entries(api.options).filter(([k])=>k!=='species'))};
 if(engine==='seedthree')return {schema:api.getSchema(s),definition:api.SPECIES[s],recipe:recipe(s,42)};
 return {recipe:recipe(s,42),lods:api.Tree.defaultLODLevels};
}
if(action==='list'){writeFileSync(1,JSON.stringify(catalog())+'\n');process.exit(0);}
if(action==='inspect'){writeFileSync(1,JSON.stringify(inspect(input.species))+'\n');process.exit(0);}
if(action==='recipe'){writeFileSync(1,JSON.stringify(recipe(input.species,input.seed??42))+'\n');process.exit(0);}
if(!['generate','program'].includes(action))throw Error('unknown action');
const r=input.recipe;register(r);checkSpecies(r.species);
// Native nature metadata authoring, scoped to this disposable process.
// No new botanical algorithms or upstream source edits.
if(r.natureOverrides!==undefined){
 if(engine!=='treegen')throw Error('natureOverrides requires TreeGen');
 const {nature}=await imp('src/nature/catalog.js');
 const m=nature[r.species];
 if(!m||!['tropical','climber','succulent','epiphyte'].includes(m.kind))throw Error('Unsupported nature family');
 for(const [k,v] of Object.entries(r.natureOverrides)){
  if(k==='count'&&Number.isInteger(v)&&v>=1&&v<=100)continue;
  if(k==='width'&&Number.isFinite(v)&&v>=.005&&v<=.6)continue;
  throw Error('Unsupported or invalid native metadata override: '+k);
 }
 nature[r.species]={...m,...r.natureOverrides};
}
mkdirSync(out,{recursive:true});
let parts=[];
let outputDir=out;
const place=input.placement??{origin:[0,0,0],yaw:0,scale:1};
const placement=new T.Matrix4().compose(new T.Vector3(...place.origin),new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),place.yaw*Math.PI/180),new T.Vector3().setScalar(place.scale));
function write(name,key,arr){writeFileSync(join(outputDir,name+'_'+key+'.bin'),Buffer.from(arr.buffer,arr.byteOffset,arr.byteLength));}
function dump(mesh,kind,materialMode){
 const g=mesh.geometry, pos=g?.attributes.position;if(!pos||!pos.count)return;
 const norm=g.attributes.normal,uv=g.attributes.uv,col=g.attributes.color;
 const count=mesh.isInstancedMesh?mesh.count:1,N=pos.count,ni=g.index?.count??N;
 if(!ni||!count)return;
 const P=new Float32Array(N*count*3), Q=new Float32Array(N*count*3), U=new Float32Array(N*count*2), I=new Uint32Array(ni*count), C=col?new Float32Array(N*count*3):null;
 const m=new T.Matrix4(), inst=new T.Matrix4(), nm=new T.Matrix3(), v=new T.Vector3(), n=new T.Vector3();
 mesh.updateWorldMatrix(true,false);
 for(let k=0;k<count;k++){
  if(mesh.isInstancedMesh){mesh.getMatrixAt(k,inst);m.multiplyMatrices(mesh.matrixWorld,inst);}else m.copy(mesh.matrixWorld);
  m.premultiply(placement);nm.getNormalMatrix(m);
  for(let j=0;j<N;j++){
   v.fromBufferAttribute(pos,j).applyMatrix4(m).toArray(P,(k*N+j)*3);
   if(norm)n.fromBufferAttribute(norm,j).applyMatrix3(nm).normalize().toArray(Q,(k*N+j)*3);
   if(uv){U[(k*N+j)*2]=uv.getX(j);U[(k*N+j)*2+1]=uv.getY(j);}
   if(C){C[(k*N+j)*3]=col.getX(j);C[(k*N+j)*3+1]=col.getY(j);C[(k*N+j)*3+2]=col.getZ(j);}
  }
  for(let j=0;j<ni;j++)I[k*ni+j]=k*N+(g.index?g.index.getX(j):j);
 }
 const name='part'+parts.length, mat=mesh.material;
 for(const [key,arr] of Object.entries({position:P,normal:Q,uv:U,index:I,...(C?{color:C}:{})}))write(name,key,arr);
 const maps={};
 if(materialMode==='native')for(const [key,tex] of [['albedo',mat.map],['normal',mat.normalMap],['orm',mat.roughnessMap]]){
  if(tex?.image?.data&&tex.image.data.length===tex.image.width*tex.image.height*4){write(name,"tex_"+key,tex.image.data);maps[key]=[tex.image.width,tex.image.height];}
 }
 parts.push({name,kind,vertices:P.length/3,triangles:I.length/3,instances:count,vertexColor:!!C,maps,alpha:mat?.alphaTest??0,materialMode,baseColor:kind==='support'?[.37,.23,.12,1]:kind==='leaf'?[.21,.37,.09,1]:[.27,.19,.12,1]});
}
let effective,stats,grid=null;
const lod=input.lod??0;
if(action==='program'){
 if(engine!=='treegen'||lod!==0)throw Error('Native program currently supports TreeGen LOD0');
 const program=await import(pathToFileURL(resolve(input.program)));
 const result=await program.build({T,api,imp,recipe:r,parameters:input.parameters??{}});
 if(!result.mesh?.isMesh)throw Error('Native program must return a mesh');
 dump(result.mesh,result.kind??'leaf','native');
 effective=r;stats={...result.stats,program:input.program};
}else if(engine==='treegen'){
 if(lod<0||lod>2)throw Error('LOD must be 0, 1 or 2');
 const t=api.createTree(r); const v=lod?api.createMeshLOD(t,[1,.12,.03][lod]):t;
 for(const m of v.children)if(m.isMesh)dump(m,/leaf|foliage/i.test(m.name)?'leaf':'wood','native');
 const worldQ=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),place.yaw*Math.PI/180);
 const frames=api.getLeafTransforms(v).map(a=>({
    position:new T.Vector3(...a.position).applyMatrix4(placement).toArray(),
    quaternion:worldQ.clone().multiply(new T.Quaternion(...a.quaternion)).toArray(),
    size:a.size[1]*place.scale,width:a.size[0]*place.scale,kind:a.kind,id:a.id
 }));
 writeFileSync(join(out,'anchors.json'),JSON.stringify({leaf_anchors:frames}));

 effective={...t.recipe,...(r.natureOverrides?{natureOverrides:r.natureOverrides}:{})};stats=v.stats;
}else if(engine==='seedthree'){
 const g=api.generate({species:r.species,seed:r.seed??r.controls?.seed??42,controls:r.controls??{},lod:r.lod??{}});
 if(!g.group.levels[lod])throw Error('Unsupported LOD '+lod);
 g.group.levels[lod].object.traverse(m=>{if(m.isMesh)dump(m,/foliage|leaf|frond|rosette|needle/i.test(m.name)||m.isInstancedMesh?'leaf':'wood','placeholder')});
 effective={...r,controls:g.preset.controls};stats=g.stats.summary;
}else{
 const t=new api.Tree();t.options.copy(r.options??presets[r.species]);
 if(!api.Tree.defaultLODLevels[lod])throw Error('Unsupported LOD '+lod);
 const guide=input.guide;
 if(guide){
   if(!t.options.trellis.enabled)throw Error('Mesh attraction requires enabled trellis force parameters');
   const raw=readFileSync(guide);const a=new Float32Array(raw.buffer,raw.byteOffset,raw.byteLength/4);
   const triangles=[];for(let j=0;j<a.length;j+=9)triangles.push(new T.Triangle(new T.Vector3(...a.subarray(j,j+3)),new T.Vector3(...a.subarray(j+3,j+6)),new T.Vector3(...a.subarray(j+6,j+9))));
   if(!triangles.length)throw Error('Empty guide mesh');
   t.getNearestTrellisPoint=function(position){
     const p=new T.Vector3(),best=new T.Vector3();let min=Infinity;
     for(const tri of triangles){tri.closestPointToPoint(position,p);const d=p.distanceToSquared(position);if(d<min){min=d;best.copy(p);}}
     return best;
   };
 }
 const geo=t.createGeometry(lod?api.Tree.defaultLODLevels[lod].detail:{});
 // Export actual native attachment transforms in the same world frame as mesh buffers.
 const detail=lod?api.Tree.defaultLODLevels[lod].detail:{};
 const worldQ=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),place.yaw*Math.PI/180);
 const anchor=(origin,orientation,size)=>({position:origin.clone().applyMatrix4(placement).toArray(),
   quaternion:worldQ.clone().multiply(new T.Quaternion().setFromEuler(orientation)).toArray(),size:size*place.scale});
 const anchors={
   leaf_anchors:t.skeleton.leaves.filter((_,i)=>i%Math.max(1,Math.floor(detail.leafStride??1))===0)
       .map(l=>anchor(l.origin,l.orientation,l.size*(detail.leafScale??1))),
   branch_tips:t.skeleton.branches.map(b=>{const s=b.sections.at(-1);return anchor(s.origin,s.orientation,s.radius);}),
   branch_junctions:t.skeleton.branches.slice(1).map(b=>{const s=b.sections[0];return anchor(s.origin,s.orientation,s.radius);})
 };
 writeFileSync(join(out,'anchors.json'),JSON.stringify(anchors));

 for(const [kind,g] of [['wood',geo.branches],['leaf',geo.leaves]])dump(new T.Mesh(g),kind,'placeholder');
 effective=r;stats={};
 if(t.options.trellis.enabled){
   const distances=t.skeleton.branches.flatMap(x=>x.sections.map(y=>y.origin.distanceTo(t.getNearestTrellisPoint(y.origin)))).sort((a,b)=>a-b);
   stats.support={mode:guide?'experimental-mesh-attraction':'native-trellis',sampleCount:distances.length,medianDistance:distances[Math.floor(distances.length/2)]*place.scale,p90Distance:distances[Math.floor(distances.length*.9)]*place.scale,meanDistance:distances.reduce((x,y)=>x+y,0)/distances.length*place.scale};
 }
 if(!guide && input.showSupport && t.options.trellis.enabled){
   const {Trellis}=await imp('src/lib/trellis.js');grid=new Trellis(t.options.trellis);grid.generate();
 }
}
if(!parts.length)throw Error('No mesh parts generated');
writeFileSync(join(out,'manifest.json'),JSON.stringify({engine,lod,recipe:effective,stats,parts},null,2));
const result={parts:parts.length,triangles:parts.reduce((a,b)=>a+b.triangles,0)};
if(grid){
 outputDir=join(out,'context');mkdirSync(outputDir,{recursive:true});parts=[];
 grid.traverse(m=>{if(m.isMesh)dump(m,'support','placeholder')});
 writeFileSync(join(outputDir,'manifest.json'),JSON.stringify({engine:'eztree-support',parts},null,2));
}
console.log(JSON.stringify(result));
