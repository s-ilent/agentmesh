// Author the growth structure here; the stock catalogue entry supplies texture style only.
import {nativeBrush} from '../../../native_brush.mjs';
export async function build(ctx){
 const result=await nativeBrush(ctx,async (b,{imp,parameters:p})=>{
 const {v,polar,shift,up,turn,colour,mix,shade}=await imp('src/nature/brush.js');
 const {frame}=await imp('src/plants/surfaces.js');
 const {sin,cos,PI,pow}=Math, rnd=b.rng, signed=b.random;
 const leaf=b.base,bark=colour(p.bark??'#8d7251');
 const compact=p.economy==='compact';
 const hostPoint=(path,t,rows)=>{
   if(!p.economy)return path(t);
   const u=Math.max(0,Math.min(rows,t*rows)),i=Math.min(rows-1,Math.floor(u));
   return mix(path(i/rows),path((i+1)/rows),u-i);
 };
 const tube=(path,r0,r1,c,rows=10,cols=7,extra={})=>b.sweep(path,t=>r0+(r1-r0)*t,c,{rows,cols,...extra});
 const sprout=(at,az,L,w,rise,c=leaf,opts={})=>{const d=polar(az),pet=t=>shift(at,d,L*.12*t).addScaledVector(up,L*.10*t);tube(pet,w*.075,w*.035,c,2,4);b.blade(pet(1),d,L,rise,w,c,{rows:7,cols:4,arch:L*.12,fold:.26,curve:L*.09*signed(),twist:.45*signed(),power:.75,...opts});};
 if(p.kind==='palm'){
 for(let j=0;j<p.stems;j++){
 const az=b.phase+j*turn,h=p.stemHeight*(.72+.28*rnd()),foot=polar(az,.07*j),d=polar(az),r=p.radius*(.85+.22*rnd());
 const path=t=>shift(foot,d,.12*t*t).addScaledVector(up,h*t);
 b.sweep(path,t=>r*(1-.26*t)*(1+.09*pow(Math.max(0,cos(t*PI*2*11)),14)),bark,{rows:compact?22:p.economy?44:63,cols:compact?4:p.economy?5:8,paint:(t,a,c)=>mix(shade(c,.82+.17*t),colour('#a0a66e'),.3*t)});
 const top=path(1);
 for(let i=0;i<p.fronds;i++){
 const a=az+i*turn+.25*signed(),d=polar(a),side=polar(a+PI/2),level=i/(p.fronds-1),len=p.frondLength*(.78+.22*rnd())*(1-.32*level),rise=len*(.30+.65*level),bend=len*(.67-.21*level),start=hostPoint(path,.93+.07*level,compact?22:p.economy?44:63),s=signed();
 const rachis=t=>shift(start,d,len*t*(1-.38*level)).addScaledVector(up,rise*t+bend*sin(PI*t*.93)-len*.64*t*t).addScaledVector(side,len*.08*sin(PI*t)*s);
 tube(rachis,r*.40,r*.055,mix(leaf,colour('#b1aa61'),.45),compact?8:p.economy?12:15,p.economy?3:5);
 for(let k=0;k<p.pairs;k++){
 const t=.16+.80*k/(p.pairs-1),pt=hostPoint(rachis,t,compact?8:p.economy?12:15),tang=rachis(Math.min(1,t+.015)).sub(rachis(Math.max(0,t-.015))).normalize(),L=len*(.13+.24*pow(sin(PI*t),.72))*(.86+.23*rnd());
 for(const sign of [-1,1]){const f=side.clone().multiplyScalar(sign).addScaledVector(tang,.47+.33*t).normalize(),tip=f.clone().multiplyScalar(L).addScaledVector(up,-L*(.09+.28*t));const mid=q=>shift(pt,tip,q).addScaledVector(up,L*.18*sin(PI*q));b.blade(pt,f,L,-L*.2,L*(.075+.02*rnd()),b.varied(leaf),{mid,rows:compact?2:p.economy?3:8,cols:p.economy?1:4,fold:.48,power:.78,twist:.3*signed(),ripple:.04});}
 }
 b.blade(hostPoint(rachis,.95,compact?8:p.economy?12:15),d,len*.10,-len*.05,len*.012,leaf,{rows:compact?2:p.economy?3:6,cols:p.economy?1:3,fold:.4});
 }}
 }else if(p.kind==='bamboo'){
 for(let j=0;j<p.canes;j++){
 const a=b.phase+j*turn,d=polar(a),side=polar(a+PI/2),h=p.height*(.76+.24*rnd()),r=p.radius*(.82+.3*rnd()),foot=polar(a,.06+.04*j),tilt=.16+.12*rnd(),nodes=p.nodes;
 const cane=t=>shift(foot,d,tilt*t*t).addScaledVector(up,h*t).addScaledVector(side,.04*sin(PI*t));
 b.sweep(cane,t=>r*(1-.48*t)*(1+.24*Math.exp(-pow((t*nodes-Math.round(t*nodes))/.065,2))),bark,{rows:Math.min(63,nodes*6),cols:8,paint:(t,a,c)=>shade(mix(c,colour('#87994a'),.22*t),1-.24*Math.exp(-pow((t*nodes-Math.round(t*nodes))/.10,2))+.08*cos(a))});
 for(let n=1;n<nodes;n++){
 const t=n/nodes,q=r*(1-.48*t),at=cane(t),axis=cane(t+.002).sub(cane(t-.002)).normalize();tube(s=>shift(at,axis,(s-.5)*q*.75),q*1.12,q*1.12,colour('#887d47'),2,8);
 if(n<2||(n<4&&rnd()<.25))continue;
 const az=a+n*turn+.4*signed(),dir=polar(az),side2=polar(az+PI/2),L=(.23+.13*rnd())*(1-.25*t),start=shift(at,dir,q*.85),twig=s=>shift(start,dir,L*s).addScaledVector(up,L*(.34*s+.32*sin(PI*s))).addScaledVector(side2,L*.16*s*s);
 tube(twig,q*.37,q*.07,colour('#8d9c4e'),6,5);
 for(let k=0;k<7;k++){const u=.19+.78*k/6,ang=az+(k%2?1:-1)*(.77+.2*rnd());sprout(twig(u),ang,(.13+.065*rnd())*(1-.20*u),.016+.004*rnd(),.02-.04*u,b.varied(leaf),{rows:6,cols:3,fold:.28,power:.92});}
 }
 const tip=cane(1),az=a+.6,dir=polar(az),shoot=t=>shift(tip,dir,.10*t*t).addScaledVector(up,.16*t);
 tube(shoot,r*.52,.0014,mix(bark,leaf,.45),6,6);
 for(let k=0;k<5;k++)sprout(shoot(.15+.19*k),az+k*turn,.14-.009*k,.018,.035,leaf,{rows:6,cols:3,fold:.32});
 }
 }else if(p.kind==='tree'){
 const phase=b.phase,bend=polar(phase,.11),side=polar(phase+PI/2,.038),H=p.height,trunk=t=>v(0,H*t,0).addScaledVector(bend,t*t).addScaledVector(side,sin(PI*t));
 tube(trunk,p.radius,.004,bark,20,10,{sculpt:(pt,c,t,a)=>c.clone().add(pt.clone().sub(c).multiplyScalar(1+.12*cos(5*a+2*t)+.22*(1-t)**8*cos(3*a)))});
 for(let i=0;i<p.branches;i++){
 const t=.32+.65*i/(p.branches-1),az=phase+i*turn+.3*signed(),d=polar(az),s=polar(az+PI/2),L=p.branchLength*(.85+.25*rnd())*(1-.62*(t-.32)),root=trunk(t),branch=q=>shift(root,d,L*q).addScaledVector(up,L*(.56*q+.19*sin(PI*q))).addScaledVector(s,L*.18*q*q),r=p.radius*(.32-.16*t);
 tube(branch,r,.0018,bark,9,7);
 for(let k=0;k<p.twigs;k++){
 const u=.35+.63*k/(p.twigs-1),at=branch(u),a=az+(k%2===0?1:-1)*(.48+.48*rnd()),dir=polar(a),l=L*(.36+.18*rnd())*(1-.34*u),twig=q=>shift(at,dir,l*q).addScaledVector(up,l*(.48*q+.14*sin(PI*q)));
 tube(twig,r*.34,.0007,mix(bark,leaf,.2),5,5);
 for(let z=0;z<p.leaves;z++){const f=.14+.84*z/(p.leaves-1),a2=a+z*turn+.5*signed(),ll=p.leafLength*(.75+.4*rnd());sprout(twig(f),a2,ll,ll*.29,ll*(.24+.50*signed()),mix(leaf,b.accent,.12*rnd()),{rows:5,cols:3,arch:ll*.09,fold:.18,power:.58});}
 }}
 }else if(p.kind==='rose'){
 const rose=(at,axis,r,c)=>{const radial=frame(axis),phase=rnd()*PI*2,counts=[7,8,7,6,5,4,3];
 for(let layer=0;layer<counts.length;layer++){const q=layer/(counts.length-1),n=counts[layer],span=r*(1-.86*q),height=r*(.49+.25*q);
 for(let i=0;i<n;i++){const angle=phase+i*2*PI/n+layer*turn+.07*signed(),size=.88+.24*rnd(),asym=.22*signed(),lift=.08*signed();
 b.patch(5,8,2,(u,t)=>{const x=2*u-1,ax=Math.abs(x),opening=.10+.90*sin(t*PI*.48)**.72,a=angle+x*(PI/n)*1.49*opening+asym*t,rad=(.018*r+span*sin(t*PI*.54)**1.37)*(1-.22*ax**2*t**3+.055*sin(5*x+angle)*t**5)*size,yy=height*t**(.62+.18*q)+r*(.055*(1-x*x)*sin(PI*t)+.025*sin(3*x+angle)*t**6)+(q<.45?-.085:.035)*r*t**7-r*.12*ax**2*t**4+r*lift*t**3;return [shift(at,radial(a),rad).addScaledVector(axis,yy),mix(shade(c,.88+.12*t-.10*q+.03*sin(3*x+angle)),colour('#d5b884'),.16*q*(1-t)+.05*q)];},{minRows:4,minCols:5});}}
 for(let i=0;i<5;i++)b.blade(at,radial(phase+i*2*PI/5),r*.48,-r*.29,r*.13,leaf,{axis,rows:5,cols:3,fold:.25,power:.92,arch:r*.08});};
 for(let j=0;j<p.shoots;j++){
 const az=b.phase+j*turn,d=polar(az),h=p.height*(.68+.32*rnd()),root=polar(az,.055+.02*rnd()),off=.12+.10*rnd(),shoot=t=>shift(root,d,off*t*t).addScaledVector(up,h*t);tube(shoot,.009,.003,mix(bark,leaf,.5),12,6);
 for(let k=0;k<6;k++){const t=.18+.69*k/5,at=shoot(t),a=az+k*turn+.2*signed(),dir=polar(a),L=.13+.03*rnd(),rachis=q=>shift(at,dir,L*q).addScaledVector(up,L*.35*q);tube(rachis,.0022,.0007,leaf,4,4);
 for(let i=0;i<2;i++)for(const sign of [-1,1]){const u=.30+i*.34,l=.057+.012*rnd();sprout(rachis(u),a+sign*.95,l,l*.29,.013,leaf,{rows:10,cols:3,edge:(t,x)=>1+.08*cos(t*PI*18+x),power:.62});}sprout(rachis(.94),a,.073,.023,.025,leaf,{rows:10,cols:3,edge:(t,x)=>1+.07*cos(t*PI*18+x),power:.62});}
 const axis=up.clone().addScaledVector(d,.24+.25*rnd()).normalize();rose(shoot(1),axis,p.flowerRadius*(.82+.22*rnd()),mix(b.accent,colour('#f8d9bf'),.18*rnd()));
 if(j%2===0){const pt=shoot(.74),end=shift(pt,polar(az+1.1),.13).addScaledVector(up,.12);b.stem(pt,end,.003,.0018,leaf);rose(end,up,p.flowerRadius*.52,b.accent);}
 }
 }else if(p.kind==='broadleaf'){
    // Upright tropical shoot with alternating lanceolate blades, curved petioles and uneven margins.
    const count=p.count??3;
    for(let j=0;j<count;j++){
      const angle=b.phase+j*turn, h=.68+.30*b.rng(), root=polar(angle,.035+.025*b.rng());
      const path=t=>shift(root,up,h*t).addScaledVector(polar(angle),.085*t*t);
      b.sweep(path,t=>.010*(1-.66*t),b.base,{rows:p.economy?5:12,cols:p.economy?4:6});
      const n=5+Math.floor(b.rng()*2);
      for(let i=0;i<n;i++){
        const t=.22+.74*i/(n-1), az=angle+i*turn+.30*b.random(),d=polar(az);
        const start=hostPoint(path,t,p.economy?5:12), length=(.24+.09*b.rng())*(1-.26*t);
        const petiole=q=>shift(start,d,.055*q).addScaledVector(up,.045*q+.023*q*(1-q));
        b.sweep(petiole,q=>.0036*(1-.46*q),b.base,{rows:p.economy?2:4,cols:p.economy?3:5});
        const at=petiole(1),rise=length*(.12+.62*t+.26*b.random());
        b.blade(at,d,length,rise,.059*(1-.20*t)*(.8+.35*b.rng()),b.varied(b.base),{
          rows:p.economy?5:12,cols:p.economy?2:6,arch:length*.22,fold:.33+.15*b.rng(),twist:.55*b.random(),
          curve:.035*b.random(),power:.72,ripple:.12,
          edge:(u,x)=>1+.10*Math.sin(8*u+2*x)+.08*x*Math.sin(5*u),
          paint:(u,x,c)=>mix(c,b.accent,.28*Math.exp(-Math.abs(x)*24)+.10*Math.pow(Math.max(0,Math.cos(36*u-5*Math.abs(x))),4))
        });
      }
    }
 }else throw Error('unknown definition');
 });
 if(ctx.parameters.kind==='rose')for(const [key,target,blend] of [['map',[248,247,243],.91],['normalMap',[128,128,255],.94],['roughnessMap',[255,155,0],.80]]){const tex=result.mesh.material[key],{width:w,height:h,data}=tex.image;for(let y=h/2;y<h;y++)for(let x=0;x<w/2;x++){const i=(y*w+x)*4;for(let c=0;c<3;c++)data[i+c]=Math.round(data[i+c]*(1-blend)+target[c]*blend);}tex.needsUpdate=true;}
 return result;
}
