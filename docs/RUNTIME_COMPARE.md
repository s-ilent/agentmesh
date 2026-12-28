# Runtime preservation comparison

Use this host-side tool for an existing static GLB refinement where
unaffected geometry, UVs, material bindings and textures must be preserved:

```sh
python am.py compare-runtime before.glb after.glb --report comparison.json
python am.py compare-runtime before.glb after.glb --allow-ao
python am.py compare-runtime before.glb after.glb --allow-image albedo=RGB
```

The default requires unchanged accessor metadata and actual component
payloads, primitive order, mesh and node structure, material definitions
and resolved texture/sampler bindings, and identical embedded image bytes.
It tolerates changed storage offsets, image/texture ordering and exporter
generator strings. UV0, UV1, positions, normals, tangents and indices are
compared as stored, not just counted. Changed primitive attributes and
per-channel changed pixel counts appear in the JSON report.

Allow only intentional edits. `--allow-image NAME=CHANNELS` permits changes
to named RGB(A) byte channels, not image size, mode, metadata or other
channels. Repeat for multiple images. `--allow-ao` permits a new or revised
AO binding sharing the exact candidate metallic-roughness texture index,
UV set, transform and unit strength, and its red channel. It refuses an
automatic red exception for an image also used in a non-ORM role. Neither
option approves changed vertex data, UVs or unrelated material settings.

This is a deliberately strict preservation check, not a geometric
correspondence solver, complete glTF conformance validator or visual
approval. It supports ordered static triangle meshes with one embedded
buffer, uniquely named PNG/JPEG images, regular scalar/vector accessors
(including interleaving) and the explicitly supported material extensions.
It rejects sparse accessors, skins, animation, morph targets, compressed
geometry and unsupported extensions. Reordered vertices, meshes or nodes
can fail even when visually equivalent. Use the original bake validation
and matched render review as well. The report includes source/candidate
SHA-256 hashes. A failed comparison exits with code 2.

## Verification

```sh
python tests/test_runtime_compare.py
```

Eleven host regression tests passed. The comparison was also run against
the previously generated standalone panel-module and all three AO fixture
exports. Each AO edit failed strict preservation and passed with the
explicit AO exception, retaining every non-red channel and all compared
geometry/material/scene checks. An independently rebuilt moving-AO export
passed strict comparison. These are existing exported fixtures, not a new
Blender build or independent-agent qualification.
