# AgentMesh — remaining scope

The original shortlist is a functionality reference, not a requirement to
ship every third-party repository or addon. Prior capabilities remain in
the source package. See README and detailed guides for tested boundaries.

| Area | Current functionality | Still missing or limited |
|---|---|---|
| Geometry/CAD | Parametric solids, measured rectangular modules, socket fastener primitives, structural extrusions, tongue-and-groove joints, slotted brackets, louvres, profiles, booleans, curves, lofts, sweeps, CadQuery including variable-radius contour fillets, convex roofs, concave orthogonal courtyard roofs, convex sharp-parent recovery, smooth axial profile lofts and four-rail Coons shells, C1 bicubic patch strips | Arbitrary nonorthogonal concave straight skeletons, concave bevel reconstruction and general NURBS surfacing and arbitrary patch networks |
| Organic/softgoods | Cushions, piping, harmonic deformation, native remesh, nearest-surface fitting, named skin weights, pinned native cloth drape, editable creased subdivision cages, branching Skin skeletons, pinned local sculpt displacement, edge-graph connected brushes, host ARAP deformation, nonrigid surface fitting and multi-pose linear-skin rest clearance fitting, scalar pose-dependent corrective shape keys | Automatic garment correspondence, multidimensional activation and runtime driver conversion, sewing, global collision assurance, exact continuous geodesics, dynamic topology sculpting |
| Mesh processing | Repair, QuadriFlow/voxel candidates, sampled error and sharp-feature guards, BVH/curvature, explicit planar-face corner-normal auditing and targeted repair, simultaneous plane-patch alignment, selected multi-width bevel offsets, local stepped blind cavities and rounded lips on convex planar faces, continuous wrapped grooves and ridges on closed prismatic quad belts, existing circular/elliptical strip correction with fixed rails and analytic extrusion normals, automatic sampled chart correspondence, protected planar patch retriangulation, native feature-locked curved reduction, shared-domain seam subdivision and authored cylindrical registration, multi-hypothesis rigid registration, locally initialized complete/partial nonrigid fitting with explicit parts | General curved retopology, global/semantic/symmetric registration, robust self-intersection/overlap certification |
| Collision | Exact prism/orthogonal 3D box decomposition, bounded general-polyhedral convex partition, OBB/hull, placement/clearance | exact-arithmetic collision certification |
| Procedural nodes | Typed nested groups, arrays, radial/face patterns, wire lattices, chart-conforming closed relief tiles, explicit linked mesh placement with GLB reuse | General surface tessellation/deformation across UV seams, broader reusable generators, automated scene deduplication and full graph roundtrip coverage |
| Materials | Metric recipes, mask layers, authored graphics, shared PBR trims, world/part metric planar UVs, deterministic periodic PBR tile generation, geometric edge/curvature/height masks | Broader graph libraries, arbitrary trim shapes, mip validation |
| UV/bake/export | Qualified unique atlases, density/detail protection, direct shared trim export | Curved/CAD fixtures passed clean-checkout structural bake checks; upholstery and diverse runtime qualification remain limited |
| Reference review | Indexed module reconciliation with holdouts, planar calibration, metric multi-view PnP, bounded focal fit, triangulation, fixed-camera landmark comparison, calibrated Blender review, named geometry silhouette masks, per-view diagnostics, local and bounded multi-hypothesis photo matching, paired detail crops, locked-camera iteration comparisons | Deferred: automatic photo-pose estimation, real-photo camera-fitting qualification, distortion estimation, automatic feature matching and bundle adjustment |
| Delivery | Organized source archive, unified CLI, compact evidence, setup requirements, dependency doctor, general regression runner | Full historical and renderer/interoperability qualification, external backend acquisition |

## Current priorities

Expand direct upstream toolkit access and qualify real modelling and material operations; avoid new bespoke geometry algorithms. Use existing APIs on actual assets; fix
reproducible integration failures, improve selection/diagnostics, and qualify
runtime outputs. The missing capabilities in the ledger are not an active
implementation backlog. Start with [AGENT QUICKSTART](../AGENT_QUICKSTART.md).

## Deferred TODO

