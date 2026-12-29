// Original growth definitions; donor catalogue entries supply native maps only.
import {nativeBrush} from '../../../native_brush.mjs';
export async function build(ctx){
 const result=await nativeBrush(ctx,async(b,{imp,parameters:p})=>{
 const {v,polar,shift,up,turn,colour,mix,shade}=await imp('src/nature/brush.js');
 const {frame}=await imp('src/plants/surfaces.js');
 const {sin,cos,PI,pow,max,min,abs,sqrt,exp}=Math;
 const rnd=b.rng,signed=b.random,green=b.base,tau=2*PI;
 const tube=(path,r0,r1,c,rows=10,cols=7)=>b.sweep(path,t=>r0*(1-t)+r1*t,c,{rows,cols});
 if(p.kind==='water_lily'){
  // Rhizome below a common waterline. The circular floating lamina has a
  // genuine open sinus, not a texture cutout or a complete disk.
  const water=.155,stem=colour('#73814c'),root=v(0,0,0);
  for(let i=0;i<p.count;i++){
   const a=b.phase+i*turn+.13*signed(),d=polar(a),side=polar(a+PI/2),distance=.13+.32*sqrt((i+.5)/p.count),R=.105+.040*rnd(),
   center=shift(v(0,water+.003*signed(),0),d,distance),gap=.29+.16*rnd(),c=b.varied(green);
   tube(t=>mix(root,center,t).addScaledVector(side,.026*sin(PI*t)).addScaledVector(up,-.035*sin(PI*t)),.0035,.0025,stem,12,6);
   b.patch(10,40,1,(u,t)=>{
    const ang=a+PI+gap*.5+u*(tau-gap),dir=polar(ang),
    r=R*(.99+.035*sin(ang*5)+.020*cos(ang*9))*(.004+.996*t),
    pt=shift(center,dir,r).addScaledVector(up,.003*t*t*(1+sin(ang*6))+.002*sin(PI*t));
    const veins=pow(max(0,cos((ang-a)*14)),24)*pow(t,.5);
    return[pt,mix(shade(c,.85+.11*t+.045*cos(8*ang+5*t)),colour('#b4bd70'),.20*veins+.16*pow(t,12))];
   });
  }
  // Nymphaea: several successive whorls of free, tapered petals, outer
  // sepals and actual yellow stamens. Flowers rest immediately above water.
  for(let i=0;i<p.flowers;i++){
   const a=b.phase+.6+i*tau/p.flowers,d=polar(a),at=shift(v(0,water+.017+.014*rnd(),0),d,.19+.055*rnd()),R=.068+.013*rnd(),white=colour(i===1?'#f3d9e7':'#fff5e3'),gold=colour('#edb92f');
   tube(t=>mix(root,at,t).addScaledVector(polar(a+PI/2),.018*sin(PI*t)),.004,.0032,stem,12,7);
   for(let l=0;l<5;l++){
    const n=[5,10,12,10,8][l],L=R*(1-.14*l);
    for(let k=0;k<n;k++){
     const ang=a+l*turn+k*tau/n+.045*signed(),dir=polar(ang),side=polar(ang+PI/2),start=shift(at,dir,R*(.05+.015*l)).addScaledVector(up,R*.055*l);
     b.patch(10,6,2,(u,t)=>{
      const x=2*u-1,w=L*(l===0?.23:.27)*pow(max(0,sin(PI*t)),.72),pt=shift(start,dir,L*t*(1-.15*l)).addScaledVector(side,w*x).addScaledVector(up,L*(.13*t+.19*l*t*t+.21*sin(PI*t))+.28*w*x*x);
      const c=l===0?mix(stem,white,.55+.35*t):mix(white,colour('#e8bac5'),.10*(1-t)+.11*pow(abs(x),4));
      return[pt,shade(c,.91+.09*t)];
     });
    }
   }
   for(let j=0;j<24;j++){
    const a=j*turn,r=R*(.045+.14*sqrt((j+.5)/24)),base=shift(at,polar(a),r).addScaledVector(up,R*.10),end=shift(base,polar(a),R*.07).addScaledVector(up,R*(.28+.08*rnd()));
    tube(t=>mix(base,end,t),R*.010,R*.006,gold,2,4);
    b.bead(end,R*.023,R*.047,gold,{axis:up,rows:3,cols:5,tile:2});
   }
  }
 }else if(p.kind==='staghorn'){
  // Epiphytic shield fronds hug a vertical host; fertile fronds emerge
  // from the crown, fork recursively, and taper at the tips.
  const shield=colour('#9eac72'),old=colour('#95764c'),front=v(0,0,1),base=v(0,.16,0);
  for(let layer=0;layer<3;layer++){
   const R=.22-.036*layer,center=v(.012*signed(),.15+.022*layer,.015*layer);
   b.patch(14,36,1,(u,t)=>{
    const a=tau*u,r=R*(.78+.15*sin(a*3+.5)+.06*sin(a*7))*(.004+.996*t),
    pt=center.clone().add(v(r*cos(a),r*sin(a)*.93,.015+.038*sin(PI*t)+.020*t*t*cos(a*4)));
    const c=mix(shield,old,.65-.25*layer+.20*pow(t,5));return[pt,shade(c,.84+.15*sin(PI*t)+.07*cos(a*9))];
   },{wrap:true});
  }
  function antler(at,dir,L,W,level,seed,arch,baseSide=null,startWidth=null,splitSign=0){
   const tangent=dir.clone().normalize(),side=tangent.clone().cross(front).normalize();
   if(side.lengthSq()<.1)side.set(1,0,0);
   const path=t=>shift(at,tangent,L*t).addScaledVector(front,arch*sin(PI*t*.8)).addScaledVector(side,L*.08*sin(seed)*t*t).addScaledVector(up,-L*.17*t*t);
   const c=b.varied(green,.11),endWidth=W*.84;
   const width=t=>level>0?((startWidth??W*.42)*(1-t)+endWidth*t+W*.19*sin(PI*t)):((startWidth??W*.42)*(1-t)+W*.8*sin(PI*t*.72))*pow(max(.001,1-t),.34);
   const cross=t=>baseSide?mix(baseSide,side,min(1,t*3)).normalize():side.clone();
   b.patch(18,10,1,(u,t)=>{
    const x=2*u-1,w=width(t)*(1+.027*sin(19*t+2*x)*sin(PI*t)),pt=path(t).addScaledVector(cross(t),w*x);
    const normalOffset=w*(.19*x*x+.035*sin(9*t+4*x)*sin(PI*t));
    pt.addScaledVector(front,baseSide ? (1-min(1,t*4))*startWidth*2*.19*pow((splitSign+x)*.5,2)+min(1,t*4)*normalOffset : normalOffset);
    const ridge=.11*exp(-abs(x)*11),vein=.035*pow(max(0,cos(t*50-abs(x)*7)),15);
    return[pt,mix(shade(c,.92+.10*t),colour('#c4d2ad'),ridge+vein+.10*pow(t,8))];
   });
   if(level>0){
    const joint=path(1),jointSide=cross(1),axis=path(1).sub(path(.99)).normalize(),angle=.40+.13*rnd();
    for(const sign of [-1,1]){
     const child=axis.clone().multiplyScalar(cos(angle)).addScaledVector(jointSide,sign*sin(angle)).addScaledVector(front,.04+.07*rnd()).normalize();
     const childBase=shift(joint,jointSide,sign*endWidth*.50);
     antler(childBase,child,L*(.66+.24*rnd()),W*.76,level-1,seed+sign*1.7,arch*.42,jointSide,endWidth*.50,sign);
    }
   }
  }
  for(let i=0;i<p.fronds;i++){
   const a=-1.15+2.30*i/(p.fronds-1)+.14*signed(),dir=v(sin(a),.85*cos(a)-.14,.25+.17*rnd()).normalize(),
    at=base.clone().add(v(.025*sin(a),.018*rnd(),.050+.016*rnd()));
   antler(at,dir,.17+.095*rnd(),.039+.012*rnd(),i%3===0?1:2,i+1,.065+.030*rnd());
  }
 }else if(p.kind==='aloe'){
  // Thick lanceolate, toothed leaves have both an adaxial channel and
  // a rounded lower surface. Each is a closed transverse section.
  for(let i=0;i<p.leaves;i++){
   const q=i/(p.leaves-1),a=b.phase+i*turn+.09*signed(),d=polar(a),side=polar(a+PI/2),
   L=(.29+.12*rnd())*(1-.45*q),run=L*(.96-.66*q),rise=L*(.27+.66*q),W=L*(.115+.022*rnd()),at=shift(v(0,.014+.055*q,0),d,.014+.02*(1-q)),c=b.varied(green,.24);
   b.patch(48,12,1,(u,t)=>{
    const ang=tau*u,x=cos(ang),upper=sin(ang)>=0,
    prof=(.77+.23*sin(PI*t))*pow(max(.00005,1-t),.78),teeth=pow(max(0,cos(t*PI*46)),9)*pow(abs(x),12)*sin(PI*t)*.16,
    w=W*prof*(1+teeth),
    pt=shift(at,d,run*t).addScaledVector(up,rise*sin(PI*t*.67)-.095*(1-q)*t*t).addScaledVector(side,w*x);
    pt.addScaledVector(up,upper?w*(.14*x*x+.095*abs(sin(ang))):-w*.35*abs(sin(ang)));
    const edge=pow(abs(x),12),tint=mix(shade(c,.86+.14*t),colour('#b6c5a1'),.20*edge+.42*teeth);
    return[pt,tint];
   },{wrap:true,minRows:20,minCols:8});
  }
  // Axillary racemes: many independent, slightly pendent tubular flowers
  // with a green base, warm corolla and six separate distal lobes.
  for(let i=0;i<p.spikes;i++){
   const a=b.phase+i*2.4,d=polar(a),H=.60+.14*rnd(),at=shift(v(0,.035,0),d,.032),path=t=>shift(at,d,.115*t*t).addScaledVector(up,H*t),stem=colour('#6d8d64'),orange=colour('#e79036'),red=colour('#d95831');
   tube(path,.008,.003,stem,20,8);
   for(let j=0;j<42;j++){
    const q=j/41,t=.68+.31*q,pos=path(t),a=j*turn+b.phase,dir=polar(a),tip=shift(pos,dir,.018*(1-.55*q)).addScaledVector(up,.010-.013*q),axis=dir.clone().multiplyScalar(.44).addScaledVector(up,-.90+.68*q).normalize(),ring=frame(axis),
    L=.040*(1-.49*q),R=.0057*(1-.20*q);
    tube(s=>mix(pos,tip,s),.0016,.001,stem,4,5);
    b.patch(9,12,2,(u,s)=>{
     const ang=tau*u,lobe=pow(.5+.5*cos(6*ang),1.3),r=R*(.56+.44*sin(PI*s*.78)+.15*pow(s,6)*lobe)*(q>.76?max(.015,1-pow(s,5)):1),length=L*(s-.09*pow(s,7)*(1-lobe)),pt=shift(tip,axis,length).addScaledVector(ring(ang),r);
     const c=mix(mix(stem,orange,min(1,s*4)),red,.44*(1-q)*sin(PI*s));return[pt,mix(c,colour('#f7cb66'),.35*pow(s,6))];
    },{wrap:true});
    if(q<.70)for(let k=0;k<3;k++){
     const start=shift(tip,axis,L*.80).addScaledVector(ring(k*2*PI/3),R*.40),end=shift(start,axis,L*.24);
     tube(s=>mix(start,end,s),.00032,.00022,colour('#ead5a0'),1,4);
     b.bead(end,.00085,.0015,colour('#b48e42'),{axis,rows:3,cols:4,tile:2});
    }
   }
  }
 }else throw Error('Unknown form '+p.kind);
 });
 // Neutralise excessively species-specific microtextures on the donor atlas.
 for(const [key,target,blend] of [['map',[249,248,247],.76],['normalMap',[128,128,255],.86]]){
  const tex=result.mesh.material[key],{width:w,height:h,data}=tex.image;
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
   const tile=(x>=w/2?1:0)+(y>=h/2?2:0);if(tile!==1&&tile!==2)continue;
   const i=(y*w+x)*4;for(let c=0;c<3;c++)data[i+c]=Math.round(data[i+c]*(1-blend)+target[c]*blend);
  }tex.needsUpdate=true;
 }
 return result;
}
