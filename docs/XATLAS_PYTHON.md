# xatlas Python — direct native UV toolkit

This adds the pinned upstream Python API, not a replacement for the existing
xatlas CLI or Blender unwrap workflow. The snapshot omits its Git submodule
contents; install fetches the two exact locked commits and builds the original
binding in an isolated Python environment. No source pins are rewritten.

```sh
python am.py sources collect acquisition.zip xatlas-python --profile selected --fetch
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit xatlas-python
python am.py --workspace workspace xatlas install --fetch
python am.py --workspace workspace xatlas exec examples/xatlas_shared_atlas.py output part-a.obj part-b.obj
```

For an existing workspace, use `am.py extend acquisition.zip workspace xatlas-python`.
Offline install accepts `--wheelhouse DIR --local-git extern/xatlas=REPO
--local-git extern/pybind11=REPO`; local repositories must contain the exact
locked commits and the wheelhouse must contain build and runtime requirements.
A C++17 compiler and CMake/Ninja toolchain are needed.

Use `Atlas.add_mesh` to create charts and `Atlas.add_uv_mesh` to pack existing
charts, without recalculating their parameterization. The example uses the
original mapping arrays to retain triangle corner correspondence and exports
new geometry-only OBJ plus exact NPZ mapping data and a chart image. These are
pre-bake UV candidates; do not replace a textured receiver with them without
rebaking the affected maps. The actual atlas dimensions may differ from the
requested approximate resolution. Use pixel-space aspect when comparing shape.
The example checks overlapping triangles across the entire shared atlas,
degeneracy, bounds, face mapping and per-triangle shape after repacking.
Small metre-unit CAD triangles were ignored by xatlas at native scale. Use
`--unwrap-scale 1000` to unwrap in millimetre-equivalent units without altering
the exported mesh coordinates. Unassigned vertices are rejected, not silently
removed. Execution qualification pending.
