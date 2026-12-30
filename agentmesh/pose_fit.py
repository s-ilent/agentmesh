"""Multi-pose rest-space clearance fitting for explicit linear blend skinning.
All coordinates and bone transforms share one metric rest frame. No rig
inference, dual-quaternion skinning, continuous collision or pose extrapolation.
"""
import numpy as np
from scipy.sparse import coo_matrix, diags, eye, vstack
from scipy.sparse.linalg import lsmr
from .surface_deform import _mesh, _indices, _normals
from .registration import Surface


def skin_maps(weights, matrices):
    w = np.asarray(weights, float)
    m = np.asarray(matrices, float)
    if (
        w.ndim != 2
        or not len(w)
        or m.shape != (w.shape[1], 4, 4)
        or not np.isfinite(w).all()
        or not np.isfinite(m).all()
        or np.any(w < 0)
        or not np.allclose(w.sum(1), 1, atol=1e-6, rtol=0)
    ):
        raise ValueError('Expected normalized skin weights and matching bone matrices')
    if (
        not np.allclose(m[:, 3, :], [0, 0, 0, 1], atol=1e-8, rtol=0)
        or not np.allclose(m[:, :3, :3].transpose(0, 2, 1)@m[:, :3, :3], np.eye(3), atol=1e-7, rtol=0)
        or np.any(abs(np.linalg.det(m[:, :3, :3])-1) > 1e-7)
    ):
        raise ValueError('Expected proper rigid bone matrices')
    a = np.einsum('nb,bij->nij', w, m[:, :3, :3])
    b = w@m[:, :3, 3]
    if np.min(np.linalg.svd(a, compute_uv=False)) < .05:
        raise ValueError('Ill-conditioned blended skin transform')
    return a, b


def skin(vertices, weights, matrices):
    a, b = skin_maps(weights, matrices)
    p = np.asarray(vertices, float)
    if p.shape != b.shape or not np.isfinite(p).all():
        raise ValueError('Invalid skin positions')
    return np.einsum('nij,nj->ni', a, p)+b


