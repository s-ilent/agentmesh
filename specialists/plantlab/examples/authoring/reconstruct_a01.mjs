import {nativeBrush} from '../../native_brush.mjs';
export async function build(ctx){
 return nativeBrush(ctx,(b,{T,parameters})=>{
   const V=x=>new T.Vector3(...x);
   for(const leaf of parameters.leaves){
     const petiole=leaf.stem.map(V), points=leaf.blade.map(V);
     if(petiole.length<2||points.length<2)throw Error('Insufficient measured stations');
     const stemCurve=new T.CatmullRomCurve3(petiole);
     b.sweep(t=>stemCurve.getPoint(t),t=>leaf.radius*(1-.57*t),b.base,{rows:8,cols:6});
     const path=new T.CatmullRomCurve3(points),d=points.at(-1).clone().sub(points[0]).normalize();
     const side=V(leaf.side).addScaledVector(d,-V(leaf.side).dot(d)).normalize();
     const axis=side.clone().cross(d).normalize();
     b.blade(points[0],d,points[0].distanceTo(points.at(-1)),0,leaf.width,b.base,{
       axis,mid:t=>path.getPoint(t),rows:18,cols:8,power:.48,fold:.13,ripple:.025,twist:0,
     });
   }
 });
}
