# Architecture / BIM specialist

Author single- or multi-storey architectural foundations from editable metric JSON,
with shared space boundaries rather than individually placed wall boxes.
The optional tool uses actual Homemaker/Molior + Topologic closed cells to
resolve the spatial topology and IfcOpenShell to author and read back IFC4
geometry. The default residential population rules are intentionally not used.
Single-storey mode does not invent doors, windows, decoration or furniture.
Multi-storey mode generates reusable glazed bays, open doors and finish
assemblies from the authored spatial relationships.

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

## Visual fixture dressing for virtual environments

See [Visual architectural services](VISUAL_SERVICES.md) for semantic
fixture placement on measured mounting surfaces, configurable visual
density, shared receiver instances and manual overrides. It is separate
from explicit engineering-style service routes; hidden connections are
not generated.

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

**Scope:** single-storey mode handles flat prism cells, constant thickness,
planar slabs, explicitly declared apertures and open terraces. Multi-storey
mode additionally supports straight stair flights, landings, glazing,
partitions and guards. Sloping roofs, curved walls,
automatic fitout migration and runtime collision are not implemented.
The report qualifies generated architecture, not a complete furnished scene.
Output belongs in the consuming project, not this repo.

## Multi-level courtyard example

```sh
python am.py bim specialists/bim/examples/courtyard.json ./build/courtyard \
  --homemaker ./bim-upstream/homemaker-addon --blender blender
blender -b --python-exit-code 1 -P specialists/bim/review_building.py -- ./build/courtyard
```

The example builds a two-storey glazed pavilion around an open courtyard,
with chamfered outside corners, a straight stair and landing, upper terrace,
glazed partitions, tile insets, coffered ceiling panels, exposed ducts and
grilles. Review generates five JPEGs from the actual native Blender mesh.
The BIM courtyard GitHub Actions workflow publishes the scene, IFC, reports,
and renders.

Use the top-level layer dimensions as defaults; each entry in `levels`
supplies an `elevation` and `rooms` (optionally overriding layer dimensions).
Adjacent elevations must meet at lower clear height + ceiling finish + upper
slab depth. Name indoor/outdoor cells; auto apertures follow common edges,
while explicit `apertures` override automatic bays. A stair declares
`name`, `from`, `to`, the lower and upper `rooms`, XY `origin`, clear
`width`, and horizontal `run`. Optional `heading_deg` rotates the flight
counterclockwise from +X, including its actual slab void, tread meshes,
guard geometry and sampled landing clearance. The origin is the lower-left
corner looking uphill, not the flight centre. The builder derives the rise
and tread count. Use an empty output directory.

For an alternate facade and oblique stair, build
`examples/courtyard_oblique.json` with the same command. A `facade` object
specifies positive metric `window_sill`, `head_clearance`, `mullion_pitch`,
`frame_width`, `frame_depth`, and `glass_depth`. Defaults match the original
pavilion. Level-specific facade fields can override the building defaults
by supplying a complete facade object; unspecified values use built-ins.
Window sill and head clearance affect automatic bays; explicitly authored
apertures retain their dimensions. Frame profiles and pane subdivisions
apply to both explicit and automatic assemblies.
The native reviewer also saves `building-review.blend` with cameras and
lighting; `building.blend` remains the clean modelling deliverable.

From Python with the optional BIM requirements installed, import
`build_multilevel(recipe, out, homemaker)` from `multilevel.py` (add
`specialists/bim` to your import path); pass the decoded recipe and
absolute Path objects for output and the pinned Homemaker checkout.
For standalone single-storey recipes use `build.build`. The same IFC
builder and topology bridge are used in both paths.

Multi-storey builds emit `resolved_recipe.json`, vertical footprint
relationships in `topology.json`, stable component IDs, and
`intersections.json`. The build fails on unexpected positive-area
intersections between evaluated prismatic meshes, with IDs and coordinates
in the report. Door-frame seating and guard joints are classified as intended;
sloped stair bodies, inclined balustrades and handrails are excluded from the
prismatic intersection audit. The Blender review separately ray-tests
doorways, stair treads and headroom, landing support, and floor UV phase.
These sampled checks are not a full swept-volume or structural-code
certification. Native review must be run explicitly to generate its checks
and renders.

## Architectural finish-detail layouts

After the IFC foundation has resolved clear bounds and opening ownership, use
`agentmesh.architectural_detail` to schedule nonstructural finishes. This is a
small, dependency-free metric adapter for the existing construction and trim
APIs, not a new room-layout/boolean/BIM stack.

- `fit_courses` and `clipping_grid` balance panel/ceramic courses over the
  actual opening-free span, preserve a reveal, and cut around explicit voids.
  Apply the resulting rectangles with the existing construction box/profile
  APIs; sweep skirting over the clipped continuous wall chains with the
  project's trim/profile tools. `fitted_tile_coordinate` gives integer tile
  count at real corners, including repeated texture atlases.
- `ceiling_bays` schedules boxed longitudinal rails, butt-ended cross rails,
  shallow acoustic/infill panels, closed reveal backing, and optional recessed
  metal service grilles. It accepts a real covered rectangle and a measured
  support underside datum. Each bay reports its mounting centre. Reuse existing
  qualified fixture receivers on these centres; keep service bays clear of
  lights. A vent grille is integrated architectural detail, not a separately
  qualified HVAC prop or a physical airflow design.
- `jamb_frame` schedules clear-span exterior jambs/head, optional sill or
  threshold, and explicit glazing mullions. No accidental mullions in doors.

Each Piece provides `bounds`, `center`, `size` and a material/role key. The
consumer keeps separate finish collections, real material assets and lighting;
never replace structural slabs, IFC openings, or circulation with these parts.
For standalone rectangular schedules, partition the resolved supported area
into explicit nonoverlapping rectangles first. The multi-level receiver
clips the existing rectangular coffer schedules to the actual inset room
polygon and stair voids; it omits services that do not fit. Arbitrary curved walls, HVAC engineering,
structural sizing, and full-world placement validation are outside this recipe.

Run `python -m unittest discover -s specialists/bim -p test_architectural_detail.py`
for the focused panel/beam/frame layout regression. Geometry rendering and
fixture qualification belong in the consuming project.


### Switchback stair and transom facade

Set `layout: "switchback"` on a stair. The same origin and heading describe
the first uphill flight; `run` is the travel of **each** flight, not the
combined stair length. The receiver creates opposed flights with equal
riser heights, a full-width intermediate turning platform, a shared slab
opening, and edge guards leaving the upper exit open. Optional `gap`
(default .24 m) separates the flights; `landing_depth` defaults to the
clear width plus .20 m. Both room footprints must contain the whole stair
and its approach. The actual native reviewer checks support and headroom
along each flight and across the intermediate turn. The existing straight
stair recipe is unchanged.

