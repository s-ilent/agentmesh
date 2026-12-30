# AgentMesh

![Detailed digital audio tape deck model created for Resonance](docs/images/agentmesh-header.webp)

General-purpose collection of modelling toolkits for agents. Use established upstream
tools, headless Blender 4.5 LTS, native/Python adapters and complementary geometry
operations. AgentMesh's job is to make tools discoverable, provisioned and composable.

Start with [AGENT QUICKSTART](AGENT_QUICKSTART.md) and the [command catalogue](docs/COMMANDS.md). See [model authoring](docs/MODEL_AUTHORING.md) for construction contracts.

## Toolkit catalogue

Use [the specialist toolkit catalogue](docs/TOOLKITS.md) and
[capability status](docs/CAPABILITY_STATUS.md) to select an appropriate upstream
tool. Those guides distinguish tested operations from source-only availability.
The short [agent quickstart](AGENT_QUICKSTART.md) points to the relevant task guides; see [detailed agent reference](docs/AGENT_REFERENCE.md) for selection examples. The [packed geometric AO guide](docs/PACKED_AO.md)
documents the optional grouped AO bake.

Source packages track the Git commit rather than a manually maintained release
number. The canonical archive is produced from main; its Git archive comment,
commit receipt and checksum identify the exact source. Historical qualification
receipts retain the original revision identifiers. Upstream dependency versions
and manifest schema versions remain pinned separately.

Optional [Plant Lab and Fitting Tools](specialists/README.md) reuse the existing botanical and garment-fitting toolkits. Use `am.py plant`, `am.py garment-field`, `am.py garment-fit` and `am.py specialists setup`. The optional [architecture/BIM specialist](specialists/bim/README.md) uses `am.py bim` to build and validate shared-boundary IFC foundations and native Blender scenes. No additional dependencies are needed for ordinary AgentMesh modelling.

## Getting started

Use Blender 4.5.17 LTS and an isolated host Python environment.

```sh
python -m pip install -r config/requirements-host.txt
python am.py doctor --blender /path/to/blender
python am.py --help
```

The built-in flat-panel build path does not require upstream provisioning.
For the complete default qualification suite, install
`python -m pip install -r config/requirements-qualification.txt` (includes CadQuery and OpenCV).

## Offline upstream setup

Use the pinned source acquisition ZIP. Both historical archive layouts are supported.

```sh
python am.py sources list
python am.py sources verify /path/to/acquisition.zip
python am.py setup /path/to/acquisition.zip /path/to/fresh-workspace --native
source /path/to/fresh-workspace/env.sh
python am.py doctor --blender /path/to/blender --require pipeline --require construction --require manifold --require meshoptimizer
python am.py build examples/panel-module.json ./build/panel --blender /path/to/blender
```

Setup builds native dependencies with CMake, Ninja and a C++ compiler,
and provisions the original pipeline, five construction toolkits and UV Toolkit.
The host Python environment and Blender remain separate. See [direct toolkit access](docs/TOOLKITS.md) and [setup and backend status](docs/SETUP.md), including the separate UV backend bundle.
A core doctor pass is not complete backend execution qualification.
For optional [CurioMesh retopology and Ucupaint layered materials](docs/RETOPO_MATERIAL.md), add `--extra-toolkit CurioMesh --extra-toolkit ucupaint` to setup.

- Host tools: `python am.py COMMAND --help`.
- Blender: import `agentmesh.*` inside background Blender.
- Direct upstream APIs are encouraged when appropriate.
- Create editable HIGH/LOW assemblies with `am.py build MANIFEST OUT --blender /path/to/blender --model-only`.
  Omit `--model-only` for baking and export. Provision upstream backends only when the selected operation requires them.
- Existing generators retain their own entry points.

## Layout

| Directory | Purpose |
|---|---|
| agentmesh | Reusable APIs and backend bridges |
| tools, am.py | Host commands and background Blender scripts |
| native | Native adapter sources |
| config | Acquisition locks, requirements and compatibility |
| examples | Generic modelling and bake fixtures |
| docs | Contracts, specialist workflows and limitations |
| tests, reports | Regression controls and scoped evidence |

