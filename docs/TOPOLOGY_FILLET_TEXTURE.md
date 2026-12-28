# AgentMesh 0.27 — constrained topology, variable fillets and PBR tiles

These tools extend construction and reuse workflows. Existing modelling,
UV, bake and material APIs remain available. No generated models or
texture maps are included in the source package.

## Preserve explicit planar features while reducing topology

```sh
python tools/retopologize_planar.py dense-mesh.json simplified.json
```

Input uses the existing metre mesh schema (`schema:1`, `units:"m"`,
`vertices`, `faces`, triangles). Optional integer `labels` per triangle
separate material/part/feature patches. The solver merges adjacent
coplanar triangles only when labels agree, then uses constrained Delaunay
triangulation on the actual patch polygon (including holes).
Every original boundary edge of every patch is retained, including
collinear boundary vertices. Mesh incidence, winding, patch coverage,
surface area and volume are checked. Original mesh is untouched.

Direct API:
```python
from agentmesh.planar_topology import simplify
p, f, labels, report = simplify(vertices, triangles, labels=face_labels)
```

Requires a closed outward valid solid. This is a constructive planar
retopology operation, not a general curved-surface quad solver.
Interior features must be expressed by patch boundaries; arbitrary
corner attributes, UVs, weights and custom normals are not transferred.
Use on pre-UV hard-surface meshes, CAD imports, planar architectural
parts and Boolean outputs. The report includes retained source vertex
indices and per-patch reductions. Import simplified closed meshes via
`mesh_file` in an assembly manifest.

## Subdivide across source chart seams rather than reject them

```sh
python tools/split_chart_seams.py examples/seam-overlay.json ./overlay
```

Supply source and target triangulations in the same registered planar
parameter domain. Both must have connected, nonoverlapping positive
winding maps with matching domain coverage. This parameter domain is not
the discontinuous output UV atlas: source `corner_values` supplies
actual UVs or other per-corner vectors separately. Input source fields:
`parameter_uv`, `faces`, integer `charts`, `corner_values` (N x 3 x C).
Target fields: `parameter_uv`, `faces`, `vertices_m` (actual target 3D
positions; piecewise affine over each target triangle).

The overlay clips target triangles against source triangles, maps
fragments back to target geometry, interpolates source corner values
within each source triangle and carries source chart IDs. It verifies
coverage per source/target triangle, internal edge incidence, normal
orientation and physical area per target triangle. Target parent IDs
and barycentrics are recorded for explicit downstream transfer.
The output may have more triangles; it is not a simplifier.

Inside Blender:
```python
from agentmesh.seam_overlay_blender import create
obj = create("Seam-aligned receiver", "./overlay/overlay.json")
```

The adapter expects 2D corner attributes and creates an independent
mesh with a UV layer and `agentmesh_chart` face integer attribute.
No rig/material assignment is inferred. Use the earlier automatic
correspondence tool on general aligned 3D meshes where seam crossing
is not present. This new tool requires explicit shared parameter
registration; it does not find that registration automatically or
certify global 3D collision freedom.

## Variable-radius CAD fillets

Optional host CadQuery/OpenCascade:
```sh
python tools/build_cad.py examples/cad-variable-fillet.json ./cad
```

Use in the CAD operation list:
```json
{
  "kind": "variable_fillet",
  "selections": [
    {"edges": "|Z", "radius_mm": [1, 4]}
  ]
}
```

The pair defines the start/end radius along the native OpenCascade
contour's direction. A scalar gives constant radius. Multiple disjoint
selector sets can specify different radius laws in one operation.
Tangent contours cannot be selected twice; oversized or failed kernel
operations are rejected. Inspect contour orientation if direction
matters. STEP and independent high/low tessellation output follow the
existing CAD workflow. This is actual kernel filleting, not automatic
reconstruction of arbitrary existing mesh bevels.

## Periodic procedural PBR texture tiles

Host NumPy/Pillow:
```sh
python tools/build_texture_tile.py examples/texture-brushed.json ./brushed
python tools/build_texture_tile.py examples/texture-fabric.json ./fabric
python tools/build_texture_tile.py examples/texture-masonry.json ./masonry
```

The source JSON contains power-of-two `size` [width,height], physical
`period_m` [U,V], linear RGB `base`, and ordered `layers`.
Each layer has a `mask` (`noise`, `grain`, `weave`, `brick`),
integer `cells`, optional seed and mask parameters. Layer `range` and
`opacity` blend `color`, `roughness`, `metallic`; `height_m` adds
signed physical relief. Weave counts and brick rows must be even.
Masks repeat analytically on the toroidal parameter domain, and
normal-map derivatives use periodic central differences. Colors are
exported in sRGB; other maps are linear. Height is normalized 16-bit
with explicit min/max metre range. Packed MR uses G roughness and B
metallic. Tangent-space normal is +Y (glTF). No lighting is baked
into albedo. These are artistic generators, not calibrated BRDFs.

Shared material in Blender:
```python
from agentmesh.texture_blender import assign_planar, material
uv = assign_planar(panel, [0, 1], "./brushed",
                   [0,0,0], [1,0,0], [0,1,0])
panel.data.uv_layers.active = uv
uv.active_render = True
panel.data.materials.append(material("Brushed", "./brushed"))
```

`assign_planar` takes explicit object-local plane origin and orthonormal
U/V axes, maps in physical metres and rejects off-plane faces. It only
assigns the selected faces; map remaining faces separately before use.
Repeating UVs intentionally extend beyond [0,1]. The material uses
standard image PBR channels, not a unique-atlas bake. The existing
shared trim pipeline can consume the generated maps as band sources.
Choose a texture size and periodic feature counts suited to target mip
levels. Physical period describes texture UV scale, not a measured
material response. Normal-map relief is artistic.

## Reproduction and qualification

```sh
python tests/test_topology_texture.py
```

The host test validates dense solid reduction (including protected planar
labels and holed profiles), seam overlay, actual OpenCascade variable
fillet tessellations, periodic mask invariance, deterministic output,
packed MR values, unit normal error and rejected inputs.

`tests/test_topology_texture_blender.py` accepts a local folder with
`overlay.json` from the seam overlay and `texture/` from the brushed
generator. Native Blender imported the six seam-aligned triangles with
exact fixture UVs and chart IDs; a shared PBR panel exported UVs spanning
three by two texture repeats. All embedded PNG pixels were independently
compared against the source maps. The variable fillet CAD assembly
import passed; prior construction, authoring, correspondence and shared
trim regressions passed. See `topology_fillet_texture_qualification.json (historical; see reports/history.json)`.

No full runtime bake qualification for the new CAD geometry, general
curved feature retopology, or arbitrary 3D seam registration is implied.
