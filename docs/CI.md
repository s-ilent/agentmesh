# Continuous qualification

[Clean checkout qualification](https://github.com/s-ilent/agentmesh/actions/workflows/qualification.yml)
runs on pushes to main, pull requests targeting main and manual dispatches.
It has two independent jobs:

| Job | Checks | Inputs |
|---|---|---|
| Host, Blender and full bakes | Default host/Blender/bridge suite, six full bakes, CAD generation, displaced-donor negative control and surface-mask regression | Current checkout, declared Python requirements, checksum-verified official Blender 4.5.17 Linux x64 |
| Live core source acquisition | Fetch the seven core source snapshots by their pins, provision a fresh workspace, inspect required backend paths | Current checkout and upstream Git repositories; no acquisition ZIP or source cache |

The qualification job deliberately does not depend on the acquisition job.
The built-in bake path needs no provisioned specialist toolkits. A source
fetch failure is visible as its own failing job rather than hiding the
bake result. The qualification job additionally checks the six individual
asset reports for zero misses and verifies that the dependent controls ran.
Both jobs fail on nonzero exit status and retain logs and receipts for
14 days, including on failure. They do not consume earlier workflow
artifacts, or publish generated assets into the repository. Neither job
claims all historical tests, visual approval, Unity approval or native
backend execution qualification.

## Run the same checks locally

```sh
python -m pip install -r config/requirements-qualification.txt
python am.py qualify ./qualification --blender /path/to/blender --bake --timeout 600
python am.py sources collect acquisition.zip --profile core --fetch
python am.py setup acquisition.zip ./workspace
python am.py --workspace ./workspace doctor --require pipeline --require construction --require uv-toolkit
```

Use fresh output paths and the official 4.5.17 executable. The full suite
generates the CAD fixture in its own scratch directory. Direct dependencies
are pinned; transitive Python dependencies are not fully locked.

## Specialist experiments

The workflows that consume a previously generated specialist artifact
are manual-only and require an explicit producer run ID. There is no
default run ID and no automatic push trigger for those consumers.
Choose a successful producer with unexpired artifacts (and inspect the
source commit) before dispatching the experiment. These experiments are
not part of routine CI and are not a substitute for the clean-checkout
jobs. Independent specialist workflows that generate their own inputs
retain their existing triggers. The source packaging workflow is unchanged.

Initial workflow integration has been committed; hosted execution must be
checked in Actions before claiming a clean-checkout pass. See
[the independent review](REVIEW_AUDIT.md).
