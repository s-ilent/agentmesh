# Skinning and expression preserving topology refinement

Use Blender's native Simple subdivision and Data Transfer to refine rigged
meshes without discarding the authored skeleton or relative shape targets.
The example is a **subdivision** workflow, not a generic retopology or
decimation tool. It accepts a GLB with a single armature, skinned meshes,
rigid bone-parented parts and basis-relative shape keys, and authored NLA
animation. It leaves the input file untouched.

```sh
blender -b --factory-startup --python-exit-code 1 \
  -P examples/refine_skinned_mesh.py -- character.glb refined-output
```

Use a fresh output directory. The default is one subdivision level;
`--levels 2` is exposed but was not qualified in this run. Work on copies.
Evaluate the identical Simple subdivision on the basis and each relative
shape independently, verify face correspondence, then reconstruct the
shape targets on the refined mesh. Preserve material slots, bone parenting
and the original armature. Do not apply the armature modifier before
exporting the live rig.

For skinned parts, use Blender's nearest-polygon interpolated Data Transfer
on a rest-pose donor without deformation modifiers. Clear the destination
weights before transfer. Explicit zero samples alone do not guarantee
unit-sum weights: the tested hands reached pre-normalization sums of 1.755.
Normalize deform influences per vertex and reject unweighted vertices.
Do not assume nearest-surface transfer is safe for touching or overlapping
clothing or body parts. Compare actual posed geometry and inspect errors.

## Verified execution

[Run 52494824418](https://github.com/s-ilent/agentmesh/actions/runs/52494824418)
used the CC0 [RobotExpressive character](https://github.com/mrdoob/three.js/tree/5114066ab06a2040e3ba4f1a13acd80c92c4966c/examples/models/gltf/RobotExpressive)
by Tomás Laulhé, modified by Don McCurdy. The exact source blob was checked.
No model data is included in AgentMesh.

| Measure | Original | Refined |
|---|---:|---:|
| Mesh parts | 14 | 14 |
| Vertices | 7,214 | 18,904 |
| Skinned hand vertices | 1,108 | 3,022 |
| Facial expression targets | 3 | 3 |

The three expression targets (Angry, Sad, Surprised) and their mixture
matched the subdivided original in world space to less than 0.000006%
of the resting character span at every sampled vertex. All three target
motions were nonzero. Dance, WalkJump and Walking were sampled at two
frames each, plus mixed expressions; bone matrix variation was confirmed
for each sampled clip. Against the reference of skinning followed by
subdivision, worst RMS difference was 0.057% of the resting character's
largest world-space dimension; maximum vertex difference was 0.916%.
Skinning before and after interpolation is not mathematically identical.

The saved blend retains the original meshes, editable refined meshes
and the original rig. Original mesh geometry, vertex group values and
shape coordinates passed hash checks. The actual GLB exported one skin,
14 named animation clips and three expression targets, with two joint/weight
sets per skinned primitive, up to seven nonzero influences and weight sums
within 2e-7 of one. Blender reimport recovered skin and named expressions.
This verifies file structure and weights, not full post-export motion fidelity.
The source has no UVs and the facial morphs are on a rigid bone-parented
mesh rather than the deforming hands. Do not infer full textured-avatar
or combined skin/morph qualification from this example. Unity's bone
influence limits and animated import have not been exercised.

See [qualification receipt](../reports/qualification-skinned-refinement.json).