Facade profiles can specify ordered `transoms` (metric heights above the
glazing sill) and `opaque_base: true` to replace the lowest row with opaque
spandrel panels. Mullions, transoms and pane edges are butt-joined using the
same reusable `glazing_grid` detail API; glazing does not change the
structural wall void.

Build `examples/courtyard_switchback.json` using the courtyard command.
The dedicated review workflow exercises all three building recipes.


### Architectural finish profiles

Set `exterior_cladding: true` to separate outside wall coverings (including
courtyard-facing walls) from internal wall coverings. This splits existing
IFC finish solids, not the backing or opening topology. Set
`outdoor_paving: true` to separate paving from the indoor floor, preserving
any authored floor inset. Both switches default to false for old recipes.

`material_profiles` maps stable material roles to partial overrides of
`agentmesh.architectural_finish.DEFAULTS`. It applies to the complete building,
not individual storeys. The existing `agentmesh.materials.material()` receiver
provides metric microtexture, roughness and color variation. A tile profile
adds world-metre UV panel joints, grout and shallow bump, without adding
coplanar geometry. Example:

```json
{
  "exterior_cladding": true,
  "outdoor_paving": true,
  "material_profiles": {
    "Cladding": {"color": [0.46, 0.51, 0.53],
                 "tile": {"size_m": [1.2, 0.6], "joint_m": 0.004}},
    "Floor": {"tile": {"size_m": [0.6, 0.6]}},
    "Paving": {"color": [0.31, 0.34, 0.35]}
  }
}
```

The resolved profiles are exported as `material_profiles.json` and the
native Blender materials are shared by role. Colors are linear RGB;
dimensions are metres. Tile joints use the existing metric planar UVs
(world XY for horizontal surfaces, tangent/Z for walls). Corner joint
phase across differently oriented walls is not a seamless perimeter unwrap.
Procedural material graphs are native Blender previews/bake sources,
not a Unity shader export. Structural backing and finish solids retain
their IFC coverage and intersection checks.

Door leaves now resolve a clear side and hinge against the actual stair
floor void, guard footprint, other apertures and already placed leaves.
The resolved recipe records the selected room and hinge; if neither side
nor hinge fits, generation fails rather than hiding the collision.


### Projecting facade details

Enable `facade_articulation: true` (or an object of metric overrides) on a
multi-storey recipe. The default receiver adds physical window jambs,
heads and sill ledges on exterior/courtyard glazing; joined lower and upper
bands; and base/shaft/capital pilasters on solid exposed wall runs.
Interior partitions are not decorated. The wall face is derived from the
resolved indoor union and wall backing, including chamfered corners.
The reusable dependency-free schedules are `facade_surround()` and
`pilaster_courses()` in `agentmesh.architectural_detail`.

Example:

```json
"facade_articulation": {
  "surround_width": 0.09,
  "surround_projection": 0.10,
  "sill_projection": 0.20,
  "band_height": 0.13,
  "band_projection": 0.16,
  "pilaster_width": 0.18,
  "pilaster_projection": 0.12,
  "pilaster_pitch": 2.8,
  "pilaster_flare": 0.035
}
```

Use material roles `FacadeTrim`, `FacadeBand`, and `FacadePier` in the
existing material profile registry. Geometry is kept in its own facade
collection per storey, with the same IFC/metric UV receiver. Bands clip
around real openings and joins, and pilasters are omitted where a complete
assembly cannot fit. The resolved recipe lists generated and omitted
details. The actual evaluated mesh is checked for positive-area wall-face
attachment at prismatic section heights, independently of the normal
intersection audit. A failed attachment is a build failure.

Build `examples/courtyard_articulated.json` with the existing command. The
CI matrix renders this fourth example without altering the other recipes.
The pilasters are decorative wall-attached elements, not load-bearing
freestanding columns. These rules do not certify structural design.


### Columns, beams, entrance canopies and roof coping

The optional `column_beams` list on a level places an explicitly authored
pair of freestanding columns and a spanning beam within a named indoor
cell. Coordinates are the two column centres, in world XY metres.
The beam meets the ceiling datum and the coffer receiver clips around
the entire assembly. The floor and doorway/stair keepouts must fit.
Example:

```json
"column_beams": [
  {"name":"Gallery portal","room":"North gallery",
   "centers":[[3,13.2],[8,13.2]],
   "column_size":0.30,"beam_width":0.24,"beam_depth":0.32}
]
```

The ground storey may have `entrance_canopies` entries naming an existing
exterior door aperture. The canopy is independent of the facade, with
four columns, two beams, a roof slab and an approach apron that joins
the existing building floor. `setback` must clear projecting facade
details. No structural wall is removed to fit the canopy.

```json
"entrance_canopies": [
  {"name":"Entrance canopy","aperture":"Main entrance",
   "depth":2.8,"setback":0.30,"height":2.90,
   "width_margin":0.80,"column_size":0.20,
   "beam_depth":0.22,"roof_depth":0.10}
]
```

`roof_parapet: true` or a dictionary of `width`, `height`, `cap_height`
and `inset` creates a top-storey parapet with recessed shaft and coping
on the actual roof slab, including courtyard holes. Lower-level
setback roofs are not automatically parapeted.

Components are actual IFC columns, beams, slabs, walls and coverings,
with independent material roles and an Architecture collection in
Blender. The build audits vertical contact patches using evaluated
IFC mesh slices on both sides of each joint; absent support or an
unexpected overlap fails the build. The native review also ray-tests
the approach apron and clearance beneath the canopy. See
`examples/courtyard_canopy.json` for the fifth qualification recipe.
These geometric checks do not validate load capacity, structural
connections, waterproofing, building codes or accessibility compliance.


### Double-height atria and raised pitched roofs

The optional top-level `atria` list declares real double-height openings
between adjacent indoor cells. Each entry has `name`, `from`, `to`,
`rooms` (lower, upper), an XY polygon `vertices`, and optional
`perimeter_width` (default 1.10 m). The receiver removes the lower
ceiling and upper floor layers, reserves a clear upper walkway,
adds edge guards and checks the opening against stair voids.
Nominal Homemaker cells remain closed for topology resolution; IFC
space geometry splits the upper room into the occupied room and
explicit atrium air volume, plus an interstorey air volume. The vertical
relationship is also recorded in topology and validation JSON.
Native review verifies the clear vertical view through the opening.

Storeys may independently override `clear_height` subject to the
existing pitch/layer join constraint. The atrium example uses a
3.25 m lower clear height and 3.55 m upper clear height.

