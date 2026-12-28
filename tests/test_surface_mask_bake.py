"""Check physical edge-mask response and curvature layer on completed panel bakes."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image

def check(weathered,baseline):
    weathered,baseline=Path(weathered),Path(baseline)
    with np.load(weathered/'raw/geometry.npz') as g:
        p=g['positions']+g['assembly_offsets'];f=g['vertices'];u=g['uv'];offs=g['assembly_offsets'];tri=p[f]
        case=np.all(offs[f]==0,axis=(1,2));im=np.asarray(Image.open(weathered/'finished/metallic.png').convert('RGB'))[:,:,0]
        h,w=im.shape
        def sample(x,y):
            for k in np.flatnonzero(case & (np.max(abs(tri[:,:,2]-.006),axis=1)<2e-6)):
                q=tri[k,:,:2];a=(q[1:]-q[:1]).T
                if abs(np.linalg.det(a))<1e-15:continue
                b=np.linalg.solve(a,np.array([x,y])-q[0]);b=np.r_[1-b.sum(),b]
                if b.min()>=-1e-8:
                    uv=b@u[k];return int(im[min(h-1,max(0,int((1-uv[1])*h))),min(w-1,max(0,int(uv[0]*w)))])
            raise ValueError('Physical sample not on case receiver')
        samples=[sample(x,.025) for x in [.055,.075,.076,.077,.078,.079]]
    assert samples[0]==0 and samples[-1]>=160 and all(a<=b for a,b in zip(samples,samples[1:])),samples
    def cap_roughness(folder):
        report=json.loads((folder/'asset-report.json').read_text());offset=np.asarray(report['construction']['translations']['PART_2'])
        with np.load(folder/'raw/geometry.npz') as g:
            ids=np.unique(g['chart'][np.all(np.isclose(g['assembly_offsets'][g['vertices']],offset,atol=1e-8,rtol=0),axis=(1,2))]);mask=np.isin(g['labels'],ids)
        values=np.asarray(Image.open(folder/'finished/roughness.png').convert('RGB'))[:,:,0][mask]
        return float(np.median(values))
    old,new=cap_roughness(baseline),cap_roughness(weathered)
    assert new<old*.6,(old,new)
    return dict(edge_metallic_8bit=samples,physical_x_m=[.055,.075,.076,.077,.078,.079],physical_y_m=.025,cap_roughness_median_8bit_before=old,cap_roughness_median_8bit_after=new)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('weathered',type=Path);p.add_argument('baseline',type=Path);a=p.parse_args();print(json.dumps(check(a.weathered,a.baseline),indent=2))
