# Transfer rig weights and relative shapes to a different mesh topology

The [Fitting Lab Blender attribute transfer module](../specialists/fitting/weights/attribute_transfer_blender.py)
uses Blender's original BVH nearest-point query and mathutils barycentric
transform to construct a shared source-triangle correspondence. It transfers
signed shape-key displacements, not absolute shape positions, and
interpolates dense normalized deform weights. The receiver keeps its own
neutral geometry, face indices, UV layers and material assignments. This
is not a new remesher or an automatic semantic correspondence solver.

Work on independent mesh copies, with the rig in REST, donor relative
shape values zero, and parts aligned in world rest space. Use explicit
source/receiver pairs rather than mapping an entire character or garment
to whatever geometry is closest. The receiver must have no existing
shape keys or modifiers. The donor supports unmasked Basis-relative keys
and at most one armature modifier. Keep the receiver's intended parenting
and coordinate frame; the transfer converts displacement vectors between
the two frames. Do not transfer pose-space positions as rest-space deltas.

```python
from specialists.fitting.weights.attribute_transfer_blender import transfer
# receiver_copy is a separate, aligned mesh with appropriate rig parenting.
# distance is in scene world units; set it to the actual part tolerance.
report = transfer(donor, receiver_copy, max_distance=0.005,
                  max_influences=4)
```

The original source data is not modified. The function mutates the
receiver, so discard the working copy if validation fails. It replaces
deform groups and keeps unrelated groups, and attaches the original
armature. A positive distance limit rejects remote correspondences.
Optional influence limiting discards the smallest weights and
renormalizes the remainder; inspect reported discarded weight before
accepting the result. Use no cap for an unrestricted authoring mesh.
Nearest-point interpolation cannot distinguish neighboring fingers,
lips, cloth layers or coincident surfaces by semantics. Separate parts
or use a trusted correspondence where necessary. Drivers, shape-key
animation, relative-key chains and masks are not transferred.

## Executable workflow

```sh
blender -b --factory-startup --python-exit-code 1 \
  -P examples/transfer_rigged_topology.py -- character.glb transfer-output
```

The example expects the RobotExpressive Head and Hand.R/Hand.L parts.
It uses Blender's Collapse Decimate on independent copies (ratio 0.85),
then transfers the original rig data. To adapt it to a loaded blend
containing one explicitly paired donor and receiver, use
`scene.blend transfer-output --source DONOR --receiver RECEIVER` after
the script separator; this input mode has not been execution-qualified.
The validation example assumes an authored NLA rig and exports the
character with at most four influences on its transferred parts by
default. Use the module directly for other situations.

## Verified execution

[Run 52495987010](https://github.com/s-ilent/agentmesh/actions/runs/52495987010)
used the same CC0 RobotExpressive character by Tomás Laulhé / Don McCurdy
as the [subdivision workflow](SKINNED_REFINEMENT.md), but with genuinely
different connectivity and fewer vertices. The more aggressive 0.65
collapse was rejected by the maximum correspondence distance gate; the
0.85 setting passed without relaxing the gate.

| Part | Source vertices | Receiver vertices | Source faces | Receiver faces |
|---|---:|---:|---:|---:|
| Head | 1,742 | 1,620 | 810 | 688 |
| Right hand | 554 | 513 | 272 | 231 |
| Left hand | 554 | 513 | 272 | 231 |

All three facial morphs had nonzero transferred displacements. Both
hands retained normalized weights with at most four influences.
The maximum individual discarded weight was 4.13%; mean discarded
weight was at most 0.031%. The receiver neutral positions and topology
were unchanged by attribute transfer, and the source geometry, groups
and morph coordinates remained unchanged.

The original and transferred surfaces were sampled at rest, each
expression, mixed expressions, and two frames plus mixed expressions
of Dance, WalkJump and Walking. Each pose pair had varying bone matrices.
Across the 14 states, worst per-part bidirectional sampled RMS distance
was 0.195% of that part's resting largest dimension; worst 95th-percentile
distance was 0.228%, and the largest individual sampled distance was
2.843%. These include collapse error and transfer error; they do not
establish exact deformation preservation.

Actual GLB weight accessors passed normalization and four-influence
checks, and the exported file contains all 14 animation names and three
named morph targets. Blender reimport recovered the morph names. The
source has no UVs, and head morphs and hand skinning occur on different
parts. Textured or jointly skinned/morphed faces, arbitrary independently
modelled targets, full animated reimport, visual fidelity, Unity and
VRChat runtime limits remain unqualified. See the
[receipt](../reports/qualification-topology-transfer.json).
