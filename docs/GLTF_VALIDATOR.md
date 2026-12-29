# Khronos glTF Validator

Use the actual Khronos specification validator on exported self-contained
GLBs, not just AgentMesh's structural checks. The pinned source targets
Dart 2.x; use Dart 2.19.6, the upstream CI version. This builds the original
CLI, without replacing validation algorithms.

```sh
python am.py sources collect acquisition.zip glTF-Validator --profile selected --fetch
python am.py setup acquisition.zip workspace --specialist-only --extra-toolkit glTF-Validator
python am.py --workspace workspace gltf-validator install --dart /path/to/dart --fetch
python am.py --workspace workspace gltf-validator validate asset.glb --report asset-validation.json
```

For an existing workspace use `am.py extend acquisition.zip workspace glTF-Validator`.
Offline install requires an existing exact SDK and a complete Dart dependency
cache (`PUB_CACHE=/path/to/cache ... install --dart ... --offline`).
The runtime receipt contains the compiled binary digest, source commit, SDK
version and resolved pubspec.lock. Validation writes the original JSON report
even if the asset has errors; exits nonzero for errors and optionally warnings
with `--warnings-as-errors`. The wrapper is scoped to GLB, not external-resource
glTF projects. No issues are suppressed. A specification-valid GLB is not proof
of acceptable visual quality, UV coverage, bake quality or VRChat performance.
## Verified execution

[Run 52467918909](https://github.com/s-ilent/agentmesh/actions/runs/52467918909)
built the original validator (2.0.0-dev.3.11) with Dart 2.19.6 on Ubuntu
24.04. Both actual build123d GLBs had zero errors and three warnings each:
the OCCT exporter omits tangents on all three normal-mapped primitives.
Do not suppress these warnings; provide explicit tangents through an
appropriate production exporter when portability requires them. The existing
CAD artifacts have not been modified. A binary NaN injection into a copy of
an actual POSITION accessor was rejected with three errors and exit code 1.
The [qualification receipt](../reports/qualification-gltf-validator.json)
records the exact scope. This is a specification gate, not a renderer or
Unity import test.

The example can be rerun against your own self-contained GLBs:
```sh
python am.py --workspace workspace exec python examples/validate_cad_exports.py validation-output part-a.glb part-b.glb
```
For arbitrary assets prefer the single-file validate command above; the
corruption-control example assumes an ordinary float POSITION accessor.