Automatic photo-pose estimation and further camera-matching work are
not active priorities. See [TODO.md](TODO.md). Use the Tsumiki office
reference to guide refinement of existing models (form, manufactured
construction, surface shading, materials and runtime fidelity), not
initial sampling. Use ordinary review views unless stricter calibration
has a specific practical benefit.

A working candidate generator is not universal production approval.

Packed geometric AO is supported for opaque matched donor/receiver pairs and the existing manifest atlas pipeline; see [Packed AO](PACKED_AO.md). Post-bake AO chart reuse remains unsupported. Independent-agent qualification is unchanged.

## Direct upstream access

`agentmesh.toolkits` exposes the pinned upstream modules and supported addon operators; see [TOOLKITS.md](TOOLKITS.md). UV Toolkit is provisioned by default. Its seam marking, island extraction, texel density, affine transform and overlap operations have headless fixture evidence; the MaxRects packer fails the oversized-chart negative control and is not promoted. Existing Blender and external UV engines are unchanged.

## Retopology and layered materials

The pinned CurioMesh GitHub addon (1.0.1) exposes its original 104-command agent API through the existing toolkit loader. A triangulated 3,968-face source produced a separate closed 256-quad receiver, with 3.05% upstream camera change. Ucupaint 3.0.2 supports headless PBR image-layer creation with a mask and five baked targets. The new fixture uses the current bake-target API with an explicit viewport context; all five 128-square maps are saved and packed. See [RETOPO_MATERIAL.md](RETOPO_MATERIAL.md). The optional native CPU core and guarded Source Relax are [qualified](CURIOMESH_TURBO.md); remaining advanced agent operations are not. A separate [organic workflow](CURIOMESH_ORGANIC.md) qualifies normal-only baking and runtime GLB export with uvunwrap replacing rejected automatic bake UVs. Material Maker now executes the upstream Godot project with a verified 4.8 runtime; wood material graph refinement and four-map export passed. See [MATERIAL_MAKER.md](MATERIAL_MAKER.md).

## LKS Baker CPU processing

The pinned upstream registry exposes 39 methods. Eight CPU map methods, direct height HBAO and image filters were executed on a two-chart fixture. A 49-touching-label filter control failed; full addon registration, GPU and runtime export are not qualified. See [LKS_BAKER.md](LKS_BAKER.md).

## Approximate convex collision

Bundled CoACD 1.0.11 from Simple Collider is execution-tested through a direct host CLI: 2 hulls for an extruded L profile and 10 for a 1,536-triangle torus. The bridge validates convexity, closed topology and budgets, and retains raw output and logs. See [COACD.md](COACD.md). Approximate candidate only; no certified exact volume partition or runtime physics approval.

## Parametric constraint solving

The original SolveSpace 3.2 host wheel bundled with CAD Sketcher is now usable without the Blender 5.0 addon. Fully constrained rectangle/circular-hole sketches, width variants, inconsistent and underconstrained controls, and profile extrusion passed. See [SOLVESPACE.md](SOLVESPACE.md). Native binding can abort on invalid entities; use isolated host workers. Only CPython 3.13 Linux x86-64 qualified.

## Specialist CAD surfacing

build123d: clean-environment provisioning, C1-constrained crown refinement,
valid BRep solids, STEP and GLB export with actual Material Maker albedo,
normal and roughness maps passed. See [BUILD123D.md](BUILD123D.md). The selected specialist workspace omits the full core. See [setup](SETUP.md) for current source collection requirements.

## Direct UV parameterization and shared packing

The pinned xatlas Python binding and its exact submodules build in an isolated host environment. Two actual CAD meshes were unwrapped and repacked into one 1024-square page with chart correspondence, 4,146 triangles, 12 charts and zero overlaps, degeneracy or out-of-bounds triangles. Pre-bake geometry-only candidates; no texture reprojection or preservation of existing attributes is claimed. See [XATLAS_PYTHON.md](XATLAS_PYTHON.md).

## Official runtime file validation

