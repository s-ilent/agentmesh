# Architecture / BIM specialist

Author a single-storey architectural foundation from editable metric JSON,
with shared space boundaries rather than individually placed wall boxes.
The optional tool uses actual Homemaker/Molior + Topologic closed cells to
resolve the spatial topology and IfcOpenShell to author and read back IFC4
geometry. The default residential population rules are intentionally not used.
No doors, windows, decoration or furniture are invented.

## Setup and build

Use a separate Python environment for the optional pinned requirements:

```sh
python -m pip install -r specialists/bim/requirements.txt
python am.py specialists setup bim ./bim-upstream --fetch
python am.py bim specialists/bim/examples/two_rooms.json ./build/two_rooms \
  --homemaker ./bim-upstream/homemaker-addon --blender blender
```

The offline setup accepts the exact pinned source ZIP via `--archives`, like
other specialists; `sources.json` identifies the filename/hash. Alternatively
use a clean detached upstream git checkout at the exact listed commit.
Homemaker is GPL-3.0-or-later and remains separate, unmodified upstream
source with its original license. IfcOpenShell and Topologic Core retain
their own licenses. No optional dependency is required to run core AgentMesh.

The build outputs:
- `rooms.json`, `topology.json`: resolved semantic cells, ownership,
  actual shared faces, volumes and footprint verification.
- `building.ifc`: IFC4 spaces, structural wall cores, slabs, separate
  visual coverings, explicit opening relationships.
- `meshes.json`: actual OpenCascade-evaluated world-space IFC meshes.
- `validation.json`: actual solids and horizontal cross-section checks;
  explicit floor-level connections with width and head clearance.
- `building.blend` if Blender requested: native Structure and Finish
  collections, metre coordinates, planar metre UVs and IFC source GUID
  properties. Saved geometry is reopened and checked against IFC.

## Authoring contract

Copy the example recipe. Coordinates are metres, Z-up. Each named cell
is a valid simple polygon in XY; adjacent polygons meet at their nominal
shared boundary (not clear interior wall faces). Walls are centered on
indoor boundaries and extend by half the wall thickness on each side.
Use a single polygon per cell, no overlaps or holes. Outdoor cells have
floors but no blanket roof or perimeter walls; the adjoining indoor
boundary still has a wall. Specify doorways/windows explicitly as a
two-point segment on the shared boundary, the owning room pair (or
`"exterior"` for outside), head height and optional sill. The opening
width is the segment length. Keep openings clear of wall intersections.
The tool rejects bad adjacency, overlapping cells/openings and unexplained
wall or floor leakage. A closed room with no door is not automatically
connected; the report enumerates authored walkable connections.

Floor, wall and roof backing are one shared system. Decorative floors,
tile insets, panels, trims and furniture belong in separate project
collections, on the finish face; don't punch away an entire floor slab
to fit a carpet. Use the existing AgentMesh modelling and finishing tools
for custom geometry; reuse source material assets. The IFC coverings are
a generic baseline, not an automatic material conversion from existing
rooms. Regenerate the foundation from its source, keep bespoke fitouts
separate, and validate furniture clearance in the finished scene.

**Scope:** this first generic tool handles flat single-storey prism cells,
constant thickness, planar slabs, explicitly declared apertures and
open terraces. Multi-storey stairwells, sloping roofs, curved walls, glazed
door/window assemblies, automatic fitout migration and runtime collision
are not implemented. The report qualifies the shell, not the complete
furnished scene. Output belongs in the consuming project, not this repo.
