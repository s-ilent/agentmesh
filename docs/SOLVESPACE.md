# SolveSpace — constrained sketch construction

The original CAD Sketcher source acquisition contains the upstream SolveSpace
3.2 Python binding (slvs). AgentMesh loads that native solver directly in
host Python. This does not require Blender or its CAD Sketcher addon, whose
pinned manifest requires Blender 5.0.

## Prepare

Use the existing source setup, or extend a provisioned workspace without
rebuilding its other dependencies:

```sh
python am.py setup acquisition.zip ./workspace --extra-toolkit CAD_Sketcher
python am.py --workspace ./workspace doctor --require solvespace
# Alternatively, add the source to an existing workspace:
python am.py extend acquisition.zip ./workspace CAD_Sketcher
```

The loader supports the actual tested CPython 3.13 Linux x86-64 manylinux
wheel. It checks the exact wheel SHA-256 before extraction into a private
temporary directory, then imports the original slvs package. It does not
install globally, modify the upstream files, or require pip during use.
Other wheels in the original archive remain unqualified. The source
archive and binary are not redistributed in this repository.

## Use the upstream API

Run a sketch worker in a fresh host process:

```sh
python am.py --workspace ./workspace exec python my_sketch.py
```

```python
import os, sys
sys.path.insert(0, os.environ["AGENTMESH_SRC"])
from agentmesh.solvespace import sketch

with sketch() as s:
    wp = s.add_base_2d(1)
    a = s.add_point_2d(1, 0, 0, wp)
    b = s.add_point_2d(2, 95, 2, wp)
    line = s.add_line_2d(2, a, b, wp)
    s.horizontal(2, line, wp)
    s.distance(2, a, b, 120, wp)
    result, failed = s.solve_sketch(2, True)
    if result["result"] != s.ResultFlag.OKAY or result["dof"] != 0:
        raise ValueError((result, failed))
    xy = [s.get_param_value(p) for p in b["param"][:2]]
```

The solver uses consistent user-selected units; the example uses mm.
Group 1 fixes the workplane and anchor; group 2 contains the solved entities.
The result is a tuple (result dictionary, failed constraint handles), not
just the dictionary suggested by the bundled type stub. Check the result
flag and remaining degrees of freedom, then independently check the actual
dimensions. Treat underconstrained or inconsistent results as candidates
or errors according to the modelling task. Handles are invalid after the
sketch is cleared. The context manager clears the module-global state on
entry and exit and rejects nested managed sketches. Direct load() exposes
the same upstream module; callers must manage its state themselves.

**Important:** this native binding is not a sandbox. An invalid entity
combination can abort the process rather than raise an exception. For
example, add_circle requires a 3D normal even for a planar sketch; passing
a 2D normal triggered an abort in the probe. Use isolated subprocesses
with explicit input validation and check exit status before consuming
outputs. Do not run simultaneous unmanaged solver calls or trust
arbitrary user-supplied handles.

## Compose with existing modelling tools

The executed plate fixture is a fully constrained rectangle with a
centred 20 mm circular aperture. It uses horizontal, vertical, distance,
midpoint and diameter constraints. For the circle, construct its fixed
normal using add_normal_3d(1, 1, 0, 0, 0). Rebuild the constraint system
with the new width to generate a parameter variant. Read the solved corner,
centre and radius parameters, convert millimetres to metres, and pass
the closed outer and tessellated hole outlines to agentmesh.profiles.polygon
and extrude. Use mesh_file to import the resulting mesh JSON into a manifest.
The underlying sketch is not an exact B-rep; the extruded circle is
polygonal. CadQuery remains available for exact CAD solids.

```sh
python am.py --workspace ./workspace exec python tests/test_solvespace_host.py ./slvs-test
```

Both 120 x 80 and 180 x 80 mm, 5 mm thick plate variants solved with zero
remaining degrees of freedom and maximum residual below 1e-8 mm. Both
produced watertight 400-triangle solids with an open aperture. The hole
centres were (60,40) and (90,40) mm. Underconstrained and inconsistent
line controls reported the expected degrees of freedom and failure
handles. See [qualification](../reports/qualification-solvespace.json).
Only this direct constraint and existing extrusion workflow is qualified;
no claim of complete upstream constraint coverage, CAD Sketcher Blender
registration or editable CAD export is made.
