# Hollow CAD sweeps and lofted transitions

Use the original pinned build123d APIs for hollow curved components. The
example combines a tangent straight–arc–straight path, an annular profile,
a corrected-frame sweep, and a hole-aware ruled loft. The two parts are
fused into one valid solid. No custom sweep or loft solver is needed.

```sh
python am.py sources collect acquisition.zip build123d --profile selected --fetch
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit build123d
python am.py --workspace workspace build123d install --fetch
python am.py --workspace workspace build123d exec examples/build123d_duct.py duct-output
python -m pip install -r config/requirements-host.txt networkx==3.6.1
python examples/audit_build123d_duct.py duct-output
```

CAD dimensions are in millimetres. The host audit reads the exported
glTF geometry in metres. Run the script with `--help` for bend and outlet
radius controls. Retain the original parametric script and STEP solid,
then use the appropriate tessellation and bake workflow for game assets.
The annulus is swept directly, and the loft preserves one inner wire per
station. In the pinned build123d version, multi-hole loft matching is
heuristic; do not assume it handles crossing or ambiguous holes.

## Verified execution

[Run 52566693826](https://github.com/s-ilent/agentmesh/actions/runs/52566693826)
provisioned the exact existing upstream commit in a fresh specialist-only
workspace. The two variants retain a 10 mm inlet outside diameter,
8 mm inlet bore, 20 mm inlet straight, 15 mm outlet straight, and a
20 mm taper to a 14 mm outside diameter and 12 mm bore.

| Measure | Initial | Refined |
|---|---:|---:|
| Bend centreline radius | 24 mm | 32 mm |
| Sweep path length | 72.699 mm | 85.265 mm |
| CAD volume | 2,746.669 mm³ | 3,101.975 mm³ |
| BRep faces | 10 | 10 |
| GLB triangles | 20,790 | 20,790 |
| Tessellation volume error | 0.0838% | 0.0835% |

The solid volumes match the independent annular-sweep and frustum
volume formulae. Normal-plane sections through the inlet, bend
midpoint, outlet straight and taper midpoint each retained exactly
one bore and matched analytic annular areas to within 1e-4 mm².
STEP reimport repeated the same checks. The actual GLB tessellation was
loaded in a separate host environment, coincident vertices welded for
topology auditing, and verified as a single closed positive-volume
mesh with nondegenerate triangles and correct bounds.

The path is tangent-continuous at the straight-to-arc joins by
construction. The ruled conical taper introduces a slope break at
the join to the cylinder; it is not a curvature-continuous blend.
The 1 mm wall is a radial cross-section dimension, not constant
normal thickness on the cone. This qualifies the selected native
operations on two circular planar bends, not arbitrary spatial curves,
noncircular profiles, smooth multisection lofts, self-intersection
certification, mechanical stress or fluid dynamics. The high-density
GLB is a geometric donor, not an optimized or visually approved
runtime receiver. UVs, materials and normal baking were not qualified.

See [qualification receipt](../reports/qualification-build123d-duct.json).
