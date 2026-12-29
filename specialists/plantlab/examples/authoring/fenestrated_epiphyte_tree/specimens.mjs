// Independently authored growth structures; native brush supplies tessellation,
// parallel-transport sweeps, blade surfaces and procedural material maps.
import {nativeBrush} from '../../../native_brush.mjs';
export async function build(ctx){
 const result=await nativeBrush(ctx,async(b,{imp,parameters:p})=>{
 const {v,polar,shift,up,turn,colour,mix,shade}=await imp('src/nature/brush.js');
 const {sin,cos,PI,pow,max,min,abs,sqrt,exp}=Math,tau=2*PI;
 const rnd=b.rng,signed=b.random,green=b.base;
 const tube=(path,r0,r1,c,rows=10,cols=7)=>b.sweep(path,t=>r0*(1-t)+r1*t,c,{rows,cols});
 if(p.kind==='monstera'){
  const stem=colour('#527747'),root=v(0,.04,0);
  // Short climbing axis with staggered nodes, aerial roots, then long petioles.
  const cane=t=>v(.10*t*t,.86*t,.07*sin(PI*t));
  tube(cane,.022,.014,stem,20,10);
  for(let i=0;i<p.leaves;i++){
   const q=i/(p.leaves-1),a=b.phase+i*turn+.21*signed(),d=polar(a),side=polar(a+PI/2),
    node=cane(.12+.78*q),reach=.20+.13*rnd(),rise=.15+.20*rnd(),
    L=(.43+.16*rnd())*(.76+.24*sin(PI*q*.85)),W=L*(.42+.06*rnd()),
    base=shift(node,d,reach).addScaledVector(up,rise),c=b.varied(green,.27);
   tube(t=>mix(node,base,t).addScaledVector(up,.085*sin(PI*t)).addScaledVector(side,.035*sin(PI*t)),.010,.006,stem,14,8);
   if(i%2===0){
    const end=shift(v(node.x,0,node.z),polar(a+1.1),.13+.19*rnd());
    tube(t=>mix(node,end,t).addScaledVector(side,.060*sin(PI*t)),.005,.0015,colour('#8c7953'),12,6);
   }
   // Lamina coordinates: t along the midrib; x relative to local half-width.
   // Each band has a true open perforation between two native patches.
   const n=q<.15?3:4+(i%2),tilt=-.05+.18*signed(),fold=.085+.06*rnd();
   const mid=t=>shift(base,d,L*t).addScaledVector(up,L*(tilt*t-.58*t*t+.065*sin(PI*t))).addScaledVector(side,.045*t*t*sin(a));
   const width=t=>W*pow(max(.0001,sin(PI*t)),.63)*(1.22-.50*t);
   const edge=t=>{
    let w=1;
    for(let j=1;j<n;j++){
     const cut=.17+j*.68/n;
     w-=(.45+.18*sin(i*2+j*1.7)**2)*exp(-pow((t-cut)/(.014+.004*(1-q)),2));
    }return max(.16,w);
   };
   function sample(t,x){
    const w=width(t),pt=mid(t).addScaledVector(side,x*w)
      .addScaledVector(up,w*(fold*x*x+.045*sin(t*PI*2*n+abs(x)*3)*abs(x)));
    const veins=.15*pow(max(0,cos((t-abs(x)*.065)*PI*2*n)),18)*abs(x);
    return [pt,mix(shade(c,.85+.13*t+.06*cos(7*t+3*x)),colour('#a9c27b'),.20*exp(-abs(x)*30)+veins)];
   }
   for(const sign of [-1,1]){
    // Keep both sides attached along a common midrib.
    const cuts=[0,.13];for(let j=1;j<n;j++)cuts.push(.17+j*.68/n);cuts.push(.87,1);
    for(let j=0;j<cuts.length-1;j++){
     const lo=cuts[j],hi=cuts[j+1],hasHole=j>0&&j<cuts.length-2&&q>.15&&((j+i+(sign===1?1:0))%3!==0);
     const rows=12;
     function bounds(s,t){
      const e=edge(t),r=hasHole?pow(max(0,sin(PI*s)),.85)*(.105+.045*sin(i+j*2)**2)*e:0,center=.45*e;
      return [center-r,center+r,e];
     }
     const orient=u=>sign===1?u:1-u;
     b.patch(rows,4,1,(u,s)=>{const t=lo+(hi-lo)*s,[l]=bounds(s,t);return sample(t,sign*orient(u)*l);});
     b.patch(rows,5,1,(u,s)=>{const t=lo+(hi-lo)*s,[l,h,e]=bounds(s,t);return sample(t,sign*(h+(e-h)*orient(u)));});
    }
   }
  }
 }else if(p.kind==='bromeliad'){
  // Tank-forming leaf rosette; coloured terminal bracts are leaves, not petals.
  for(let i=0;i<p.leaves;i++){
   const q=i/(p.leaves-1),a=b.phase+i*turn+.12*signed(),d=polar(a),side=polar(a+PI/2),
    L=(.30+.13*rnd())*(1-.38*q),reach=L*(.91-.69*q),H=L*(.32+.60*q),W=L*(.15+.032*rnd()),
    at=shift(v(0,.018+.055*q,0),d,.018+.021*(1-q)),c=b.varied(green,.25);
   b.patch(20,10,1,(u,t)=>{
    const x=2*u-1,w=W*(.64+.36*sin(PI*t))*pow(max(.0001,1-t),.55),
     pt=shift(at,d,reach*t*t).addScaledVector(up,H*sin(PI*t*.78)-.085*(1-q)*t*t).addScaledVector(side,w*x)
       .addScaledVector(up,w*(.49*x*x+.022*sin(24*t+4*x)));
    return[pt,mix(shade(c,.81+.22*t),colour('#b2bd78'),.14*exp(-abs(x)*16)+.07*pow(abs(x),7))];
   });
  }
  const scarlet=colour('#d64139'),orange=colour('#ef7746'),st=colour('#76945b');
  const stalk=t=>v(.013*t*t,.30*t,.009*sin(PI*t));
  tube(stalk,.012,.005,st,16,8);
  for(let i=0;i<18;i++){
   const q=i/17,a=b.phase+i*turn,d=polar(a),side=polar(a+PI/2),at=stalk(.60+.38*q),
    L=(.105+.045*rnd())*(1-.52*q),W=.032*(1-.42*q),c=mix(scarlet,orange,.25*q+.13*rnd());
   b.patch(14,8,2,(u,t)=>{
    const x=2*u-1,w=W*pow(max(.0001,sin(PI*t)),.60),
     pt=shift(at,d,L*t*(.86-.23*q)).addScaledVector(up,L*(.52*t+.19*sin(PI*t))).addScaledVector(side,w*x).addScaledVector(up,.33*w*x*x);
    return[pt,mix(shade(c,.83+.16*t),colour('#a73b34'),.12*pow(abs(x),5))];
   });
   // Tiny tubular true flowers emerge from axils between the bright bracts.
   if(i>7&&i<15){
    const pos=shift(at,d,.022),axis=d.clone().multiplyScalar(.24).addScaledVector(up,.96).normalize(),r=.0045,L=.035+.010*rnd();
    // Local transverse basis.
    const s=side,other=axis.clone().cross(s).normalize();
    b.patch(9,12,2,(u,t)=>{
     const ang=tau*u,lobe=.5+.5*cos(3*ang),rr=r*(.48+.50*pow(t,3)+.22*pow(t,7)*lobe),
      pt=shift(pos,axis,L*t).addScaledVector(s,rr*cos(ang)).addScaledVector(other,rr*sin(ang));
     return[pt,mix(colour('#f6e7ab'),colour('#fff9df'),t)];
    },{wrap:true});
   }
  }
 }else if(p.kind==='willow'){
  const bark=colour('#78664c'),twig=colour('#84934b'),H=3.0,R=.11;
  const trunk=t=>v(.13*sin(t*PI*.9),H*t,.08*t*t);
  tube(trunk,R,.027,bark,22,12);
  // Primary scaffold ascends and arches outward. Thin, tapered lateral
  // branches produce long pendent shoots bearing alternate narrow leaves.
  for(let i=0;i<p.branches;i++){
   const q=i/(p.branches-1),a=b.phase+i*turn+.24*signed(),d=polar(a),s=polar(a+PI/2),
    at=trunk(.39+.49*q),L=(.92+.50*rnd())*(1-.28*q),rise=.78+.49*rnd(),bow=.15*signed(),
    path=t=>shift(at,d,L*t).addScaledVector(up,rise*sin(PI*t*.73)).addScaledVector(s,bow*t*t);
   tube(path,.052*(1-.4*q),.007,bark,15,8);
   for(let j=0;j<6;j++){
    const u=.26+.72*j/5,node=path(u),sign=j%2?1:-1,angle=a+sign*(.48+.42*rnd()),dir=polar(angle),side=polar(angle+PI/2),
     len=.33+.36*rnd(),arm=t=>shift(node,dir,len*t).addScaledVector(up,.21*sin(PI*t)-.10*t*t);
    tube(arm,.011,.003,twig,7,5);
    for(let k=0;k<3;k++){
     const v0=.27+.35*k,pos=arm(v0),ang=angle+(k-1)*.70+.20*signed(),f=polar(ang),lat=polar(ang+PI/2),
      drop=(.87+.84*rnd())*(.80+.20*u),out=.13+.22*rnd(),
      pend=t=>shift(pos,f,out*sin(t*PI*.65)).addScaledVector(up,.11*sin(PI*t)-drop*t*t*.87-drop*t*.13).addScaledVector(lat,.09*sin(PI*t*1.5)*sin(ang));
     tube(pend,.004,.00085,twig,12,5);
     for(let l=0;l<19;l++){
      const t=.035+.95*l/18,org=pend(t),aa=ang+l*turn+.35*signed(),leafdir=polar(aa),ll=(.15+.085*rnd())*(1-.25*t),w=ll*(.105+.035*rnd());
      const leafbase=shift(org,leafdir,.013).addScaledVector(up,-.005);
      b.stem(org,leafbase,.0009,.0006,twig,{cols:4});
      b.blade(leafbase,leafdir,ll,-ll*(.31+.35*rnd()),w,b.varied(green,.30),{rows:4,cols:2,arch:.016,fold:.22,power:.62,curve:.016*signed(),twist:.20*signed()});
     }
    }
   }
  }
 }else throw Error('Unknown form '+p.kind);
 });
 if(ctx.parameters.kind==='monstera'){
  // Smooth coincident patch borders without welding UV seams or closing holes.
  const g=result.mesh.geometry,pos=g.attributes.position,n=g.attributes.normal,groups=new Map();
  for(let i=0;i<pos.count;i++){
   const key=[pos.getX(i),pos.getY(i),pos.getZ(i)].map(x=>Math.round(x*1e6)).join(',');
   if(!groups.has(key))groups.set(key,[]);
   groups.get(key).push(i);
  }
  for(const ids of groups.values()){
   if(ids.length<2)continue;
   let x=0,y=0,z=0;for(const i of ids){x+=n.getX(i);y+=n.getY(i);z+=n.getZ(i);}
   const len=Math.hypot(x,y,z);if(len<1e-6)continue;
   for(const i of ids)n.setXYZ(i,x/len,y/len,z/len);
  }n.needsUpdate=true;
 }
 // Suppress donor-specific details; pigment is authored per surface.
 for(const [key,target,blend] of [['map',[249,248,247],ctx.parameters.kind==='monstera'?.91:.72],['normalMap',[128,128,255],ctx.parameters.kind==='monstera'?.94:.82]]){
  const tex=result.mesh.material[key],{width:w,height:h,data}=tex.image;
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
   const tile=(x>=w/2?1:0)+(y>=h/2?2:0);if(tile!==1&&tile!==2)continue;
   const i=(y*w+x)*4;for(let c=0;c<3;c++)data[i+c]=Math.round(data[i+c]*(1-blend)+target[c]*blend);
  }tex.needsUpdate=true;
 }
 return result;
}
