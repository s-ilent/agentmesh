# OmooNodes procedural helical components

Use the existing pinned OmooNodes asset source, not a reimplementation of
its screw operation. The original O Screw group contains repeat zones
that produce a helical edge path from a seed mesh. The example sweeps a
native Blender circular curve profile along the result and assigns a
steel material. The editable modifier exposes coil radius, pitch, turn
count and wire radius. The source mesh is a single vertex.

```sh
python am.py sources collect acquisition.zip OmooNodes --profile selected --fetch
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit OmooNodes
python am.py --workspace workspace exec /path/to/blender -b --factory-startup --python-exit-code 1 -P examples/omoo_spring.py -- spring-output
```

Use a fresh output directory. The original OmooNodes Python package and
asset definitions are loaded directly from the verified acquisition.
The original GPL notices remain in that source. A selected specialist
workspace now supports the existing OmooNodes loader without requiring
the full construction bundle.

## Verified execution

[Run 52501448847](https://github.com/s-ilent/agentmesh/actions/runs/52501448847)
used pinned OmooNodes commit 119d82307cf9a51c205450314335cea08cc3b9fe
and Blender 4.5.17 LTS. Both evaluations produced a single closed mesh
with positive volume and no degenerate faces. The seed mesh remained
unchanged.

| Parameter | Initial | Refined |
|---|---:|---:|
| Turns | 5 | 6 |
| Pitch | 8 mm | 6 mm |
| Coil centre radius | 18 mm | 18 mm |
| Wire radius | 1.5 mm | 1.5 mm |
| Overall diameter | 39 mm | 39 mm |
| Overall height | 42.98 mm | 38.99 mm |
| Evaluated triangles | 5,148 | 6,172 |

Outputs include the editable Geometry Nodes blend, steel-material render,
evaluated GLB and numerical report. The refined GLB was reimported and
matched the evaluated triangle count, dimensions and material count.
The render was inspected: the overall shape is correct; slight faceting
is visible with the current 32 segments per turn and 16-sided wire.

This is a procedural geometry donor, not a load-rated mechanical
spring or optimized game receiver. The parameter ranges are not
independently certified for collision-free turns; maintain pitch
above wire diameter and inspect clearance. No stress, fatigue, UV,
bake or general repeat-zone export qualification is claimed. The
saved graph was not independently reopened in this run.

See [qualification receipt](../reports/qualification-omoo-spring.json).
