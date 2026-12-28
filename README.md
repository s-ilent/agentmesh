# AgentMesh 0.46.0

General-purpose collection of modelling toolkits for agents. Use established upstream
tools, headless Blender 4.5 LTS, native/Python adapters and complementary geometry
operations. AgentMesh's job is to make tools discoverable, provisioned and composable.

Start with [AGENT QUICKSTART](AGENT_QUICKSTART.md), [capability status](docs/CAPABILITY_STATUS.md)
and [model authoring](docs/MODEL_AUTHORING.md).

## New in 0.46.0

Opt-in [packed geometric AO](docs/PACKED_AO.md) for manifest builds and existing generators, with rigid-group contact occlusion, channel-safe atlas padding, exported glTF binding checks, and generated-image persistence. The original no-AO path remains unchanged. See the [standalone qualification receipt](reports/qualification-0.46.0.json) for the scope and limits of testing.

## Getting started

Use Blender 4.5.17 LTS and an isolated host Python environment.

```sh
python -m pip install -r config/requirements-host.txt
python am.py doctor --blender /path/to/blender
python am.py --help
```

Provision the upstream pipeline and optional backends using the [advanced workflows](docs/ADVANCED_WORKFLOWS.md).
Core doctor success does not establish full backend readiness.

- Host tools: `python am.py COMMAND --help`.
- Blender: import `agentmesh.*` inside background Blender.
- Direct upstream APIs are encouraged when appropriate.
- Create editable HIGH/LOW assemblies with `am.py build MANIFEST OUT --blender /path/to/blender --model-only`.
  Omit `--model-only` for baking and export after provisioning the pipeline.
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

1. Reproducible provisioning and precise backend availability.
2. Broader access to integrated upstream toolkits.
3. Evaluate missing specialist modelling and material toolkits.
4. Searchable capabilities, executable examples and common contracts.
5. Independent usability and clean-environment interoperability tests.

Retain useful APIs. Prefer established upstream implementations to new algorithms.
Third-party components retain their respective licenses. This repository is licensed
under the included GPL-3.0 license.