An exposed top storey can declare `pitched_roofs`, each with a named
rectangular footprint (`center`, `length`, `width`, `heading_deg`),
`pitch_deg`, `eave_height`, `skin_depth` and `wall_width`.
The roof shell is generated as two closed sloped solids and two
perimeter gable closure solids. The rectangular footprint must be
fully supported by the actual deck. The flat ceiling/deck remains,
so this is a raised attic roof, not yet an exposed sloped interior
ceiling or an arbitrary-polygon hip/valley solver. Parapet and gable
assemblies are mutually exclusive on this receiver.
Slope UVs measure actual surface distance, not the horizontal projection;
the native reviewer checks physical edge lengths against the UVs.
Actual mesh section checks sample sloped roof pairs at three heights
per interval; native rays verify the roof elevations, and the closure
base is checked against deck support. This is not structural or
weatherproofing certification.

Build `examples/courtyard_atrium.json` for the sixth example.


### Exposed daylight roofs

A pitched roof may specify `open_interior: true` and the owning indoor
`room`. After topology resolution, the deck and ceiling finish are cut
inside the roof's closure wall, retaining a 35 mm deck bearing lip.
The existing coffer and service layout consumes the same opening.
The roof footprint must fit entirely within a clear room; beams
and other ceiling assemblies must not intersect the new opening.
Additional IFC air-space solids describe the increased room volume.

Optional `skylights` use local roof-plan rectangles `rect: [u0,v0,u1,v1]`
in metres, with `frame_width` and `mullion_pitch`. They must lie on one
slope and clear the ridge and closure. The roof skin is actually cut;
a disjoint frame and recessed glass panes fill the opening. The rect
is in horizontal projection, while the rendered UVs remain metric
on the actual sloped plane.

Optional `clerestories` use `side: "north"|"south"` (local +v/-v eave),
`span: [u0,u1]`, `sill` and `head` measured above the deck, plus
`frame_width` and `mullion_pitch`. Sill and head must fit below the
minimum eave height. The wall closure is split around the opening.
This creates actual transmissive glass solids, not opaque wall
textures or overlapping proxy glazing.

The native reviewer casts rays from above the roof and from inside
the open ceiling, checking the first hit's height and material role.
Clerestory rays verify glass through the vertical wall opening.
See `examples/courtyard_daylight.json`. This receiver does not solve
arbitrary hips, valleys, roof drainage or structural engineering.


### Compound hip roofs

`compound_roofs` accepts one to eight rectangular, oriented hip
wings per connected roof plan, with a common `eave_height` and
independent wing `pitch_deg`. The planar arrangement solver in
`agentmesh.roof_plan` computes the lower envelope of the four
inward eave planes for each hip, and the upper envelope of the
overlapping wings. Equal planes merge; the roof is cut into
non-overlapping facets before mesh generation. The solved plan
identifies ridges, hips and valleys and checks area coverage and
height continuity along joins and eaves.

```json
"compound_roofs": [
  {
    "name": "North west roof",
    "eave_height": 0.28,
    "skin_depth": 0.10,
    "wall_width": 0.16,
    "wings": [
      {"center":[9.75,13.5],"length":17.3,"width":4.2,"pitch_deg":28},
      {"center":[3.45,10.05],"length":9.1,"width":5.5,"heading_deg":90,"pitch_deg":28}
    ]
  }
]
```

Retain the deck for multi-room roofs, or opt into an exposed
interior by naming one containing clear indoor `room` and setting
`open_interior: true`. The actual union footprint, rather than
individual rectangles, drives the closure wall and deck opening.
Optional `skylights` have `center`, `length`, `width`, optional
`heading_deg`, `frame_width` and `mullion_pitch`. Each fits
wholly within one facet, away from the eave, hips and valleys.
They are physical openings with fitted frame and glass parts.

The resolved recipe records plan facets, plane coefficients and
seam vertices. IFC mesh sections check the roof solids and
vertical bearing patches; Blender rays sample both sides of the
classified seams and verify roof elevations. Separate roof
facets are closed, butt-jointed IFC elements, with shared
sloping boundary coordinates; no overlapping whole-wing solids.
See `examples/courtyard_compound.json`. This is a wing-envelope
solver, not a general straight-skeleton solution for arbitrary
polygons, disconnected plans, courtyards within roofs, or
intersecting gable ends. No drainage or load certification.


### Detailed hip roof assemblies

A compound roof can specify `details: true` or a dictionary of metric
dimensions. The equal-pitch wings are extended by `overhang` (default
0.22 m), and their roof-plane datum is lowered by overhang times the
pitch tangent so the original wall bearing planes are preserved.
The enlarged roof skin and original wall footprint are independent.
Mixed-pitch overhangs are rejected rather than creating discontinuous
eaves. The exterior clearance check includes the gutter.

The optional receiver generates:
- a joined horizontal soffit and sloped-top fascia;
- an open-channel gutter with separate bottom and two lips;
- plane-following ridge/hip caps and valley flashing, with resolved
  junctions and skylight keepouts;
- timber rafters on exposed interior facets, clipped to the actual
  opening and skylights.

All parts are closed solids with named material roles
(`RoofSoffit`, `RoofFascia`, `Gutter`, `RoofFlashing`, `RoofTimber`).
The existing roof UV and sampled intersection audits include the new
components. Native mesh rays check the gutter channel, soffit underside,
rafter underside and capped seams. See `examples/courtyard_roof_details.json`.
The gutter is a constant-height architectural channel: no drainage
falls, outlets, downpipes, fastening system or structural rafter sizing
are implied. Details currently apply to the compound hip receiver only.


### Coordinated ceiling services

The optional level-local `service_routes` list describes a named room,
a `kind` of `duct`, `tray` or `pipe`, and XY `points` in metres.
Rectangular services use `width` and `depth`; pipes use `diameter`.
All accept `wall`, `offset` (centerline distance below original
ceiling), `support_pitch` and `clearance`. The explicit polyline
receiver uses mitred sections and rejects folded or overly sharp routes.
Ducts and pipes are hollow and open at their ends; trays are open at
the top. Exposed ducts may opt into a connected louver terminal
(`terminal: true`). Suspension crossbars and rods are placed on straight
runs and rejected where they conflict with other reserved service space.

`suspended_ceilings` takes a named room, polygon `vertices`, `drop`,
`tile_pitch` and `grid_width`. The resulting acoustic tiles and
exposed grid are independent solids, with a perimeter transition and
clear grid suspension rods. Services inside a zone must fit its plenum;
otherwise their clearance envelopes must remain outside it. Coffer
panels, existing decorative ducts and recessed luminaires consume the
same room/ceiling reservations. Routes remain room-local, with a single
horizontal centerline elevation; no wall penetrations, automatic
network sizing, junction/branch fittings, airflow, drainage, fire
sealing or engineering certification are provided.

