# uvunwrap — secondary UVs and compression-aware packing

Use the original Rust unwrapper through the exact previously acquired Python
wheel, verified against `config/uv-backends-lock.json`. The standalone installer
does not require the older all-or-nothing UV acquisition bundle or change
global dependencies. Linux x86-64, Python 3.11+ ABI3 wheel; other platforms
need their own verified acquisition.

```sh
python am.py uvunwrap uv-runtime --fetch
blender -b --factory-startup --python-exit-code 1 -P examples/uvunwrap_lightmap.py -- uv-runtime lightmap-output part-a.glb part-b.glb
python examples/audit_uvunwrap_lightmap.py lightmap-output
```

Offline use `--wheel /path/to/exact-locked-wheel.whl`. The Blender example
adds LightmapUV (UV1) to imported static meshes, using world-space positions,
original polygon IDs and material assignments, and explicitly marked seam
edges. The original UV0, normals, mesh, materials and source image pixels
are checked before and after assignment. One shared atlas, exact page size,
four-texel padding and block alignment; output retains an editable blend
and evaluated GLB. The host audit checks actual exported UV1 correspondence,
overlap, bounds, degeneration and positive-area 4x4 compression-block
ownership. It does not certify a particular lightmap bake, mip chain, or
Unity importer configuration. No overwrite of existing UV1 is permitted.
## Verified execution

[Run 52485353993](https://github.com/s-ilent/agentmesh/actions/runs/52485353993)
used the locked uvunwrap 0.3.0 wheel inside Blender 4.5.17 LTS on Linux
x86-64. Two previously textured CAD exports (4,146 triangles) shared one
1024-square atlas with 16 charts, 73.60% true UV occupancy, and no overlapping,
degenerate or out-of-bounds triangles. The audit found 49,459 occupied 4x4
blocks, with zero blocks containing positive-area contributions from more
than one chart. Unwrapping took approximately 37 ms on the CI runner;
this excludes import, export and the independent audit. Original geometry,
corner normals, UV0, material slots and six source image pixel hashes were
unchanged inside Blender. The GLB contains UV0, UV1, explicit tangents,
two materials and six embedded images. Exported UV1 matches the assigned
layout after glTF's V-axis conversion.

The GLB export issued a sampler warning; original source texture pixel
preservation was checked inside Blender, not byte-for-byte across the
exporter. Existing UV1, linked mesh instances, arbitrary polygon topology,
multiple pages, actual compressed mipmaps and Unity lighting are outside
this qualification. See [receipt](../reports/qualification-uvunwrap-lightmap.json).
