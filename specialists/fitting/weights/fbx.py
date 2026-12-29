import struct,zlib,numpy as np
from pathlib import Path
class Node:
 def __init__(self,name,p,c):self.name=name;self.p=p;self.c=c
 def get(self,name):return next((x for x in self.c if x.name==name),None)
 def all(self,name):return [x for x in self.c if x.name==name]
 def val(self,name):return self.get(name).p[0]
def read(path):
 b=Path(path).read_bytes(); ver=struct.unpack_from('<I',b,23)[0]; h='<QQQB' if ver>=7500 else '<IIIB'; hs=struct.calcsize(h)
 def parse(i):
  end,n,pl,nl=struct.unpack_from(h,b,i);i+=hs
  if not end:return None,i
  name=b[i:i+nl].decode();i+=nl;p=[]
  for _ in range(n):
   k=chr(b[i]);i+=1
   if k in 'YCBIFDL':
    fmt={'Y':'h','C':'?','B':'b','I':'i','F':'f','D':'d','L':'q'}[k];p.append(struct.unpack_from('<'+fmt,b,i)[0]);i+=struct.calcsize(fmt)
   elif k in 'SR':
    l=struct.unpack_from('<I',b,i)[0];i+=4;p.append(b[i:i+l].decode('utf8','replace') if k=='S' else b[i:i+l]);i+=l
   elif k in 'fdilbc':
    l,e,s=struct.unpack_from('<III',b,i);i+=12;raw=b[i:i+s];i+=s;p.append(np.frombuffer(zlib.decompress(raw) if e else raw,dtype={'f':'<f4','d':'<f8','i':'<i4','l':'<i8','b':'u1','c':'u1'}[k]).copy())
   else:raise ValueError(k)
  c=[]
  while i<end:
   a,i=parse(i)
   if a is None:break
   c.append(a)
  return Node(name,p,c),end
 root=[];i=27
 while i<len(b):
  a,i=parse(i)
  if a is None:break
  root.append(a)
 return Node('root',[],root)
def name(o):return o.p[1].split('\x00')[0]
def meshdata(root):
 O={o.p[0]:o for o in root.get('Objects').c}; con=[c.p for c in root.get('Connections').c if c.name=='C' and c.p[0]=='OO'];par={};ch={}
 for _,a,b,*_ in con:par.setdefault(a,[]).append(b);ch.setdefault(b,[]).append(a)
 for id,o in O.items():
  if o.name!='Geometry' or o.p[2]!='Mesh':continue
  model=O[par[id][0]];v=o.val('Vertices').reshape(-1,3);idx=o.val('PolygonVertexIndex');f=[];pol=[]
  for i in idx:
   pol.append(int(i if i>=0 else -i-1))
   if i<0:
    f.extend([pol[0],pol[j],pol[j+1]] for j in range(1,len(pol)-1));pol=[]
  skins=[O[x] for x in ch.get(id,[]) if O[x].name=='Deformer' and O[x].p[2]=='Skin'];clusters=[]
  for s in skins:
   for ci in ch[s.p[0]]:
    c=O[ci]; bone=next((O[x] for x in ch.get(ci,[]) if O[x].name=='Model'),None)
    if bone is None or c.get('Indexes') is None:continue
    clusters.append((name(bone),bone.p[0],c,c.val('Indexes'),c.val('Weights'),c.val('TransformLink').reshape(4,4).T))
  yield dict(name=name(model),v=v,f=np.array(f),clusters=clusters,model=model,geo=o,objects=O,parents=par,children=ch)
if __name__=='__main__':
 import sys
 for path in sys.argv[1:]:
  print(path)
  for m in meshdata(read(path)):
   print(m['name'],len(m['v']),len(m['f']),m['v'].min(0).round(3),m['v'].max(0).round(3),len(m['clusters']), [(x[0],x[5][:3,3].round(3).tolist()) for x in m['clusters'] if x[0] in ['Hips','UpperLeg_L','Upper_leg.L','Chest','UpperChest']])
