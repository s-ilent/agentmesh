
// Headless host for upstream IvyPlant. Original TS sources remain unchanged.
import fs from 'node:fs';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
const [engine, configFile, output] = process.argv.slice(2);
const config=JSON.parse(fs.readFileSync(configFile));
const root=path.resolve(engine,'VegetationGeneratorThreeJS-main');
const THREE=await import(pathToFileURL(path.join(root,'node_modules/three/build/three.module.js')));
const {IvyPlant,defaultIvySettings}=await import(pathToFileURL(path.join(root,'src/ivy.ts')));
const {windSettings}=await import(pathToFileURL(path.join(root,'src/wind.ts')));
// Record the Canvas2D operations used by the original ivy texture into SVG.
// Python rasterizes this SVG using Cairo; no new texture design is introduced.
class Canvas {
 constructor(){this.width=512;this.height=512;this.paths=[];this.defs=[];}
 getContext(kind){
  if(kind!=='2d')throw Error('Canvas2D only');
  const c=this;
  let d='',scale=[1,1],style={fillStyle:'#000000',strokeStyle:'#000000',lineWidth:1,lineCap:'butt'};
  const color=(s)=>{if(typeof s==='object')return [`url(#${s.id})`,1];let m=String(s).match(/^rgba\(([^)]+)\)$/);if(m){let a=m[1].split(',');return [`rgb(${a.slice(0,3).join(',')})`,Number(a[3])];}return [s,1];};
  const ctx={
   scale(x,y){scale=[x,y]},beginPath(){d=''},moveTo(x,y){d+=` M${x} ${y}`},lineTo(x,y){d+=` L${x} ${y}`},
   quadraticCurveTo(a,b,x,y){d+=` Q${a} ${b} ${x} ${y}`},closePath(){d+=' Z'},
   createLinearGradient(x1,y1,x2,y2){let g={id:'grad'+c.defs.length,x1,y1,x2,y2,stops:[],addColorStop(o,s){this.stops.push([o,s]);}};c.defs.push(g);return g;},
   fill(){let [f,o]=color(style.fillStyle);c.paths.push(`<path d="${d}" transform="scale(${scale.join(' ')})" fill="${f}" fill-opacity="${o}"/>`);},
   stroke(){let [s,o]=color(style.strokeStyle);c.paths.push(`<path d="${d}" transform="scale(${scale.join(' ')})" fill="none" stroke="${s}" stroke-opacity="${o}" stroke-width="${style.lineWidth}" stroke-linecap="${style.lineCap}"/>`);}
  };
  for(const key of Object.keys(style))Object.defineProperty(ctx,key,{get:()=>style[key],set:v=>style[key]=v});
  return ctx;
 }
 svg(){return `<svg xmlns="http://www.w3.org/2000/svg" width="${this.width}" height="${this.height}" viewBox="0 0 ${this.width} ${this.height}"><defs>${this.defs.map(g=>`<linearGradient id="${g.id}" gradientUnits="userSpaceOnUse" x1="${g.x1}" y1="${g.y1}" x2="${g.x2}" y2="${g.y2}">${g.stops.map(([o,s])=>`<stop offset="${o}" stop-color="${s}"/>`).join('')}</linearGradient>`).join('')}</defs>${this.paths.join('')}</svg>`;}
}
globalThis.document={createElement(name){if(name!=='canvas')throw Error('Unexpected element');return new Canvas();}};
const read=(f,Type)=>{const b=fs.readFileSync(f);return new Type(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));};
const hostDir=config.context;
const manifest=JSON.parse(fs.readFileSync(path.join(hostDir,'manifest.json')));
const targets=[];
for(const p of manifest.parts){
 const g=new THREE.BufferGeometry();
 g.setAttribute('position',new THREE.BufferAttribute(read(path.join(hostDir,p.name+'_position.bin'),Float32Array),3));
 g.setIndex(new THREE.BufferAttribute(read(path.join(hostDir,p.name+'_index.bin'),Uint32Array),1));
 g.computeVertexNormals();
 const m=new THREE.Mesh(g,new THREE.MeshBasicMaterial({side:THREE.DoubleSide}));m.updateMatrixWorld(true);targets.push(m);
}
const settings={...defaultIvySettings,...config.recipe.settings,quality:config.lod?'low':'high'};
const ray=new THREE.Raycaster();
const sample=(s)=>{
 const p=new THREE.Vector3(...s.position),n=new THREE.Vector3(...s.normal).normalize();
 // Snap control points to the nominated surface. Reject off-host control points.
 ray.set(p.clone().addScaledVector(n,config.recipe.snapDistance),n.clone().negate());
 ray.far=2*config.recipe.snapDistance;
 const h=ray.intersectObjects(targets,true)[0];
 if(!h||!h.face)throw Error('Stroke sample does not project onto support: '+JSON.stringify(s));
 const normal=h.face.normal.clone().transformDirection(h.object.matrixWorld);
 if(normal.dot(n)<0)normal.negate();
 return {position:h.point.clone(),normal};
};
windSettings.strength=0;
const groups=[],stats={strokes:[],raycast:'standard Three.js (no BVH acceleration)',quality:settings.quality};
const plants=[];
for(let j=0;j<config.recipe.strokes.length;j++){
 const stroke=config.recipe.strokes[j].map(sample);
 const plant=new IvyPlant(stroke,(config.recipe.seed+j)>>>0,{...settings},targets);
 plant.finishGrowth();
 if(config.recipe.bloom==='open'){plant.bloomAll();for(let i=0;i<150;i++)plant.update(.025);}
 plant.updateLeaves(0);
 plant.group.updateMatrixWorld(true);
 plants.push(plant);groups.push(plant.group);
 stats.strokes.push({samples:stroke.map(s=>({position:s.position.toArray(),normal:s.normal.toArray()})),stems:plant.stems.length,leaves:plant.leaves.length,flowers:plant.flowers.length});
}
// Flatten the actual upstream geometry and rest-pose instances into static mesh parts.
const parts=new Map(),mat=new THREE.Matrix4(),local=new THREE.Matrix4(),nm=new THREE.Matrix3();
const pvec=new THREE.Vector3(),nvec=new THREE.Vector3(),col=new THREE.Color();
for(const plant of plants){
 plant.group.traverse(o=>{
  if(!o.isMesh)return;
  // Skip hidden flower/bud instances; export only selected stage.
  if(o===plant.flowerMesh&&config.recipe.bloom!=='open')return;
  if(o===plant.budMesh&&config.recipe.bloom!=='buds')return;
  const kind=o===plant.leafMesh?'leaf':(o===plant.flowerMesh||o===plant.budMesh?'flower':'wood');
  const g=o.geometry,m=o.material;
  const key=kind;
  if(!parts.has(key))parts.set(key,{name:key,kind,position:[],normal:[],uv:[],color:[],index:[],instances:0,material:m});
  const part=parts.get(key),pos=g.attributes.position,norm=g.attributes.normal,uv=g.attributes.uv,vc=g.attributes.color;
  const count=o.isInstancedMesh?o.count:1;
  for(let i=0;i<count;i++){
   if(o.isInstancedMesh){o.getMatrixAt(i,local);mat.multiplyMatrices(o.matrixWorld,local);}else mat.copy(o.matrixWorld);
   if(Math.abs(mat.determinant())<1e-10)continue;
   nm.getNormalMatrix(mat);col.setRGB(1,1,1);if(o.instanceColor)o.getColorAt(i,col);
   const offset=part.position.length/3;
   for(let j=0;j<pos.count;j++){
    pvec.fromBufferAttribute(pos,j).applyMatrix4(mat);nvec.fromBufferAttribute(norm,j).applyMatrix3(nm).normalize();
    part.position.push(...pvec.toArray());part.normal.push(...nvec.toArray());part.uv.push(uv?uv.getX(j):0,uv?uv.getY(j):0);
    part.color.push(col.r*(vc?vc.getX(j):1),col.g*(vc?vc.getY(j):1),col.b*(vc?vc.getZ(j):1));
   }
   const n=g.index?g.index.count:pos.count;
   for(let j=0;j<n;j++)part.index.push(offset+(g.index?g.index.getX(j):j));
   part.instances++;
  }
 });
}
const out=[];
for(const part of parts.values()){
 if(!part.index.length)continue;
 for(const k of ['position','normal','uv','color','index']){
  let a=k==='index'?new Uint32Array(part[k]):new Float32Array(part[k]);fs.writeFileSync(path.join(output,`${part.name}_${k}.bin`),Buffer.from(a.buffer));
 }
 const m=part.material,maps={};
 if(m.map){const c=m.map.image;fs.writeFileSync(path.join(output,`${part.name}_native.svg`),c.svg());maps.albedo=[c.width,c.height];}
 out.push({name:part.name,kind:part.kind,vertices:part.position.length/3,triangles:part.index.length/3,instances:part.instances,maps,alpha:m.alphaTest||0,vertexColor:true,materialMode:m.map?'native procedural canvas via SVG rasterization':'native solid material',baseColor:[m.color.r,m.color.g,m.color.b,1]});
}
fs.writeFileSync(path.join(output,'manifest.json'),JSON.stringify({engine:'vine',recipe:config.recipe,lod:config.lod,parts:out,stats:{...stats,support:{mode:'native-stroke-guided-surface-growth'}}},null,2));
