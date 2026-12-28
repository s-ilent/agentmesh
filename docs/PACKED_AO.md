# Packed geometric ambient occlusion

Opt-in on the existing `am.py build` path. Existing manifests without AO
keep their previous behavior. Use an opaque rigid assembly; transparent or
independently articulated geometry must be exported separately when needed.
AO is geometry-derived, not illumination. It is stored in the red channel
of the existing linear ORM image (file name `metallic_roughness.png`).
Green remains roughness, blue metallic. Do not multiply AO into base color.

## Manifest builds

Add the following under the existing `bake` object, with physical metres
for `distance_m`, even for manifests authored in millimetres:

```json
"occlusion": {
  "groups": [["case", "collar"], ["dial"]],
  "distance_m": 0.008,
  "samples": 64
}
```

Groups must partition all paired part IDs exactly once. If omitted, all
parts belong to one rigid group. Choose distance per asset; keep moving
parts in separate groups. This controls occlusion, not exported articulation:
the standard single-atlas builder still exports one merged opaque receiver.

The existing exploded projection pair is unchanged. Linked, unselected
high-poly neighbours reproduce the assembled locations for each group's
local AO rays. The code rejects overlapping ray cells, checks raw AO hits
against independent projection coverage, and uses existing chart-aware
padding. All original materials/UVs/tangents are preserved. The host export
audit checks exact embedded ORM pixels and same texture/UV/transform binding.

```sh
python am.py build examples/panel-ao-moving.json /tmp/panel-ao-moving --blender /path/to/blender
```

## Existing production generators

Inside Blender, call `agentmesh.occlusion.bake_grouped_ao(high, low, groups,
path, size=512, distance_m=.008, extrusion=.001, ray=.003, samples=64,
uv_name="UV0")`. `high` and `low` are matched part-ID dictionaries of
distinct explicit opaque mesh objects. Receivers have a shared disjoint
atlas, one node material, and the named UV layer. Group IDs must partition
the pair IDs. No scene floor or neighbouring assets contribute. The raw
PNG stores AO in red and independent white hit markers in green/blue.
The call returns top-down floating RGBA pixels; the raw file is unpadded.

Use `agentmesh.orm.merge_packed_occlusion(orm, raw, hits, labels, radius=8)`
in host Python with RGB uint8 arrays, bool measured coverage and existing
chart labels. It requires identical AO/coverage masks and every chart
centre hit; it uses existing strict chart padding, preserving green/blue.
For generators allowing boundary misses, retain their independent
validator and chart-local repair policy; do not relax the strict helper.

Inside Blender, `agentmesh.occlusion.connect_packed_occlusion(tree,
red_socket)` connects the existing ORM red output to glTF Occlusion.
`agentmesh.orm.audit_packed_ao(path, name, expected_orm=None,
baseline=None, require_signal=False)` audits the actual embedded binding,
texture pixels and optional unchanged baseline G/B. In the standard
builder, this audit runs automatically. Do not mistake a grayscale
emissive AO diagnostic for an engine's PBR lighting response.

Use `agentmesh.occlusion.persist_generated_image(image)` after editing
generated texture pixels, before saving the review scene. The image must
have a real user or fake user to survive Blender's unused-data cleanup.
Reopen and validate its pixels before visual review.

## Reproduce qualification

Use fresh output directories; run the existing panel module and all three
AO variants with the same Blender executable:
```sh
for name in panel-module panel-ao-isolated panel-ao-moving panel-ao-rigid; do
  python am.py build examples/$name.json /tmp/am-ao/$name --blender /path/to/blender
done
python tests/test_occlusion_release.py /tmp/am-ao
python tests/test_orm.py
blender -b -t 4 --python-exit-code 1 -P tests/test_grouped_occlusion_blender.py -- /tmp/am-ao/direct
blender -b -t 4 --python-exit-code 1 -P tests/review_occlusion_blender.py -- /tmp/am-ao/panel-ao-rigid
```

All four independent manifest builds preserve the original donor/receiver
and decal source. Three AO variants use the same existing panel geometry;
they test isolated, partially movable, and rigid grouping. The merged
receiver has 376 triangles, two UV sets, one material and three embedded
512-square images. The 198,216 occupied UV centres are covered with no
misses. The 5,181 dial texels in the movable control match the isolated
control exactly; 3,758 darken in the rigid control. The direct assembled
pair test verifies contact AO and restoration of source scene state;
generated image persistence is tested by reopening a saved scene.
See [release receipt](../reports/qualification-0.46.0.json).

## Limits

This is not independent-agent qualification, Unity/VRChat integration,
or a full fresh run of every historical optional solver test. AO stages
are deliberately rejected by post-bake chart-reuse candidates until
AO-aware chart identity is supported. Repack before baking instead.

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