The actual mesh audit samples circular pipe sections as nonprismatic
geometry. Native rays check exposed route undersides, terminals and
suspended tile surfaces. See `examples/courtyard_services.json`.


### Connected interstorey duct networks

`duct_networks` is a top-level list of named square-section ventilation
graphs. Nodes are explicit world XYZ metre coordinates; `edges` connect
node names along a single coordinate axis. The receiver builds the union
of outer envelopes minus the union of inner envelopes in exact horizontal
sections. This produces open, continuous junctions, bends and vertical
risers without overlapping hollow tubes. Edges are not independently
capped. The nominal width and wall thickness are constant.

Declare a wall crossing with `edge`, `level` and `rooms` naming the
two resolved adjacent indoor cells. The actual shared wall is validated
and cut by the duct's width and elevation. Undeclared wall intersections
fail. Interstorey risers derive matching floor and ceiling openings plus
a fitted sleeve. These are small architectural penetrations, not
fire-rated construction or an accessible shaft design.

A leaf can terminate in a closed equipment plenum (`plenums`, with
`node` and XYZ `size`) or a ceiling terminal (`terminals`, with
`node`, `level`, named suspended ceiling `zone` and square `size`).
A ceiling terminal uses a downward vertical edge ending 55 mm above
the suspended ceiling datum. The tile grid and transition fascia are
cut around the actual equipment/duct envelopes; an open louver grille
and throat complete the connection. Native rays test the interior air
path along every edge, including the wall and floor crossings, and
the open terminal slot. The IFC readback checks actual shell coverage
against every resolved network section.

See `examples/courtyard_network.json`. The explicit graph supports
orthogonal, constant square sections only; the plenums are connection
boxes, not simulated air-handling units. No automated routing, pressure
loss, equipment sizing, fire dampers or rated penetration detailing
are provided.


### Interior fitout assemblies

Level-local `fitouts` entries have `name`, `kind`, `room`, local-back
`origin` (world XY), `heading_deg`, `width`, `height` and `access`.
The local positive Y direction faces the user. The receiver reserves the
entire unit and its standing aisle, checks actual floor support, door
approaches, stair/atrium voids and columns, and clips skirting at the base.

- `casework`: dimensioned carcasses, recessed plinths, backs, shelves,
  optional doors or drawer fronts and pulls, separate worktop.
- `display`: open recessed shelf bays in the same carcass system.
- `vanity`: sink counter with actual rounded ceramic bowl and drain
  opening, cut worktop and mixer. A wide central bay is required.
- `panelling`: balanced wall-backed panel courses with metric joints;
  rejected where they cover door/window apertures.

The casework receiver is a reusable data-only schedule in
`agentmesh.fitout_plan`; the IFC/Blender receiver provides distinct
native semantic components and role-based materials. Native rays sample
standing access and counter surfaces. See `examples/courtyard_fitouts.json`.
Drawer fronts and doors are fixed visual geometry (not animated or fully
mechanical hardware); the basin and mixer are architectural models, not
plumbed or engineered equipment. Shelves are recessed within the built-in
carcass, not excavated into structural walls.


### Room-local fitout suites

A level can specify `room_suites`, each with a name, owning room,
world XY origin, optional heading, and a list of `fixtures` using
suite-local origins and relative headings. The compiler expands them
into the same fitout receiver and preserves all clearance checks.
An optional local `wet_floor` polygon replaces the existing floor
finish within its exact boundary (no raised overlapping plane).
It is rejected if it crosses another inset, void or room boundary.

New fixture kinds are `kitchen` (fitted casework, optional cooktop,
backsplash and task light), `toilet` (ceramic shell, open bowl,
separate seat, cistern and flush button), `table` and `bench`.
Vanities support optional `mirror` height in metres and `light`.
Materials include wet-area tiles, metallic mirror surface, cooktop
glass and seat finish. Lights are emissive surfaces. The example
`courtyard_room_suites.json` demonstrates a tea kitchen, wash area
and seating group. It does not imply a private enclosed washroom,
plumbing connections, appliance internals or code compliance.


### Room subdivision and privacy screens

Level-local `room_subdivisions` compiles an indoor parent into two
actual child cells before Homemaker, aperture generation and IFC space
creation. Each entry names a `parent`, two `children` with unique names,
a straight boundary-to-boundary `segment` and a `seed` strictly inside
the first child. Sequential cuts are supported. The union must preserve
the original footprint. Minimum room area and width are checked.
A child can retain the parent name; author dependent room references
explicitly against the final children. Set `exterior_glazing: false`
on a child to suppress automatic exterior windows.

`partition_interfaces` configures a shared indoor wall by its two room
names: `mode: solid | door | glazed`, optional `door_width`,
`door_head`, fractional `position` along the resolved shared edge and
`door_leaf: solid | glass`. Solid mode has no automatic apertures;
glazed mode creates a door with glazed side bays where sufficient span
exists. Explicit aperture overrides still apply. Full-height partitions
use the existing shared wall core and finish thickness; this is not yet
a variable-thickness stud wall system.

`privacy_screens` describes a room-local freestanding polyline with
`points`, `height`, `thickness`, `pitch`, `post_width` and optional
`glazed_above`. The mitred footprint is split into separate rails,
uprights and infill; the receiver validates finished floor support and
door/void clearances and reserves the screen against fitouts. This
creates open cubicle arrangements, not enclosed IFC cells. See
`examples/courtyard_partitions.json`. Privacy glass is a rough
transmissive material; acoustic/fire ratings are not implied.

Glazed partition bays also receive native horizontal pane probes. Existing
glass-door leaf component names are preserved for stable IFC/Blender IDs.

### Variable interior wall sections

Level-local `wall_sections` assigns a shared indoor room pair a `thickness` (85 mm up to the baseline structural thickness), `lining`, and `construction: stud | masonry`. Stud sections accept `stud_pitch` and `stud_width`; the plan splits the core into solid stud envelopes and infill, with separate board skins. This is architectural geometry, not thin-gauge fabrication or structural engineering. A noded boundary graph preserves structural returns at T-junctions, merges equal-profile paths, and assigns mixed lightweight junctions to the thicker section first. The original exterior envelope is unchanged. Apertures and door frames use local thickness; skirting and fitouts use resolved clear footprints. Other receivers may conservatively retain the baseline inset. IFC section checks qualify the full combined wall and portal coverage. See `examples/courtyard_wall_sections.json`. Thicker-than-baseline and exterior overrides are not supported yet.

Layer-specific IFC section checks compare each board, stud and infill footprint against evaluated solids independently. Native wall-face rays check the specified thickness and board material on both sides, away from junctions and apertures.

### Junction-aware manufactured profiles

