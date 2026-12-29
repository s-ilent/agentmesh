# Section-derived planar profiles

Use the existing `agentmesh.profiles` APIs for metric planar construction:
Shapely polygon validation, offsets, Boolean regions and constrained Delaunay
caps. The example composes these with Trimesh's original DXF input/output
and GLB mesh operations, rather than introducing another profile format
or triangulator. It uses the released, tested Shapely 2.1.2 host package
already declared in requirements-host.txt, not a new build of the
separately acquired Shapely source snapshot.

```sh
python -m pip install -r config/requirements-host.txt networkx==3.6.1 rtree==1.4.1
python examples/profile_flange.py section-01.dxf flange-output
```

Input must be a closed single-outline DXF in millimetres. The source
profile is retained as a dimensional constraint; it is not approximated
by a new fitted circle. Convert to metres internally. Use the actual
part outline and specify clearance, radial wall, mounting centres,
lug radius, through-hole radius, slot extension, depth and minimum web.
Run with `--help` for dimensions. This is a planar geometric construction,
not an engineering flange design tool. The example creates two versions
with the same outer envelope and aperture, one using round mounting
holes and the other replacing two with tangential slots.

Each variant writes an existing `am.py profile` JSON spec, a millimetre
DXF cutting pattern and an evaluated GLB solid. The original script and
section together retain the editable design parameters; the exported
profile JSON retains exact resulting loops, not parametric constraints.

```sh
python am.py profile flange-output/slotted/profile.json solid.json
```

## Validation

[Run 52565155529](https://github.com/s-ilent/agentmesh/actions/runs/52565155529)
used the high crown's measured section from the
[qualified Trimesh workflow](TRIMESH.md). Its SHA-256 and original
314.02908 mm² area are recorded. The design has 0.25 mm nominal
aperture clearance, 3 mm wall offset, 29 mm bolt circle, 3.3 mm lug
radius, 3.2 mm diameter holes and 2 mm extrusion depth.

| Measure | Round | Slotted |
|---|---:|---:|
| Openings (including central aperture) | 5 | 5 |
| Minimum measured web | 1.698 mm | 1.199 mm |
| Planar material area | 292.546 mm² | 286.146 mm² |
| Solid volume | 585.093 mm³ | 572.293 mm³ |
| Triangles | 3,488 | 3,504 |

The original 3 mm lug radius was rejected for inadequate web around
the slots. Increasing the radius to 3.3 mm passed the unchanged 1 mm
minimum-web requirement. A deliberately impossible 10 mm web was also
rejected. NetworkX and Rtree are necessary optional Trimesh dependencies
for path traversal and classification of nested loops; the example
provisions both explicitly rather than changing all host environments.

Both variants passed positive volume, single closed component and
nondegenerate-face checks. The union of the constrained cap triangles
exactly matched the intended region; neither aperture nor fastener
holes were filled. Reloaded DXFs retained all holes and areas within
1e-5 mm². Actual GLB reloads retained closed topology and volume, and
a fresh centre section retained five holes and area within 1e-6
relative error. The input was unchanged.

Paths are polygonal; exact analytic arcs, general multi-region output,
tool-radius/kerf compensation, production strength, collision with the
mating part, and UV/material/bake qualification are outside this example.
The default input artifact can expire; regenerate the Trimesh section
or supply an equivalent real measured DXF.

See [qualification receipt](../reports/qualification-profile-flange.json).
