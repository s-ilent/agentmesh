"""Measured rectangular grids and reusable removable panel assemblies.

All inputs to these functions use metres. Grid measurements must already
be expressed in an authored orthonormal local frame; no axis discovery.
Hardware is a simplified unthreaded socket-head representation, not an
engineering fastener specification or structural design.
"""
import math
import numpy as np


def fit_axis(observations, *, max_error_m, holdout=(), expected_pitch_m=None, pitch_tolerance_m=None):
    """Weighted fit x(i)=origin+pitch*i, with independent indexed checks.

    Observations are {index, position_m, optional weight}; no outlier removal.
    Repeated index measurements are allowed. Holdouts must use unseen indices.
    """
    def rows(items):
        out=[]
        for item in items:
            i=item['index'];x=float(item['position_m']);w=float(item.get('weight',1))
            if type(i) is not int or abs(i)>100000 or not math.isfinite(x+w) or w<=0:
                raise ValueError('Invalid indexed grid observation')
            out.append((i,x,w))
        return np.array(out,float).reshape(-1,3)
    a=rows(observations);b=rows(holdout)
    if len(a)<2 or len(set(a[:,0]))<2 or not math.isfinite(max_error_m) or max_error_m<=0:
        raise ValueError('Need two different indices and a positive error tolerance')
    if set(a[:,0])&set(b[:,0]):raise ValueError('Holdout indices overlap fit indices')
    i,x,w=a.T;center=np.average(i,weights=w);scale=np.ptp(i)
    X=np.column_stack([np.ones(len(i)),(i-center)/scale]);sw=np.sqrt(w/w.max())
    coeff=np.linalg.lstsq(X*sw[:,None],x*sw,rcond=None)[0]
    pitch=float(coeff[1]/scale);origin=float(coeff[0]-pitch*center)
    if not math.isfinite(origin+pitch) or pitch<=0:raise ValueError('Nonpositive grid pitch')
    if expected_pitch_m is not None:
        if pitch_tolerance_m is None or not math.isfinite(expected_pitch_m+pitch_tolerance_m) or expected_pitch_m<=0 or pitch_tolerance_m<0 or abs(pitch-expected_pitch_m)>pitch_tolerance_m:
            raise ValueError('Measured pitch outside expected range')
    residual=x-(origin+pitch*i);validation=b[:,1]-(origin+pitch*b[:,0])
    if max(abs(residual))>max_error_m or len(validation) and max(abs(validation))>max_error_m:
        raise ValueError('Grid residual exceeds tolerance')
    return dict(origin_m=origin,pitch_m=pitch,fit_samples=len(a),holdout_samples=len(b),
                rms_m=float(np.sqrt(np.average(residual**2,weights=w))),max_error_m=float(max(abs(residual))),
                holdout_max_error_m=float(max(abs(validation))) if len(validation) else None,
                holdout_validated=bool(len(b)),fit_residuals_m=residual.tolist(),holdout_residuals_m=validation.tolist())


def panel_array(spec):
    """Generate a metre assembly manifest with real through-holes and hardware.

    Grid origins are first cell CENTRES. Panel dimensions are pitch minus gap.
    Each panel has four identical mounts inset from edges. The fastener head
    seats on the top face; the shaft extends below it. No substrate is assumed.
    """
    if spec.get('schema')!=1 or spec.get('units')!='m':raise ValueError('Expected metre module spec')
    nx,ny=spec['count']
    if any(type(x) is not int or not 1<=x<=64 for x in (nx,ny)) or nx*ny>128:raise ValueError('Panel count exceeds budget')
    fit={axis:fit_axis(**spec['axes'][axis]) for axis in ('x','y')}
    px,py=[fit[k]['pitch_m'] for k in ('x','y')];ox,oy=[fit[k]['origin_m'] for k in ('x','y')]
    gx,gy=map(float,spec['gap_m']);th=float(spec['thickness_m']);inset=float(spec['mount_inset_m'])
    h=spec['hardware'];shaft=float(h['shaft_radius_m']);hole=float(h['hole_radius_m']);head=float(h['head_radius_m']);height=float(h['head_height_m']);length=float(h['shaft_length_m']);socket=float(h['socket_apothem_m']);depth=float(h['socket_depth_m']);bevel=float(h.get('head_bevel_m',0))
    values=[gx,gy,th,inset,shaft,hole,head,height,length,socket,depth,bevel]
    if not np.isfinite(values).all() or min(values[:-1])<=0 or bevel<0:raise ValueError('Invalid module dimensions')
    w,d=px-gx,py-gy;segments=48
    clearance=hole*math.cos(math.pi/segments)-shaft
    if min(w,d)<=2*(inset+head) or inset<=head or not shaft<hole<head or clearance<=0 or length<th or not 0<depth<height or socket/math.cos(math.pi/6)>=head-bevel or bevel>=height/2:
        raise ValueError('Mount pattern, fastener envelope or seating is invalid')
    centers=[(sx*(w/2-inset),sy*(d/2-inset)) for sy in (-1,1) for sx in (-1,1)]
    cuts=[dict(shape=dict(kind='cylinder',radius=hole,depth=th*3,low_segments=segments,high_segments=segments),position=[x,y,0]) for x,y in centers]
    shape=dict(kind='box',dimensions=[w,d,th],cuts=cuts)
    fast=dict(kind='socket_fastener',shaft_radius=shaft,shaft_length=length,head_radius=head,head_height=height,socket_apothem=socket,socket_depth=depth,head_bevel=bevel,low_segments=24,high_segments=60)
    parts=[];groups=[];datums=[]
    for j in range(ny):
        for i in range(nx):
            key=f'panel.{i:02d}.{j:02d}';groups.append(dict(id=key,position=[ox+i*px,oy+j*py,0]))
            parts.append(dict(id=key+'.plate',parent=key,shape=shape,material='panel',**({'metric_uv':spec['metric_uv']} if 'metric_uv' in spec else {})))
            for k,(x,y) in enumerate(centers):
                parts.append(dict(id=f'{key}.fastener{k}',parent=key,position=[x,y,th/2],shape=fast,material='hardware'))
                datums.append(dict(id=f'{key}.mount{k}',object=key,point=[x,y,th/2]))
    manifest=dict(schema=1,id=spec.get('id','measured-panel-array'),units='m',parameters={},groups=groups,parts=parts,datums=datums,
                  materials=spec.get('materials',{'panel':{'recipe':'powder_coat'},'hardware':{'recipe':'brushed_metal'}}),
                  expected_dimensions=[nx*px-gx,ny*py-gy,length+height],dimension_tolerance=1e-5,
                  reference={'status':'indexed-grid-fit','note':'Source observations and authored hardware dimensions; no structural engineering validation'})
    report=dict(grid=fit,panel_count=nx*ny,mount_count=4*nx*ny,panel_size_m=[w,d,th],gaps_m=[gx,gy],min_radial_clearance_m=clearance,
                head_edge_margin_m=inset-head,shaft_projection_m=length-th,assembly_bounds_m=[nx*px-gx,ny*py-gy,length+height])
    return manifest,report
