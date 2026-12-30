# Independent usability review and remediation

The independent review of commit ec87fd8 used Linux, Git 2.43 and the
Blender 4.5.18 bpy module (not the target Blender 4.5.17 executable).

| Finding | Independent evidence | Remediation status |
|---|---|---|
| Fresh source collection | All six reachable core archives failed compressed hash verification; BoltFactory unreachable | Tar pins derived from all 21 original verified archives; recompressed core + LKS setup passed locally; Live core acquisition and fresh workspace provisioning passed after explicitly pinning the original CRLF export policy |
| Host dependencies | 24/29 host tests with base requirements; all passed with CadQuery and OpenCV | Full qualification requirements declared; clean-checkout host and Blender qualification passed |
| Curved/CAD bakes | curved-mount: 1 missed centre; cad-mount-assembly: 16; smooth-surface-study: 676 | Zero measured missing centres in all three local Blender 4.5.17 fixtures; CAD and smooth completed full export audit. All six full bakes and coverage controls passed in first hosted clean-checkout CI |
| CI | Specialist workflows and archived run-ID dependencies; no general push qualification | Clean-checkout qualification and live core acquisition jobs defined; first hosted qualification job passed; live acquisition passed after the CRLF export fix; archived-input specialist workflows now require explicit manual run IDs |
| Discovery | Large docs and command list without descriptions | Grouped descriptions for all 49 commands; short quickstart and task/backend/evidence catalogue |
| Test accounting | 59 of 107 test scripts listed in qualification at reviewed revision | All 110 pre-change scripts classified; new catalogue consistency test added to host qualification |
| Readability | 161 Python lines longer than 200 characters | First focused formatting pass: 11 build/bake/authoring modules, 27 over-200-character lines removed, all syntax trees unchanged; remaining modules still to review |

Positive evidence: 17/17 Blender-side tests, 8/8 bridge checks, and
three flat full bakes passed in the independent review. That reviewer
did not test native/specialist backends, Unity import or visual quality.

This review is independent evidence, not the three completed modelling
sessions specified in FRESH_AGENT_TRIALS.md. Keep new toolkit additions
paused until source acquisition, curved baking and routine CI work.

First clean-checkout [CI run 52743007115](https://github.com/s-ilent/agentmesh/actions/runs/52743007115) completed with the full qualification job passing (including report/coverage checks), and the live acquisition job failing at `simple_collider-89453c45c2aa.tar.gz`. Source collection remains unresolved; do not treat the workflow as entirely green. The subsequent [host checks](https://github.com/s-ilent/agentmesh/actions/runs/52745884709) passed, including the command catalogue test. The remaining live acquisition failure again identified Simple Collider. The CRLF export policy fix reproduces the original tar exactly from a reconstructed Git tree; the upstream fetch and setup still require a successful fresh CI run.

The [CRLF-fix CI run](https://github.com/s-ilent/agentmesh/actions/runs/52749037741) completed successfully: host tests, live core fetch, fresh workspace setup and required backend-path inspection passed. The expensive Blender job was skipped by its change filter; the earlier full-bake qualification remains the evidence for the six fixtures.

The first readability pass reformats densely packed statements and argument lists in 11 core authoring modules. Every before/after Python AST is identical (ignoring source locations), and the exact verified formatted blobs are committed. Three focused host tests passed in a reconstructed standalone source archive; see the [receipt](../reports/qualification-readability-pass.json). The entire current checkout still needs its own CI execution. No algorithms, coverage settings, manifest defaults or source pins were changed. New toolkit expansion is no longer blocked by the three original high-priority review issues, but the remaining readability work and independent agent trials are still open.
