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

## Restrict a local edit to selected pixels

A whole-channel exception is often too broad for a local decal, surface
repair or chart-specific material edit. Add a binary permission mask to an
existing image-channel exception:

```sh
python am.py compare-runtime before.glb after.glb \
  --allow-image albedo=RGB --mask-image albedo=approved-region.png
python am.py compare-runtime before.glb after.glb \
  --allow-ao --mask-image metallic_roughness=approved-charts.png
```

Use the exact embedded image name. Repeat `--mask-image NAME=PNG` for
multiple images. The mask must be a single-frame PNG in mode 1 or L,
with the exact image dimensions, containing only black (protected)
and white (permitted) pixels, with at least one white pixel. Image
coordinates use top-left origin. A mask restricts an existing allowance;
it never grants additional channels. It also restricts the automatic
red-channel allowance from a valid shared AO binding. The report
contains the mask SHA-256, size, permitted pixel count, changed-pixel
bounding rectangle (half-open x0,y0,x1,y1), and outside-region counts
per channel and across all channels. A single changed protected pixel
fails. Other preservation checks are unchanged.

Build the mask from independently chosen chart IDs, artwork or edit
region, not from the resulting image difference. For an existing
AgentMesh atlas build, include the original chart-owned padding where
that padding is intended to change. For example, using the original
stage geometry and measured coverage:

```python
import json
import numpy as np
from PIL import Image
from pathlib import Path
from agentmesh.atlas import padding_map

folder = Path("original-build")
with np.load(folder / "raw/geometry.npz", allow_pickle=False) as z:
    labels = z["labels"]
hits = np.load(folder / "raw/hits.npy", allow_pickle=False)
radius = json.loads((folder / "finished/finished.json").read_text())["radius"]
owner = padding_map(labels, hits, radius)[0]
# Replace with the independently inspected positive chart IDs.
approved_ids = [1, 2]
Image.fromarray(np.isin(owner, approved_ids).astype(np.uint8) * 255).save(
    "approved-charts.png")
```

This recipe applies to the standard chart-padding workflow; use the
original ownership policy for other atlas workflows. Mask-based
preservation is a mip-zero pixel audit, not a guarantee about filtered
appearance, mip bleed or scene lighting.

The existing standalone isolated/moving/rigid AO panel exports were
reused for a real control. The independently derived case/collar chart
mask (including original padding) permits 226,716 pixels and excludes
the dial's six charts and 26,393 background pixels. The moving-AO
export changed 22,712 red pixels, all permitted; the rigid-AO export
changed 32,168 red pixels including 6,305 protected pixels and was
rejected. Green and blue remain unchanged in both comparisons. The
15-test host suite passed, including four new permission-mask tests.
No new Blender bake or independent-agent trial was performed.
