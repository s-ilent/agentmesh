// Standalone pre-bake adapter. Input vertex records xyz or uv, ordered triangles.
#include "xatlas.h"
#include <iostream>
#include <vector>
#include <iomanip>
#include <string>
int main(int argc,char**argv){
 if(argc!=4)return 1; bool pack=std::string(argv[1])=="pack"; unsigned res=std::stoul(argv[2]),pad=std::stoul(argv[3]);
 unsigned nv,nf; if(!(std::cin>>nv>>nf)||!nv||!nf)return 2;
 std::vector<float> p(nv*(pack?2:3));std::vector<uint32_t> ix(nf*3),fam(nf);
 for(auto &x:p)if(!(std::cin>>x))return 2;
 for(auto &x:ix)if(!(std::cin>>x)||x>=nv)return 2;
 for(auto &x:fam)if(!(std::cin>>x))return 2;
 auto *a=xatlas::Create(); xatlas::AddMeshError err;
 if(pack){xatlas::UvMeshDecl d;d.vertexUvData=p.data();d.vertexCount=nv;d.vertexStride=8;d.indexData=ix.data();d.indexCount=ix.size();d.indexFormat=xatlas::IndexFormat::UInt32;d.faceMaterialData=fam.data();err=xatlas::AddUvMesh(a,d);}
 else{xatlas::MeshDecl d;d.vertexPositionData=p.data();d.vertexCount=nv;d.vertexPositionStride=12;d.indexData=ix.data();d.indexCount=ix.size();d.indexFormat=xatlas::IndexFormat::UInt32;err=xatlas::AddMesh(a,d);}
 if(err!=xatlas::AddMeshError::Success){xatlas::Destroy(a);return 3;}
 xatlas::ChartOptions co;co.fixWinding=true;
 xatlas::PackOptions po;po.resolution=res;po.padding=pad;po.bruteForce=true;
 xatlas::Generate(a,co,po);
 if(a->meshCount!=1||a->atlasCount!=1||a->meshes[0].indexCount!=ix.size()){xatlas::Destroy(a);return 4;}
 auto &m=a->meshes[0];std::cout<<a->width<<' '<<a->height<<' '<<m.chartCount<<'\n'<<std::setprecision(9);
 for(unsigned j=0;j<ix.size();j++){auto &v=m.vertexArray[m.indexArray[j]];if(v.atlasIndex!=0||v.xref!=ix[j]){xatlas::Destroy(a);return 5;}std::cout<<v.uv[0]<<' '<<v.uv[1]<<' '<<v.chartIndex+1<<'\n';}
 xatlas::Destroy(a);
}
