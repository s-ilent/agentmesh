# Toolkit qualification

Use generic fixtures to establish backend execution and compatibility, real assets separately to establish usefulness. An import test is not a complete bake or production acceptance.

```sh
python am.py doctor --blender /path/to/blender
python am.py qualify ./qualification --blender /path/to/blender --bake
```

Optional native tests require provisioned backends. This selected suite does not exercise every historical specialist test. Retained generic evidence is indexed in reports/history.json; generate fresh reports for current runs.

Record exact versions, preparation commands, actual headless operations, geometry and UV diagnostics, measured projection coverage, embedded material maps, export attributes and matched runtime appearance. Preserve original inputs and thresholds.
