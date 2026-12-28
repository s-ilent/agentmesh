# Geometry-aware materials and selective surface editing

## Material masks

In assembly material definitions, add layers using the existing PBR blend
interface. Three new mask types complement periodic noise, fabric and brick.

```json
{
  "color": [0.035, 0.055, 0.07],
  "roughness": 0.58,
  "metallic": 0.0,
  "layers": [
    {
      "mask": {"kind": "geometry_edge", "radius_m": 0.004,
               "angle_deg": 15, "side": "convex", "max_edges": 256},
      "color": [0.65, 0.38, 0.16],
      "metallic": 0.8,
      "roughness": 0.25
    }
  ]
}
```

`geometry_edge` selects finite nonplanar mesh edges by signed dihedral
angle, then evaluates exact Euclidean distance to those segments in the
part's local metre coordinates. `side` is `convex`, `concave` or `both`.
Mask strength is one at an edge and fades smoothly to zero at `radius_m`.
It works across coarse faces without needing interpolated vertex colors.
It is an artistic geometric wear mask, not an abrasion simulation or a
surface-geodesic distance; nearby unrelated surfaces on the same part
may receive the mask. The graph cost grows with edge count; limit
`max_edges` (hard limit 512) and prefer baking rather than using dense
node graphs at runtime. No selected edges gives zero mask.

`curvature` uses signed integrated dihedral length divided by barycentric
vertex area (inverse metres), evaluated as a point attribute. It is
mesh-dependent near creases, not exact differential curvature. Choose
`side`, `min_per_m`, `max_per_m` to select the desired range. For example
`{"kind":"curvature","side":"concave","min_per_m":5,"max_per_m":150}`.
`height` uses local X/Y/Z coordinate and explicit metre interval, e.g.
`{"kind":"height","axis":"Z","min_m":-0.02,"max_m":0.02,"invert":true}`.
Each uses the existing layer `range`, `opacity`, PBR channels and bump.

For direct scripts call `material_layers.apply_layers(mat, layers, obj=obj)`
on a closed consistently wound static mesh with applied scale. Rebuild
masks after geometry changes. Geometry edge distances and height depend
on the local part frame; the existing exploded bake path keeps that frame
stable. Curvature writes reserved point attribute `am_signed_curvature`.

Run the generic example (no production asset changes):

```sh
python am.py build examples/weathered-panel.json ./weathered --blender /path/to/blender
```

## Selective mesh bevel

```python
from agentmesh.mesh_edit import bevel_edges
candidate, report = bevel_edges(source, [(0, 1), (1, 2)],
    width_m=.002, segments=3, max_error_m=.004)
```

Uses native BMesh bevel on explicit nonplanar manifold edge selections.
One operation has one offset width and profile; this is not variable-radius
filleting or arbitrary bevel reconstruction. The source is never altered.
The standard plain pre-UV guard applies. Closed topology, positive volume,
nonadjacent triangle intersections and optional sampled surface deviation
are checked. Source edge indices are invalidated by topology changes;
choose subsequent edges from the actual new mesh. For exact variable CAD
fillets use the existing OpenCascade adapter instead. Output remains a
candidate, not an independent global collision guarantee.

## Evidence

Run `blender -b --python-exit-code 1 -P tests/test_surface_editing.py` and
`python am.py qualify ./qualification --blender /path/to/blender --bake`.
Compact results are in `reports/qualification.json`; full outputs remain
in the local run directory.


## Feature-locked curved simplification (0.30)

```python
from agentmesh.curved_topology import simplify

candidate, report = simplify(
    source, ratio=.55,
    max_error_m=.002, max_sampled_distance_m=.0015,
    feature_angle_deg=40, max_volume_error=.05,
    protected_edges=[(12, 13)],
    face_labels=labels)
```

Use a plain static closed pre-UV mesh, rigid transform and at most one
material. `face_labels` is optional: one integer per evaluated triangle,
in `mesh_inspect.evaluated` order. Explicit edges use original vertex IDs.
The native meshoptimizer adapter locks sharp edges, designated edges and
label boundaries; simplifies each label separately without relocating
vertices; and checks exact protected edge incidence, label boundaries,
per-label and total topology signatures, sampled surface distance,
nonadjacent intersections and volume drift. Output retains local vertex
positions and single material, recomputes smooth shading with designated
sharp edges, and returns source vertex IDs and labels in the local report.
This is a candidate generator, not a UV/rig-preserving operation or
certified global Hausdorff/self-intersection bound. For already UV-mapped
meshes use the existing `blender_native.lod_mesh`.

Requires the explicitly provisioned `AGENTMESH_MESHOPT` shared library
(see the existing native setup in ADVANCED_WORKFLOWS.md). No new binary
bundled. The verified acquisition archive used for the test contained
meshoptimizer commit snapshot `67a14bf48459`; SHA-256
`2f2c464067b6096f803c5c3f58f999b3b3fd2e2c5ddcc09b1f0992db49432f2f`.
The shell test reduced 1056 to 580 triangles while retaining 336 protected
edges including 144 label-boundary edges. Maximum sampled distance was
0.5123 mm; relative volume drift was 2.16%. Choose budgets for the asset.

## Recover a convex sharp parent before rebeveling

```sh
python am.py bevel-parent support-selection.json ./recovered
```

Input: `vertices_m`, triangle `faces`, explicit `support_faces` (triangle
indices identifying the original planar faces), `max_expansion_m`, and
optional `tolerance_m`. Host SciPy/Qhull intersects the selected support
planes, checks that they bound a convex volume containing the source, and
checks distance from recovered vertices to the original convex surface.
It writes `parent.json` in the existing metre mesh schema, suitable for
`mesh_file` or `primitives.solid`. Bevel the resulting selected edges with
`mesh_edit.bevel_edges` to create a new profile or segment count.
This recovers a selected convex sharp parent, not arbitrary topology,
concave bevel strips or automatic original fillet-radius inference.
Do not include the chamfer faces among the parent support planes.

## Cylindrical seam registration

The seam-overlay CLI now supports an authored cylindrical frame:

```sh
python am.py seams cylindrical-registration.json ./registered
```

Set `registration: "cylindrical"`; `source` contains `vertices_m`, `faces`,
`charts`, `corner_values`; `target` contains `vertices_m` and `faces`.
Provide `frame` with `origin`, `axis`, `radial` vectors (origin in metres),
and `max_distance_m`. A common open cylindrical patch is required.
The frame fixes the angular branch cut, axial origin and orientation.
The tool computes angle and axial coordinates from the geometry; both
triangulated domains must agree and have positive orientation, with no
overlap. It uses the existing seam overlay to preserve piecewise-linear
target surface geometry and transfers corner attributes. The 3D distance
between registered source and target fragments is bounded at fragment
vertices for the affine mapping. It does not fit the axis automatically,
handle closed wrap welding, or guarantee successful subdivision for every
valid mesh pair. A small precision grid helps avoid numerical fragments;
strict incidence and area checks remain in force. Seven tested grid
combinations pass; a 3-column, 3-row target combination remains rejected.
Use explicit domain registration or adjust the authored mesh when needed;
never silently accept a failed seam overlay.

## Tests

`python tests/test_surface_registration.py` checks convex recovery,
cylindrical transfer and negative controls. With a provisioned native
meshoptimizer library, run `python am.py qualify ./qualification --blender
/path/to/blender --native --bake` (one line). The new native test also runs
directly as `blender -b --python-exit-code 1 -P tests/test_advanced_surface_edit.py`.
Detailed outputs stay in the local test/build directory.
