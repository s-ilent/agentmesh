# build123d — specialist CAD surfacing and material transfer

The pinned upstream source uses a new native OCCT stack. Install it separately
from CadQuery and Blender rather than changing existing CAD dependencies.
Use Python 3.13. The original constrained surface filling and textured
STEP/GLB workflow passed on a clean Linux x86-64 runner.

```sh
python am.py extend acquisition.zip workspace build123d
python am.py --workspace workspace build123d install --fetch
python am.py --workspace workspace build123d exec examples/build123d_surface.py surface-output --maps wood-output/refined/maps
```

For a new CAD/material-only workspace, avoid downloading unrelated Blender addons:
```sh
python am.py sources collect acquisition.zip material-maker build123d --profile selected --fetch
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit material-maker --extra-toolkit build123d
```
The full core source collector currently rejects the pinned Simple Collider
archive on the hosted runner (byte digest mismatch); retain the original lock
and verified archive. The specialist-only mode avoids that unrelated dependency.
Offline installation accepts `--wheelhouse DIR` with all build and runtime wheels.
The installer includes the native OpenEXR Python bindings for linear roughness maps (the hosted OpenCV 5.1 wheel returned no pixels for the verified EXR). The installer records the resolved versions, runs pip check, and uses the
original build123d library directly. The example retains a cylinder's side
and base, fills a C1 crown through an explicit height, checks BRep validity,
exports STEP and GLB, and applies Material Maker maps. CAD dimensions are mm.
The wood density is illustrative, and its metallic map is deliberately not
used. UVs are the upstream exporter UVs, not a validated production atlas.

## Verified result

[Successful CI run](https://github.com/s-ilent/agentmesh/actions/runs/52455400053):
5 mm and 8 mm crowns on a 20 mm diameter cylindrical side, valid closed
solids, crown point errors below 0.00006 mm, three textured primitives and
three embedded images per GLB. Original refined Material Maker map digests
were verified before use. See [receipt](../reports/qualification-build123d.json).
The CI composition run uses an existing qualified upstream material artifact;
if it expires, regenerate it with the documented Material Maker wood example.
For independent use, supply your own equivalent exported map directory.
C1 was requested from the upstream solver; tangent continuity was not independently
measured. General CAD surface networks and arbitrary material graphs are not
qualified by this example.

## Hollow swept components

The separate [hollow elbow and lofted transition workflow](BUILD123D_DUCT.md) uses the original annular sweep and hole-aware loft, verifies analytic sections after STEP reimport, and audits the actual GLB tessellation independently.

## Smooth lofts and spatial sweeps

The [noncircular multisection and spatial sweep example](BUILD123D_SPATIAL.md) exercises original non-ruled loft and Frenet frame operations, sampled station dimensions and slopes, STEP reimport and independent GLB topology checks.
