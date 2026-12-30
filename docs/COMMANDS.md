# Command catalogue

Run `python am.py --help` for a grouped list, and `python am.py COMMAND --help` for its actual arguments. Host means the separate Python environment. Workspace means provision only the indicated backend. All Blender APIs must run in Blender; they are not host commands. Evidence below describes restricted tested operations, not blanket production, visual or engine approval.

## Setup and qualification

| Command | Task | Required backend | Evidence / scope |
|---|---|---|---|
| `doctor` | Check available dependencies, not execution quality | Host; optional Blender | [Import/path check](SETUP.md) |
| `sources` | List, verify, collect or unpack pinned sources | Host; Git for fetch | [Verified cache; live core fetch currently blocked](SETUP.md) |
| `setup` | Provision a fresh workspace | Host; optional native compiler | [Offline workspace tested](SETUP.md) |
| `extend` | Add pinned source toolkits to a workspace | Host | [Incremental sources tested](SETUP.md) |
| `probe` | Exercise selected upstream operations | Workspace; Blender for addons | [Operation-specific probes](TOOLKITS.md) |
| `qualify` | Run selected regression suite | Host; Blender for bakes | [Clean-checkout host/Blender/bakes passed](CI.md) |
| `specialists` | Discover and provision optional specialist tools | Host; selected engine | [Per-specialist evidence](../specialists/README.md) |

## Build and surface authoring

| Command | Task | Required backend | Evidence / scope |
|---|---|---|---|
| `build` | Construct editable HIGH/LOW meshes; optionally bake/export | Host + Blender | [Six full bake fixtures passed](MODEL_AUTHORING.md) |
| `cad` | Build measured CAD solids and tessellations | Host + CadQuery | [CAD fixture passed](MODEL_AUTHORING.md) |
| `profile` | Extrude measured planar profiles and holes | Host | [Profile controls](PLANAR_PROFILES.md) |
| `roof` | Construct supported convex/orthogonal roofs | Host | [Restricted roof controls](COLLISION_ROOFS_SETUP.md) |
| `modules` | Generate measured module assemblies | Host; Blender to build | [Host/bridge tested](MODULAR_CONSTRUCTION.md) |
| `components` | Generate manufactured components and manifests | Host; Blender to build | [Host/bridge tested](MANUFACTURED_COMPONENTS.md) |
| `bevel-parent` | Recover supported convex pre-bevel parent | Host | [Restricted convex controls](LOCAL_REFINEMENT.md) |
| `retopology` | Simplify supported planar geometry | Host | [Planar controls](TOPOLOGY_FILLET_TEXTURE.md) |
| `deform` | Deform a mesh with explicit constraints | Host | [Host controls](MESH_PATTERN_MATERIAL.md) |
| `seams` | Subdivide geometry on specified chart boundaries | Host | [Host controls](TOPOLOGY_FILLET_TEXTURE.md) |
| `tiles` | Generate chart-conforming surface tiles | Host | [Host controls](REFERENCE_SURFACE.md) |
| `texture` | Generate periodic PBR texture tiles | Host | [Host controls](TOPOLOGY_FILLET_TEXTURE.md) |
| `trim` | Prepare shared trim artwork/geometry | Host; Blender for export | [Restricted trim workflow](MESH_PATTERN_MATERIAL.md) |

## Collision, fitting and reference

