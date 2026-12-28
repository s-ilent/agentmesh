# Toolkit qualification

Use generic fixtures to establish backend execution and compatibility, real assets separately to establish usefulness. An import test is not a complete bake or production acceptance.

```sh
python am.py doctor --blender /path/to/blender
python am.py qualify ./qualification --blender /path/to/blender --bake
```

Optional native tests require provisioned backends. This selected suite does not exercise every historical specialist test. Retained generic evidence is indexed in reports/history.json; generate fresh reports for current runs.

Record exact versions, preparation commands, actual headless operations, geometry and UV diagnostics, measured projection coverage, embedded material maps, export attributes and matched runtime appearance. Preserve original inputs and thresholds.

## 0.46.0 standalone packed AO qualification

Four independent builds of the generic panel fixture compare the unchanged
no-AO path, isolated groups, a separately moving dial, and a fully rigid
assembly. The full runtime GLB attribute/index arrays and existing PBR
channels agree; AO projection loses or gains no samples. The moving dial's
AO is pixel-identical to its isolated control. Direct paired baking checks
scene-state restoration and packed generated-image persistence after reopening.
See [reproduction commands](PACKED_AO.md) and [receipt](../reports/qualification-0.46.0.json).
These are toolkit tests, not independent-agent or engine qualification.
