# Direct upstream toolkit access

The convenience adapters in AgentMesh are not the extent of the upstream
toolkits. Use their original modules and Blender operators directly.
The setup command now provisions UV Toolkit as well as the original
five construction toolkits. No separate UV-engine archive is needed
for UV Toolkit itself.

```sh
python am.py setup acquisition.zip ./workspace
source ./workspace/env.sh
python am.py doctor --require OmooNodes --require BoltFactory --require tissue --require simple_collider --require NodeToPython --require uv-toolkit
```

CurioMesh and Ucupaint are optional, directly usable Blender toolkits. Add
`--extra-toolkit CurioMesh --extra-toolkit ucupaint` to the setup command.
See [retopology and material authoring](RETOPO_MATERIAL.md) for the executed
workflows. Other optional snapshots remain source-only until qualified. Material Maker runs outside Blender: see [Godot runtime and graph export](MATERIAL_MAKER.md).

Run scripts using Blender 4.5.17, in a fresh background process. Isolate
Blender user resources (BLENDER_USER_CONFIG, BLENDER_USER_SCRIPTS,
BLENDER_USER_DATAFILES) when experimenting with addons. No preferences
are saved by the toolkit loader. Addon code may have its own side effects.

```python
import os, sys
sys.path.insert(0, os.environ["AGENTMESH_SRC"])
from agentmesh.toolkits import load, enable, status
```

`load(name)` returns the original imported module. `enable(name)`
loads and enables supported addons in the current Blender process.
The loader checks the import origin against the explicit setup directory,
not the user's existing global addons; it is not a runtime security
sandbox or a re-verification of extracted archive bytes.

| Toolkit | Access | Use and qualification scope |
|---|---|---|
| OmooNodes | load("OmooNodes") | Original Python graph builder and node catalogue; evaluated array fixture and [editable helical component](OMOO_NODES.md) |
| BoltFactory | enable("BoltFactory") | Original mesh.bolt_add operator and all its RNA options; hex, cap and pan donors checked |
| Tissue | enable("tissue") | Original dual mesh and curved PATCH component tessellation, editable source motif refresh, non-destructive surface lattice deformation and GLB export tested; see [Tissue](TISSUE.md) |
| Simple Collider | load("simple_collider") | Use direct functions and existing enclosing_sphere adapter; GUI-invoke-dependent operators not supported |
| NodeToPython | enable("NodeToPython") | Original ntp.export operator; nested procedural shader and Geometry Nodes group export, independent reconstruction, editable parameter refinement and evaluated GLB export tested; see [NodeToPython](NODETOPYTHON.md) |
| UV Toolkit | enable("uv-toolkit") | Original UV operators and core modules; headless seam/density/transform/overlap operations tested; packing not qualified |

| CurioMesh | enable("CurioMesh") | 104 discoverable upstream agent commands; Python retopology, separate-result apply, [organic normal baking with uvunwrap](CURIOMESH_ORGANIC.md), and [native acceleration and guarded local refinement](CURIOMESH_TURBO.md) tested |
| Ucupaint | enable("ucupaint") | Layered PBR image authoring, mask and five-channel bake-target workflow tested |

For operator parameters, inspect the actual RNA in the installed Blender
version, e.g. `bpy.ops.mesh.bolt_add.get_rna_type().properties`.
BoltFactory's dimensions are in millimetres; the resulting Blender
geometry is in metres in a metre-scale scene. Full-thread geometry is
a donor, not a default runtime mesh.

```python
import bpy
enable("BoltFactory")
bpy.ops.mesh.bolt_add(bf_Model_Type="bf_Model_Bolt", bf_Head_Type="bf_Head_Hex")
```

Optional [Plant Lab and Fitting Tools](../specialists/README.md) reuse the existing botanical and garment-fitting toolkits. Use `am.py plant`, `am.py garment-field`, `am.py garment-fit` and `am.py specialists setup`. No additional dependencies are needed for ordinary AgentMesh modelling.

## UV Toolkit

Use original core modules without viewport context. This example edits
a copy of an existing UV-mapped mesh in Object Mode. Existing UVs are
required. Rebuild or rebake affected maps after changing a layout.

