# AgentMesh 0.26 — calibrated reference views and conforming surface geometry

Use these tools to reproduce measured forms and create surface patterns
without hand-modelling every component. Existing planar reference,
construction, UV, baking and fitting workflows remain available.

## Multi-view camera calibration (host)

Requires NumPy, SciPy and OpenCV (`cv2`, optional host dependency; not
bundled). Inputs are explicit named landmarks, not automatically extracted
image features. All world coordinates are metres. Images must be rectified
for lens distortion; pixel coordinates are continuous, upper-left origin,
x right, y down.

```sh
python tools/fit_multiview.py examples/multiview-reference.json ./cameras.json
```

Input fields:

- `landmarks_m`: named known 3D landmarks. Each camera needs at least six
  noncoplanar, well-conditioned correspondences. For a single plane use
  the existing `tools/fit_reference.py` instead.
- `views`: keyed camera records. Supply `image_size`, zero-skew pinhole `K`,
  `calibration_px` by landmark name, and optional disjoint `holdout_px`.
  `max_error_px` and `max_holdout_error_px` are independent gates.
- Optional `focal_bounds_px`: estimate horizontal focal length inside
  explicit bounds, retaining the supplied focal aspect ratio and principal
  point. A locally ill-conditioned fit is rejected. This is not a guarantee
  of global pose uniqueness or unknown lens-distortion recovery.
- `reconstruct_px`: unknown named landmarks observed in at least two views,
  mapping view names to pixel coordinates. Triangulation rejects a weak
  baseline, negative depth and excessive reprojection error.
- `measurements`: named distances between reconstructed landmarks,
  optionally compared with an independently supplied expected distance and
  tolerance (metres).

The example is a synthetic noisy test rig, not a commercial-product photo
calibration. Real measurement quality depends on actual reference
correspondences, camera intrinsics, scale anchors and image accuracy.

## Compare candidate models without refitting the camera

```sh
python tools/compare_reference.py cameras.json model-landmarks.json comparison.json
```

The candidate JSON contains `model_m` (named world-space points on the
candidate), `observations_px` (view to named reference pixel coordinates),
and optional `max_error_px`. Keep the calibration fixed: changing a
candidate cannot change the camera to disguise inaccurate proportions.
For `--overlay-dir ./overlays`, provide `images` (view to reference image
path relative to candidate JSON), with exact calibrated image dimensions.
Reference points are green circles; projected model points are red squares;
yellow segments show residuals. A failed error gate exits with code 2
after writing the report. These are landmark checks, not silhouette or
whole-image visual approval.

## Review from the actual reference camera in Blender

```sh
blender -b ./build/editable.blend -P tools/review_asset.py -- ./build high reference ./cameras.json left
blender -b ./build/runtime.blend -P tools/review_asset.py -- ./build runtime reference ./cameras.json left
```

Use the same calibrated camera and world-space model for both renders.
The review script retains its existing matched studio lighting. The new
`agentmesh.reference_camera.create` also exposes the camera directly in
Blender scripts. Supports shifted principal points and unequal fx/fy using
pixel aspect. The bridge is tested against Blender's camera projection
function, not only against a second copy of the host formula.
Existing orthographic review modes still work.

## Surface-conforming relief tiles (host)

```sh
python tools/build_surface_tiles.py examples/curved-relief.json ./tiles --recipe ceramic
python build_game_asset.py ./tiles/manifest.json ./model --blender /path/to/blender --model-only
```

Use a single connected authored carrier chart: `vertices_m`, `faces`
(triangles), and `uv` (one continuous coordinate per carrier vertex). Split
separate UV islands into separate jobs. UV coordinates must have consistent
positive triangle winding and no overlap. Sharp folds greater than 90°
are rejected. The example is an open cylindrical panel with developed UVs.

Pattern parameters:
- `pitch_uv`, `gap_uv`, `origin_uv`: chart-space repetition. Chart space can
  be authored in developed metres for cylindrical/planar panels, but the
  generator does not guarantee constant physical pitch on arbitrary surfaces.
- `motif`: optional normalized polygon with `outer` and `holes`, inside the
  unit square. Default is a rectangle.
- `height_m`, `offset_m`: relief thickness and offset along interpolated
  carrier vertex normals. Keep these small relative to local curvature.
- `boundary`: `"clip"` retains trimmed edge pieces; `"full"` keeps only
  complete motifs. `max_tiles` bounds the candidate grid.

Tiles are clipped and triangulated against individual carrier triangles;
the caps map to the actual piecewise-planar surface using barycentric
coordinates, not rigid instances at face centres. Internal cap edges must
conform. UV area, offset-cap orientation, closed topology, winding and
positive volume are checked. Every piece is a separate solid; intersecting
carrier sheets, folded offsets or global tile interactions are not fully
certified. This is useful for architectural relief, grille motifs, panel
tiles, decorative inlays and repeated surface detail.

The output directory contains individual metre mesh JSON files, a combined
mesh and a report. `--recipe` creates an editable assembly manifest;
`--combined` opts for a single combined mesh instead of individual parts.
Generated mesh files and scenes stay local; maintain source carrier and
pattern parameters as the editable input. The imported assembly is
construction-qualified, not automatically bake/export-qualified.

## Tests

```sh
python tests/test_multiview_tiles.py
python tools/fit_multiview.py examples/multiview-reference.json /tmp/cameras.json
blender -b --python-exit-code 1 -P tests/test_reference_camera.py -- /tmp/cameras.json examples/multiview-reference.json
```

The report `multiview_surface_qualification.json (historical; see reports/history.json)` records three
synthetic calibrated views (one with unknown focal length), held-out
landmarks, metric triangulation and fixed-camera candidate comparisons;
planar holed motifs and curved relief; native Blender camera projection,
editable 25-part assembly and calibrated review render; and rejected
ambiguous/degenerate inputs. Prior construction, authoring and
correspondence regression checks passed.
