# AgentMesh — agent instructions

Use AgentMesh as a toolbox, not a mandatory modelling framework.
- Find the appropriate operation in AGENT_QUICKSTART.md, capability status and specialist guides.
- Verify backend availability before use. Prefer supplied setup paths and direct upstream APIs.
- Create or edit assets using appropriate existing tools. Preserve geometry, units, pivots, materials, UV sets and authored graphics.
- Check actual geometry, UV, bake, export and visual results; structural validity is not artistic approval.
- Keep outputs local and preserve original source until changes are accepted. Record commands, versions and limitations.

Prioritize integration, provisioning and discoverability. Avoid project-specific work or new algorithms unless needed for a demonstrated general capability gap.

Do not put AgentMesh release numbers or "New in" release headings in living documentation. Use the Git commit and canonical archive checksum to identify a source revision. Keep historical qualification identifiers, exact upstream dependency pins and schema versions where they describe actual evidence or compatibility.

Fitting Lab (`specialists/fitting`) owns anatomical and garment fitting, weight and morph transfer, corrective blendshapes and pose-dependent clothing refinement. Keep specialist implementations there; AgentMesh provides shared primitives and compatibility entry points. Do not duplicate fitting solvers or treat general AgentMesh development as a parallel fitting project.
