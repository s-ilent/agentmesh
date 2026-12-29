// Refine A_01 with actual lamina width profile and midrib, using native sweep/blade.
// No reference triangle connectivity is used.
import {nativeBrush} from '../../native_brush.mjs';
export async function build(ctx){
 return nativeBrush(ctx,(b,{T,parameters})=>{
   const V=x=>new T.Vector3(...x);
   const interp=(a,t)=>{const x=Math.max(0,Math.min(1,t))*(a.length-1),i=Math.floor(x);
      return a[i]+(a[Math.min(i+1,a.length-1)]-a[i])*(x-i);};
   for(const leaf of parameters.leaves){
     const petiole=leaf.stem.map(V), points=leaf.midrib.map(V);
     const stemCurve=new T.CatmullRomCurve3(petiole);
     const radii=leaf.stem_widths.map(w=>Math.max(.0025,w*.38));
     b.sweep(t=>stemCurve.getPoint(t),t=>interp(radii,t),b.base,{rows:8,cols:6});
     const path=new T.CatmullRomCurve3(points);
     const d=points.at(-1).clone().sub(points[0]).normalize();
     const side=V(leaf.side).addScaledVector(d,-V(leaf.side).dot(d)).normalize();
     const axis=side.clone().cross(d).normalize();
     const n=side.clone().cross(d).normalize();
     const cross=leaf.edges.map((pair,i)=>pair.map(e=>V(e).sub(points[i])));
     const half=cross.map(pair=>pair.map(e=>Math.max(.001,Math.abs(e.dot(side)))));
     const foldSamples=cross.slice(1,-1).flatMap(pair=>pair.map(e=>e.dot(n)/Math.max(.01,Math.abs(e.dot(side)))));
     foldSamples.sort((a,b)=>a-b);
     const fold=Math.max(-.65,Math.min(.65,foldSamples[Math.floor(foldSamples.length/2)]??0));
     b.blade(points[0],d,points[0].distanceTo(points.at(-1)),0,leaf.width,b.base,{
       axis,mid:t=>path.getPoint(t),rows:18,cols:8,power:1,fold,ripple:0,twist:0,
       edge:(t,x)=>interp(half.map(w=>w[x<0?0:1]),t)/
                 (leaf.width*(.012+Math.max(0,Math.sin(Math.PI*t)))),
     });
   }
 });
}
