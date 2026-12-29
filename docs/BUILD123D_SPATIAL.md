# Smooth multisection lofts and oriented spatial sweeps

Use the original build123d loft and sweep operations to generate noncircular
components. This example makes two separate solid donors, using five aligned
elliptical stations for a smooth loft and an elliptical profile on a
three-dimensional helical path for a Frenet-oriented sweep. It does not
implement a new CAD kernel or surface solver.

```sh
python am.py sources collect acquisition.zip build123d --profile selected --fetch
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit build123d
python am.py --workspace workspace build123d install --fetch
python am.py --workspace workspace build123d exec examples/build123d_spatial.py spatial-output
python -m pip install -r config/requirements-host.txt networkx==3.6.1
python examples/audit_build123d_spatial.py spatial-output
```

Reuse an existing provisioned build123d runtime if present. CAD units are
millimetres; the independent GLB audit uses metres. Run with `--help` for
the outlet width and helix pitch controls. Only the default configuration
was qualified. Retain the script and exact STEP solids as editable source
rather than treating tessellated triangles as CAD.

## Direct native operations

```python
from build123d import Edge, Ellipse, Plane, Vector, SweepFrame, loft, sweep
stations = [(0,8,5), (12,8.5,5.5), (24,10,6), (36,10.75,6.5), (48,11,7)]
body = loft([Plane.XY.offset(z)*Ellipse(rx,ry) for z,rx,ry in stations],
            ruled=False)

path = Edge.make_helix(pitch=40, height=20, radius=25)
p = path.position_at(0)
radial = Vector(p.X,p.Y,0).normalized()
profile = Plane(origin=p,x_dir=radial,z_dir=path.tangent_at(0))*Ellipse(3,1.5)
rail = sweep(profile,path,frame=SweepFrame.FRENET)
```

A non-ruled loft interpolates between sections; aligned ellipse seams avoid
ambiguous correspondence. For profiles with corners, twists, holes or
changing topology, check correspondence and the actual intermediate surfaces.
The Frenet frame follows local curvature and tangent. It keeps the major
ellipse axis radial on this helix; it may twist unexpectedly on arbitrary
paths or become problematic near zero curvature. The upstream corrected
frame reduces twist, the fixed frame retains orientation, and the original
API also offers normal, binormal, support and guide controls. Those
alternative modes were not compared or qualified here.

## Verified execution

[Run 52580400755](https://github.com/s-ilent/agentmesh/actions/runs/52580400755)
provisioned the original pinned build123d source in a fresh specialist-only
workspace. Both results are single valid solids with three BRep faces.
The smooth loft changes section dimensions from 16 × 10 mm to 22 × 14 mm
over 48 mm. All three interior sections match the specified elliptical
areas and dimensions within the script tolerances. Finite-difference
width/height slope discrepancies across each station (0.05 mm step) are
below 0.000639 mm/mm. This is a sampled check, not formal certification
of tangent or curvature continuity.

The half-helix has a 25 mm radius, 40 mm pitch, 20 mm rise and a constant
6 × 3 mm elliptical section. Five normal-plane samples were measured in
the radial frame; dimensions agree with the target within 0.000001 mm
and area agrees within 0.002 relative error. Volume agrees with path
length times section area to within 0.001 relative error. STEP reimports
passed the same section checks and preserve BRep volume.

| Measure | Smooth loft | Spatial sweep |
|---|---:|---:|
| CAD volume | 8,832.198 mm³ | 1,145.765 mm³ |
| Tessellated triangles | 5,694 | 28,488 |
| Tessellation volume error | 0.385% | 0.578% |
| Closed single-component GLB | Pass | Pass |

The independent host audit welds coincident exported vertices for topology
checking and verifies positive volume, bounds and nondegenerate triangles.
These are dense geometry-only donors, not optimized or visually approved
runtime receivers. No UV, normal bake, general arbitrary profile,
guide-rail, inflection handling, or mechanical qualification is claimed.

See [qualification receipt](../reports/qualification-build123d-spatial.json).
