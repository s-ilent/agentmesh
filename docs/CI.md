# Continuous qualification

[Clean checkout qualification](https://github.com/s-ilent/agentmesh/actions/workflows/qualification.yml)
keeps ordinary development checks cheap and runs the full Blender suite on request.

| Job | Trigger | Checks |
|---|---|---|
| Host checks | Relevant code/config/example/test changes on main or PRs targeting main | Selected host regressions and doctor, without Blender or full bakes |
| Host, Blender and full bakes | Manual dispatch | Default host/Blender/bridge suite, six full bakes, CAD generation, displaced-donor negative control and surface-mask regression |
| Live core source acquisition | Provisioning/config changes, or manual dispatch | Fetch the core source snapshots by their pins, provision a fresh workspace, inspect required backend paths |

The BIM courtyard review matrix is manual-dispatch only, including all Blender construction, geometry audits, renders and artifact generation. It must not be triggered by ordinary pushes or pull requests.

Documentation-only changes do not run core qualification. Manual full qualification is independent of routine host checks. The canonical standalone source ZIP continues to be produced for every main commit.

The full qualification job does not depend on successful source acquisition.
The built-in bake path needs no provisioned specialist toolkits. A source
fetch failure remains visible as its own failing job rather than hiding the
bake result. The full qualification job checks the six individual
asset reports for zero misses and verifies that the dependent controls ran.
Jobs retain logs and receipts for 14 days, including on failure. They do not
publish generated assets into the repository. A host-only pass is not a
Blender/bake pass; none of these jobs claims all historical tests, visual
approval, Unity approval or native backend execution qualification.

## Run the same checks locally

```sh
python -m pip install -r config/requirements-qualification.txt
python am.py qualify ./host-qualification --timeout 180
python am.py qualify ./qualification --blender /path/to/blender --bake --timeout 600
python am.py sources collect acquisition.zip --profile core --fetch
python am.py setup acquisition.zip ./workspace
python am.py --workspace ./workspace doctor --require pipeline --require construction --require uv-toolkit
```

Use fresh output paths and the official 4.5.17 executable for full bakes.
The full suite generates the CAD fixture in its own scratch directory.
Direct dependencies are pinned; transitive Python dependencies are not fully locked.

## Specialist builds

Independent specialist workflows remain narrowly path-filtered or manual-only.
Workflows consuming previously generated specialist artifacts are manual-only
and require an explicit producer run ID. Choose a successful producer with
unexpired artifacts, and check its source commit, before dispatching.
These workflows provide optional reproducible build tools on a clean runner;
they are not mandatory checks on every commit. Run relevant host checks and
actual Blender builds locally before committing; do not dispatch Actions to
replace local validation. Use the full render/bake matrices only when the owner
explicitly requests an on-demand run.

See [the independent review](REVIEW_AUDIT.md) for historical qualification evidence.

The original full-bake qualification job passed on run 52743007115. The later [CRLF-fix run](https://github.com/s-ilent/agentmesh/actions/runs/52749037741) passed host and live core acquisition jobs (fresh fetch, setup and doctor); its Blender job was intentionally skipped by the change filter. These are separate successful checks, not a claim that all jobs executed on the same revision.