def _signed(surface, x):
    """Closest surface distance with solid angle sign for closed oriented body.
    Chunked numerical winding classification; ambiguous winding is rejected.
    """
    cp, d, ids = surface.nearest(x)
    inside = np.zeros(len(x), bool)
    chunk = max(1, min(64, 100000//len(surface.tri)))
    for start in range(0, len(x), chunk):
        end = min(start+chunk, len(x))
        q = surface.tri[None]-x[start:end, None, None, :]
        a, b, c = q[:, :, 0], q[:, :, 1], q[:, :, 2]
        la, lb, lc = [np.linalg.norm(v, axis=-1) for v in (a, b, c)]
        dot = lambda u, v:np.einsum('...i,...i->...', u, v)
        w = np.arctan2(dot(a, np.cross(b, c)), la*lb*lc+dot(a, b)*lc+dot(b, c)*la+dot(c, a)*lb).sum(1)/(2*np.pi)
        near = d[start:end] < 1e-9
        if np.any((np.minimum(abs(w), abs(w-1)) > 1e-5)&~near):
            raise ValueError('Ambiguous body winding; inspect collider')
        inside[start:end] = w > .5
    signed = np.where(inside, -d, d)
    n = np.divide(x-cp, d[:, None], out=surface.normal[ids].copy(), where=d[:, None] > 1e-9)
    n[inside&(d > 1e-9)] *= -1
    return signed, n


def _sampling(n, f, e):
    rows = np.r_[np.arange(n), np.repeat(n+np.arange(len(e)), 2), np.repeat(n+len(e)+np.arange(len(f)), 3)]
    cols = np.r_[np.arange(n), e.ravel(), f.ravel()]
    vals = np.r_[np.ones(n), np.full(e.size, .5), np.full(f.size, 1/3)]
    return coo_matrix((vals, (rows, cols)), shape=(n+len(e)+len(f), n)).tocsr()


def _prepare(p, weights, poses):
    import trimesh
    prepared = []
    for pose in poses:
        a, b = skin_maps(weights, pose['matrices'])
        if b.shape != p.shape:
            raise ValueError('Skin weight vertex count mismatch')
        bp, bf, _ = _mesh(pose['body_vertices'], pose['body_faces'])
        body = trimesh.Trimesh(vertices=bp, faces=bf, process=False)
        if (
            not body.is_watertight
            or not body.is_winding_consistent
            or any(x.volume <= 0 for x in body.split(only_watertight=False))
        ):
            raise ValueError('Expected closed outward body solid')
        prepared.append((pose['name'], a, b, Surface(bp, bf)))
    return prepared


def audit_clearance(vertices, faces, weights, poses, *, clearance_m=.002, tolerance_m=.00005):
    """Independent sampled clearance audit of explicit held-out poses."""
    if not poses or len(poses) > 32 or not np.isfinite(clearance_m+tolerance_m) or not 0 <= tolerance_m < clearance_m:
        raise ValueError('Invalid audit settings')
    p, f, e = _mesh(vertices, faces)
    B = _sampling(len(p), f, e)
    reports = []
    for name, a, b, body in _prepare(p, weights, poses):
        x = np.einsum('nij,nj->ni', a, p)+b
        d, _ = _signed(body, B@x)
        reports.append(dict(
            name=name,
            min_sampled_clearance_m=float(d.min()),
            penetrating_samples=int(np.count_nonzero(d < 0)),
            below_clearance_samples=int(np.count_nonzero(d < clearance_m-tolerance_m)),
            samples=len(d)
        ))
    return dict(
        poses=reports,
        passes=all(r['below_clearance_samples'] == 0 for r in reports),
        continuous_collision_certified=False
    )


def fit(
    vertices,
    faces,
    weights,
    poses,
    *,
    clearance_m=.002,
    max_move_m=.02,
    max_edge_strain=.2,
    pins=(),
    iterations=20,
    smoothing=.05,
    margin_m=.00075,
    tolerance_m=.00005
):
    """Solve one shared rest geometry across named authored poses.
    Each pose: name, rigid bone matrices, closed posed body vertices/faces.
    Active sample constraints at garment vertices, edge midpoints, centroids.
    Output preserves topology and weights; no automatic skin weight editing.
    """
    p, f, e = _mesh(vertices, faces)
    n = len(p)
    fixed = _indices(pins, n)
    if (
        not poses
        or len(poses) > 32
        or type(iterations) is not int
        or not 1 <= iterations <= 100
        or not np.isfinite([clearance_m, max_move_m, max_edge_strain, smoothing, margin_m, tolerance_m]).all()
        or min(clearance_m, max_move_m, smoothing, margin_m, tolerance_m) <= 0
        or max_edge_strain < 0
        or tolerance_m >= clearance_m
    ):
        raise ValueError('Invalid fitting budgets')
    names = [r['name'] for r in poses]
    if len(set(names)) != len(names) or any(not isinstance(k, str) or not k for k in names):
        raise ValueError('Expected unique pose names')
    B = _sampling(n, f, e)
    prepared = _prepare(p, weights, poses)
    i, j = e.T
    length = np.linalg.norm(p[i]-p[j], axis=1)
    # Smooth rest corrections, not posed shape; discourage global movement.
    E = coo_matrix(
        (np.r_[np.ones(len(e)), -np.ones(len(e))], (np.r_[np.arange(len(e)), np.arange(len(e))], np.r_[i, j])),
        shape=(len(e), n)
    ).tocsr()
    from scipy.sparse import kron
    reg = vstack([smoothing**.5*kron(E, eye(3)), (.002)**.5*eye(3*n)]).tocsr()
    free = np.setdiff1d(np.arange(3*n), np.array([3*k+c for k in fixed for c in range(3)], int))
    q = p.copy()
    history = []
    def evaluate(q, linear=False):
        reports = []
        mat = []
        rhs = []
        cost = 0.
        for name, a, b, body in prepared:
            x = np.einsum('nij,nj->ni', a, q)+b
            d, normal = _signed(body, B@x)
            deficit = np.maximum(clearance_m+margin_m-d, 0.)
            cost += float(deficit@deficit)
            reports.append(dict(
                name=name,
                min_sampled_clearance_m=float(d.min()),
                penetrating_samples=int(np.count_nonzero(d < 0)),
                below_clearance_samples=int(np.count_nonzero(d < clearance_m-tolerance_m)),
                samples=len(d)
            ))
            if linear:
                active = np.flatnonzero(deficit > 0)
                bb = B[active].tocoo()
                grad = np.einsum('ni,nij->nj', normal[active][bb.row], a[bb.col])*bb.data[:, None]
                J = coo_matrix(
                    (grad.ravel(), (np.repeat(bb.row, 3), (bb.col[:, None]*3+np.arange(3)).ravel())),
                    shape=(len(active), 3*n)
                ).tocsr()
                mat.append(J)
                rhs.append(deficit[active])
        return reports, cost, mat, rhs
    def gate(x):
        move = np.linalg.norm(x-p, axis=1)
        strain = abs(np.linalg.norm(x[i]-x[j], axis=1)/length-1)
        _, area, normal = _normals(x, f)
        _, oldarea, oldnormal = _normals(p, f)
        if (
            move.max() > max_move_m
            or strain.max() > max_edge_strain
            or np.min(area/oldarea) < .2
            or np.min(np.einsum('ij,ij->i', normal, oldnormal)) < .1
        ):
            raise ValueError('Rest correction exceeds geometry budgets')
        # Detect collapsed posed triangles and additional local stretch.
        for _, a, b, _ in prepared:
            old = np.einsum('nij,nj->ni', a, p)+b
            new = np.einsum('nij,nj->ni', a, x)+b
            ol = np.linalg.norm(old[i]-old[j], axis=1)
            nl = np.linalg.norm(new[i]-new[j], axis=1)
            _, oa, on = _normals(old, f)
            _, na, nn = _normals(new, f)
            if (
                np.any(ol < 1e-10)
                or np.max(abs(nl/ol-1)) > max_edge_strain
                or np.min(na/oa) < .2
                or np.min(np.einsum('ij,ij->i', on, nn)) < .1
            ):
                raise ValueError('Posed correction exceeds geometry budgets')
        return float(move.max()), float(strain.max())
    gate(q)
    initial, _, _, _ = evaluate(q)
    for it in range(iterations):
        reports, cost, mat, rhs = evaluate(q, True)
        if all(r['below_clearance_samples'] == 0 for r in reports):
            break
        if not len(free):
            raise ValueError('Clearance constraints incompatible with pins')
        M = vstack(mat+[reg]).tocsr()
        delta = np.zeros(3*n)
        delta[free] = lsmr(M[:, free], np.r_[np.concatenate(rhs), -reg@(q-p).ravel()], atol=1e-9, btol=1e-9, maxiter=500)[0]
        if not np.isfinite(delta).all():
            raise ValueError('Invalid clearance solve')
        accepted = False
        for alpha in (1., .5, .25, .125, .0625):
            x = q+alpha*delta.reshape(n, 3)
            try:
                gate(x)
            except ValueError:
                continue
            _, nc, _, _ = evaluate(x)
            if nc < cost-1e-14:
                q = x
                accepted = True
                history.append(float(nc))
                break
        if not accepted:
            break
    final, _, _, _ = evaluate(q)
    move, strain = gate(q)
    if any(r['below_clearance_samples'] for r in final):
        raise ValueError('Multi-pose sampled clearance gate failed: '+str(final))
    if not np.array_equal(q[fixed], p[fixed]):
        raise ValueError('Pins moved')
    return q, dict(
        before=initial,
        after=final,
        iterations=len(history),
        max_rest_move_m=move,
        max_rest_edge_strain=strain,
        pinned_vertices=len(set(fixed)),
        clearance_m=clearance_m,
        tolerance_m=tolerance_m,
        continuous_collision_certified=False,
        global_intersection_certified=False
    )
