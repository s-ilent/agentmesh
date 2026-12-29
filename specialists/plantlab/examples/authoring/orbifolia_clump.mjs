// Native tropical growth with an orbifolia-specific leaf/petiole recipe.
// Botanical geometry and phyllotaxis remain upstream.
import {nativeBrush} from '../../native_brush.mjs';
export async function build(ctx){
 return nativeBrush(ctx,async(b,{imp,T})=>{
   const {tropical}=await imp('src/nature/canopy.js');
   const blade=b.blade, stem=b.stem;
   const {colour,mix,clamp}=await imp('src/nature/brush.js');
   const silver=colour('#b2cead'), green=colour('#4a8554'), margin=colour('#315e36');
   tropical({...b,
     stem:(a,z,r,s,c,opts)=>{
       // Spread the petiole bases slightly instead of converging on one point.
       const root=a.clone().lerp(z,.12);root.y=a.y;
       stem(root,z,r*.8,s*.85,c,opts);
     },
     blade:(at,a,length,rise,width,c,opts)=>{
       const L=length*1.07;
       // Width is a half-span in the native blade API.
       blade(at,a,L,rise*1.05,Math.hypot(L,rise*1.05)*.48,c,{
         ...opts,fold:.055,twist:(opts.twist??0)*.12,curve:(opts.curve??0)*.18,
         ripple:.012,arch:L*.15,power:.48,flare:-.12,
         paint:(t,x,col)=>{
           const q=Math.abs(x);
           // Wider, soft, alternating pale bands follow the native
           // prayer-plant motif along curved lateral veins.
           const wave=Math.cos(2*Math.PI*(6.5*t-0.82*q-0.31*q*q));
           const band=clamp(.5+.73*wave);
           const edge=clamp((q-.86)*7.2), rib=Math.exp(-q*32);
           return mix(mix(mix(green,silver,.24+.69*band),margin,edge*.65),
                      silver,rib*.55).multiplyScalar(.90+.10*t);
         }
       });
     }
   });
 });
}
