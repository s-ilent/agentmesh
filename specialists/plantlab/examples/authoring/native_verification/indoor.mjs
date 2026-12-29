// Independent species studies: no reference mesh, UV, texture or organ data.
import {nativeBrush} from '../../../native_brush.mjs';
export async function build(ctx){
 const result=await nativeBrush(ctx,async (b,{imp,parameters})=>{
  const {v,polar,shift,up,turn,colour,mix,shade}=await imp('src/nature/brush.js');
  if(parameters.kind==='rose'){
    const {herbs}=await imp('src/nature/garden.js');
    const {frame}=await imp('src/plants/surfaces.js');
    // Native herb growth and native patch tessellation; replace the stock pointed
    // blade-shaped corolla with rounded, overlapping cupped petal panels.
    herbs({...b,m:{...b.m,count:parameters.count??6},
       bloom:(at,r,c,n,l,cup,opt)=>{
         const axis=opt.axis??up, radial=frame(axis), phase=b.rng()*Math.PI*2;
         const petalCount=[7,8,7,6,5,4,3];
         const radius=r*1.13;
         for(let layer=0;layer<petalCount.length;layer++){
           const q=layer/(petalCount.length-1), n=petalCount[layer];
           const span=radius*(1-.86*q), height=radius*(.49+.25*q);
           for(let i=0;i<n;i++){
             const angle=phase+i*2*Math.PI/n+layer*turn+.07*b.random();
             const size=.88+.24*b.rng(), asym=.22*b.random(), lift=.08*b.random();
             b.patch(parameters.compact?5:9,parameters.compact?8:12,2,(u,t)=>{
               const x=2*u-1, ax=Math.abs(x);
               const opening=(.10+.90*Math.sin(t*Math.PI*.48)**.72);
               const a=angle+x*(Math.PI/n)*1.49*opening+asym*t;
               const rad=(.018*radius+span*(Math.sin(t*Math.PI*.54)**1.37))*
                  (1-.22*ax**2*t**3+.055*Math.sin(5*x+angle)*t**5)*size;
               const curl=(q<.45?-.085:.035)*radius*t**7;
               const yy=height*(t**(.62+.18*q))+
                    radius*(.055*(1-x*x)*Math.sin(Math.PI*t)+.025*Math.sin(3*x+angle)*t**6)+curl
                    -radius*.12*ax**2*t**4 + radius*lift*t**3;
               const pt=shift(at,radial(a),rad).addScaledVector(axis,yy);
               return [pt,mix(shade(c,.88+.12*t-.10*q+.03*Math.sin(3*x+angle)),colour('#d5b884'),.16*q*(1-t)+.05*q)];
             },{minRows:4,minCols:5});
           }
         }
         // Green calyx, not a visible yellow bead under the flower.
         for(let i=0;i<5;i++){
           const d=radial(phase+i*2*Math.PI/5);
           b.blade(at,d,r*.48,-r*.29,r*.13,b.base,{axis,rows:5,cols:3,fold:.25,power:.92,arch:r*.08});
         }
       }});
  }else if(parameters.kind==='broadleaf'){
    // Upright tropical shoot with alternating lanceolate blades, curved petioles and uneven margins.
    const count=parameters.count??3;
    for(let j=0;j<count;j++){
      const angle=b.phase+j*turn, h=.68+.30*b.rng(), root=polar(angle,.035+.025*b.rng());
      const path=t=>shift(root,up,h*t).addScaledVector(polar(angle),.085*t*t);
      b.sweep(path,t=>.010*(1-.66*t),b.base,{rows:12,cols:6});
      const n=5+Math.floor(b.rng()*2);
      for(let i=0;i<n;i++){
        const t=.22+.74*i/(n-1), az=angle+i*turn+.30*b.random(),d=polar(az);
        const start=path(t), length=(.24+.09*b.rng())*(1-.26*t);
        const petiole=q=>shift(start,d,.055*q).addScaledVector(up,.045*q+.023*q*(1-q));
        b.sweep(petiole,q=>.0036*(1-.46*q),b.base,{rows:4,cols:5});
        const at=petiole(1),rise=length*(.12+.62*t+.26*b.random());
        b.blade(at,d,length,rise,.059*(1-.20*t)*(.8+.35*b.rng()),b.varied(b.base),{
          rows:12,cols:6,arch:length*.22,fold:.33+.15*b.rng(),twist:.55*b.random(),
          curve:.035*b.random(),power:.72,ripple:.12,
          edge:(u,x)=>1+.10*Math.sin(8*u+2*x)+.08*x*Math.sin(5*u),
          paint:(u,x,c)=>mix(c,b.accent,.28*Math.exp(-Math.abs(x)*24)+.10*Math.pow(Math.max(0,Math.cos(36*u-5*Math.abs(x))),4))
        });
      }
    }
  }else throw Error('unknown study');
 });
 if(ctx.parameters.kind==='rose'){
   // Keep the upstream atlas for stems/foliage, damp the unusually strong
   // native striations on the petal panel only. No image inputs.
   for(const [key,target,blend] of [['map',[248,247,243],.91],['normalMap',[128,128,255],.94],['roughnessMap',[255,155,0],.80]]){
     const tex=result.mesh.material[key],{width:w,height:h,data}=tex.image;
     for(let y=h/2;y<h;y++)for(let x=0;x<w/2;x++){
       const i=(y*w+x)*4;
       for(let c=0;c<3;c++)data[i+c]=Math.round(data[i+c]*(1-blend)+target[c]*blend);
     }
     tex.needsUpdate=true;
   }
 }
 return result;
}
