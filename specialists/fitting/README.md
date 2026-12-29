# Fitting Lab

Fitting Lab is the owner of AgentMesh's specialized anatomical fitting,
garment and layered-surface transport, skin weight and morph transfer,
corrective blendshape authoring and pose-dependent clothing refinement.
Use shared AgentMesh modelling, deformation and validation tools as needed.
Do not maintain a competing general AgentMesh fitting implementation.

| Operation | Canonical implementation / guide |
|---|---|
| Anatomical field and bounded garment geometry | [geometry solver](geometry/README.md) |
| Surface-aware native weight inpainting | [weights adapter](weights/robust_weights_blender.py), [runtime and example](../../docs/ROBUST_WEIGHTS.md) |
| Relative shapes and skin weights across different topology | [attribute transfer](weights/attribute_transfer_blender.py), [example](../../docs/TOPOLOGY_TRANSFER.md) |
| Rigged subdivision | [skinned refinement](../../docs/SKINNED_REFINEMENT.md) |
| Pose-dependent correctives | [existing shared corrective tools](../../docs/CORRECTIVE_SHAPES.md) |

Run `python am.py specialists setup fitting ./fitting-upstreams --fetch`
for the pinned original source snapshots, or use an offline archive cache.
For the independently verified official Robust Weight Transfer native
release use `python am.py robust-weights rwt-runtime --fetch`; source
acquisition alone does not install that binary. No third-party code or
private avatar data is copied into the Fitting Lab source.

The canonical Blender imports are
`specialists.fitting.weights.robust_weights_blender` and
`specialists.fitting.weights.attribute_transfer_blender`. AgentMesh's older
module paths forward to these implementations, not copies. Existing command
names and example paths remain supported. Historical receipts retain their
original commit identifiers. See the individual guides for qualified scope;
the glove-shell example does not establish real garment collision clearance.