`agentmesh.curves.junction_sweep` extends the existing sweep/loft primitives with common miter rings, transported perpendicular sections, concave triangulated end caps, closed loops, acute-turn bevel connectors and continuous station/perimeter UV coordinates. Upright mode retains vertical sections for glazing and trim. `connected_paths` extracts continuous unbranched runs from BIM edges. Reuse these primitives for skirting, coves, trims, frames and non-branching duct profiles; existing receivers are not automatically migrated. A folded section, reversing path or incompatible closed-loop frame is rejected. Global collision freedom still requires the assembly audit.

Stair guards now use continuous upper and lower slotted channels. Switchback inner and outer runs include both slopes and the intermediate landing; shared upright corner posts and fitted glazing occupy the open slots with gasket clearance. Floor guards use joined runs and curbs. Profile UVs transfer from the source rings to evaluated IFC mesh vertices in Blender. Joined guard sections receive the sampled intersection audit without the legacy guard-joint exemption. Native review scenes include close-up plan corner and slope-transition cameras. These are architectural models, not engineered or certified balustrades.

The same sweep accepts `holes` in the planar section, retaining an open-ended hollow duct or frame lumen with triangulated annular end faces. Contours receive independent perimeter UV seams. A vertical first segment selects a deterministic nonparallel reference direction. The Blender receiver verifies the actual imported side UV values after save and reopen.

### Continuous upper stair exit and service shells

Straight and switchback stair receivers join both flight-side rail paths through a single upper-storey perimeter run. Short offset returns sit on the floor beyond the opening; the associated curb supports the horizontal channel. The upper storey retains the full edge keepout for door and fitout resolution but does not emit duplicate guards. The lower storey owns the complete native rail assembly. Review cameras include `rail-upper-exit.jpg`. Routed rectangular ducts and open cable trays now consume the same junction sweep and profile UV transfer; their independently calculated clearance envelopes and expected shell volumes are retained. Branched duct networks still use their existing junction CSG receiver. Existing skirting, coves and window frames are not migrated in this pass.

### Joined architectural mouldings and window perimeters

Opt into `architectural_profiles: true` or an options dictionary. `skirting`, `cove`, `chair_rail`, and `window_frames` independently enable manufactured sweeps. Dimensions use metres: `skirting_depth`, `skirting_height`, `cove_depth`, `cove_height`, `chair_depth`, `chair_height`, `chair_elevation`, and `frame_chamfer`. Trim paths follow the oriented actual clear-room wall boundary, including variable-thickness returns and reentrant corners. Clearance masks split the run before sweeping; unusually acute or short wall-backed corners are explicitly terminated rather than losing wall attachment. Each joined moulding is sampled for clearance and backing. Glazing uses one closed chamfered perimeter frame around the existing grid; mullions, transoms, panes and aperture dimensions retain their existing schedules. UV data is transferred and verified by the common native receiver. Chair rails are optional and should be specified only in rooms without unsupported wall-mounted fitout conflicts; the assembly intersection audit still rejects collisions. Exterior sill/surround articulation remains in the existing facade receiver. See `examples/courtyard_profiles.json`.

### Layered exterior assemblies

`exterior_assembly: true` or a dictionary enables separate `cladding`, `insulation` and `sheathing` thicknesses within the existing outer half-wall. Nested offsets preserve the existing envelope, courtyard, slab and roof interface and provide continuous material returns at oblique corners. `reveal` defines a thin window reveal liner, fitted between the frame's exterior face and cladding datum. `joined_surrounds` merges header and jambs into one mitred profile, retaining the deeper sill. `corner_flashing` adds folded metal corner covers where the actual façade and opening reservations permit them. The existing bands remain continuous polygon-offset solids. Layer-specific IFC readback checks apply even without interior wall sections. These are simplified solid material layers, not a drained cavity, moisture design or structural/thermal certification. See `examples/courtyard_exterior.json`.

### Seated door frames and gravity-aligned glazed guard channels

Decorated builds treat the authored door span/head as finished clear dimensions. The wall opening is expanded by the exact jamb/header width and cut through every layer. A single mitred U-shaped frame and a single unequal-width leaf ring replace independent frame members. The prior frame-wall intersection exemption is removed. Native jamb face probes verify the actual seated frame. Guard channel slots are gravity-aligned throughout compound slope/plan changes, eliminating roll of the transported section relative to upright glass. Posts seat against the slot web and glass retains a small clearance. The specified channel height is vertical rather than normal to the incline. Native web probes confirm the top solid surface along every segment. Evaluated profile solids and leaf rings must be connected with no duplicate triangles; UV and sampled intersection checks remain mandatory.

### Welded guard metal assemblies

`junction_section_sweep` extends the shared upright mitre sweep with a station-dependent section schedule. It triangulates a noded planar material arrangement once and emits only exposed side faces and section-change caps. Guard channels and shared posts become a single connected watertight metal mesh per run, with no concealed interface faces; glazing and mechanical supports remain separate. Post spans expand to accommodate mitre reach, and glazing is refitted to the resulting bays. Per-section-edge perimeter coordinates retain the existing metric longitudinal UV convention. The actual mesh audit uses local triangle height breakpoints for large welded runs, while slicing the entire evaluated solid for intersection checks. This is a welded architectural representation, not a manufacturing or structural specification.

### Welded glazing grids

All glazed apertures now use one connected frame solid generated from the original glazing schedule. Jambs, sill, head, mullions and transoms share topology; the panes and opaque spandrels remain individually editable. A metric chamfer is applied to the front and back frame faces without narrowing the central glazing seat (reduced automatically to preserve seating depth). The existing `frame_chamfer` option controls the bevel for joined profiles. The general rectangular-grid extrusion uses the existing planar profile and constrained triangulation functions. Every evaluated IFC frame must have one closed connected shell and match its aperture-bearing section at seven depth planes, including the bevel. Native face probes check the original member locations on both sides. The default grid is an architectural solid representation, not a hollow extruded aluminium section with modeled fasteners or gaskets.

### Refined glazing seats and guard proportions

The welded window grid now supports an actual recessed pane seat with retaining lips on both sides and a short sloped transition. The rebate preserves central pane dimensions, with 1 mm depth clearance to each shoulder; it is disabled for very shallow frames. The evaluated mesh audit checks six additional depth planes around the shoulders. Door pulls are continuous swept U profiles seated on the latch stile, within the existing hardware keepout. Guard post intervals derive from each local plan turn, rather than the worst corner in the entire run; straight bays use 46 mm posts, and short return bays are retained when the available span permits. The guard receiver still uses one welded metal mesh, with independent glazing. These are simplified architectural retaining lips and handles, not detachable bead, gasket or hinge fabrication details.

### Hardware, seals and rail end treatments

