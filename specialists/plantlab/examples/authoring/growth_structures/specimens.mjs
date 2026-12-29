// Original Sarracenia, fountain grass and mophead hydrangea definitions.
// Stock species keys provide only native texture style; growth is authored here.
import {nativeBrush} from '../../../native_brush.mjs';
export async function build(ctx) {
 const result=await nativeBrush(ctx,async(b,{imp,parameters:p})=>{
 const {v,polar,shift,up,turn,colour,mix,shade}=await imp('src/nature/brush.js');
 const {frame}=await imp('src/plants/surfaces.js');
 const {sin,cos,PI,pow,max,min,abs,sqrt,exp}=Math,rnd=b.rng,signed=b.random,green=b.base;
 const tube=(path,r0,r1,c,rows=8,cols=6)=>b.sweep(path,t=>r0*(1-t)+r1*t,c,{rows,cols});
 if(p.kind==='pitcher'){
  for(let i=0;i<p.count;i++){
   const a=b.phase+i*turn+.22*signed(),d=polar(a),side=polar(a+PI/2);
   const H=p.height*(.52+.48*rnd()),R=H*(.105+.022*rnd()),lean=H*(.14+.28*rnd()),root=shift(v(0,.005,0),d,.018+.025*rnd()),wine=colour('#8b334b'),lime=colour('#c9d477'),c=b.varied(green);
   const center=t=>shift(root,d,lean*t*t).addScaledVector(up,H*t).addScaledVector(side,.10*R*sin(PI*t));
   const radius=t=>R*(.065+.935*pow(t,.90))*(1+.10*sin(PI*t));
   // The lumen is not a capped solid. Wall turns around the rolled lip and
   // returns to a closed inner floor. A continuous surface defines both sides.
   const angle=u=>2*PI*u;
   b.patch(36,32,1,(u,q)=>{
     const a=angle(u),outer=q<=.49,lip=q>.49&&q<.56;
     let t,r,pt,clr;
     if(outer){t=q/.49;r=radius(t);pt=center(t);}
     else if(lip){t=1;const l=(q-.49)/.07;r=radius(1)-R*.075*(1-cos(PI*l));pt=center(1).addScaledVector(up,R*.10*sin(PI*l));}
     else {t=1-(q-.56)/.44*.91;r=max(.0001,radius(t)-R*.15)*min(1,(1-q)/.025+.001);pt=center(t);}
     pt.addScaledVector(d,r*cos(a)).addScaledVector(side,r*sin(a)*.91);
     const veins=pow(max(0,cos(12*a+1.3*sin(PI*t))),20)*pow(t,.9);
     clr=mix(shade(c,.84+.27*t),lime,.32*t);
     clr=mix(clr,wine,min(.91,.68*veins+.48*pow(t,9)+(lip?.26:0)));
     if(!outer&&!lip)clr=shade(mix(clr,wine,.14+.24*(1-t)),.80+.18*t);
     return[pt,clr];},{wrap:true,minRows:24,minCols:20});
   // A narrow longitudinal wing, continuous with the outer wall.
   b.patch(18,4,1,(u,t)=>{const r=radius(t),w=R*.24*pow(sin(PI*t),.8),pt=center(t).addScaledVector(d,r+w*u);pt.addScaledVector(side,.10*w*sin(PI*u));return[pt,mix(shade(c,.87+.12*t),wine,.14+.3*pow(u,4))];});
   // Operculum projects over part of the opening, leaving a visible dark mouth.
   const attach=center(1).addScaledVector(d,-R*.94);
   const lidBase=attach.clone().addScaledVector(up,R*.27);
   tube(t=>mix(attach,lidBase,t),R*.13,R*.095,c,4,7);
   b.patch(12,16,1,(u,t)=>{const x=2*u-1,w=R*(.06+.97*pow(max(0,sin(PI*t)),.45)),pt=shift(lidBase,d,R*(.24*t+.40*t*t*t)).addScaledVector(side,w*x).addScaledVector(up,R*(1.38*t+.28*sin(PI*t)-.15*x*x+.11*sin(PI*t)*cos(8*x)));const vein=pow(max(0,cos(22*x+7*t)),17)*sin(PI*t);return[pt,mix(mix(lime,c,.45),wine,.20+.55*vein+.15*abs(x)**5)];});
  }
 }else if(p.kind==='grass'){
  const bladeCount=p.blades;
  for(let i=0;i<bladeCount;i++){
   const a=b.phase+i*turn+.38*signed(),d=polar(a),side=polar(a+PI/2),rank=rnd(),L=p.height*(.38+.60*rnd()),run=L*(.28+.56*rank),rise=L*(.82-.28*rank),root=shift(v(0,.004,0),d,.012+.045*rnd()),curl=.34*signed(),W=.008+.006*rnd(),c=b.varied(green,.45);
   const mid=t=>shift(root,d,run*pow(t,1.38)).addScaledVector(up,rise*sin(PI*t*(.62+.34*rank))).addScaledVector(side,curl*L*t*t);
   // Grass blades are long, narrow, folded and tapered; avoid ellipsoidal leaves.
   b.patch(18,4,1,(u,t)=>{const x=2*u-1,w=W*(.32+.68*pow(max(0,sin(PI*t**.65)),.65))*pow(1-t,.40)+.00008,pt=mid(t).addScaledVector(side,w*x*cos(.7*signedSeed(i)*t)).addScaledVector(up,w*(.38*abs(x)+.5*x*sin(.7*signedSeed(i)*t)));const col=mix(shade(c,.78+.30*t),b.accent,.26*pow(t,5)+.13*exp(-abs(x)*10));return[pt,col];});
  }
  function signedSeed(i){return sin(i*17.713+ b.phase);}
  // Loose, feathery inflorescences: actual paired spikelets on curved axes.
  for(let i=0;i<p.plumes;i++){
   const a=b.phase+i*turn+.2*signed(),d=polar(a),side=polar(a+PI/2),H=p.height*(.91+.29*rnd()),run=H*(.19+.23*rnd()),root=shift(v(0,.003,0),d,.015+.025*rnd()),axis=t=>shift(root,d,run*t*t).addScaledVector(up,H*(t-.10*t**4)).addScaledVector(side,.02*sin(PI*t));
   tube(axis,.0028,.0011,colour('#97945a'),20,5);
   const tan=colour('#d9cbb0'),base=colour('#a68b61');
   for(let k=0;k<20;k++){
    const t=.71+.28*k/19,at=axis(t),tangent=axis(min(1,t+.001)).sub(axis(t-.001)).normalize(),ring=frame(tangent),q=k/19,L=.040*(.20+.80*pow(sin(PI*q),.50))*(.85+.26*rnd());
    for(let j=0;j<4;j++){
     const dir=ring(j*PI/2+k*turn),tip=shift(at,dir,L).addScaledVector(tangent,L*.85);
     // A pair of tapered glumes and two awns per short stalk.
     tube(t=>mix(at,tip,t),.00065,.00028,base,1,4);
     for(const sign of [-1,1]){
      const offset=ring(j*PI/2+k*turn+sign*.4),end=shift(tip,offset,L*.15).addScaledVector(tangent,.013);
      b.blade(tip,offset,L*.31,.018,.0034,shade(tan,.90+.13*rnd()),{axis:tangent,tile:2,rows:3,cols:2,fold:.42,arch:.0015});
      const awnTip=shift(end,tangent,.013+.007*rnd()).addScaledVector(offset,.006);b.patch(2,1,2,(u,t)=>[mix(end,awnTip,t).addScaledVector(offset,(2*u-1)*.00065*(1-t)),tan]);
     }
    }
   }
  }
 }else if(p.kind==='hydrangea'){
  const sepal=colour('#a6b5e8'),heart=colour('#9daf80'),wood=colour('#657c45');
  for(let i=0;i<p.shoots;i++){
   const a=b.phase+i*turn+.28*signed(),d=polar(a),side=polar(a+PI/2),H=p.height*(.62+.38*rnd()),run=.10+.15*rnd(),root=shift(v(0,.006,0),d,.017),path=t=>shift(root,d,run*t*t).addScaledVector(up,H*t).addScaledVector(side,.032*sin(PI*t));
   tube(path,.006,.0025,wood,16,7);
   for(let k=0;k<4;k++){
    const t=.20+.205*k,at=path(t),L=.16*(1-.24*t)*(.85+.3*rnd());
    for(const sign of [-1,1]){
     const la=a+k*PI/2+(sign<0?PI:0)+.25*signed(),dir=polar(la),pt=shift(at,dir,.037).addScaledVector(up,.017);
     tube(t=>mix(at,pt,t),.0022,.0012,wood,4,5);
     b.blade(pt,dir,L,-.034-.019*rnd(),L*.39,b.varied(green),{rows:16,cols:8,fold:.20,twist:.28*signed(),arch:.040,power:.62,edge:(t,x)=>1+.065*cos(22*PI*t+2*x)*pow(sin(PI*t),.4),paint:(t,x,c)=>mix(c,b.accent,.16*exp(-abs(x)*12)+.08*pow(max(0,cos(40*t-abs(x)*12)),14))});
    }
   }
   // The head is an open branching corymb. Each visible floret has four
   // separate showy sepals and a small central fertile flower.
   const at=path(1),radius=.101*(.88+.25*rnd()),N=p.florets,clusterPhase=rnd()*2*PI;
   for(let j=0;j<N;j++){
    const q=(j+.5)/N,rho=radius*sqrt(1-pow(1-q,2)),a=clusterPhase+j*turn+.05*signed(),d=polar(a),y=radius*(.90*(1-q)+.04*signed()),point=shift(at,d,rho).addScaledVector(up,y+.008),joint=shift(at,d,rho*.44).addScaledVector(up,y*.35);
    tube(t=>t<.55?mix(at,joint,t/.55):mix(joint,point,(t-.55)/.45),.0014,.00065,wood,4,4);
    const axis=up.clone().multiplyScalar(max(.10,1-q)).addScaledVector(d,.18+.92*q).normalize(),ring=frame(axis),R=radius*(.235+.025*rnd()),phase=rnd()*2*PI,c=mix(sepal,colour('#c3c1eb'),.3*rnd());
    for(let k=0;k<4;k++){
     const dir=ring(phase+k*PI/2+.09*signed()),lat=dir.clone().cross(axis).normalize();
     b.patch(5,6,2,(u,t)=>{const x=2*u-1,w=R*.54*pow(max(0,sin(PI*t**1.32)),.40),pt=shift(point,dir,R*t).addScaledVector(lat,w*x).addScaledVector(axis,R*(.13*t+.09*sin(PI*t))+.18*w*x*x);return[pt,mix(shade(c,.87+.15*t),colour('#e8e6f7'),.16*pow(t,4)+.07*exp(-abs(x)*11))];});
    }
    b.bead(shift(point,axis,R*.09),R*.12,R*.10,heart,{axis,rows:3,cols:5});
   }
  }
 }else throw Error('Unknown growth form '+p.kind);
 });
 // Flower and pitcher surfaces use their authored colour patterns rather
 // than the donor species' strongly contrasting microtexture.
 if(['hydrangea','pitcher','grass'].includes(ctx.parameters.kind)){
  for(const [key,target,blend] of [['map',[249,248,247],.80],['normalMap',[128,128,255],.85]]){
   const tex=result.mesh.material[key],{width:w,height:h,data}=tex.image;
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    const tile=(x>=w/2?1:0)+(y>=h/2?2:0);
    if(tile!==2&&!(ctx.parameters.kind==='pitcher'&&tile===1))continue;
    const i=(y*w+x)*4;for(let c=0;c<3;c++)data[i+c]=Math.round(data[i+c]*(1-blend)+target[c]*blend);
   }tex.needsUpdate=true;
  }
 }
 return result;
}