```python
import bmesh
load("uv-toolkit")
from uv_toolkit.core import island, seam, density, overlap

bm = bmesh.new()
try:
    bm.from_mesh(obj.data)
    bm.normal_update()
    uv = bm.loops.layers.uv.active
    if uv is None:
        raise ValueError("Create an authored UV layer first")
    seam.mark_seams_by_angle(bm, 66, True, False)
    islands = island.get_islands(bm, uv)
    # Upstream density is texels per square metre (not linear texels/m).
    values = [density.compute_texel_density(i, 1024) for i in islands]
    # Scale a specific island by changing its area density.
    density.set_texel_density(islands[0], values[0] * .25, 1024, uv)
    print(overlap.find_overlapping_islands(islands))
    # Inspect and validate the candidate before writing it to the mesh.
    # bm.to_mesh(obj.data)
finally:
    bm.free()
```

UV Toolkit's overlap helper is a diagnostic; use the existing AgentMesh
triangle-level UV validation before accepting an atlas. Do not use
UV Toolkit's current packer as a production replacement. Two charts
with 0.8 x 0.8 bounding boxes return identical origin placements
instead of a packing failure. The original code is unchanged; do
not interpret addon registration as packer qualification.

## Known backend limits

The pinned Geometry Script manifest requires Blender 5.2, so that
snapshot is not a compatible replacement for OmooNodes on 4.5.
Simple Collider can register with addon preferences, but the direct
bounding-box operator fails in a headless execute path (missing
tmp_meshes); its existing direct sphere function is still usable.
CurioMesh's optional native CPU acceleration and scoped Source Relax are [execution-qualified](CURIOMESH_TURBO.md); GPU, other platforms and the remaining advanced tools are unqualified. Ucupaint's bake requires an explicit VIEW_3D context
override in background Blender; its deprecated y_bake_channels operator
is not registered. See RETOPO_MATERIAL.md.
The legacy combined UV bundle remains separate; the individual xatlas Python, uvunwrap and AutoUV installers are independently qualified. Direct [xatlas Python](XATLAS_PYTHON.md) now builds from the pinned binding and both exact native submodules, independently of Blender.

## Reproduction

```sh
blender -b --factory-startup --python-exit-code 1 -P tests/test_direct_toolkits.py -- ./direct-test
```

The fixture runs original upstream operations and records actual geometry
and UV results in report.json. Use a fresh output directory. See
[qualification receipt](../reports/qualification-direct-toolkits.json).

## LKS Baker (host)

Use `load("LKS_Baker")` from host Python, not `enable`. See [LKS_BAKER.md](LKS_BAKER.md) for the 39-method registry, tested CPU subset and many-island filter limitation.

## Verify provisioned toolkit operations

Use `doctor` for dependency/source discovery without importing Blender
addons. To actually exercise the existing upstream smoke fixtures, use
the workspace launcher and the new scoped probe command:

```sh
python am.py --workspace ./workspace probe ./toolkit-probe --blender /path/to/blender
python am.py --workspace ./workspace probe ./uv-probe --blender /path/to/blender --toolkit uv-toolkit
python am.py --workspace ./workspace probe ./lks-probe --toolkit LKS_Baker
```

Use fresh output directories. The default probes known provisioned
toolkits and lists unprovisioned ones as skipped. Repeat `--toolkit` to
select specific toolkits; explicitly requested missing sources fail.
Each Blender test runs in a fresh process with factory startup and its
own user resource directories. LKS Baker uses the host Python fixture.
The runner continues after individual failures, checks nonempty expected
outputs and JSON receipts, and writes probe.json plus per-toolkit logs.
A nonzero exit status indicates a failed request (including zero executed
checks). Use `--timeout` for a per-toolkit timeout in seconds.

A passed probe applies only to the operation named in its scope, not an
entire addon. The scoped NodeToPython probe checks registration only; the separate [procedural shader workflow](NODETOPYTHON.md) qualifies actual export and reconstruction on the pinned version. UV Toolkit checks the existing seam, density, island,
transform and overlap operations; its oversized-chart packer remains
rejected. CurioMesh checks separate-result quad retopology; Ucupaint checks
the five actual masked PBR bake targets. LKS Baker's host test is wired
in but its source was absent from this particular workspace and its
execution through the new launcher was not rerun here. Use trusted
sources only; process isolation is not a security sandbox.
See [fresh probe receipt](../reports/qualification-toolkit-probe.json).

