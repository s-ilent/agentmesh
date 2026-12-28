# Broader view search and locked photo iterations (0.41)

> Optional specialist workflow. Further automatic camera-pose estimation
> is deferred in [TODO.md](TODO.md). Do not require this workflow for
> ordinary model refinement. See [model refinement](REFERENCE_DRIVEN_PRODUCTION.md).

Use the fast review workflow in PHOTO_REVIEW.md for a known rough view.
When the viewing direction is unknown, supply a bounded search grid:

```json
{"search": {}, "clay": true}
```

Default: 12 azimuths at 30 degree intervals, 3 elevations (0,25,50),
one focal factor and fill .72, and 5 locally refined finalists. Optional
`search` keys: `azimuths`, `elevations`, `focal_factors` (multiples of
the longer image dimension), `fills`, `finalists`, `ambiguity_px`.
At most 144 seed hypotheses. Each seed uses freshly visibility-tested
model edge samples. Local fit options remain in `fit`. Finalists are
reranked with visibility recomputed after refinement. If a materially
different refined rotation is within the score margin, the best candidate
is flagged ambiguous and not accepted. This is bounded sampled search,
not exhaustive camera recovery; upright, approximately centered,
uncropped geometry is assumed. It can fail on cluttered, textured,
symmetric or incorrect geometry. An explicit rough view is faster.

## Lock the review

A successful review writes `camera-lock.json`. Inspect the review first;
the lock is not a certificate that the fitted pose is correct. Once
satisfied, use the same reference and a lock file to review subsequent
model versions, e.g.:

```json
{"lock": "review-before/camera-lock.json", "clay": true}
```

The lock path is relative to the settings JSON. Do not combine `lock`
with `view`, `initial`, `search` or `fit`. The reference RGB pixel digest,
image dimensions, camera, edge-detection settings, clay mode and
standard light rig framing are held fixed. A changed reference or clay
mode is rejected. The lock preserves the lighting center/scale even
if model bounds change. Lock files from the older 0.40 release did not
include these settings; create a new review with 0.41. Model geometry
and original files remain unchanged. Locked review recomputes visible
edges and returns a diagnostic, not a camera-acceptance score.

```sh
python am.py photo-review before.blend ref.png settings.json ./before --blender /path/to/blender
# Inspect before/camera-lock.json; author locked-settings.json.
python am.py photo-review after.blend ref.png locked-settings.json ./after --blender /path/to/blender
python am.py photo-iterations ./before ./after ref.png ./comparison
```

The final command validates identical locks and reference pixels, then
writes a reference/before/after full sheet, paired trouble-region crops
(retaining old regions), and `iterations.json` with changes in fresh
visible-edge scores. Render size, camera, and standardized light rig
are fixed; sampled edge identities can differ as geometry changes.
Photographic edges can represent labels, highlights or clutter; scores
are hints and cannot determine visual quality or guarantee correct
geometry. No automatic geometry editing, texture matching, or real-photo
accuracy certification is performed.

Tests: `tests/test_photo_search.py` checks unknown azimuth recovery on a
synthetic line image and ambiguity rejection for a symmetric prism.
`tests/test_photo_iterations_bridge.py BLENDER OUT` checks native renders
of a changed component and its corrected version at an identical lock,
reference change rejection and comparison output. Tests use synthetic
references.
