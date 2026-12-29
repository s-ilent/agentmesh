// Reuse the whole native tropical generator. Decorate only its leaf calls
// for broader, less crumpled blades; no new growth or leaf meshing code.
import {nativeBrush} from '../../native_brush.mjs';
export async function build(ctx){
 return nativeBrush(ctx,async(b,{imp})=>{
   const {tropical}=await imp('src/nature/canopy.js');
   const blade=b.blade;
   tropical({...b,blade:(at,a,length,rise,width,c,opts)=>{
     blade(at,a,length*1.16,rise*.8,width,c,{...opts,fold:.075,twist:(opts.twist??0)*.25,curve:(opts.curve??0)*.3,ripple:.018,arch:length*.10,power:.55,flare:0});
   }});
 });
}
