// Native TreeGen patch/sweep authoring from measured cross sections.
// Measurements are organ stations, not source triangle connectivity.
import {nativeBrush} from '../../native_brush.mjs';
export async function build(ctx){
 let low,high,uvs=[],rules;
 const result=await nativeBrush(ctx,(b,{T,p,parameters})=>{
   rules=p;low=new T.Vector3(Infinity,Infinity,Infinity);
   high=new T.Vector3(-Infinity,-Infinity,-Infinity);
   const V=x=>new T.Vector3(...x);
   function track(q){low.min(q);high.max(q);return q;}
   function sample(a,t){
     const k=Math.min(a.length-1,Math.max(0,t)*(a.length-1)),i=Math.floor(k),f=k-i;
     return a[i].map((v,j)=>v+(a[Math.min(i+1,a.length-1)][j]-v)*f);
   }
   for(const o of parameters.organs){
     if(o.kind==='lamina'){
       b.patch(o.rows,o.cols,1,(u,t)=>{
         const L=V(sample(o.left,t)),M=V(sample(o.mid,t)),R=V(sample(o.right,t));
         // Quadratic cross-section through measured lamina/midrib stations.
         const q=L.multiplyScalar((1-u)*(1-2*u)).addScaledVector(M,4*u*(1-u)).addScaledVector(R,u*(2*u-1));
         const a=sample(o.uv_left,t),m=sample(o.uv_mid,t),z=sample(o.uv_right,t);
         const w=u<.5?2*u:2*u-1, A=u<.5?a:m,B=u<.5?m:z;
         uvs.push(A[0]+w*(B[0]-A[0]),A[1]+w*(B[1]-A[1]));
         return [track(q),b.base];
       });
     }else if(o.kind==='ring'){
       // Measured cross-section profiles; use the native patch tessellator.
       // The last sample duplicates the seam with its independent atlas UV.
       function ringSample(a,t,u){
         const n=a[0].length-1,k=u*n,i=Math.min(n-1,Math.floor(k)),f=k-i;
         const A=sample(a.map(r=>r[i]),t),B=sample(a.map(r=>r[i+1]),t);
         return A.map((v,j)=>v+f*(B[j]-v));
       }
       b.patch(o.rows,o.cols,0,(u,t)=>{
         uvs.push(...ringSample(o.uv_rings,t,u));
         return [track(V(ringSample(o.rings,t,u))),b.base];
       });
     }else if(o.kind==='bead'){
       const c=V(o.centre), r=o.radius, [u0,v0]=o.uv_min,[u1,v1]=o.uv_max;
       b.bead(c,r[0],r[1],b.base,{rows:o.rows,cols:o.cols,depth:r[2]/r[0],
         shape:(z,a)=>1+(o.ripple||0)*Math.sin(5*a+4*z)*Math.cos(3*z),
         paint:(t,a,col,q)=>{track(q);return col;}});
       // Circular source atlas islands; planar polar UV approximation.
       for(let j=0;j<=o.rows;j++)for(let i=0;i<=o.cols;i++){
         const lat=Math.PI*(j/o.rows-.5), a=2*Math.PI*i/o.cols;
         uvs.push((u0+u1)/2+Math.cos(a)*Math.cos(lat)*(u1-u0)*.47,
                  (v0+v1)/2+Math.sin(a)*Math.cos(lat)*(v1-v0)*.47);
       }
     }else if(o.kind==='tube'){
       b.sweep(t=>V(sample(o.centres,t)),t=>sample(o.radii,t)[0],b.base,{
         rows:o.rows,cols:o.cols,sculpt:q=>track(q),minRows:1
       });
       for(let j=0;j<=o.rows;j++){
         const a=sample(o.uv_left,j/o.rows),z=sample(o.uv_right,j/o.rows);
         for(let i=0;i<=o.cols;i++)uvs.push(a[0]+i/o.cols*(z[0]-a[0]),a[1]+i/o.cols*(z[1]-a[1]));
       }
     }else throw Error('Unknown organ kind');
   }
 });
 // Native finish normally recentres/scales a standalone species. Undo its
 // exact normalisation to preserve the measured world-space placement.
 const g=result.mesh.geometry, pos=g.attributes.position, sy=rules.height/(high.y-low.y),
       sx=sy*rules.spread*(rules.variant==='compact'?.67:rules.variant==='spreading'?1.42:1),
       cx=rules.mount?0:(low.x+high.x)/2, cy=rules.mount?0:low.y,cz=rules.mount?0:(low.z+high.z)/2;
 for(let i=0;i<pos.count;i++){
   const y=pos.getY(i);
   pos.setXYZ(i,(pos.getX(i)-y*rules.lean)/sx+cx,y/sy+cy,(pos.getZ(i))/sx+cz);
 }
 pos.needsUpdate=true;g.computeVertexNormals();g.computeBoundingBox();g.computeBoundingSphere();
 if(uvs.length!==pos.count*2)throw Error('Native grid size mismatch');
 g.attributes.uv.array.set(uvs);g.attributes.uv.needsUpdate=true;
 return result;
}
