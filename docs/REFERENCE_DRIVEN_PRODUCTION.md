# Model refinement: lessons from Unity Japan Office

## Source and scope

Reviewed the user-provided `Unity-Japan-Office-Reference.zip`: all six
Japanese making-of articles from Tsumiki Tech Times (2019-09-26), and a
representative selection of the embedded diagrams/photos. The archive is
reference material, not a source of distributable textures or geometry.
This guide paraphrases the authors' process and separates AgentMesh
recommendations from historical Unity HDRP implementation details.

**Scope directive:** Use these lessons primarily to refine an existing model,
not to automate initial sampling, camera recovery or reference acquisition.
A normal first-pass model and available photographs/drawings are sufficient
to begin. The agent should spend its effort correcting the asset itself.
Do not turn the Tsumiki reference into a computer-vision project.

| Article | Observed production technique | AgentMesh application |
|---|---|---|
| [1. Site capture](https://tsumikiseisaku.com/blog/unity-japan-office-1/) | Scan and drawings establish the room; photography and direct measurements fill gaps. Photogrammetry supplies furniture reference. RAW/gray-card capture and separate light-source exposures support calibration. | Recheck existing model dimensions against available evidence; correct drift in proportions. Record color confidence independently of geometry. |
| [2. Modelling](https://tsumikiseisaku.com/blog/unity-japan-office-2/) | Rough architecture is corrected against the scan; 600 mm ceiling modules corroborate scale. Visible ducts, hangers, rails and pipes are traced, not all hidden wiring. Visible corners are beveled with controlled normals, grooves and joints modelled where meaningful. | Dimensioned assemblies, actual openings and material boundaries; flat-face normal checks; use reusable physical modules. |
| [3. Lighting](https://tsumikiseisaku.com/blog/unity-japan-office-3/) | Establish material reflectance and matched camera exposure before fine lighting. Isolate fixtures, compare gray-card values, iterate inexpensive lighting tests before final bakes. | Keep albedo distinct from lighting; retain fixture sizes and emission surfaces, use controlled review images. Scene lighting is a downstream scene task. |
| [4. Materials](https://tsumikiseisaku.com/blog/unity-japan-office-4/) | Unique maps for small heterogeneous props, tiled textures at consistent scale for large surfaces, separate UVs for unique occlusion. Linear data maps, anisotropy, bent normals and detail maps serve distinct purposes. | Pick the right UV/material strategy for each asset; preserve physical grain direction, texture frequency and data-map encoding. Use the existing UV tools. |
| [5. Reflections](https://tsumikiseisaku.com/blog/unity-japan-office-5/) | Localized reflections and reflection suppression inside occluded areas; believable reflected light-source brightness. Expensive planar reflections were an explicit tradeoff. | Review under directional highlights and in recessed areas, keep reflector/light geometry believable. Do not adopt HDRP probe counts or planar reflection settings blindly. |
| [6. Rendering techniques](https://tsumikiseisaku.com/blog/unity-japan-office_6/) | Thin-glass color approximations, separately handled glass/water surfaces, distant scenery and layered room-box projections for inaccessible spaces. | Split surfaces by actual render function when required. Use impostors only with constrained sightlines, parallax/VR review and explicit limitations. |

Representative archive images reviewed: `1-pointcloud2`, `1-scale`,
`2-duct3`, `2-bevel2`, `2-bevel4`, `2-furniture3`, `2-lightmap5`,
`3-albedo5`, `4-uv23`, `4-bentnormal2`, `5-ref7`, `6-cube8` (filename
prefix `unity-japan-office-`, extension `.jpg`). The scan overlay, tape
measure photographs, selective ceiling infrastructure, bevel/normal
comparison and tiled/unique UV example were particularly useful. No source
images or article HTML are included in the AgentMesh source package.

## Production protocol for agents (recommendations)

### 1. Inspect the existing model and prioritize actual corrections

Begin with the current editable model, its established scale and the
available reference material. Preserve approved features. Inspect ordinary
matched-angle renders, close-ups and the model itself; approximate camera
matching is normally enough. Use existing measurements or obtain a missing
dimension only when it will materially resolve a modelling discrepancy.
Do not require masks, calibrated cameras, scans, landmarks, or a reference
sampling pass before proceeding with refinement.

- Compare major proportions, silhouette, panel depths, corner radii,
  feature placement and physical openings. Correct visible shape errors
  before adding decorative detail.
- Identify how real parts meet: thickness, steps, flanges, seams, mounting
  hardware, recesses, clearances and transitions. Replace schematic or
  placeholder geometry with convincing manufactured construction.
- Keep a short prioritized correction list tied to observable evidence.
  Distinguish observed details from inferred construction; avoid invented
  greebles. Work in batches that visibly improve the model.
- Preserve the established high/low workflow. First refine the high-poly
  donor to the appropriate physical fidelity; update low-poly silhouette,
  UVs, decals and bakes where the correction actually requires it.

### 2. Refine manufactured construction and surface shading

- Model by assembly and physical function: enclosure, panel, fastener,
  aperture, gasket, foot, handle, mounting structure. Repeat standard parts
  parametrically. Preserve the joint/hinge/pivot and mating clearances.
- Real geometry: silhouette changes, physical bevels, deep recesses,
  actual holes, assembly gaps, major cast shadows and nearby visible
  reflections. Use a high-detail donor for smaller geometric detail and
  retain only the runtime geometry that changes the silhouette or shading.
- Texture/decal: printed labels, fine paint marks, screen graphics and tiny
  relief. Do not extrude painted markings. Don't model unseen wiring or
  repeat every fastener unless required by viewing distances or interaction.
- Specify bevel width in physical units, and different donor/receiver
  segments. Control normals on intended planar faces. More bevel segments
  alone cannot correct unwanted broad-face shading. Review grazing light
  and reflection, not just a head-on diffuse render.

Native audit for actual loop normals, independent of a material preview:

```python
from agentmesh.normal_audit import audit
# Select *known planar* manufactured faces by their authored geometry.
# This is not an automatic classification of all faces.
r = audit(mesh, planar_face_ids, max_angle_deg=1.0)
assert r['passes'], r['failed_faces']
```

Audit is in world space, accounts for positive nonsingular object scale,
checks planarity, and compares every split/corner normal against the selected
face plane. It does not change normals or flatten curved faces. On the
beveled plate regression, weighted normals passed 6/6 planar faces; a
smooth-only copy failed all six. The geometry is identical in that test.
Use the targeted operations in [LOCAL_REFINEMENT.md](LOCAL_REFINEMENT.md)
to repair selected flat-face normals without globally overriding the
surface, align specified panel planes, or apply distinct bevel offsets to
selected sharp edges on pre-UV construction geometry. Preserve the source
and inspect the result. Re-bake affected tangent-space maps. For physical
recesses, mounting seats and curved lips on existing pre-UV housing faces,
use [RECESSED_DETAILS.md](RECESSED_DETAILS.md).

### 3. Refine material response and UVs at physical scale

- Small heterogeneous prop: unique baked PBR atlas, retain text legibility
  and texture density by visible importance. Large architectural surfaces:
  consistent metres-per-repeat with shared tiled materials or trim sheets.
  Keep wood grain, brushed metal and weave aligned to manufacturing axes.
- For repeated patterns vary offsets, rotations only where the real
  material is nondirectional, and repeated component variants when justified.
  Don't randomize wood grain orientation on structural boards.
- Use separate UV domains where tiled color/detail and unique baked masks
  genuinely need different coordinates. Keep color textures in sRGB and
  roughness, metallic, AO, masks and normals in linear/data encoding.
- Keep the existing Rust UV tooling and qualification workflow. Prefer
  straight, aligned charts where appropriate, unobtrusive seams, valid
  gutters, consistent scale and no unintended overlap in unique UV sets.
  The article's bevel/lightmap density discussion informs inspection, not a
  mandate to start a separate lightmap packer. Do not copy HDRP channel
  packing blindly into unrelated shaders.

### 4. Verify the refinements, not the reference-sampling process

- Use ordinary reference/model comparisons and stable review framing; inspect
  close silhouette, grazing highlights, joints and actual openings from
  normal user viewpoints. Don't hide inaccurate proportions by changing the
  camera or hide bad normals with roughness. Keep review images local.
- Where calibrated photos exist, use gray-card/RAW evidence and separate
  exposure/light-source references. Consumer JPEG colors without known
  lighting are visual estimates, not measured linear reflectance. Do not
  automatically treat a gray-card normalization as de-lighting all textures.
- Evaluate recesses/reflections, coherent light fixture scale, and glass/
  water sorting under the actual target renderer and stereo view when
  relevant. The 2019 HDRP examples are not transferable VRChat settings.
- Optimize LOD/UV/texture/bake only after the assembly's form is convincing.
  Audit physical dimensions, closed solids where expected, normals, actual
  bake coverage, texture sampling and export structure. No test receipt
  implies human visual approval or runtime validation beyond its scope.

## Follow-up implementation (0.37)

The measured-grid helper, mounting/socket primitives and shared metric UV
projection are implemented in [MODULAR_CONSTRUCTION.md](MODULAR_CONSTRUCTION.md).
Automatic photo-pose estimation and additional camera-matching research are deferred TODOs; they are not prerequisites for refinement.
Many core capabilities already exist (calibration, CAD, spatial clearance,
weighted bevels, trims and bake audits). Avoid duplicating them or adding
renderer-specific tricks merely because the article demonstrates them.

## Refinement pass: practical acceptance checklist

For each pass, select the issues that matter for this particular asset.

| Pass | Correct the model | Inspect the result |
|---|---|---|
| Form | Major proportions, curved transitions, thickness, silhouette, feature positions | Reference-angle and alternate-view renders; known dimensions |
| Construction | Panel seams, joints, recesses, real holes, fastener seating, manufacturing logic | Close-ups, section views and physical gaps |
| Surface | Bevel widths and continuity, planar split normals, curved highlight quality | Grazing-light review; targeted planar normal audit |
| Materials | Material boundaries, grain direction, reflectance/roughness, repeat scale, label and decal fidelity | Neutral and directional light; relevant close-up views |
| Runtime | Preserve important silhouette and openings, allocate texture density, bake fine donor detail | Existing low-poly, UV and bake gates; inspect visible artifacts |

Do not use the checklist as a reason to rebuild a satisfactory component.
Do not increase triangle count merely to satisfy a numeric target. Increase
donor resolution where it improves actual surface fidelity. Printed or
painted details belong in textures/decals. A refinement pass is useful when
the revised asset is more faithful and convincing, not when it produces
more reference metadata, reports or comparison images.

See [TODO.md](TODO.md) for deferred camera automation work.

For visibly uneven existing molded transitions, use the selected-strip
correction in [ROUNDED_REFINEMENT.md](ROUNDED_REFINEMENT.md) where the
intended profile is circular or elliptical. Preserve the tangent rails
and other panel geometry; inspect highlights and texel stretch after
refinement. Analytic strip shading is limited to constant extruded
profiles. Do not replace deliberate design curvature with a generic arc.

For continuous molded seams and ridges on an existing prismatic housing,
use [BELT_DETAIL.md](BELT_DETAIL.md). Select the actual affected belt; retain
the surrounding assembly and verify the depth, material boundaries and
corner transitions. Do not rebuild the entire asset to add a local seam.
