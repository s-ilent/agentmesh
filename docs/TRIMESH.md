# Direct specialist trimesh workflows

The core host dependency remains at its existing pinned release. For direct
access to the newer acquired trimesh source, use an isolated workspace runtime.
This avoids silently changing core AgentMesh compatibility.

```sh
python am.py sources collect acquisition.zip trimesh --profile selected --fetch
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit trimesh
python am.py --workspace workspace trimesh install --fetch
python am.py --workspace workspace trimesh exec examples/trimesh_sections.py asset.glb section-output
```

Use `extend` instead of re-provisioning an existing workspace. Offline install
accepts `--wheelhouse DIR` with all build and runtime wheels. The original
trimesh `section_multiplane` recovers cross-section paths, and the original
`slice_plane(cap=True, engine="triangle")` cuts closed solids and caps both halves.
This workflow exports DXFs in millimetres with a metres-to-world transform
for each section, and geometry-only GLB candidates. Supply a plane normal
in glTF world axes; heights and cut positions are fractions of projected
bounds. The candidate explicitly discards UV/material data, welds geometry
and rejects non-volume input. It is not a finished runtime mesh editor.
Recreate affected UVs and bake maps after geometry changes. Verification checks
closed volume, orientation, cap half-space, volume conservation and reimport.
Execution qualification pending.
