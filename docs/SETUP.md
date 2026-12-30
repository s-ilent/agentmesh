# Setup and upstream inventory

Use a compatible isolated host Python environment (Python 3.12+ for safe
tar extraction), Blender 4.5.17 LTS, and the pinned acquisition ZIP.
The archive can be collected from pinned commits or supplied locally. No third-party archives, binaries or wheelhouse
are distributed in this source repository. The registry records exact
upstream commits, uncompressed tar SHA-256 and sizes, historical compressed archive hashes, observed license paths and
submodule references; an empty license-path list is not redistribution permission.

```sh
python -m pip install -r config/requirements-host.txt
python am.py sources list
python am.py sources verify acquisition.zip
python am.py setup acquisition.zip ./workspace --native
source ./workspace/env.sh
python am.py doctor --blender /path/to/blender --require pipeline --require construction --require manifold --require meshoptimizer
```

For the complete default qualification suite, install
`python -m pip install -r config/requirements-qualification.txt` instead.
It includes CadQuery and OpenCV, which the default tests exercise.

Use a fresh workspace. Setup verifies exact source-tar digests before extraction,
supports quarantine/ and upstream-snapshots/ layouts, and writes local
setup.json and env.sh. Without --native it provisions the pipeline, construction toolkits and
UV Toolkit. `--extra-toolkit NAME` (repeatable) unpacks other pinned sources
into the same workspace; it does not certify them. Native mode needs a C++ compiler, CMake and
Ninja. No network fetch or global addon installation.

| Backend | Current provisioning trial |
|---|---|
| Blender Asset Pipeline | Provisioned; full PBR fixture passed |
| OmooNodes, BoltFactory, Tissue, Simple Collider, NodeToPython | Construction and round-trip fixtures passed |
| Manifold, meshoptimizer | Offline compiled, native fixture and host audit passed |
| Shapely, Trimesh, NumPy, SciPy, Pillow | Existing installed host dependencies |
| CadQuery, OpenCV | Optional host dependencies, not requalified in this trial |
| xatlas Python, uvunwrap | Independent runtime installers; see [xatlas](XATLAS_PYTHON.md), [uvunwrap](UVUNWRAP.md) |
| AutoUV | [Independent original-source installer](AUTOUV.md) |
| Legacy xatlas CLI | Separate pinned UV bundle |
| glTF Validator | [Original Dart CLI](GLTF_VALIDATOR.md), independently built and qualified |
| UV Toolkit | Direct seam, island, density and overlap APIs tested; packer rejected |
| CurioMesh, Ucupaint | Optional source setup; direct agent retopology and layered PBR bake qualified |
| Other specialist toolkits | See [toolkit catalogue](TOOLKITS.md) and individual qualification scope |

To prepare the separate UV acquisition when available:
```sh
python am.py setup acquisition.zip ./workspace-with-uv --native --uv-archive uv-backends-acquired.zip
```
The UV lock requires all seven pinned artifacts. The main 21-source archive
does not contain them. xatlas-python has two source gitlinks and is not a
substitute for native xatlas or a built wheel. The new preflight names missing
members; no silent fallback.

For integration work:
```sh
python am.py sources unpack acquisition.zip ./new-sources CurioMesh uv-toolkit
```
Verify and unpack retains archive layout and license files. Use upstream
APIs directly when useful. Source availability is not addon registration
or execution certification.

## Reproduce the setup checks

```sh
python tests/test_acquisition.py
python tests/test_reference_detail_budget.py
blender -b --factory-startup --python-exit-code 1 -P tests/test_construction.py -- ./construction-test
blender -b --factory-startup --python-exit-code 1 -P tests/test_node_roundtrip.py -- ./construction-test/node_export/AgentMeshRepeat.zip
blender -b --factory-startup --python-exit-code 1 -P tests/test_native.py -- ./native-test
python tools/audit_native.py ./native-test
python am.py build examples/panel-module.json ./panel-test --blender /path/to/blender
```
The historical setup trial and separately qualified packed AO workflow have retained receipts in [reports](../reports/README.md). Doctor checks explicit paths and host imports, not
addon execution. A clean offline host wheelhouse, prebuilt distribution and
remaining backend integrations are outstanding.