| Command | Task | Required backend | Evidence / scope |
|---|---|---|---|
| `collision` | Partition a supported polyhedral solid | Host | [Host controls; not exact arithmetic](COLLISION_ROOFS_SETUP.md) |
| `prism-collision` | Decompose supported prismatic shapes | Host | [Prism controls](MESH_PATTERN_MATERIAL.md) |
| `box-collision` | Decompose orthogonal solids into boxes | Host | [Host controls](FEATURE_FITTING_COLLISION.md) |
| `coacd-collision` | Generate guarded approximate convex hulls | Workspace + CoACD binary | [Native candidate fixtures](COACD.md) |
| `register` | Register aligned mesh candidates | Host | [Host/Blender controls](REGISTRATION.md) |
| `fit` | Nonrigid surface fitting with explicit correspondence | Host | [Host/bridge tested](NONRIGID_FITTING.md) |
| `pose-fit` | Fit rest geometry against named poses | Host; Blender for capture/apply | [Host/bridge tested](POSE_FITTING.md) |
| `correctives` | Fit pose-dependent corrective shapes | Host; Blender for capture/apply | [Host/bridge tested](CORRECTIVE_SHAPES.md) |
| `reference` | Calibrate a reference and metric feature measurements | Host | [Controlled calibration](REFERENCE_DRIVEN_PRODUCTION.md) |
| `multiview` | Calibrate multiple measured views | Host + OpenCV | [Controlled multi-view fixtures](REFERENCE_SURFACE.md) |
| `compare` | Compare model landmarks to calibrated references | Host | [Reference controls](REFERENCE_SURFACE.md) |
| `compare-masks` | Compare geometry silhouette masks | Host | [Host controls](VISUAL_VERIFICATION.md) |
| `photo-review` | Review model against a reference photograph | Host + Blender | [Host/bridge; not automatic camera matching](PHOTO_REVIEW.md) |
| `photo-iterations` | Compare revisions with locked camera settings | Host + Blender | [Bridge controls](PHOTO_ITERATIONS.md) |

## Atlas and runtime verification

| Command | Task | Required backend | Evidence / scope |
|---|---|---|---|
| `chart-mask` | Generate permission mask from original UV charts | Host; original bake folder | [Original bake fixtures tested](RUNTIME_COMPARE.md) |
| `compare-runtime` | Compare static GLB geometry, bindings and map pixels | Host | [Strict ordered GLB fixtures](RUNTIME_COMPARE.md) |
| `gltf-validator` | Run original Khronos GLB validator | Workspace + Dart runtime | [Official validator fixture](GLTF_VALIDATOR.md) |

## Optional upstream engines

| Command | Task | Required backend | Evidence / scope |
|---|---|---|---|
| `build123d` | Install/run original build123d BRep tools | Workspace + isolated CAD runtime | [Scoped CAD surface/sweep fixtures](BUILD123D.md) |
| `trimesh` | Install/run original Trimesh operations | Workspace + isolated Python runtime | [Measured section and cut fixtures](TRIMESH.md) |
| `xatlas` | Unwrap and pack geometry with original xatlas | Workspace + compiled binding | [Pre-bake shared-atlas fixture](XATLAS_PYTHON.md) |
| `uvunwrap` | Use original compression-aligned UV unwrapper | Host + acquired wheel; Blender for apply | [Secondary UV fixture](UVUNWRAP.md) |
| `autouv` | Generate low-seam UV candidates | Host + isolated engine | [Scoped layout comparison](AUTOUV.md) |
| `curiomesh-turbo` | Run original accelerated retopology backend | Workspace + native CurioMesh | [CPU retopo/local refinement scope](CURIOMESH_TURBO.md) |
| `material-maker` | Export PBR maps from original procedural graphs | Workspace + Godot runtime | [Wood graph export fixture](MATERIAL_MAKER.md) |

## Specialist projects

| Command | Task | Required backend | Evidence / scope |
|---|---|---|---|
| `bim` | Construct and validate shared-boundary building models | BIM specialist environment | [See specialist scope](../specialists/bim/README.md) |
| `plant` | Author procedural plants and export candidates | Plant Lab + selected engine | [See specialist scope](../specialists/README.md) |
| `garment-field` | Build garment correspondence field | Fitting Lab environment | [See specialist scope](../specialists/fitting/README.md) |
| `garment-fit` | Fit garment geometry with supplied field | Fitting Lab environment | [See specialist scope](../specialists/fitting/README.md) |
| `robust-weights` | Run surface-aware skin weight transfer | Fitting Lab + native backend | [Scoped inpainting fixture](ROBUST_WEIGHTS.md) |

## Direct Blender operations

Not every API needs a CLI wrapper. Use the existing editable source and its original generator. See [refinement selection](LOCAL_REFINEMENT.md), [surface editing](SURFACE_EDITING.md), [advanced workflows](ADVANCED_WORKFLOWS.md), [packed AO](PACKED_AO.md), and [direct toolkit access](TOOLKITS.md). For operations without fresh current-checkout evidence, consult the linked guide and rerun its named test; `doctor` does not establish execution quality.
