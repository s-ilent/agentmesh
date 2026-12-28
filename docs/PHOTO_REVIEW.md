# Fast photographic review (0.40)

> Optional specialist workflow. Further automatic camera-pose estimation
> is deferred in [TODO.md](TODO.md). Do not require this workflow for
> ordinary model refinement. See [model refinement](REFERENCE_DRIVEN_PRODUCTION.md).

Use this before the more labor-intensive authored-mask verification path.
It needs an oriented, preferably undistorted RGB reference photograph,
a Blender model at approximately correct physical scale, and a rough view
direction. It does **not** require foreground masks or paired landmarks.

```sh
python am.py photo-review model.blend reference.png review-settings.json ./review --blender /path/to/blender
```

Minimal settings for a roughly front-right view:

```json
{
  "view": {"azimuth_deg": 30, "elevation_deg": 15},
  "clay": true
}
```

Azimuth 0 views from -Y, +90 from +X. Elevation is camera height angle.
Default focal length in pixels equals the longer image dimension, default
fill fraction is .72. Optional `focal_px` and `fill` adjust the initial
framing. Supply `initial` as an existing calibrated pinhole camera
dictionary to refine it instead. The default search refines camera
rotation and translation from this rough view; this is not an unrestricted
global view search. `fit: {"fit_focal": true}` optionally fits focal
length with bounded changes, but distance/focal ambiguity is possible.
The camera principal point remains fixed. Do not use uncertain fits as
dimensional measurement. For accurate measurement use known landmark
calibration and independent reference views.

`objects` can explicitly select mesh object names; if omitted, the
visible mesh objects in the loaded scene are used. For cluttered scenes,
explicitly isolate the intended model. Use a disposable Blender process;
the input file is not saved. Scene instances and unsupported nonmesh
geometry are not captured automatically. Evaluated triangle geometry is
used; large models may exceed the bounded visibility workload. Use a
representative cleaned/simplified review mesh if needed.

The fitter extracts Canny edges from the photo, detects mesh boundaries,
creases and silhouette edges, and ray-checks visibility from the initial
camera. A robust edge-distance objective refines the camera locally with
multiple small starting perturbations. The edge visibility set is frozen
during the solve. Held-out sample positions share structural edge
identities; they are not independent photographs. Background clutter,
reflection edges, occlusion, textures, weak contrast, symmetry and an
incorrect model can mislead the fit. A candidate acceptance flag means
the bounded sampled objective improved and reached the selected inlier
threshold; it is **not** visual approval or proof of camera correctness.
A rejected candidate still generates the review images (exit code 2).
Blank or unmatchable input may fail before rendering.

Optional `fit` parameters: `fit_focal`, `rotation_limit_deg`,
`translation_limit_fraction`, `focal_factor`, `crease_deg`, `low`, `high`,
`min_inlier_fraction`, `inlier_px`. Translation limits are fractions of
model diagonal; rotation/translation component bounds are not global
norm bounds. Defaults keep the refinement local. Reference RGB image
size must be 32..2048 pixels per side; orient/rectify beforehand.

## Review output

- `side-by-side.png`: unchanged reference and matched Blender render.
- `edge-overlay.png`: cyan projected mesh edge samples close to detected
  photo edges, orange samples farther than 3 pixels.
- `reference-detail-hints.png`: additional magenta photo-edge hints
  without nearby projected geometric edges within the projected bounds.
  They may be text, painted artwork, lighting, reflections or background;
  not necessarily missing geometry.
- `detail-00.png`, etc.: paired identical pixel crops ranked by local
  edge mismatch and reference-only hints, enlarged equally.
- `camera.json` and `review.json`: pose, sampled statistics and crop
  coordinates. All diagnostic outputs stay in the local review folder.

`crops` settings: `crop_size` (default 160), `max_crops` (default 6),
and optional `manual_crops` as [x0,y0,x1,y1] pixel rectangles. This lets
the agent choose important details after inspecting the full view.
`clay: false` (default) retains copied authored mesh materials;
`clay: true` uses neutral shading for shape inspection. The lighting is
standardized, not reconstructed from the photograph. Materials that
depend on external scene objects may need an explicit review setup.

## Practical agent loop

Inspect the aligned images and detail crops; decide whether the model,
material or camera needs adjustment. Correct geometry or textures in
the editable source. For subsequent modelling comparisons, reuse the
accepted `camera.json` as the fixed camera using
`tools/photo_review_blender.py -- render settings.json camera.json out.png`
after loading the model in Blender. Do not repeatedly refit the camera
to conceal model shape changes. Use the optional mask/landmark path
when a strict measurable geometric gate is needed.

## Qualification

`python tests/test_photo_review.py` tests a controlled line image and
blank image rejection. `python tests/test_photo_bridge.py /path/to/blender
./test` runs actual native reference and matched RGB renders, checks
camera refinement and paired crops. The RGB reference is a synthetic
Blender render, not a real-world photograph. No real-photo accuracy,
arbitrary-view recovery, photometric matching, or automatic aesthetic
approval has been established.