The resolved open door pose now carries two surface-mounted hinge assemblies, each with alternating knuckles and a distinct pin. The hinge footprint participates in the existing room-side placement test. Continuous rubber gasket pairs fill the sub-millimetre window rebate clearance on both pane faces; guard glazing receives fitted U-gaskets in its upper and lower channels. Open rail ends have integral welded slot closures, generated by the shared section schedule. Hardware and seals remain separate material components. Doors are still static visual open leaves; the hinge assembly is not an animated hinge, and a full closed-position door stop/latch system is not claimed.

### Operable door assemblies

Opt in with level-local `operable_doors`, a list of resolved aperture names. The receiver fits a full-width leaf to the finished opening with 4 mm side/head gaps and an 8 mm floor gap, places the hinge axis at the exposed jamb face, reserves the complete 0–90° swing, and adds frame stops and latch/strike faceplates. The fixed frame, fixed knuckles and pins remain stationary; leaf, glass, pull, latch faceplate and moving knuckles share a native Blender Empty pivot. Rotate its local Z between zero (open) and its `close_delta_rad` (closed), using the rotation limits. The saved IFC remains in the qualified open pose; no IFC animation or mechanical latch bolt is implied. The solver samples 91 angles against the frame and reserves their buffered envelope against architectural obstacles and subsequent fitouts. Native reopening verifies moving vertices at three poses, then restores the open pose. The switchback example opts in one doorway; existing static leaves remain unchanged elsewhere.

The evaluated IFC door-motion audit additionally tests the actual moving meshes at 22.5°, 45°, 67.5° and closed, against all nearby static building solids. These checks are mandatory in a normal build, alongside the initial open-pose audit; the 91-angle planar reservation is still used for the full sweep. They are sampled geometry checks, not certification of physical operation.

### Sliding door mechanisms and portable pivots

Level-local `sliding_doors` maps resolved aperture names to 1 (single) or 2 (bi-parting) leaves. The receiver resolves a clear indoor parking run, creates a continuous slotted overhead rail, wall brackets, separate hangers and carriages, glazed metal leaf frames and pulls. Bi-parting leaves move away from one another along the same track. The entire motion envelope is reserved against subsequent fitouts. The actual evaluated door audit moves the members of each coordinated group together through four intermediate/closed poses. Moving mesh coordinates are now local to the native controller's origin, rather than relying on an inverse-parent offset. `door_motion.json` contains stable member names/GUIDs, group IDs and open-to-closed translation (metres) or rotation (radians) in the building Z-up coordinate system. It is an engine-neutral integration contract, not a Unity importer. For sliding doors set controller location to its open position plus `close_delta_m` times the closed fraction; for hinged doors set Z rotation to `close_delta_rad` times the fraction. The switchback entrance demonstrates bi-parting doors. Surface-mounted sliding doors are not pocket doors, and hardware is visual rather than certified load-bearing construction.

### Unified mechanism recipes and paired hinges

Level-local `door_mechanisms` maps aperture names to `{kind: hinged | sliding, leaves: 1 | 2}`. For paired hinged doors, `split` optionally changes the relative leaf widths (default 0.5). Both leaves share a group but have distinct hinge origins; the closed meeting edges have a combined 8 mm gap, no artificial center jamb, and the header stop is emitted once. The same 91-angle planar solver checks the two leaves simultaneously; evaluated IFC motion checks and native local-origin transforms use the existing grouped controller contract. Legacy `operable_doors` and `sliding_doors` remain accepted, but duplicate declarations are rejected. The switchback recipe demonstrates all three: a single hinged leaf, paired hinged leaves and bi-parting sliders. The meeting plates are visual hardware; there is no simulated latch bolt or automatic sequencing. Folding mechanisms are not yet implemented.

### Pocket door construction primitives (host geometry)

`agentmesh.assembly_hardware.pocket_door_plan` returns a centered leaf,
parking run, and disjoint wall-core cut volumes for the parking cavity and
track recess. `pocket_door_meshes` produces the welded split-jamb frame,
slotted overhead rail, mounting pads, solid or glazed leaf with recessed
pulls, carriages, guides and a translation controller in the open pose.
The local basis is metres, X toward the pocket, Y across the partition,
Z up. The BIM receiver resolves and cuts the actual non-load-bearing wall,
checking neighboring apertures, studs, services and fitouts. This is a visual
architectural assembly, not a certified door system.

### Pocket door receiver

`door_mechanisms` accepts `{"kind":"pocket"}` for a single floor-level door on an explicitly declared stud wall section. The receiver checks the full straight parking run against the resolved lightweight wall footprint, reserves the hidden cavity and head recess before emitting wall layers, and generates the split-jamb frame and moving leaf. Pocket doors require at least 130 mm wall thickness, enough uninterrupted wall beside the opening, and head backing. The fixed geometry and moving parts remain independent; the existing translation controller represents the entire travel. The focused `examples/pocket_door.json` fixture retains the west-office aperture and stud-wall dimensions from the courtyard wall-sections example, without the unrelated stairs, roofs or fitouts.


### Top-hung folding partitions

Use an explicit interior floor-level door aperture and
`"door_mechanisms": {"aperture name": {"kind": "folding", "leaves": 4}}`.
The even leaf counts 2, 4, 6 and 8 are supported, with 0.40–1.10 m hinge
pitch and 1.95–3.20 m nominal head. Use an explicit aperture on a solid
partition interface for spans wider than the automatic pedestrian door.
The receiver preserves the existing seated rough-opening frame and
structural wall/board cuts, fits a continuous slotted overhead track,
joined panel frames, solid/glazed infill, offset hinge knuckles/pins,
edge seals and a leading pull. It searches both parking ends and swing
sides, rejects obstructed sweeps, and reports the actual parked passage
width and track-reduced head. The parking stack projects into the selected
room; it is not an in-wall pocket or a free-moving operable-wall trolley.
No acoustic, load-rating or structural certification is implied.

`door_motion.json` includes a `kind: "fold"` controller per rigid panel
and per track guide. Its `fold` object stores pitch, thickness, open angle
(radians), link index, world XY track axis, side and whether the component
rotates. `agentmesh.articulation.motion_pose(meta, fraction)` evaluates
the coupled rigid transforms (0 parked, 1 closed); use the same fraction
for every member of the group. Native Blender exposes one
`closed_fraction` property on the Folding control empty, with simple
drivers on child pivots. Geometry and UVs stay rigid; use the analytic
metadata in an engine or bake the driven transforms for animation export.
The native reviewer uses the same control for open, intermediate and
closed JPEGs. Run the focused fixture:

```sh
python am.py bim specialists/bim/examples/folding_partition.json ./build/folding \\
  --homemaker ./bim-upstream/homemaker-addon --blender blender
blender -b --python-exit-code 1 -P specialists/bim/review_building.py -- ./build/folding
python -m unittest discover -s specialists/bim -p test_folding_partition.py
```


### Independently movable operable walls

Use an explicit floor-level interior opening and
`"door_mechanisms": {"aperture name": {"kind": "movable", "leaves": 4}}`.
Two through eight leaves are supported with .45–1.20 m pitch. A single
swivel carrier per rigid panel follows a continuous main rail, room-side
branch and perpendicular parking rack. Each panel travels separately,
turns at a clearance point and parks parallel to the adjacent parked
panels. The deterministic reverse-order deployment avoids passing
parked panels or crossing occupied leaf positions. The receiver searches
both parking ends and sides, rejects obstructed sweeps, joins track
channel courses across junctions, and fits suspension seats through
decorative ceiling layers to overhead backing; service/void conflicts
are rejected. The system is a visual assembly, not a certified load-bearing
or acoustic partition.

`door_motion.json` uses `kind: "path"` with a shared group and absolute
world XY / relative Z-rotation keys `[fraction, x_m, y_m, angle_rad]`.
`motion_pose` evaluates a piecewise-linear rigid transform from the parked
pose. Native Blender uses a shared `closed_fraction` property with a
separate pivot for each independently transported panel; the coordinated
sequence can be baked or evaluated in an engine. This is a prescribed
collision-free sequence, not an unrestricted trolley network simulator.

The focused fixture is `examples/movable_partition.json`; build with the
same commands as the folding fixture, substituting `movable_partition`
and `build/movable`, then run `test_movable_partition.py` with unittest.


### Fitted suspended ceiling systems

Existing `suspended_ceilings` zones retain their legacy layout unless a
`system` is specified. Set `"system": "t_grid"` for joined, stepped
T-profile flange/web geometry, centred nominal `tile_pitch` modules and
balanced perimeter cuts. Acoustic tiles and fixture housings sit on the
flange shoulders; cut tiles follow the actual zone polygon. Network
terminal openings cut the grid and tiles and receive a fitted border.
Optional `"fixtures": [{"bay": [2, 2], "kind": "light"}]` (zero-based
column/row in the zone bounding frame) replaces a whole rectangular bay
with a framed luminaire; `"grille"` uses real louvres and a dark backing
but does not itself connect to a duct. Use network terminals for actual
connected air routes. Fixtures must fit unobstructed rectangular bays.
Independent movable-wall hangers may pass through acoustic tiles using
fitted collars; rail, perimeter and service conflicts are rejected.

Set `"system": "baffle"` for open parallel blades, transverse top
carriers and independent suspension rods. `tile_pitch` specifies blade
spacing, `blade_width` defaults to .045 m, and `blade_depth` defaults to
.14 m. The original ceiling remains visible above; no enclosing fascia
is generated. Direct fixture modules, network terminals and partition
penetrations in baffle zones are not yet supported.

The focused `examples/suspended_ceiling_systems.json` fixture combines
both ceiling types with an existing movable wall. Build via `am.py bim`
and review with `review_building.py` as above; run
`test_suspended_ceiling.py` for the targeted geometry checks.
These are architectural visual assemblies, not rated suspension or
acoustic designs.


### Continuous drop ceilings and flush access floors

Use `"system": "gypsum"` in `suspended_ceilings` for a continuous 13 mm
plasterboard soffit, concealed furring and hangers, with a nominal drop
of at least .15 m. Adjacent non-overlapping zones can specify different
drops to create a stepped bulkhead. Optional `fixtures` specify
`{"kind":"downlight","xy":[1.1,6.2],"size":0.10}` or
`{"kind":"access","xy":[1.9,7.3],"size":0.40}`; sizes are metres
(diameter or square side). Service openings and fitted partition mounts
cut the board and furring; clashes with reserved services are rejected.

A level may declare `access_floors` with `name`, `room`, `vertices`,
`recess` (default .10 m), `pitch` (default .60 m), and optional `boxes`
with `xy` and rectangular `size`. The system recesses the slab locally
and preserves the existing finished floor datum. Separate removable
panel meshes, sealed joints, pedestal bases/stems/heads and service box
casings/lids occupy that recess. Zones must stay clear of walls, floor
voids, existing insets and wet-tile zones. Nominal remaining slab
thickness is at least .10 m. This is a visual assembly; neither slab
capacity nor pedestal load capacity is certified. Service boxes are
geometric casings, not connected electrical systems. Raised platforms
with ramps and above-datum thresholds are not supported by this mode.

The focused `examples/drop_ceiling_access_floor.json` combines stepped
gypsum, flush access flooring, the existing suspended systems and the
movable partition. Use the standard local BIM build/review commands and
`test_drop_access.py` for focused planner checks.

### Architectural lighting in continuous gypsum ceilings

Add linear, cove and track assemblies to a `gypsum` zone's `fixtures`
along with downlights and access hatches. Each route is a series of
metric XY waypoints in the level's coordinate system. For example:

```json
[
  {"kind":"linear","points":[[0.9,6.0],[2.9,6.0],[2.9,7.6]],"width":0.065,"power_per_m":55},
  {"kind":"cove","points":[[0.95,7.0],[0.95,9.9],[2.05,9.9]],"width":0.34,"power_per_m":85},
  {"kind":"track","points":[[1.85,7.25],[1.85,9.15]],"spots":[0.22,0.50,0.78],"spot_watts":35}
]
```

Recessed linear fittings use one joined housing, a recessed continuous
diffuser and a backing plate. The cove is a trough with a continuous
concealing shelf, upward-facing emitter and raised reflector soffit;
the emitter is masked from directly below. Straight track fixtures use
a slotted channel, separate stem/housing/lens meshes and downward
spotlights at normalised positions along the rail. These are fixed
downward heads, not aiming joints. Each fixture reserves its cutout
against board, furring, other fixtures, ceiling mounts and services;
suspension rods seat on its backing and extend to the original datum.
The cove is an in-soffit recess, not an open wall-perimeter valance.

Optional `depth` sets the housing/reflector top above the dropped-ceiling
datum; `color` is linear RGB in [0,1]. `power_per_m` is nominal Blender
area-light watts per metre of emitting route (for a cove, the emitting
perimeter), while `spot_watts` specifies the approximate watts per head.
These values are visual defaults, not calibrated lumens or IES data.

Multi-level builds write `architectural_lights.json` with stable source
IDs, position, horizontal axis, size, up/down direction, colour and
power in Z-up metre coordinates. The native Blender scene contains
matching area/spot lights in an Architectural lighting collection,
with emissive diffuser geometry retained for engine export. Review
renders of lit zones omit the normal review fill. Engine adapters
should translate source axes and tune energy for their renderer; avoid
double-counting emissive surfaces and explicit lights in baked GI.