Khronos glTF Validator is execution-qualified from its pinned source for self-contained GLB inputs. Both actual CAD exports passed with zero errors and three generated-tangent-space warnings each. A corrupted POSITION accessor was rejected. See [GLTF_VALIDATOR.md](GLTF_VALIDATOR.md); specification validation does not replace renderer, UV, bake or engine checks.

## Curved procedural component tessellation

Tissue's original PATCH mode runs with Blender 4.5.17 LTS from a selected pinned-source workspace. A 40-cell curved aperture screen was generated and refined through the original refresh operator, preserving its carrier and 40 closed motif components. The editable blend, GLB exports and actual render passed the documented scope. See [TISSUE.md](TISSUE.md).

## Reusable procedural shader source

NodeToPython 4.3.0 exports nested shader groups as executable Python from Blender 4.5.17. The actual Tissue screen received a procedural metallic finish, which was reconstructed in an independent process with identical rendered pixels, then refined through its roughness input without changing geometry. See [NODETOPYTHON.md](NODETOPYTHON.md). Compositor export and game-engine material baking are outside this qualification. A separate [Geometry Nodes assembly workflow](NODETOPYTHON.md#editable-geometry-assembly-recipes) reconstructs a nested component rail graph in a fresh Blender process, preserves the source mesh, modifies count and pitch, and verifies the evaluated GLB after reimport. Simulation zones and arbitrary graph coverage remain unqualified.

## Non-destructive curved surface deformation

Tissue's original surface lattice operator creates an editable 9 × 7 × 8 control cage and Blender lattice modifier. The existing 40-motif screen was flattened in a working copy and then reshaped onto a compound-curved quad grid; 1,280 vertices, 1,280 quads, original rest positions and material indices were retained. Corrected GLB export explicitly evaluates the lattice; reimport confirms the evaluated 147.25 mm span, replacing the earlier undeformed export. See [TISSUE.md](TISSUE.md). The tested donor has no UVs; strain, clearance and texture distortion are not certified.

## Direct solid sectioning and capped cutting

The isolated acquired trimesh runtime uses original section_multiplane and
slice_plane APIs with constrained Triangle caps. Both CAD crown variants
passed six DXF profile roundtrips and four watertight GLB half-solid exports
in total, with volume conservation and source preservation. Geometry-only
candidates; attributes must be regenerated. See [TRIMESH.md](TRIMESH.md).

## Compression-aligned secondary UVs

The independently installed uvunwrap Rust wheel adds lightmap UV1 to existing textured static geometry. Two CAD receivers share a 1024-square page (16 charts, 73.60% occupancy, zero overlap, degenerate or outside triangles, zero positive-area cross-chart 4x4 blocks). UV0, geometry, normals, material slots and image pixels remained unchanged in Blender; actual GLB UV1 correspondence and tangent presence were verified. See [UVUNWRAP.md](UVUNWRAP.md). Actual lightmap and compressed mip validation remain outside scope.

## Low-seam texture layout authoring

The original acquired AutoUV package runs in an isolated Python environment. On a curved CAD receiver, chart merging and ARAP reduced charts from 11 to 10 and upstream area distortion by approximately 73%, while true occupancy decreased from 35.72% to 28.78%. Both GLB outputs passed overlap, degeneration and bounds checks. Geometry-only candidates; see [AUTOUV.md](AUTOUV.md).

## Organic retopology with audited normal-map export

CurioMesh's original Auto and Apply operations on Spot produced 850 closed quads from 5,856 triangles. A separate 1,700-triangle runtime receiver uses uvunwrap and CurioMesh's original bake implementation. Actual GLB UV audit passed with zero overlap, degeneration and outside triangles, explicit tangents and an embedded 512-square normal map. The original CurioMesh automatic UV result was rejected. See [CURIOMESH_ORGANIC.md](CURIOMESH_ORGANIC.md). No animation or complete material-transfer qualification.

## Native organic retopology and scoped refinement

The exact matching official CurioMesh native library executes CPU kernels from the existing addon. On Spot, native Auto took 2.93 s against 10.82 s for Python, with different output quad counts (950 vs 850). A guarded 78-face Source Relax operation improved loop quality without introducing bad faces; undo and redo reproduced exact geometry. See [CURIOMESH_TURBO.md](CURIOMESH_TURBO.md). GPU and animation remain unqualified.

## Editable multiresolution detail reconstruction

Blender's original Multires, Shrinkwrap and Reshape operators reconstruct donor detail on the existing organic quad cage. Two levels produced 13,600 closed quads, reduced sampled donor-to-candidate RMS error from 1.358 to 0.248 mm, and preserved original donor and cage geometry. The saved blend reopens with editable levels; evaluated high-level GLB bounds and triangle count were verified. See [MULTIRES.md](MULTIRES.md). Nearest-point projection and donor faceting limit visual quality.

## Skin and expression preserving subdivision

Native Blender subdivision and rest-surface Data Transfer refined the 14-part RobotExpressive character from 7,214 to 18,904 vertices. All three authored expression targets matched subdivided original positions to floating-point precision. Three sampled clips had verified pose variation; maximum world-space RMS difference was 0.057% of resting character span. Actual GLB retained 14 animation names, skin, up to seven normalized influences and three named morphs. See [SKINNED_REFINEMENT.md](SKINNED_REFINEMENT.md); arbitrary retopology, textured meshes, morphs on the same deforming mesh and Unity import are outside this qualification.

## Different-topology morph and weight transfer

Original Blender BVH and barycentric APIs transfer relative displacements and normalized skin weights to independently collapsed RobotExpressive head and hands (1,354 to 1,150 faces). Neutral receiver and donor data remain unchanged. Fourteen sampled expression/pose states passed local surface distance gates; the actual GLB has normalized four-influence skinning, three named morphs and 14 animation names. See [TOPOLOGY_TRANSFER.md](TOPOLOGY_TRANSFER.md). Separate skin and morph parts, no UVs, no Unity or animated reimport certification.

## Surface-aware weight inpainting

The official Robust Weight Transfer native release is independently provisioned. On a variable-clearance shell derived from the authored RobotExpressive hand, native matching accepted 747 of 818 vertices and filled 71 rejected vertices. Anchor-only inpainting reduced worst sampled edge strain from 69.60% to 39.79%; ten smoothing steps worsened p95 strain relative to nearest transfer. All three variants exported and reimported normalized four-influence skinning. See [ROBUST_WEIGHTS.md](ROBUST_WEIGHTS.md). This is a derived shell example, not independent garment or collision qualification.

## Parametric helical components

The original OmooNodes O Screw repeat-zone group produces a helical path, swept with native Blender curve geometry. Two spring configurations passed closed topology, volume and dimension checks, with the refined 6,172-triangle GLB independently reimported. The original seed is unchanged; see [OMOO_NODES.md](OMOO_NODES.md). Geometric authoring only, not mechanical engineering or bake qualification.

## Section-derived planar flange construction

Shapely's original offset, union, difference and constrained Delaunay operations construct round and slotted mounting variants from an existing measured CAD section. Both retained five openings, passed unchanged 1 mm minimum-web requirements and produced closed positive-volume solids; DXF roundtrip and actual GLB resection checks passed. See [PLANAR_PROFILES.md](PLANAR_PROFILES.md). No engineering, exact analytic curve or bake qualification.

## Hollow swept CAD components

The original build123d annular sweep and hole-aware ruled loft produced two single-solid hollow elbow variants (24 and 32 mm bend radii), with four analytic cross-section checks repeated after STEP reimport. Independent GLB topology and volume checks passed; tessellation volume error was below 0.084%. See [BUILD123D_DUCT.md](BUILD123D_DUCT.md). Planar tangent paths and linear conical transition only, not arbitrary smooth lofts or engineering qualification.

## Smooth multisection CAD lofts and oriented spatial sweeps

Original build123d non-ruled loft through five elliptical stations and Frenet sweep of a 6 × 3 mm ellipse along a half-helix produced valid three-face solids. Sampled station dimensions, finite-difference section slopes, radial orientation and STEP roundtrip passed. Actual GLB meshes were closed, with volume error below 0.58%. See [BUILD123D_SPATIAL.md](BUILD123D_SPATIAL.md). No formal G1/G2, arbitrary guide-rail or game receiver qualification.
