
#include "manifold/manifold.h"
#include "manifold/mesh.h"
#include <iostream>
#include <iomanip>
#include <stdexcept>
#include <cmath>
#include <vector>
#include <string>
using namespace manifold;
static void require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
template<class T> T read(){T v{};require(bool(std::cin>>v),"invalid input");return v;}
Manifold readmesh(uint32_t id){
  auto n=read<size_t>(), f=read<size_t>();
  require(n>=4 && f>=4 && n<=10000000 && f<=20000000,"invalid size");
  MeshGL64 mesh;
  for(size_t i=0;i<n*3;i++){double v=read<double>();require(std::isfinite(v),"nonfinite");mesh.vertProperties.push_back(v);}
  for(size_t i=0;i<f;i++){
    for(int j=0;j<3;j++){auto ix=read<uint64_t>();require(ix<n,"index");mesh.triVerts.push_back(ix);}
    auto face=read<uint64_t>();require(face<=2147483647,"face id");mesh.faceID.push_back(face);
  }
  mesh.runIndex={0,3*f};mesh.runOriginalID={id};
  Manifold solid(mesh);
  require(solid.Status()==Manifold::Error::NoError && solid.Volume()>0,"invalid input solid");
  return solid;
}
int main(){try{
  auto op=read<std::string>();
  auto id=Manifold::ReserveIDs(2);
  auto a=readmesh(id),b=readmesh(id+1);
  Manifold c;
  if(op=="DIFFERENCE")c=a-b;else if(op=="UNION")c=a+b;
  else if(op=="INTERSECT")c=a^b;else throw std::runtime_error("invalid operation");
  require(c.Status()==Manifold::Error::NoError,"boolean failed");
  auto mesh=c.GetMeshGL64();
  require(mesh.numProp==3 && mesh.mergeFromVert.empty(),"unexpected property vertices");
  require(mesh.faceID.size()==mesh.NumTri(),"missing face provenance");
  std::cout<<std::setprecision(17)<<mesh.NumVert()<<" "<<mesh.NumTri()<<" "<<c.Volume()<<"\n";
  for(size_t i=0;i<mesh.NumVert();i++){auto p=mesh.GetVertPos(i);std::cout<<p.x<<" "<<p.y<<" "<<p.z<<"\n";}
  for(size_t r=0;r<mesh.NumRun();r++){
    auto oid=mesh.runOriginalID[r];require(oid==id || oid==id+1,"unknown original");
    for(size_t i=mesh.runIndex[r]/3;i<mesh.runIndex[r+1]/3;i++){
      auto t=mesh.GetTriVerts(i);
      std::cout<<t.x<<" "<<t.y<<" "<<t.z<<" "<<(oid-id)<<" "<<mesh.faceID[i]<<" "<<mesh.Backside(r)<<"\n";
    }
  }
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
