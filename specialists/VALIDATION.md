# Specialist integration validation

Host-only qualification on a clean staging directory with Python 3.12 and
Node 24, using the original supplied source snapshots and pinned npm packages:

- Offline Plant Lab and fitting source provisioning completed.
- Plant Lab entry point generated Monstera seed 42 (10,700 triangles) and GLB.
- Five original plant toolkit tests passed: catalogues, deterministic geometry
  for TreeGen/SeedThree/EZ-Tree, LOD reduction, GLB readback, authored species,
  invalid recipe handling and preview.
- Four original Vine tests passed, including deterministic native generation.
- Fourteen original fitting geometry tests passed, covering smoothing/transport,
  landmark fields, UV/topology preservation and anatomy-normalized strain.
- Actual garment-field and bounded garment-fit CLI: a synthetic body/garment pair was translated by 20 mm, with unchanged faces. The original SciPy weight fallback also preserved two anchors and normalized the other weights on a synthetic mesh.
- Online fitting and Plant Lab provisioning completed against pinned commits; all five original plant tests also passed with online sources. The public TreeGen and SeedThree commit archives include additional original assets; their full verified content hashes are recorded separately.

This is not a general production skinning, collision or Blender/Unity/VRChat
qualification. The independently installed official Robust Weight Transfer native library
has subsequently been execution-qualified; see [weight inpainting](../docs/ROBUST_WEIGHTS.md).
The original research code, MochiFitter, Overgrowth and full botanical
composition pipelines remain separately scoped.
