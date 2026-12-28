# Fixed-camera visual verification (0.39)

> Optional specialist workflow. Further automatic camera-pose estimation
> is deferred in [TODO.md](TODO.md). Do not require this workflow for
> ordinary model refinement. See [model refinement](REFERENCE_DRIVEN_PRODUCTION.md).

Use reference images with a calibrated pinhole camera (see
REFERENCE_SURFACE.md) and explicitly authored single-channel foreground
masks. This does not infer silhouettes from RGB brightness, reframe the
camera, estimate lens distortion, or automatically approve visual quality.
Undistort photographs and calibrate in that same image coordinate frame
before comparing. Use the existing landmark comparison for named detail
positions.

## Render geometry masks

In a disposable background Blender session, load the authored scene and
run:

```sh
blender -b model.blend --python-exit-code 1 -P tools/render_reference_masks.py -- review.json ./masks
```

The review JSON contains `cameras` (named camera dictionaries with `K`,
`R`, `t_m`, `image_size`, in the existing calibration convention) and
`groups`, e.g.:

```json
{"groups":{"housing":{"objects":["HIGH.housing"],"occluders":["HIGH.knob"]}}}
```

Supply the cameras in the same JSON. Every group is independently rendered
using only its listed objects and optional black opaque occluders.
Evaluated meshes are copied into a separate review scene. Source materials
are replaced with white/black emission. The renderer is geometry-only:
transparent materials, texture-cutout holes and lighting are deliberately
ignored. Explicitly realize collection instances or other unsupported
visible nonmesh geometry before review. Rendered grayscale PNGs use the
Standard view transform and 188 threshold (approximately half linear
coverage). Edges are sampled, not an exact analytic rasterization.
`masks.json` records cameras, groups, filenames and the threshold.
The original scene is not saved.

## Compare named reference masks

```sh
python am.py compare-masks comparisons.json ./masks ./comparison
```

The comparison JSON contains the same `cameras` mapping and a
`comparisons` array. Each row includes `view`, `group`, `reference_mask`
(relative path to explicit binary grayscale PNG), optional `valid_mask`
(white = evaluate, black = exclude), optional `reference_image` (RGB
background for diagnostic overlay), and optional `limits`:

```json
{"view":"front","group":"housing","reference_mask":"front-housing.png",
 "limits":{"min_iou":0.96,"max_boundary_p95_px":1.5}}
```

Other supported limits: `max_area_error_fraction`,
`max_centroid_shift_px`. Gates are per view/group; no averaging hides a
failing feature. Ungated comparisons have null verdicts. A failed gated
comparison exits 2 and retains overlays and `comparison.json`. Image
dimensions and camera definitions must agree exactly. Reference masks use
128 threshold, rendered masks use the recorded renderer threshold.
Do not use exclusion regions to conceal geometry errors; document their
reason and extent.

Report includes IoU, missing/extra foreground pixels, centroid shift,
bidirectional boundary distances, the worst directed p95 boundary
distance, valid pixel fraction and largest connected error regions.
Blue indicates missing geometry and orange extra geometry. Boundary
samples next to invalid regions are omitted to avoid artificial occlusion
edges. Distances are Euclidean screen-space pixels, not metric or
geodesic distances. A good silhouette is not proof of correct hidden
geometry, normals, material appearance, physical dimensions or lighting.

## Qualification

`python tests/test_visual_compare.py` exercises shifts, apertures,
exclusion masks and rejection gates. Run
`python tests/test_visual_bridge.py /path/to/blender ./visual-test`
for two calibrated cameras, explicit occlusion and independent analytic
slab-ray reference masks. A deliberately filled aperture must fail both
views. All output images, scene files and detailed reports stay outside
the source archive. No real-photograph segmentation or visual material
matching is claimed.
