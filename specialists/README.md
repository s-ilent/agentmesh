# Optional modelling specialists

These are the existing Plant Lab and Fitting Lab source kits and the optional architecture/BIM tool, shared through
AgentMesh rather than rebuilt as competing algorithms. Neither is installed
by core setup. Run them with a separate host Python environment. Source
generators remain editable and independently usable; build outputs belong
in the consuming project, not this repository or an archive of past outputs.

## Plant Lab

Plant Lab provides native procedural species, parameter editing, custom
botanical programming, leaf/wood materials, LODs, support-guided growth,
composition and diagnostic previews. It uses TreeGen Studio, SeedThree,
EZ-Tree and VegetationGeneratorThreeJS rather than reimplementing their growth.

```sh
python -m pip install -r specialists/plantlab/requirements.txt
python am.py specialists setup plants ./plant-engines --fetch
export PLANT_ENGINES="$PWD/plant-engines"
python am.py plant list --engine treegen --query Monstera
python am.py plant new treegen Monstera ./monstera.json --seed 42
python am.py plant generate ./monstera.json ./build/monstera
python am.py plant generate ./monstera.json ./build/monstera-lod --lod 1
python am.py plant inspect ./build/monstera
```

For offline provisioning use `--archives /path/to/archives` instead of
`--fetch`. The verified archive names and upstream revisions are in
[sources.json](sources.json). The public TreeGen and SeedThree archives contain extra original source assets (the online downloads total roughly 620 MiB); the smaller supplied snapshots also remain supported and verified. Existing engines are never overwritten. The
CLI accepts the original Plant Lab recipe format. See its
[authoring guide](plantlab/README.md) and
[building skill](plantlab/skills/plant-building/SKILL.md) for direct native APIs,
composition and reference-informed design. Plant output is Y-up; import into
Blender using its glTF importer, inspect textured geometry, and use AgentMesh
for scene-scale placement, material/atlas checks and any necessary finishing.
Use the original runtime material semantics where supported: do not
automatically rebake or collapse transparent foliage.

Overgrowth is optional and its upstream license remains unresolved. Only the
existing adapter is included; bring an authorized copy of the pinned
`plants-main.zip` yourself and follow the Plant Lab installation instructions.
No private architecture textures or reference meshes are bundled. Some stock
SeedThree/EZ-Tree textures are unavailable in the upstream snapshots; their
diagnostic material path is not a verified production PBR replacement.

## Fitting Lab

The reusable geometry solver retains paired anatomical controls, RBF and
offset-field fitting, footwear policies, connected layer transport, morph
control transport, and anatomy-relative welded-edge strain projection.
Fitting Lab owns the garment/anatomical fitting and attribute-transfer workflows,
including corrective shapes and posed clothing refinement. AgentMesh provides
shared mesh, deformation, baking and export primitives; do not create parallel
fitting implementations. See the [Fitting Lab guide](fitting/README.md).

```sh
python -m pip install -r specialists/fitting/requirements.txt
python am.py garment-field source.obj target.obj profile.json field.npz
python am.py garment-fit field.npz donor.obj fitted.obj --policy fitted --bounded
```

Use metres and Y-up, with matched T-poses. Fill the
[profile template](fitting/geometry/profile.template.json) with measured
anatomical landmarks. OBJ fitting is a geometry-only step; it does not export
a rig. For production use the original `BodyField.fit_bounded` API and its
strain guard after the final collision/clearance/layer changes; inspect posed
clearance separately. Import the fitted result into the existing skinned
pipeline and restore validated weights, UVs and material assignments. See
[geometry solver](fitting/geometry/README.md).

Independent upstream source provisioning (not required for the solver):

```sh
python am.py specialists setup fitting ./fitting-upstreams --fetch
```

This installs exact source snapshots of MochiFitter Kai, Robust Weight
Transfer and the original Robust Skin Weights Transfer research
implementation. Source provisioning is separate from native execution. The official matching
Robust Weight Transfer release has an independently qualified native runtime:
`python am.py robust-weights rwt-runtime --fetch`. See the [Fitting Lab guide](fitting/README.md)
for execution scope. MochiFitter and the original research implementation
are source-only here. The reusable fallback array routines and FBX parser
are under `fitting/weights/`; the SciPy cotangent Laplacian fallback is not
the research implementation. Use the existing AgentMesh native deformation
and export APIs for production validation rather than adapting historical
project-specific export scripts.

## Architecture / BIM

Use the [BIM specialist](bim/README.md) for structured space recipes,
shared wall boundaries, explicit door/window openings, separate structural
and finish layers, real IFC validation and editable native Blender output.
Homemaker is a pinned external dependency, not copied into AgentMesh.

## Source and license boundaries

The original specialist source is retained under the repository's license;
external dependencies retain their original licenses in their own extracted
directories. `sources.json` records origins, revisions, exact archive hashes
and normalized relative-path/file hashes. Public sources may be acquired
online or from an existing offline cache. The source installer validates
every file rather than assuming a GitHub branch/archive wrapper name is stable.
No generated models, original avatar bodies, proprietary fonts, garment
meshes, project-specific Unity adapters, historical experiments or private
reference material are distributed. The original fitting kit remains separate
for project-specific experiments; this integration is its general-purpose
subset. Kiln and the unrelated shader snapshot are not required by the fitting
solver and are not duplicated.

See [validation](VALIDATION.md) for scope. Do not treat successful provisioning
as successful Blender/Unity execution of an upstream addon.