Use `python am.py doctor --require uv-toolkit` to check the provisioned UV Toolkit path. See [direct toolkit access](TOOLKITS.md) for the headless examples and limitations.

For CurioMesh and Ucupaint use `python am.py setup acquisition.zip ./workspace --extra-toolkit CurioMesh --extra-toolkit ucupaint`, then source its env.sh. They are available through the same explicit addon loader and individual doctor checks. See [working examples](RETOPO_MATERIAL.md).

## Run directly from a provisioned workspace

After the normal offline setup, use the receipt instead of sourcing env.sh.
The option must precede the command:

```sh
python am.py --workspace ./workspace doctor --blender /path/to/blender --require pipeline
python am.py --workspace ./workspace build examples/panel-ao-moving.json ./build/panel --blender /path/to/blender
python am.py --workspace ./workspace qualify ./qualification-ao --suite ao --blender /path/to/blender
python am.py --workspace ./workspace exec /path/to/blender -b --python-exit-code 1 -P my_generator.py
```

`--workspace` loads the schema-1 setup.json, validates the provisioned
directory/file paths and backend flags, binds AGENTMESH_SRC to the current
checkout, clears stale setup-managed backend variables and passes the
environment to a new process. Paths with spaces work without shell
evaluation; exec forwards arguments and exit status. No global configuration
is changed. Source env.sh still works for existing workflows. Host Python
requirements must already be installed. The launcher's optional UV paths
are prepended to the inherited PYTHONPATH; manually configured dependencies
and other inherited environment variables remain the caller's responsibility.

Use trusted workspaces only: this is path validation, not an addon sandbox
or a cryptographic re-verification of extracted source contents. Schema-1
receipts retain their original absolute workspace paths; if a workspace
is moved or required files are missing, reprovision it. This is not
runtime qualification of every discovered backend.

The [workspace launcher receipt](../reports/qualification-workspace.json)
records a fresh offline provisioning, doctor, real build and rendered
export, plus nine host controls. Native and separate UV engine execution
were not rerun.

For the optional LKS Baker host map engine, add `--extra-toolkit LKS_Baker` to setup. See [LKS_BAKER.md](LKS_BAKER.md). This is direct CPU access, not Blender addon qualification.

The native CoACD executable already shipped with Simple Collider is available on Linux x86-64 without --native or extra downloads. `doctor --require coacd-cli` checks its digest and executable path. See [COACD.md](COACD.md).

## Add optional toolkits to an existing workspace

Do not recreate a functioning workspace just to add an optional source.
The new command uses the original pinned acquisition archive:

```sh
python am.py extend acquisition.zip ./workspace LKS_Baker
python am.py --workspace ./workspace probe ./lks-probe --toolkit LKS_Baker
```

Multiple registry names are accepted. Existing recorded sources with
matching pins are skipped; repeated requests do not rewrite inventories.
New snapshots are verified and extracted into a temporary staging
directory before moving them into the existing upstream directory.
The setup and source inventories are updated with rollback on ordinary
exceptions. Existing source contents, pipeline, compiled backends and
environment scripts are untouched. A cooperating-writer lock rejects
simultaneous extensions. The command refuses conflicting paths,
mismatched source pins and inconsistent inventories instead of overlaying
them.

This is additive source provisioning, not a native/UV binary installer
or an upgrade mechanism. It does not rehash all previously extracted
files, install packages, or qualify operations. Use trusted workspaces
and run the appropriate probe after extending. Do not move or modify
the workspace concurrently. A process kill or power loss can leave
a lock or incomplete inventories; inspect the workspace before retrying.
For incompatible source pins, provision a separate fresh workspace.

The standalone regression added the real pinned LKS Baker snapshot to
an existing three-toolkit workspace. All 1,785 preexisting non-inventory
files retained their bytes and modification times. A repeat request
was a no-op. The existing full LKS CPU smoke fixture passed through
the workspace probe, including eight registry map methods, height HBAO,
and normal conversion/filter controls. The 49-touching-label blur
limitation remains. See [receipt](../reports/qualification-workspace-extension.json).

## Collect an acquisition ZIP from pinned sources