Use `examples/ceiling_lighting.json` for the focused two-storey fixture
and `test_ceiling_lighting.py` for the planner checks. No load, electrical,
fire-rating or photometric compliance is implied.

### Modular curtain-style glazing and solar shading

An explicit exterior glass aperture may specify a `curtain_wall` object:
`{"pitch":1.2,"transoms":[0.65,1.85],"opaque_bays":[[0,0],[1,0]]}`.
Pitch is a maximum mullion spacing; transoms are heights above the sill.
The zero-based bay indices are `[column,row]`, starting at the first
aperture endpoint and the bottom row. Every listed bay becomes a spandrel
infill in the existing welded, rebated glazing grid; frame and gasket
geometry remains unchanged. This models curtain-style infill seated in
a structural rough opening, not a slab-hung unitised curtain wall.

A level's `solar_shades` list supports two assemblies:

- `{"name":"South louvres","kind":"louvre","aperture":"South curtain wall",
  "projection":0.36,"pitch":0.42,"blade":0.035,"jamb":0.08}` fits repeated
  horizontal blades with integral returns seated on both solid jambs.
- `{"name":"Corner sunshade","kind":"ribbon","points":[[0,10.4],[0,5],[4.1,5]],
  "height":2.91,"projection":0.55,"thickness":0.075}` sweeps one joined
  profile around the exterior boundary, including a continuous mitred
  corner and metric sweep UVs. Height is relative to the level datum.
  The complete inner edge must seat on solid wall; an opening, blocked
  jamb or conflicting shade causes rejection rather than clipping.

The focused `examples/curtain_wall_shades.json` exercises two perpendicular
glazed bays, six louvres and a corner ribbon together with the existing
movable partition. Run `test_curtain_wall.py` for planner checks and the
standard BIM local build/review. Shading is fixed, not operable, and
does not imply structural wind-load or thermal performance certification.


### Full-height corner curtain infill

Use a level's `corner_curtain_walls` list to specify a continuous polyline
on the resolved exterior boundary of one room. Disable automatic exterior
glazing for that room (`"exterior_glazing": false`) and explicitly author
any other non-overlapping apertures. The receiver reserves one full-height
wall cut, including the mitred corner; it is not a walkable portal.

```json
{
  "name": "Gallery corner",
  "room": "Gallery",
  "points": [[0,4.4],[0,0],[5.4,0]],
  "pitch": 1.45,
  "transoms": [2.70],
  "opaque_rows": [1],
  "fins": 0.24,
  "slab_edge": 0.035
}
```

Coordinates and all dimensions are metres. Each leg is divided into equal
bays no wider than `pitch`; transoms are local heights from finished
floor. `opaque_rows` selects zero-based rows, starting at the bottom.
Optional `width`, `depth` and `glass` set frame face width, frame depth
and infill depth. `fins` sets outward projection from the frame face;
the fins seat on intermediate mullions. The optional `slab_edge`
sets the depth of a continuous mitred opaque cover outside the
storey's slab band, retaining the actual slab geometry behind it.

The three-dimensional corner shares one post footprint per row rather
than duplicating jambs from two windows. Horizontal rails are continuous
profile sweeps with metric UVs; separate gasket rings and inset panes
fit between posts and rails. The planner supports straight legs and
corner turns up to 120 degrees, subject to adequate bay and wall
clearance. Invalid wall crossings, overlapping openings, missing
terminal jambs or unsupported slab-edge seats are rejected.

Build `examples/corner_curtain.json` with the standard local multi-level
BIM command and review with `review_building.py` (optional
`--corner-only` after the output directory for focused preview renders).
Run `test_corner_curtain.py` with unittest for the planner and cut checks.
This is a full-height architectural infill assembly, not a certified
load-bearing curtain wall, engineered slab anchor or thermal-break system.


### Fully glazed pitched roofs and raked perimeter glazing

The existing rectangular pitched-roof receiver accepts an optional
`glazed_roof` object. This replaces the opaque roof skin, skylight inserts
and masonry closure with a fully glazed gable assembly. It requires
`open_interior: true` and preserves the existing deck bearing ring and
open ceiling. Do not combine this mode with `skylights` or `clerestories`.

```json
"glazed_roof": {
  "frame_width": 0.065,
  "mullion_pitch": 1.4,
  "slope_pitch": 1.2,
  "glass_depth": 0.024,
  "closure_pitch": 1.4
}
```

All dimensions are metres. Mullion pitch is measured along the ridge;
slope pitch is measured on the actual inclined roof surface, not its
horizontal projection. Each slope has a joined frame grid, separate
gasket rings and recessed glazing. One continuous bent ridge rail seats
both grids. The perimeter comprises deck-seated sill rails, raked head
rails, corner and intermediate posts and fitted vertical glass panes.
The raked heads meet the roof perimeter frame at the underside plane.

The focused `examples/glazed_roof.json` fixture combines this assembly
with an existing full-height corner curtain wall. Use the standard
local BIM build command and `review_building.py -- <output> --glazed-roof-only`
for the dedicated interior and exterior views. The planner tests in
`test_glazed_roof.py` exercise coverage, disjoint frame/infill regions
and true slope-axis bay spacing at 10, 24, 45 and 60 degrees.

This models an architectural gable pavilion supported by a rectangular
deck ring. It does not provide an arbitrary multi-facet glass roof,
drainage, thermal breaks, structural engineering or load certification.


### Glazed barrel vaults

Set `"shape": "barrel"` inside a pitched roof's existing `glazed_roof`
object to select the faceted circular barrel-vault receiver. The same
open-interior, room, deck-bearing and footprint requirements apply.
For example:

```json
"glazed_roof": {
  "shape": "barrel",
  "spring_angle": 52,
  "mullion_pitch": 1.4,
  "slope_pitch": 1.1,
  "closure_pitch": 1.4
}
```

The spring angle is the tangent angle at the eave (15–70 degrees).
It determines the radius and rise from the roof width. The outer
pitched-roof `pitch_deg` does not determine barrel curvature.
Slope pitch limits arc spacing; an even number of flat chordal facets
is used. Each transverse rib is one watertight full-arch extrusion;
longitudinal transoms are shared bent sections between ribs.
Separate flat panes and gasket borders seat between these members.
Raked perimeter panes and heads follow the exact chord stations, with
one continuous bearing sill on the retained deck ring.

Use `examples/barrel_vault.json` and the existing
`--glazed-roof-only` native review mode for the focused exterior and
interior views. The targeted `test_barrel_vault.py` checks arc spacing,
connected ribs and disjoint coverage. This is a rectangular visual
pavilion assembly, not curved glass or a structurally rated arch.