Run `python am.py qualify ./qualification --blender /path/to/blender --bake`
for the selected regression suite. Historical evidence is not fresh qualification.

## Development priorities

1. Reproducible fresh-clone provisioning and complete qualification requirements.
2. Diagnose and fix curved/CAD bake coverage failures without weakening coverage checks.
3. Maintain clean-checkout host checks and on-demand Blender/full bake qualification.
4. Simplify capability discovery, document test coverage and improve readability.
5. Resume specialist expansion only after the core workflow is reliable.

Retain useful APIs. Prefer established upstream implementations to new algorithms.
Third-party components retain their respective licenses. This repository is licensed
under the included GPL-3.0 license.

## Focused AO regression

After provisioning the upstream pipeline and host requirements, run:

```sh
python am.py qualify ./qualification-ao --suite ao --blender /path/to/blender
```

Use a fresh output directory. This suite checks the pipeline path and Blender
first, then runs the four standalone builds, compares their exported geometry,
existing maps and AO groups, checks direct paired baking and saved image
persistence, and renders the actual rigid export. It stops on failure;
`qualification.json` lists unsuccessful and unexecuted checks. Each step
has a log, and expected output files must exist and be nonempty. A successful
process exit alone is insufficient. Increase `--timeout` (seconds per step)
for slower hosts. This is a targeted regression, not full historical or
independent-agent qualification.

### Workspace launcher

Use `python am.py --workspace ./workspace doctor --blender /path/to/blender` (or `build`, `qualify`, `exec`) to use a provisioned workspace without sourcing a shell script. See [setup instructions](docs/SETUP.md#run-directly-from-a-provisioned-workspace).

Optional [LKS Baker CPU map tools](docs/LKS_BAKER.md) expose original host-side curvature, ID, wireframe and normal-map operations. Provision with `--extra-toolkit LKS_Baker`; full Blender addon registration is not qualified.

### Verify upstream toolkit operations

Run `python am.py --workspace ./workspace probe ./toolkit-probe --blender /path/to/blender` to exercise the existing provisioned toolkit smoke fixtures independently. Inspect `probe.json`, scoped results and logs. See [toolkit probing](docs/TOOLKITS.md#verify-provisioned-toolkit-operations).

### Approximate convex collision

The normal setup already contains the pinned Simple Collider CoACD executable. On Linux x86-64, use `python am.py --workspace ./workspace coacd-collision mesh.json ./colliders` for approximate convex hulls. See [CoACD guide](docs/COACD.md).

Add optional pinned sources to an existing workspace with `python am.py extend acquisition.zip ./workspace NAME [NAME ...]`. See [additive setup](docs/SETUP.md#add-optional-toolkits-to-an-existing-workspace).

Prepare the pinned source ZIP using `python am.py sources collect acquisition.zip --cache ./source-cache --fetch` (network opt-in) or an offline verified cache. See [source collection](docs/SETUP.md#collect-an-acquisition-zip-from-pinned-sources).

Compare existing static runtime exports using `python am.py compare-runtime BEFORE AFTER`, with explicit permitted image-channel exceptions. See [runtime preservation comparison](docs/RUNTIME_COMPARE.md).

### Parametric sketches

The [SolveSpace host binding](docs/SOLVESPACE.md) provides original constraint solving from the pinned CAD Sketcher acquisition. Use `--extra-toolkit CAD_Sketcher` or `extend` to provision the source, then `doctor --require solvespace`. No Blender addon registration is required.

Generate chart-owned permission masks from the original bake with `python am.py chart-mask ORIGINAL_BUILD approved.png --chart ID` or `--part NAME`. See [atlas masks](docs/RUNTIME_COMPARE.md#generate-an-approved-mask-directly-from-the-original-atlas).

Automatic host checks, change-scoped live source acquisition and on-demand Blender/full-bake qualification: see [continuous qualification](docs/CI.md).