You can now prepare the source input without retaining the original
monolithic acquisition archive. On a host with Git and network access:

```sh
python am.py sources collect acquisition.zip LKS_Baker --cache ./source-cache --fetch
python am.py setup acquisition.zip ./workspace --extra-toolkit LKS_Baker
```

The default profile is `core` (the pipeline, five construction sources,
and UV Toolkit). Positional toolkit names add sources. Use `--profile
native` for the core plus Manifold and meshoptimizer, `--profile all` for
the full registry, or `--profile selected` with explicit names for a
small optional-source extension bundle. Without `--fetch`, collection
is offline. A cache contains individual pinned tar.gz files, named
exactly as in the registry. Existing verified snapshots can be copied
from the original acquisition archive into this cache. Alternatively,
repeat `--local-git NAME=PATH` to export from trusted existing Git
repositories containing the locked commits.

For a missing source with `--fetch`, Git fetches the locked commit into
a temporary repository. Collection exports that commit (not HEAD or
working-tree changes) with the original name prefix, gzip level and
explicit locked line-ending policy,
then checks the decompressed tar length and SHA-256 against the lock.
No third-party code is executed, no pins are changed, and the output ZIP
is published only after the selected snapshots pass the existing verifier.
The output and cached snapshots are never silently overwritten. A
failed request may leave individual, already verified cache members,
which are useful for retrying. The output filesystem must support hard
links for publication without replacement.

Different gzip encoders and headers are accepted if the exact uncompressed
tar length and digest match. The original compressed hashes are retained
for provenance and component-lock consistency. This does not relax the
commit pins or accept modified source files. Different tar metadata or
export layout still fails verification; report those cases rather than
repinning automatically. Binary UV artifacts retain exact byte pins.

Simple Collider is the one core snapshot with `archive_autocrlf: true`.
Its historical Git archive exported `text=auto` files with CRLF. The
collector passes `core.autocrlf=true` explicitly for that source and
`false` for the others. The reconstructed source tree matches the pinned
upstream Git tree, and a reconstructed Git export reproduced the exact
original uncompressed tar. Native binary members were unchanged. Neither
commit pins nor archive digests have changed. This is an export setting,
not a line-ending normalization of arbitrary received archives. Git system/global config is disabled for the
collection subprocess, so authentication/proxy settings in those files
are not used. This is not an acquisition route for private repositories
or a sandbox for untrusted local Git configuration. The separate UV
artifact bundle and host Python wheelhouse are unchanged.

Verify a subset by passing the names it contains to
`python am.py sources verify acquisition.zip NAME [NAME ...]`;
verification with no names expects all registry entries. Setup checks
the sources it actually requires. Collection does not imply backend
execution qualification.

The standalone regression assembled all 21 actual pinned snapshots
from a verified cache, then provisioned a fresh workspace from the
eight-source core-plus-LKS bundle. The existing AO panel build and
LKS CPU-map probe passed. Local Git export and exact-commit fetch
were tested using a local repository fixture, not live upstream
network access. Direct HTTPS Git fetching could not be exercised
in the test environment. See the [collection receipt](../reports/qualification-source-collection.json).

The optional CAD Sketcher source contains the SolveSpace 3.2 host binding. On CPython 3.13 Linux x86-64, use `--extra-toolkit CAD_Sketcher` (or `extend`) and `doctor --require solvespace`. See [SOLVESPACE.md](SOLVESPACE.md) for constraints, composition and native-process limitations.

## Specialist-only workspace

For standalone upstream tools such as Material Maker and build123d, collect
only the required pinned snapshots and pass `setup --specialist-only` with
explicit `--extra-toolkit` selections. This omits Blender construction,
pipeline, native and UV backends, and retains the same `--workspace` launcher
and additive `extend` mechanism. It is not a substitute for full core setup.
See [BUILD123D.md](BUILD123D.md) for a tested two-tool example.

The [clean-checkout live acquisition job](https://github.com/s-ilent/agentmesh/actions/runs/52749037741) subsequently fetched all pinned core sources, provisioned a fresh workspace, and passed the required backend-path inspection. The source CRLF policy and all previous pins were retained. This verifies provisioning, not native execution quality.
