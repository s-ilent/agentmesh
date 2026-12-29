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
Execution qualification pending.