The LKS Baker host probe has subsequently passed after adding the pinned source using the [workspace extension command](SETUP.md#add-optional-toolkits-to-an-existing-workspace). The original probe receipt remains historical; the fresh receipt is [here](../reports/qualification-workspace-extension.json). CPU methods only; addon registration and the rejected 49-label blur remain unchanged.

## Specialist acquisition checks

The pinned PropGon UV Trim commit contains only LICENSE and README.md; no executable addon source. Do not register or qualify it from this snapshot. The build123d pinned source is an execution-qualified isolated CAD environment for constrained surface filling and textured STEP/GLB export; see [BUILD123D.md](BUILD123D.md).

The [Khronos glTF Validator](GLTF_VALIDATOR.md) builds from its pinned Dart source and checks actual GLB structure, accessor data and embedded resources. Two textured CAD exports passed the error gate; missing explicit tangents remain warnings.

## Trimesh specialist runtime

Use the original acquired trimesh release in its own host environment, without
changing the core dependency. The direct section and capped cutting workflow
produces DXF profiles and closed pre-UV GLB candidates. See [Trimesh](TRIMESH.md).

## Compression-aware secondary UVs

[uvunwrap](UVUNWRAP.md) installs the independently verified acquired wheel, adds UV1 to existing textured static meshes and validates actual shared-page export and compression-block separation. This complements xatlas pre-bake unwrap and repack.

## Low-seam texture layout

[AutoUV](AUTOUV.md) provides original cone segmentation, chart merging and ARAP refinement on pre-bake geometry. Compare distortion and true occupancy; the tested refinement reduces distortion but loses packing efficiency.

## Native Blender sculpt reconstruction

[Multiresolution reconstruction](MULTIRES.md) combines the original Blender modifiers and Reshape with CurioMesh's editable quad output. Use it for high-detail editable donors, rather than building a new sculpting engine.

## Fitting Lab and animation-aware refinement

[Fitting Lab](../specialists/fitting/README.md) owns the specialist workflows below; older AgentMesh import paths forward to the canonical fitting modules.

[Skinned mesh refinement](SKINNED_REFINEMENT.md) composes native Blender Simple subdivision and rest-surface weight transfer with explicit relative shape reconstruction, retaining the original rig and validating sampled animation and actual GLB weights. The qualified workflow is subdivision, not arbitrary retopology or texture transfer.

[Different-topology attribute transfer](TOPOLOGY_TRANSFER.md) uses Blender's original surface query and barycentric APIs to map relative morph displacements and normalized bone weights onto an aligned receiver. The executed example uses conservative collapse meshes, with a four-influence export check.

## Surface-aware clothing weight transfer

[Robust Weight Transfer](ROBUST_WEIGHTS.md) provisions the official native release and uses its original distance/normal matching, component diagnostics and weight inpainting with explicit donor/receiver pairs. The derived hand-shell comparison demonstrates that optional smoothing can worsen posed strain; inspect the measured result rather than automatically selecting the smoothest field.

## Editable helical component authoring

[OmooNodes](OMOO_NODES.md) uses the original O Screw group and native curve sweep to build and refine closed parametric spring geometry. Use the actual node asset source rather than another helical generator.

## Measured planar profiles

[Section-derived planar profiles](PLANAR_PROFILES.md) compose the existing Shapely profile operations with measured DXF sections, Boolean apertures and mounting cutouts, constrained cap triangulation and checked solid export. No separate geometry framework or custom triangulator is needed.

[Hollow CAD sweeps and lofts](BUILD123D_DUCT.md) compose the original build123d corrected-frame annular sweep and hole-aware ruled loft. Both bend variants preserve the bore and pass STEP section and GLB volume checks.

[Noncircular lofts and oriented spatial sweeps](BUILD123D_SPATIAL.md) use original build123d operations on aligned elliptical profiles and a half-helix, with sampled section and orientation checks.
