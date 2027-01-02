# Visual architectural services

Use the visual fitout planner when a virtual environment needs convincing
building services, not a complete mechanical/electrical/plumbing design.
It plans **visible fixtures only**. Power and LAN plates do not imply cables,
circuits or a connection for every electronic device. Hidden services are
omitted; retain the existing explicit `service_routes` and network tools
for a deliberately visible duct, conduit or pipe. This is not a building
code, fire coverage, electrical load or airflow calculation.

## Workflow

1. Build the architectural host and identify opaque finished wall/ceiling
   surfaces, openings, beams and occupied envelopes.
2. Supply a project asset catalogue with measured mounting envelopes and
   semantic anchors (a workstation bank, counter or entrance, not each
   appliance). Supply blocking footprints with vertical intervals for
   furnishings, beams, circulation reservations and existing fixtures.
3. Select the visual rules and budgets appropriate to the room. A sparse
   layout is valid. High-priority requests are attempted first; an
   unsatisfied request is reported rather than forcing a collision.
4. Inspect the plan; exclude unwanted request IDs or lock chosen poses.
   Re-run on revised geometry. Verify the actual native mounting faces and
   instance the project's finished receiver meshes.

The generic host module `agentmesh.visual_fitout` uses the existing
`spatial.rigid`, `snap`, `footprint` and prism `clearance` functions and
Shapely polygon operations (the pinned BIM host dependencies). Its
`Surface` has a stable ID, owning room, wall/ceiling kind, rigid metric
frame and actual available surface-local Polygon/MultiPolygon.
Mount-local X/Y span the fixture and +Z faces the room; on walls +Y is up.
`measured_region` unions only front-facing coplanar triangles and clips
to the owning room, preserving holes. Supply explicit frames for other
architectural systems.

Asset sizes are width, height (both in the mount plane), and outward
projection. An optional rigid `socket` is the mounting frame in the
asset's mesh-local coordinates. The placement matrix maps those original
asset coordinates into world space without scaling. Tune `edge_clearance`,
`gap` and `separation` per asset. Use surface cutout geometry for genuinely
recessed fixtures separately; this planner currently mounts on the
existing plane and does not cut host geometry.

`expand_rules` generates requests from semantic anchor tags or the
`ceiling_grid` target. `height_offset` is relative to the anchor's Z,
`radius` and `step` bound the candidate search, `priority` resolves
competition, and `max_per_room` caps successful placements of that rule.
Ceiling grid spacing is an aesthetic hint. A request may constrain its
surface; wall searches maintain the requested height. `locks` maps
request IDs to surface IDs and local UV centres; `excluded` is a list of
request IDs. Locks take precedence over ordinary requests and budgets but
cannot bypass physical fit. A blocked lock is reported, not relocated.
Deterministic greedy selection is intentionally lightweight, not a global
optimizer; repeated requests use one shared physical occupancy list.
IDs follow semantic anchors or surface grid indices, not absolute
coordinates. If a layout changes topology or grid dimensions, review
changed/deleted slots and overrides. Regeneration is a full deterministic
pass, not yet a cached incremental solver.

## Existing BIM example

The flat single-storey BIM adapter consumes the actual validated IFC
readback (`topology.json`, `meshes.json`) and the original recipe. It
finds opaque Wall and Ceiling finish triangles on the nominal finished
planes and derives doorway anchors from explicit apertures. It does not
infer wall skins on glazing or custom nonplanar assemblies. Outdoor cells
are excluded. The rule file is separate from the building recipe and
contains generic envelope definitions, not substitute art assets.

    python am.py bim specialists/bim/examples/two_rooms.json build/two_rooms --homemaker /path/to/homemaker-addon --blender /path/to/blender
    python specialists/bim/visual_services.py specialists/bim/examples/two_rooms.json build/two_rooms specialists/bim/examples/visual_services.json build/two_rooms/visual_services.json
    python -m unittest specialists.bim.test_visual_fitout -v

The JSON output contains fixture IDs, asset IDs, owning rooms, mounting
surfaces, local positions, rigid transforms, and explicit omissions.
No geometry, hidden networks, or project-specific assets are authored by
this operation. Keep the underlying IFC unchanged.

In Blender, use `agentmesh.visual_fitout_blender.verify_backing` on the
actual furnished host with a project-supplied accepted-surface predicate.
It checks nine points per fixture for expected backing plane and normal.
After supplying the finished, unmodified mesh prototypes and an empty
output collection, `instantiate` checks declared envelope and rigid
transform, then creates instances sharing the original mesh data and
material assignments, including both UV layers if present. It never
silently scales assets or overwrites existing collections. The caller
owns asset provenance, loading and regenerated collection replacement.
The sample native test uses temporary test meshes only to validate the
adapter, not as an art deliverable:

    blender -b build/two_rooms/building.blend --python-exit-code 1 -P specialists/bim/test_visual_fitout_blender.py -- specialists/bim/examples/visual_services.json build/two_rooms/visual_services.json

## Qualification and scope

The first pass was exercised on the actual two-room IFC/native host:
19 visual fixture poses, three deliberately omitted by room budgets,
171 sampled native backing points passing, and 19 temporary test
instances sharing six original prototype meshes. Five focused host tests
cover apertures, collision and coordination, sparse semantic rules,
locks, exclusions, and socket transforms. A second actual IFC build
moved the shared partition by 0.7 m: all 19 original placement IDs
remained, 17 transforms changed, and two additional grid-light slots
were created. The Blender save/reopen and native checks completed
before an observed process shutdown segmentation fault; the exit code
was not a pass. No real project receiver was imported or published.
Full multi-storey/suspended-ceiling/custom wall adapters, furnished-scene
collision verification, artist overrides across topology changes and
explicit visible route planning integration remain future work.
