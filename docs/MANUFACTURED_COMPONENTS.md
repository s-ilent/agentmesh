# Reusable manufactured components (0.38)

Build authored dimension-driven architectural components, with separate
parts and groups. The output is an editable assembly input, not a structural,
fastener or ventilation engineering specification. All dimensions in the
component specification are metres; placement rotations are degrees.

```sh
python am.py components examples/manufactured-components.json ./components
python am.py build ./components/manifest.json ./model --blender /path/to/blender --model-only
```

The first command writes a fresh directory containing the resolved component
manifest, reusable local metre mesh files, and a compact geometry receipt.
Keep the manifest and its relative `meshes/` directory together. The second
command imports these into separate named HIGH/LOW assemblies. No production
geometry or textures are bundled with the toolkit.

## Component specification

The top-level object has `schema:1`, `units:"m"`, `id`, and `components`.
Each component has a unique `id`, `kind`, optional `position`, `rotation_deg`,
`material` (default `metal`), and the dimensions below. Optional top-level
`materials` replaces the default powder-coated metal and rubber recipes.
See the authored example for complete values.

| Kind | Required fields | Local frame |
|---|---|---|
| `profile` | `profile`, `width_m`, `height_m`, `wall_m`, `length_m`; `lip_m` for slotted rail | Cross section XY, centred extrusion Z |
| `joint` | `panel_width_m`, `thickness_m`, `gap_m`, `engagement_m`, `tongue_m`, `clearance_m`, `gasket_height_m`, `length_m` | Left panel shoulder at X=0; thickness Y; length Z |
| `bracket` | `foot_m`, `height_m`, `width_m`, `wall_m`, `slot_length_m`, `slot_width_m`, `slot_center_m` | Foot along +X, flange along +Y, width Z |
| `louvre` | `width_m`, `height_m`, `depth_m`, `border_m`, `blade_chord_m`, `blade_thickness_m`, `angle_deg`, `min_gap_m`, `blade_count` | Front XY, depth Z, blade length X |

Profiles: `tube`, `angle`, `i`, `channel`, `slotted_rail`. Rails have a real
open channel and overhanging lips, not a cosmetic line. Sharp-edged sections
are intentionally identical in both LODs; do not add triangles just to
increase the donor count. Optional production beveling is a separate task.
The rectangular tube is open at the ends, with closed solid wall geometry.

Joint: actual interlocking tongue and receiver; side and tip clearances are
explicit. The separate rectangular gasket contacts both shoulders without
volume overlap. No elastic compression or adhesive is modelled. The host
polygon checks verify the intended cross-section overlap and clearance.

Bracket: a single L-angle solid with a capsule through-slot in the foot.
The high and low slot end caps use 32 and 8 segments per quarter-circle.
The receipt's `inscribed_end_circle_diameter_low_m` is a conservative
inscribed circle diameter at a rounded slot end, not a universal slot-width
minimum. No fastener or load rating is implied.

Louvre: a hollow rectangular frame and separate rotated solid blades.
Blade ends contact the frame at the aperture edges; they are not Boolean
united or mechanically fastened. Depth, projected gap and edge clearance
are gated. Frontal open area is a geometric projection normal to the frame,
not airflow performance or effective area for arbitrary viewing angles.

## Explicit shared-mesh placements

In Blender, reuse an already prepared static, unparented mesh:

```python
from agentmesh.instances import linked_copies
copies, report = linked_copies(source, placement_matrices, uv_frame="part")
```

Each placement is an absolute 4x4 proper rigid local-to-world matrix. The
objects have independent placements but reference the same mesh data and
materials. Use `uv_frame="none"` only for UV-free meshes; `"part"` is the
caller's explicit assertion that all UVs can be shared. Do not link objects
that require world-phase UVs, distinct lightmaps, per-instance atlas charts,
per-object material overrides or deformations. Make single-user before
editing individual geometry. This helper does not automatically deduplicate
existing assemblies or generate GPU instancing extensions. The test exports
12 ordinary glTF mesh nodes referencing one mesh.

## Qualification

`tests/test_components.py` checks analytic profile areas, closed source
extrusions, joint clearance and invalid configurations. `test_components_bridge.py`
invokes the CLI and native Blender build, then tests slot ray clearance,
solid volumes, planar normals and frontal ray openness for both LODs.
`test_instances.py` checks mesh identity, absolute placement, shared UVs and
actual GLB mesh reuse. All new modelling components are construction-qualified;
no unique-atlas bake signoff is claimed for them. Logs and generated geometry
stay in external build directories.
