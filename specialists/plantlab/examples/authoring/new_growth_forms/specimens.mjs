// Original growth definitions. Species keys select procedural texture styles only.
import {nativeBrush} from '../../../native_brush.mjs';
export async function build(ctx){
 const result=await nativeBrush(ctx,async(b,{imp,parameters:p})=>{
 const {v,polar,shift,up,turn,colour,mix,shade}=await imp('src/nature/brush.js');
 const {frame}=await imp('src/plants/surfaces.js');
 const {sin,cos,PI,pow,max,min,abs}=Math,rnd=b.rng,signed=b.random,green=b.base;
 const tube=(path,r0,r1,c,rows=8,cols=6)=>b.sweep(path,t=>r0*(1-t)+r1*t,c,{rows,cols});
 if(p.kind==='fern'){
 const compact=p.economy==='compact', stemRows=compact?8:p.economy?12:18;
 const hostPoint=(path,t)=>{if(!p.economy)return path(t);const u=t*stemRows,i=Math.min(stemRows-1,Math.floor(u));return mix(path(i/stemRows),path((i+1)/stemRows),u-i);};
 for(let i=0;i<p.fronds;i++){
 const a=b.phase+i*turn+.23*signed(),d=polar(a),side=polar(a+PI/2),rank=i/(p.fronds-1),L=p.length*(.72+.28*rnd())*(1-.25*rank),rise=L*(.45+.65*rank),run=L*(1-.32*rank),root=polar(a,.018),curl=.08*signed();
 const rachis=t=>shift(root,d,run*t).addScaledVector(up,rise*sin(PI*t*.83)-L*.27*t*t).addScaledVector(side,L*curl*t*t);
 tube(rachis,.0034,.00045,colour('#829444'),stemRows,p.economy?3:5);
 for(let k=0;k<p.pairs;k++){
 const t=.17+.79*k/(p.pairs-1),at=hostPoint(rachis,t),axis=rachis(min(1,t+.01)).sub(rachis(max(0,t-.01))).normalize(),w=L*(.025+.047*pow(sin(PI*t),.8)),len=L*(.055+.135*pow(sin(PI*t),.64))*(.92+.15*rnd());
 for(const sign of [-1,1]){
 const dir=side.clone().multiplyScalar(sign).addScaledVector(axis,.22+.42*t).normalize(),tip=dir.clone().multiplyScalar(len).addScaledVector(up,-len*.20),pt=shift(at,axis,sign===1?len*.035:0),mid=q=>shift(pt,tip,q).addScaledVector(up,len*.16*sin(PI*q));
 b.blade(pt,dir,len,-len*.16,w*.52,b.varied(green),{mid,rows:compact?2:p.economy?3:5,cols:p.economy?1:4,fold:.26,twist:.15*signed(),power:.60,edge:(q,x)=>1+.055*cos(14*PI*q+x),paint:(q,x,c)=>mix(c,b.accent,.19*Math.exp(-abs(x)*18))});}}
 b.blade(hostPoint(rachis,.95),d,L*.09,-L*.025,L*.012,green,{rows:compact?2:p.economy?3:6,cols:p.economy?1:4,fold:.2});}
 }else if(p.kind==='orchid'){
 for(let i=0;i<p.leaves;i++){
 const a=b.phase+(i%2)*PI+.16*signed(),d=polar(a),side=polar(a+PI/2),L=.255*(1-.085*i)*(.88+.24*rnd()),root=shift(v(0,.025+.008*i,0),d,.007),mid=t=>shift(root,d,L*(.92+.04*i/5)*t).addScaledVector(up,L*((.19+.055*i)*sin(PI*t*.87)-(.15-.051*i)*t*t));
 const bend=.16*signed(),twist=.24*signed(),base=b.varied(green);
 b.patch(22,12,1,(u,q)=>{const t=.5-.5*cos(PI*q),x=2*u-1,w=L*.238*(.009+pow(max(0,sin(PI*t)),.38)*(.80+.33*t)),pt=mid(t).addScaledVector(side,L*bend*t*t+w*x).addScaledVector(up,w*(.12*x*x+x*twist*t-.18*pow(abs(x),5)*t));return[pt,mix(shade(base,.80+.22*t-.07*x*x),colour('#9fae73'),.065*Math.exp(-abs(x)*23))];});}
 for(let i=0;i<6;i++){const a=b.phase+i*turn+.25*signed(),d=polar(a),side=polar(a+PI/2),root=shift(v(0,.026+.007*rnd(),0),d,.012),L=.042+.13*rnd(),bend=.65*signed(),lift=.012+.036*rnd(),drop=.012+.042*rnd();b.sweep(t=>shift(root,d,L*t).addScaledVector(side,L*bend*sin(PI*t*.75)*t).addScaledVector(up,lift*sin(PI*t*.94)-drop*t*t),t=>.0036*(1-.22*t),colour('#a0aa94'),{rows:18,cols:8,tile:3,paint:(t,a,c)=>mix(c,colour('#6e995b'),.58*pow(t,12))});}
 function flower(at,axis,R){
 const vertical=up.clone().addScaledVector(axis,-up.dot(axis)).normalize(),right=vertical.clone().cross(axis).normalize(),rad=a=>vertical.clone().multiplyScalar(cos(a)).addScaledVector(right,sin(a));
 const white=colour('#fff4e9'),pink=colour('#e4a8bf'),wine=colour('#a63c74');
 for(const [a,L,w,depth] of [[0,1.02,.30,-.12],[2.40,.91,.31,-.12],[-2.40,.91,.31,-.12],[1.42,1.04,.63,.045],[-1.42,1.04,.63,.045]]){
 const d=rad(a+.045*signed()),base=shift(at,axis,R*depth);
 const sideways=d.clone().cross(axis).normalize(),curl=.10*signed();
 b.patch(20,16,2,(u,q)=>{const t=.5-.5*cos(PI*q),x=2*u-1,width=R*w*pow(max(0,sin(PI*t)),.36)*(.84+.30*t),point=shift(base,d,R*L*t).addScaledVector(sideways,width*x).addScaledVector(axis,R*(.09*t+.08*sin(PI*t))+width*(.12*x*x+curl*.45*x*t+.04*sin(9*t+5*x)*pow(abs(x),5)));return[point,mix(shade(white,.96+.04*t-.08*x*x),pink,.07+.14*(1-t)**2+.09*pow(abs(x),8)+.07*pow(max(0,cos(PI*(3*x+1.25*x*t))),16)*sin(PI*t))];});}
 const lipbase=shift(at,axis,R*.17),down=vertical.clone().negate(),gold=colour('#f1b92e');
 // Separate curled side lobes and a projecting, notched central labellum.
 for(const sign of [-1,1])b.patch(12,10,2,(u,t)=>{const x=2*u-1,w=R*.105*pow(max(0,sin(PI*t)),.52),point=shift(lipbase,right,sign*R*(.035+.22*t)).addScaledVector(vertical,R*(-.03+.18*sin(PI*t)+.06*t)+w*x).addScaledVector(axis,R*(.06+.24*t+.09*sin(PI*t))+w*(.8*x*x+sign*.4*x));let c=mix(white,pink,.2+.35*t);c=mix(c,wine,.16*pow(max(0,cos(28*t+11*x)),18)+.25*pow(abs(x),6));return[point,c];});
 b.patch(18,16,2,(u,t)=>{const x=2*u-1,w=R*(.035+.15*pow(sin(PI*t*.88),.80)),notch=.105*pow(1-abs(x),4)*pow(t,6),point=shift(lipbase,down,R*(.46*t-notch)).addScaledVector(right,x*w).addScaledVector(axis,R*(.075+.35*t-.11*t*t+.10*x*x+.045*sin(10*x+3*t)*pow(t,5)));let c=mix(white,wine,(.18+.66*t)*(.75+.25*cos(PI*x*.5)));c=mix(c,white,.65*pow(abs(x),8));c=mix(c,gold,.88*pow(1-t,4));const spots=pow(max(0,cos(42*t+8*x)*cos(21*x-10*t)),14);c=mix(c,wine,.72*spots*(1-t));return[point,c];});
 for(const sign of [-1,1])b.bead(shift(lipbase,right,sign*R*.048).addScaledVector(axis,R*.105),R*.026,R*.060,gold,{axis,rows:6,cols:8,depth:.78});
 b.sweep(t=>shift(at,axis,R*(.12+.19*t)).addScaledVector(vertical,R*(.075+.045*sin(PI*t)-.025*t*t)),t=>R*(.062-.023*t),white,{rows:10,cols:8,tile:2});
 b.bead(shift(at,axis,R*.31).addScaledVector(vertical,R*.05),R*.050,R*.042,colour('#fff4cc'),{axis,rows:6,cols:9,depth:.78});}
 // Racemes emerge from separate leaf axils, then arch under their own weight.
 // Blossoms are arranged in two ranks. Their pedicel direction, not a fixed
 // world axis, establishes facing. A projected vertical vector keeps lips down.
 const exposure=polar(p.facingAzimuth??(b.phase+PI/2));
 for(let i=0;i<p.spikes;i++){
 const sideSign=i%2?1:-1,a=(p.facingAzimuth??(b.phase+PI/2))+sideSign*(1.02+.24*rnd()),d=polar(a),lateral=polar(a+PI/2),H=.50-.072*i+.035*rnd(),reach=.34-.065*i+.035*rnd(),root=shift(v(0,.035+.009*i,0),d,.022);
 const P0=root,P1=shift(root,d,.025).addScaledVector(up,H*1.25),P2=shift(root,d,reach*.55).addScaledVector(up,H*1.34),P3=shift(root,d,reach).addScaledVector(up,H*.77);
 const spike=t=>P0.clone().multiplyScalar((1-t)**3).addScaledVector(P1,3*(1-t)**2*t).addScaledVector(P2,3*(1-t)*t*t).addScaledVector(P3,t**3).addScaledVector(lateral,.018*sin(PI*t));
 tube(spike,.0034,.0010,colour('#65794b'),34,7);
 // Place blooms by approximate arc length, rather than equally spaced curve parameters.
 const samples=[0];let distance=0;for(let k=1;k<=128;k++){distance+=spike(k/128).distanceTo(spike((k-1)/128));samples.push(distance);}
 const parameterAt=dist=>{let k=1;while(k<128&&samples[k]<dist)k++;return ((k-1)+(dist-samples[k-1])/max(1e-6,samples[k]-samples[k-1]))/128;};
 const count=p.flowers,first=distance*.48,last=distance*.87;
 for(let j=0;j<count;j++){
 const fraction=j/max(1,count-1),t=parameterAt(first+(last-first)*fraction),at=spike(t),sign=(j%2?1:-1)*(i%2?-1:1),tangent=spike(min(1,t+.002)).sub(spike(max(0,t-.002))).normalize();
 const cross=tangent.clone().cross(up).normalize();if(cross.dot(exposure)<0)cross.negate();
 const across=cross.clone().cross(tangent).normalize();if(across.dot(up)<0)across.negate();
 // Opposite insertion sides along a curved rachis; turn toward the open side
 // of the arch to varying degrees, with distinctly different azimuths.
 const horizontal=tangent.clone().addScaledVector(up,-tangent.dot(up)).normalize();
 const f=cross.clone().multiplyScalar(.88).addScaledVector(horizontal,sign*(.42+.24*rnd())+.16*signed()).addScaledVector(up,.02+.20*rnd()).normalize();
 const R=(.044-.007*fraction)*(.93+.14*rnd());
 const end=shift(at,f,.033+.009*rnd()).addScaledVector(across,sign*(.009+.007*rnd())).addScaledVector(up,.005);
 const c1=shift(at,across,sign*.013).addScaledVector(cross,.008),c2=shift(end,f,-.015);
 tube(q=>at.clone().multiplyScalar((1-q)**3).addScaledVector(c1,3*(1-q)**2*q).addScaledVector(c2,3*(1-q)*q*q).addScaledVector(end,q**3),.0018,.0013,colour('#729151'),8,6);
 b.blade(at,across.clone().multiplyScalar(sign),.010,.003,.003,green,{axis:cross,rows:5,cols:3,fold:.15});
 flower(end,f,R);
 }
 // Closed buds at the tapering end, each with a short pedicel.
 for(let j=0;j<3;j++){const t=.90+.04*j,at=spike(t),axis=d.clone().addScaledVector(up,-.18-.09*j).normalize(),side=lateral.clone().multiplyScalar(j%2?1:-1),end=shift(at,axis,.018-.003*j).addScaledVector(side,.010-.002*j);tube(q=>mix(at,end,q),.0013,.0009,green,5,5);b.bead(end,.0085-.0014*j,.012-.002*j,colour('#c5c8a6'),{axis,rows:9,cols:12,depth:.85,tile:3});}
 }

 }else if(p.kind==='succulent'){
 for(let i=0;i<p.leaves;i++){
 const q=i/(p.leaves-1),a=b.phase+i*turn+.12*signed(),d=polar(a),s=polar(a+PI/2),L=p.radius*(1-.81*q)*(.90+.17*rnd()),W=L*(.27+.055*rnd()),root=shift(v(0,.014+.038*q,0),d,.009*(1-q)),c=mix(b.varied(green),colour('#bdd7b4'),.35*q),tip=colour('#c7888c');
 b.patch(16,16,3,(u,t0)=>{const t=.5-.5*cos(PI*t0),angle=u*2*PI,xx=cos(angle),yy=sin(angle),profile=pow(max(0,sin(PI*t**1.32)),.60),width=W*profile,thick=L*(.11*(1-.42*t))*profile,center=shift(root,d,L*t*(1-.17*q)).addScaledVector(up,L*((.15+.70*q)*t+.27*t*t));const point=center.addScaledVector(s,width*xx).addScaledVector(up,thick*yy*(yy>0?.65:1.1)+width*.34*xx*xx);let col=shade(c,.91+.12*t+.055*yy);col=mix(col,tip,.48*pow(t,8)+.16*pow(abs(xx),10)*pow(t,2));return[point,col];},{wrap:true,minRows:6,minCols:8});}
 }else if(p.kind==='climber'){
 const purple=colour('#8b79df'),heart=colour('#fff2e2');
 const leaf=(at,a,L)=>{const d=polar(a),s=polar(a+PI/2),tip=shift(at,d,L*.15).addScaledVector(up,.025);tube(q=>mix(at,tip,q),.002,.0012,green,3,5);
 b.patch(10,8,1,(u,t)=>{const x=2*u-1,shape=(.012+.988*pow(max(0,sin(PI*t**.55)),.68)),width=L*.49*shape,pt=shift(tip,d,L*t-L*.55*x*x*pow(1-t,2)*shape).addScaledVector(s,width*x).addScaledVector(up,L*(.25*sin(PI*t)-.29*t+.12*x*x*shape));return[pt,mix(shade(green,.86+.14*t+.08*cos(5*x)),b.accent,.22*Math.exp(-abs(x)*17))];});};
 const flower=(at,axis,R)=>{const ring=frame(axis),phase=rnd()*2*PI;
 // Continuous basal tube with five distinct, softly scalloped distal lobes and radial pleats.
 b.patch(22,50,2,(u,t)=>{const a=u*2*PI,sector=cos(5*a+phase),valley=pow((1-sector)*.5,5),lobe=pow((1+sector)*.5,.8),edge=pow(t,5),flare=pow(t,2.1),r=R*(.045+.955*flare)*(1+edge*(.095*lobe-.16*valley)),len=R*(.76*(1-pow(1-t,1.7))+.10*pow(t,2.5)*valley-.09*pow(t,7)+.045*edge*sin(10*a+phase)+.025*edge*cos(5*a+phase));
 const pt=shift(at,ring(a),r).addScaledVector(axis,len);let c=mix(colour('#fff9ec'),colour('#6755c9'),min(1,pow(t,.83)*1.19));c=mix(c,colour('#a499ef'),.22*edge*(.6+.4*lobe));const ray=pow((1-sector)*.5,9)*(.75-.30*t);c=mix(c,colour('#e7d9fa'),ray*(.38+.45*t));c=mix(c,colour('#f4e8fa'),.52*pow(1-t,4));return[pt,c];},{wrap:true,minRows:10,minCols:25});
 for(let i=0;i<5;i++)b.blade(at,ring(i*2*PI/5),R*.20,R*.28,R*.07,green,{axis,rows:5,cols:4,fold:.42});
 for(let i=0;i<5;i++){const d=ring(i*2*PI/5+phase/5),base=shift(at,axis,R*.14),tip=shift(at,axis,R*.38).addScaledVector(d,R*.062);b.sweep(q=>mix(base,tip,q),R*.007,heart,{rows:5,cols:5,tile:2});b.bead(tip,R*.017,R*.029,colour('#fff1ba'),{axis,rows:5,cols:7});}
 b.sweep(t=>shift(at,axis,R*(.12+.31*t)),t=>R*.013,heart,{rows:5,cols:6,tile:2});b.bead(shift(at,axis,R*.43),R*.025,R*.025,colour('#f8e5c8'),{axis,rows:5,cols:7});};
 for(let j=0;j<p.stems;j++){
 const H=p.height*(.80+.20*rnd()),x=(j-(p.stems-1)/2)*p.spacing,phase=b.phase+j*turn,turns=3.2+.8*rnd(),path=t=>v(x*(1-Math.exp(-t*12))+.026*cos(phase+t*2*PI*turns),H*t,.026*sin(phase+t*2*PI*turns));
 tube(path,.004,.0016,green,60,6);
 for(let k=0;k<12;k++){const t=.12+.85*k/11,at=path(t),a=phase+k*turn+.30*signed();leaf(at,a,.155*(1-.30*t)*(.85+.3*rnd()));if(k>3&&k%2===j%2){const f=polar(a+(k%2?1:-1)*.85).addScaledVector(up,.26+.30*rnd()).normalize(),end=shift(at,f,.105).addScaledVector(up,.060);tube(q=>mix(at,end,q).addScaledVector(up,.012*sin(PI*q)),.0021,.0012,green,6,5);flower(end,f,.048*(.86+.25*rnd()));}}
 const at=path(.60),sign=j%2?1:-1,L=.24,branch=t=>shift(at,v(sign,0,.15),L*t).addScaledVector(up,L*(.6*t-.9*t*t)).addScaledVector(v(0,0,1),.035*sin(PI*t));tube(branch,.0025,.001,green,12,5);for(let k=0;k<4;k++)leaf(branch(.2+.25*k),phase+k*turn,.09-.009*k);}
 }else throw Error('Unknown growth form '+p.kind);
 });
 if(['orchid','climber'].includes(ctx.parameters.kind))for(const [key,target,blend] of [['map',[249,248,247],.78],['normalMap',[128,128,255],.90]]){const tex=result.mesh.material[key],{width:w,height:h,data}=tex.image;for(let y=h/2;y<h;y++)for(let x=0;x<w/2;x++){const i=(y*w+x)*4;for(let c=0;c<3;c++)data[i+c]=Math.round(data[i+c]*(1-blend)+target[c]*blend);}tex.needsUpdate=true;}
 if(ctx.parameters.kind==='succulent')for(const [key,target,blend] of [['map',[249,248,247],.93],['normalMap',[128,128,255],.96],['roughnessMap',[255,180,0],.85]]){const tex=result.mesh.material[key],{width:w,height:h,data}=tex.image;for(let y=h/2;y<h;y++)for(let x=w/2;x<w;x++){const i=(y*w+x)*4;for(let c=0;c<3;c++)data[i+c]=Math.round(data[i+c]*(1-blend)+target[c]*blend);}tex.needsUpdate=true;}
 return result;
}
