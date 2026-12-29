# AutoUV — fewer seams for hand-editable texture layouts

The acquired upstream AutoUV Python package provides cone-based chart
segmentation, validated chart merging, conformal/ARAP parameterization and
skyline packing. It is a different option from xatlas shared packing and
uvunwrap's compression-aligned secondary UV workflow. Use it on pre-bake
geometry where large coherent islands matter more than maximum packing speed.

```sh
python am.py autouv install autouv-runtime --fetch
python am.py autouv exec autouv-runtime examples/autouv_refine_layout.py part.glb autouv-output
```

Offline install: `--archive /path/to/AutoUV-f0e0ff896321.tar.gz --wheelhouse DIR`.
The source archive and MIT license blob are checked against the existing UV
lock. Host dependencies are isolated from the core toolkit. The example
disables upstream proximity welding to avoid accidentally merging small
physical gaps; it welds exact coincident positions only. It compares the
original segmentation with the upstream merge/ARAP refinement, validates
triangle correspondence and checks the resulting and exported UVs. These
are new geometry-only candidates, not preservation edits of textured
receivers. The upstream web UI is not installed or required.
## Verified execution

[Run 52486071876](https://github.com/s-ilent/agentmesh/actions/runs/52486071876)
installed the exact acquired source and ran on the curved build123d crown
(1,846 triangles). Both initial and refined layouts preserved the oriented
triangle multiset and passed independent UV audits before and after GLB
export.

| Measure | Initial (LSCM/planar) | Merge + ARAP |
|---|---:|---:|
| Charts | 11 | 10 |
| Upstream area distortion | 0.022415 | 0.005954 |
| Upstream angle distortion | 1.000013 | 1.000046 |
| True atlas occupancy | 35.72% | 28.78% |
| Upstream runtime (CI) | 0.266 s | 0.425 s |
| Overlaps / degenerate / outside | 0 / 0 / 0 | 0 / 0 / 0 |

Nine of the ten refined charts used ARAP. Both layouts contain one
consistently negative-oriented chart, but no chart has mixed signs.
The upstream fill ratio measures packing differently from the independently
summed triangle area; report both rather than treating it as true occupancy.
Refinement reduced area distortion and chart count at the expense of
packing efficiency. Prefer it when those tradeoffs suit texture authoring;
do not replace xatlas or uvunwrap automatically. The example does not
establish normal-map bake validity, padding distance, or universal
performance. See [receipt](../reports/qualification-autouv.json).
