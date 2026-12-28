"""Use the CoACD executable shipped in the pinned Simple Collider archive.

No Blender registration, Python coacd wheel, or replacement decomposition.
This Linux x86-64 bridge returns approximate convex collision candidates.
"""
import hashlib
import math
import os
from pathlib import Path
import platform
import subprocess

BINARY = "simple_collider/simple_collider/coACD_app/Linux/coacd_1_0_11_linux_amd64"
SHA256 = "25c880240b4fb1837c3832ee47fe9300e92acd27bdf3de64c8c74118423b76c9"


def executable():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("The bundled CoACD bridge is qualified only on Linux x86-64")
    base = Path(os.environ["AGENTMESH_CONSTRUCTION_SRC"]).resolve(strict=True)
    path = (base / BINARY).resolve(strict=True)
    if not path.is_relative_to(base) or not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError("Expected executable in pinned Simple Collider workspace")
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Bundled CoACD executable digest mismatch")
    return path


def availability():
    row = {"env": "AGENTMESH_CONSTRUCTION_SRC", "files_present": False,
           "execution_qualified": False, "version": "1.0.11"}
    try:
        row.update(path=str(executable()), files_present=True, digest_verified=True)
    except (KeyError, OSError, RuntimeError, ValueError) as exc:
        row["error"] = str(exc)
    return row


def _mesh(vertices, faces):
    import numpy as np
    import trimesh
    v, f = np.asarray(vertices, dtype=float), np.asarray(faces)
    if (v.ndim != 2 or v.shape[1] != 3 or len(v) < 4 or not np.isfinite(v).all()
            or f.ndim != 2 or f.shape[1] != 3 or len(f) < 4 or f.dtype.kind not in "iu"
            or np.any(f < 0) or np.any(f >= len(v))):
        raise ValueError("Expected finite metre vertices and integer triangle indices")
    mesh = trimesh.Trimesh(vertices=v, faces=f, process=False)
    if (not mesh.is_watertight or not mesh.is_winding_consistent
            or not math.isfinite(mesh.volume) or mesh.volume <= 0
            or not mesh.nondegenerate_faces().all()):
        raise ValueError("Expected closed outward nondegenerate triangle mesh")
    return mesh


def _read_hulls(path):
    import numpy as np
    # Upstream emits distinct OBJ objects with global positive face indices.
    # Generic OBJ import may merge all objects by material; preserve boundaries.
    vertices, groups = [], []
    for line in path.read_text().splitlines():
        fields = line.split()
        if not fields or fields[0].startswith("#"):
            continue
        tag = fields[0]
        if tag == "o" and len(fields) == 2:
            groups.append((len(vertices), []))
        elif tag == "v" and len(fields) == 4 and groups:
            vertices.append([float(s) for s in fields[1:]])
        elif tag == "f" and len(fields) == 4 and groups:
            start, faces = groups[-1]
            f = [int(s) - 1 for s in fields[1:]]
            if min(f) < start or max(f) >= len(vertices):
                raise ValueError("OBJ hull references vertices outside its own object")
            faces.append(f)
        else:
            raise ValueError(f"Unexpected CoACD OBJ record: {line!r}")
    result = []
    for _, faces in groups:
        if not faces:
            raise ValueError("Empty CoACD hull")
        ids, local = np.unique(np.asarray(faces), return_inverse=True)
        mesh = _mesh(np.asarray(vertices)[ids], local.reshape(-1, 3))
        if not mesh.is_convex:
            raise ValueError("CoACD output is not convex")
        result.append(mesh)
    if not result:
        raise ValueError("CoACD produced no hulls")
    return result


def decompose(vertices, faces, work, *, threshold=.05, max_hulls=32,
              max_vertices=256, iterations=60, seed=42, threads=2, timeout=120):
    """Return validated separate hulls and approximate volume diagnostics.

    Only closed outward input is supported; no upstream remeshing or
    decimation. Hull count/vertex limits are strict output gates. The
    threshold is CoACD's normalized approximation parameter, not metres
    or a guaranteed bound. Review clearance/coverage before runtime use.
    Work must be a fresh directory; raw upstream outputs and log are retained.
    """
    if not math.isfinite(threshold) or not 0 < threshold <= 1:
        raise ValueError("threshold must be in (0, 1]")
    for name, val, lo, hi in (
        ("max_hulls", max_hulls, 1, 256), ("max_vertices", max_vertices, 4, 4096),
        ("iterations", iterations, 1, 1000), ("seed", seed, 0, 2147483647),
        ("threads", threads, 1, 32), ("timeout", timeout, 1, 3600)
    ):
        if type(val) is not int or not lo <= val <= hi:
            raise ValueError(f"Invalid {name}")
    source = _mesh(vertices, faces)
    exe = executable()
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=False)
    inp, out = work / "input.obj", work / "output.obj"
    source.export(inp)
    args = [str(exe), "-i", str(inp), "-o", str(out),
            "-ro", str(work / "remesh.obj"), "-t", str(threshold),
            "-c", str(max_hulls), "-pm", "off", "-mi", str(iterations),
            "-md", "3", "-mn", "20", "-r", "2000", "--seed", str(seed)]
    env = dict(os.environ, OMP_NUM_THREADS=str(threads))
    with (work / "coacd.log").open("w") as log:
        subprocess.run(args, cwd=work, env=env, stdout=log,
                       stderr=subprocess.STDOUT, timeout=timeout, check=True)
    hulls = _read_hulls(out)
    if len(hulls) > max_hulls or any(len(h.vertices) > max_vertices for h in hulls):
        raise ValueError("CoACD exceeded requested output hull/vertex budget")
    pieces = [{"schema": 1, "units": "m", "vertices": h.vertices.tolist(),
               "faces": h.faces.tolist(), "volume_m3": float(h.volume),
               "triangle_count": len(h.faces)} for h in hulls]
    return {"backend": "CoACD 1.0.11 (Simple Collider)", "status": "approximate_candidate",
            "source_triangles": len(source.faces), "source_volume_m3": float(source.volume),
            "hull_count": len(hulls), "sum_hull_volume_m3": float(sum(h.volume for h in hulls)),
            "sum_hull_to_source_volume_ratio": float(sum(h.volume for h in hulls)/source.volume),
            "max_hull_vertices": max(len(h.vertices) for h in hulls),
            "threshold": threshold, "seed": seed, "threads": threads, "iterations": iterations,
            "pieces": pieces}
