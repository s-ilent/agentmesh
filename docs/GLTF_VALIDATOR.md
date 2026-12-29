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
Execution qualification pending.
