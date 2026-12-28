"""Explicit scalar pose controls and piecewise-linear corrective shapes.
No automatic bone-angle inference, extrapolation or multi-axis driver.
"""
import numpy as np
from .pose_fit import fit, audit_clearance, skin
from .surface_deform import _mesh, _normals, _indices


def blend_weights(knots, value):
    k = np.asarray(knots, float); v = float(value)
    if k.ndim != 1 or not 2 <= len(k) <= 32 or not np.isfinite(k).all() or np.any(np.diff(k) <= 0) or not np.isfinite(v) or not k[0] <= v <= k[-1]:
        raise ValueError('Expected increasing knots and an in-range pose control')
    i = min(int(np.searchsorted(k, v, side='right')-1), len(k)-2)
    a = (v-k[i])/(k[i+1]-k[i]); w = np.zeros(len(k)); w[i] = 1-a; w[i+1] = a
    return w


def evaluate(bank, value):
    shapes = np.asarray(bank['shapes_m'], float); w = blend_weights(bank['knots'], value)
    if shapes.ndim != 3 or shapes.shape[0] != len(w) or shapes.shape[2] != 3 or not np.isfinite(shapes).all():
        raise ValueError('Invalid corrective shape bank')
    return np.einsum('i,ijk->jk', w, shapes)


def train(vertices, faces, weights, poses, controls, *, training, base_control=0., pins=(), max_move_m=.02, max_edge_strain=.25, clearance_m=.002, margin_m=.0015, tolerance_m=.00005, iterations=20, smoothing=.05):
    """Fit training knots separately, then audit interpolated holdout shapes.
    controls maps every captured pose name to a scalar. Other captures are
    holdouts, never used in the solve. Reject any failed supplied pose.
    """
    p, f, e = _mesh(vertices, faces); fixed = _indices(pins, len(p)); i,j = e.T
    names = [r['name'] for r in poses]; training = list(training)
    if not 2 <= len(training) <= 32 or len(set(training)) != len(training) or len(set(names)) != len(names) or set(controls) != set(names) or not set(training) <= set(names):
        raise ValueError('Invalid pose control mapping or training selection')
    if not np.isfinite(list(controls.values())).all(): raise ValueError('Nonfinite pose control')
    ordered = sorted(training, key=lambda x: controls[x]); knots = [float(controls[k]) for k in ordered]
    if base_control not in knots: raise ValueError('Base control must be an authored knot')
    for v in controls.values(): blend_weights(knots, v)
    lookup = {r['name']: r for r in poses}; shapes = []; training_reports = []
    for name in ordered:
        q,r = fit(p,f,weights,[lookup[name]],pins=fixed,max_move_m=max_move_m,max_edge_strain=max_edge_strain,clearance_m=clearance_m,margin_m=margin_m,tolerance_m=tolerance_m,iterations=iterations,smoothing=smoothing)
        shapes.append(q.tolist()); training_reports.append(dict(name=name,control=float(controls[name]),max_move_m=r['max_rest_move_m'],min_clearance_m=r['after'][0]['min_sampled_clearance_m']))
    bank = dict(schema=1,units='m',knots=knots,knot_names=ordered,base_index=knots.index(base_control),shapes_m=shapes,faces=f.tolist(),controls={k:float(v) for k,v in controls.items()})
    reports=[]
    def gate(old,new):
        length=np.linalg.norm(old[i]-old[j],axis=1)
        if np.any(length<1e-10):raise ValueError('Collapsed edge')
        strain=float(abs(np.linalg.norm(new[i]-new[j],axis=1)/length-1).max())
        _,a,n=_normals(old,f);_,b,m=_normals(new,f)
        if strain>max_edge_strain or np.min(b/a)<.2 or np.min(np.einsum('ij,ij->i',n,m))<.1:raise ValueError('Interpolated correction exceeds geometry budgets')
        return strain
    for pose in poses:
        name=pose['name'];q=evaluate(bank,controls[name]);move=float(np.linalg.norm(q-p,axis=1).max())
        if move>max_move_m or not np.allclose(q[fixed],p[fixed],atol=1e-12,rtol=0):raise ValueError('Interpolated displacement or pin gate failed')
        rs=gate(p,q);ps=gate(skin(p,weights,pose['matrices']),skin(q,weights,pose['matrices']))
        audit=audit_clearance(q,f,weights,[pose],clearance_m=clearance_m,tolerance_m=tolerance_m)
        if not audit['passes']:raise ValueError('Interpolated clearance failed: '+str(audit))
        reports.append(dict(**audit['poses'][0],control=float(controls[name]),training=name in training,max_rest_move_m=move,max_rest_edge_strain=rs,max_posed_edge_strain=ps))
    return bank,dict(training=training_reports,audits=reports,holdout_count=len(names)-len(training),passes=True,continuous_collision_certified=False,global_intersection_certified=False)
