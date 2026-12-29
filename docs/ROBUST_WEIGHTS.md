# Surface-aware weight inpainting

This is a [Fitting Lab](../specialists/fitting/README.md) workflow. Use the original [Robust Weight Transfer](https://github.com/sentfromspacevr/robust-weight-transfer)
native library for aligned clothing and body parts when blindly copying
nearest-surface weights is unsuitable. Its matching rejects distance and
normal mismatches; the native inpainting fills rejected regions using the
receiver's surface connectivity. Optional native smoothing can refine
the transitions. This implements the existing upstream tool, not a
replacement solver. The underlying research is Abdrashitov, Raichstat,
Monsen and Hill, [Robust Skin Weights Transfer via Weight Inpainting](https://doi.org/10.1145/3610543.3626180),
SIGGRAPH Asia 2023.

```sh
python am.py robust-weights rwt-runtime --fetch
blender -b --factory-startup --python-exit-code 1 \
  -P examples/robust_weight_shell.py -- rwt-runtime robot.glb rwt-output --smooth-steps 0
```

Offline, supply `--archive /path/to/robust-weight-transfer-v1.2.0.zip`.
The installer verifies the exact official release's length and SHA-256.
The tag identifies upstream commit 682ca2f09466b95370e70197322666f768e13887.
The upstream GPL-licensed release stays in a separate runtime directory;
no upstream binary or example model is included in AgentMesh source.
The native API loads inside Blender using its NumPy and ctypes; Linux
x86-64 Blender 4.5.17 is execution-qualified. Other platforms are not.

## Existing clothing

Use explicit aligned donor and receiver parts in world rest space, not an
arbitrary nearest object. Work on a separate receiver with no armature
modifier, and put the original armature in REST. The receiver surface
should be connected where weights must propagate; weld intentional
seams on a working copy only. Set physical correspondence tolerances
for the specific garment, not the entire avatar's bounding box.

```python
from specialists.fitting.weights.robust_weights_blender import load, solve, apply
api = load("/path/to/rwt-runtime")
names, weights, diagnostics = solve(
    api, body_part, garment_copy, rig,
    distance=0.005, angle=45, smooth_steps=0, max_influences=4)
# Inspect diagnostics["matched"], ["labels"], ["anchor_error"],
# and ["discarded"] before accepting.
apply(garment_copy, rig, names, weights)
```

The distance above is only illustrative (5 mm in a metre-unit scene).
An optional per-receiver-vertex Boolean `reject_mask` forces marked
regions to be inpainted instead of copying nearest weights. The wrapper
rejects components with no trusted anchors using upstream diagnostics.
It preserves neutral positions and topology, replaces deform groups
only, and attaches the original armature. It does not copy morphs or
guarantee correct clothing-specific bones or protected dynamics groups
that share deform bone names. Do not use the solver on a garment
without checking which bones it should follow. Influence limiting is
explicit and discarded weight is reported; inspect it and choose the
actual target's influence budget. Smoother weights do not necessarily
mean better deformation.

## Verified execution

[Run 52499397896](https://github.com/s-ilent/agentmesh/actions/runs/52499397896)
used the pinned CC0 RobotExpressive hand by Tomás Laulhé / Don McCurdy.
The example welded and subdivided a separate copy and offset it by a
varying clearance, generating an 818-vertex, 1,632-triangle glove-like
shell from the 554-vertex authored hand. It is a derived demonstration,
not a separately authored garment. The native matcher accepted 747
vertices and rejected 71; the original native inpainting recovered all
71 with zero pre-smoothing anchor error. One connected component was
diagnosed. A 1.4%-of-part-span distance limit and 80-degree normal
threshold were used for this mechanical test part, not prescribed
for human anatomy.

The comparison uses the same four-influence limit for all candidates.
Edge weight deltas are L2 differences between neighboring bone-weight
vectors on edges incident to rejected vertices. Strain is the absolute
fractional edge-length change from rest in six actual authored pose
samples (Dance, Punch, Wave). Worst values over these sampled states:

| Method | Edge-weight delta p95 | Edge strain p95 | Maximum edge strain |
|---|---:|---:|---:|
| Nearest | 0.527 | 25.84% | 69.60% |
| Inpaint, no smoothing | 0.428 | 24.54% | 39.79% |
| Inpaint, 3 smoothing steps | 0.370 | 25.94% | 49.80% |
| Inpaint, 10 smoothing steps | 0.345 | 27.64% | 65.65% |

Choose the **unsmoothed inpaint** for this example, not the smoothest
weight field. It reduces the worst sampled strain, while ten steps
actually worsen the 95th-percentile strain relative to nearest transfer.
The recommended example discards up to 12.95% of a vertex's weight
during four-influence limiting; a wider influence budget may be
appropriate for editing. This is not a production garment quality gate.

Each candidate exported and reimported a live skinned GLB with four
influences, actual weight sums within 1.2e-7 of one, and fourteen named
animation clips. Source geometry and weights and receiver rest positions
were unchanged. The blend retains the nearest-transfer comparison,
inpainted shell, original rig and donor. The matched mask is stored as
a point attribute. No visual review, animated reimport fidelity,
collision-free clothing, self-intersection, independent garment dataset,
Unity or VRChat qualification is claimed. See the
[qualification receipt](../reports/qualification-robust-weights.json).
