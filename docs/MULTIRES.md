# Editable multiresolution reconstruction

Use Blender's original Multiresolution, Shrinkwrap and Reshape operations
to recover an existing donor's surface on an editable quad cage. This
composes the existing [CurioMesh organic workflow](CURIOMESH_ORGANIC.md)
with native Blender functionality; no additional addon or custom
reconstruction solver is required.

```sh
blender -b organic-output/organic.blend --python-exit-code 1 \
    -P examples/multires_reconstruct.py -- sculpt-output --levels 2
```

For other saved scenes specify `--donor NAME --base NAME`. Use a closed
quad cage with no preceding modifiers, and an aligned static donor.
Work on a copy. The example duplicates the evaluated Multires mesh to
retain exact vertex correspondence, projects it onto the donor using
Shrinkwrap, then transfers the projected positions into Multires with
the original Reshape operator. The original donor, base cage and
editable subdivision levels are retained.

Projection uses nearest surface points, which worked on this donor.
Inspect thin parts and nearby sheets carefully: this method can snap
to the wrong surface. Blender also supports directional Shrinkwrap
projection for suitable shapes; see the
[Multiresolution manual](https://docs.blender.org/manual/en/4.5/modeling/modifiers/generate/multiresolution.html).
Do not blindly increase subdivision levels or claim new detail was recovered
beyond what the donor contains. Faceted donors can remain faceted.

## Verified execution

[Run 52492436970](https://github.com/s-ilent/agentmesh/actions/runs/52492436970)
used the Spot donor and the editable 850-quad receiver from the
qualified organic workflow. Two Catmull-Clark levels produced 13,600
quads, 13,602 vertices and a closed nondegenerate mesh. At the existing
400 mm working scale:

| Sampled surface distance | Smoothed subdivision | After reconstruction |
|---|---:|---:|
| Donor to candidate RMS | 1.358 mm | 0.248 mm |
| Candidate to donor RMS | 1.216 mm | 0.120 mm |
| Donor to candidate 95th percentile | 2.379 mm | 0.467 mm |
| Candidate to donor 95th percentile | 2.072 mm | 0.250 mm |

Both source mesh hashes and the sculpt's base geometry were preserved.
Reopening the saved blend and switching between the base and highest
level reproduced the verified geometry. The exported high-level GLB
reimported with 27,200 triangles and matching world bounds. The actual
neutral-material render was reviewed; original donor faceting remains
visible in places. This is an editable sculpt donor, not an optimized
runtime receiver. Use an appropriate low-poly bake when finished.

No actual brush strokes, self-intersection certification, new surface
detail, texture/skin transfer, or animation readiness are claimed. The
distances are vertex/face-center samples rather than exact Hausdorff
bounds. See the [qualification receipt](../reports/qualification-multires-reconstruction.json).
