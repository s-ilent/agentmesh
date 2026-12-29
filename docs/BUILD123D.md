# build123d — specialist CAD surfacing candidate

The pinned upstream source uses a new native OCCT stack. Install it separately
from CadQuery and Blender rather than changing existing CAD dependencies.
Use Python 3.13. This candidate is not execution-qualified until the actual
surface and textured export run passes.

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
