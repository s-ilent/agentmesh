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
Execution qualification pending.
