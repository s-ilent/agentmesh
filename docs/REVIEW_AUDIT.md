# Independent usability review and remediation

The independent review of commit ec87fd8 used Linux, Git 2.43 and the
Blender 4.5.18 bpy module (not the target Blender 4.5.17 executable).

| Finding | Independent evidence | Remediation status |
|---|---|---|
| Fresh source collection | All six reachable core archives failed compressed hash verification; BoltFactory unreachable | Tar pins derived from all 21 original verified archives; recompressed core + LKS setup passed locally; live upstream fetch still to verify |
| Host dependencies | 24/29 host tests with base requirements; all passed with CadQuery and OpenCV | Explicit full qualification requirements provided; full suite not rerun here |
| Curved/CAD bakes | curved-mount: 1 missed centre; cad-mount-assembly: 16; smooth-surface-study: 676 | Zero measured missing centres in all three local Blender 4.5.17 fixtures; CAD and smooth completed full export audit. Corrections integrated; complete current-checkout rerun and curved final export confirmation still required |
| CI | Specialist workflows and archived run-ID dependencies; no general push qualification | Clean-checkout qualification and live core acquisition jobs defined; full hosted result pending; archived-input specialist workflows now require explicit manual run IDs |
| Discovery | Large docs and command list without descriptions | Open: concise task/command/backend/status index |
| Test accounting | 59 of 107 test scripts listed in qualification at reviewed revision | Open: classify standalone, staged, backend-specific and historical tests |
| Readability | 161 Python lines longer than 200 characters | Open: focused readability fixes during remediation |

Positive evidence: 17/17 Blender-side tests, 8/8 bridge checks, and
three flat full bakes passed in the independent review. That reviewer
did not test native/specialist backends, Unity import or visual quality.

This review is independent evidence, not the three completed modelling
sessions specified in FRESH_AGENT_TRIALS.md. Keep new toolkit additions
paused until source acquisition, curved baking and routine CI work.
