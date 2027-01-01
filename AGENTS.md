# AgentMesh contributor instructions

Start with [AGENT_QUICKSTART.md](AGENT_QUICKSTART.md) and the relevant specialist guide. Preserve existing interfaces, upstream pins, and approved asset details.

## Local validation first

- Test changed functionality on your own computer or execution environment, using the smallest relevant existing fixture and the actual Blender build/review path where geometry is affected. Inspect the resulting meshes, reports and renders as appropriate before committing. Report concrete local blockers; do not substitute a CI verdict for local qualification.
- Keep automated checks focused on significant functional or compatibility regressions. Avoid hard-coded checks for intentionally maintained metadata, incidental documentation text, or minor implementation details.
- GitHub Actions is not a remote development computer. Do not dispatch, rerun, expand or rely on Actions for routine iteration. Do not add automatic full Blender builds, bake/render matrices or artifact-generating example workflows. Existing full qualification and BIM courtyard review matrices are manual-only; dispatch them only when the owner explicitly requests it.
- Keep lightweight, relevant host checks and the canonical source packaging workflow intact. See [docs/CI.md](docs/CI.md) for local entry points and qualification boundaries.

For BIM changes, run the targeted host tests, build the relevant existing recipe locally with `am.py bim`, and run the native Blender review script against its output. A successful process exit or a green badge does not demonstrate an acceptable model.
