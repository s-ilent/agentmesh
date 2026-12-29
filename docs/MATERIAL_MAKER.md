# Material Maker — upstream Godot project

**Execution-qualified: upstream wood graph export and parameter refinement.** The pinned Material Maker
snapshot is a Godot 4.8 project (not compatible with older Godot versions).
AgentMesh invokes the original project and its material export CLI, with no
replacement shader or graph implementation.

Provision with `am.py setup acquisition.zip workspace --extra-toolkit material-maker`
or `am.py extend acquisition.zip workspace material-maker`. Then:

```sh
python am.py --workspace workspace material-maker install --fetch
# Offline alternative: install --archive /path/to/Godot_v4.8-stable_linux.x86_64.zip
python am.py --workspace workspace material-maker export material.ptex output --size 1024 --target Blender
python am.py --workspace workspace exec python examples/material_maker_wood.py wood-output
```

The Linux x86-64 install validates the upstream release ZIP SHA-256 and
stores Godot locally in workspace/runtime/4.8-stable. A trusted existing
Godot 4.8 stable executable may be supplied with --godot. Export requires
a functioning Vulkan device and X11 (Xvfb if no DISPLAY); software Vulkan
can be tested with Mesa lavapipe. Do not use Godot's dummy headless renderer.
The source project receives its normal Godot import cache. No global Godot
preferences are required. Use a fresh output directory for every export.

The export command keeps upstream import/export logs and map digests.
Use --expect NAME to require individual files; the Blender profile writes
connected channels only (albedo and normal PNG, roughness/metallic/height/AO
EXR). Keep the original .ptex as editable source. The wood example edits
actual upstream grain parameters and compares decoded albedo and normal pixels;
it does not substitute new geometry or textures. A workflow checks this
operation against the pinned project and Godot build. The [recorded successful run](https://github.com/s-ilent/agentmesh/actions/runs/52449351395) used the pinned source and exact Godot 4.8 stable on Mesa software Vulkan. Both graphs produced four decoded 512×512 maps; mean absolute albedo and normal changes were 18.70 and 52.92 (8-bit RGB). See [receipt](../reports/qualification-material-maker.json). Upstream emits Steam/user-target and shutdown cleanup warnings; export succeeded. The upstream wood graph's metallic map is not physically appropriate for wood; override metalness for a dielectric. This scope does not qualify all graph nodes, export profiles or graphics devices.
