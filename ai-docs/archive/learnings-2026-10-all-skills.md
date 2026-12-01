# LEARNINGS archive: entries to 2026-11-20 (and older), all skills

Full text of the learnings dated up to 2026-11-14, moved out of the installed skills folder on 2026-12-01 to keep it under the 800 KB budget. Headings stay in each skill's LEARNINGS.md.

## polywright-capture

### L-001 · 2026-10-11 · Overpass returns whole ways: clip lines and polygons to the box
- Trigger: First park run put roads hundreds of metres outside a 540 m box (2026-10-11)
- Hypothesis: `>; out skel` recurses to every node of a way that touches the box
- Rule: Clip lines (Liang-Barsky) and polygons (Sutherland-Hodgman) to the box before building meshes
- Evidence: C-20261011-1, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-002 · 2026-10-11 · A Manifold union silently drops every operand when the base is inside out
- Trigger: Park print tile came out with no buildings; trimesh showed the terrain block with negative volume (2026-10-11)
- Hypothesis: The block's rim runs clockwise seen from above, so walls and bottom were wound inward
- Rule: Wind walls and bottom for a clockwise rim; test blocks closed and outward; compare union bounds with the inputs and fall back to EXACT
- Evidence: C-20261011-1, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-003 · 2026-10-11 · Overpass: descriptive user agent, narrow queries, is_in for enclosing areas
- Trigger: a Central Park box failed on every mirror (504 and 500); curl with a generic user agent got 406; the park polygon itself never came back
- Hypothesis: overpass-api.de filters generic agents and limits slots per address; an all-elements query in a dense city times out; box filters only match ways with a node inside the box
- Rule: send a descriptive User-Agent, query only the tags used, add `is_in` at the centre for leisure, landuse and natural areas, wait for a free slot (`/api/status`) instead of hammering mirrors
- Evidence: C-20261011-1, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-004 · 2026-10-11 · Multipolygons need stitching; smaller areas paint last; flatten water
- Trigger: Central Park's lake and park polygons were missing or painted over islands; the lake surface was bumpy
- Hypothesis: relation outlines are split across ways; class priority painted water over smaller land areas; lidar returns over water are noise
- Rule: stitch outer and inner member ways into rings (inner = holes), paint areas largest first, flatten each water body to its lowest grid point
- Evidence: C-20261011-1, render of the Bethesda Terrace tile, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-005 · 2026-10-23 · Terrarium heights in a dense old city include the rooftops: smooth and lower them before placing houses
- Trigger: `pw.py place` for Jerusalem's Old City (terrarium z14, 10 m grid): the ground inside the walls rose about 9 m within 120 m of the north wall, and house blocks placed on it stood above the wall-walk and hid every landmark from it.
- Hypothesis: terrarium tiles are SRTM-derived, a surface model, so in a packed city of flat roofs they measure roofs, not streets; open spaces (the Haram esplanade) read true.
- Rule: before placing building blocks on a terrarium or SRTM grid inside a dense built-up area, smooth it 3x3 and take off an estimated building height inside the built area, feathered from its edge, but not on open squares; level a known platform at its true height; say in the hand-over that the figure is an estimate. Lidar DEMs (USGS 3DEP) are bare earth and need none of this.
- Evidence: D:/<folder>/siege_news/sets/blockout/build_sets.py (5 m off, feathered over 25 m): from the wall-walk the Dome of the Rock and the citadel then showed over the roofs as the plan expects.
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-23

## polywright-finish

### L-001 · 2026-10-11 · Generated meshes have no UVs: Roblox check fails until unwrapped
- Trigger: Fountain game GLB failed require_uvs (2026-10-11)
- Hypothesis: Hunyuan3D-2 shape output carries no UV layer
- Rule: convert --uv (Smart UV Project) after decimation, before export
- Evidence: C-20261011-1, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-002 · 2026-10-22 · A tiny broken fixture can be fixed by hand, so it tests the outcome, not the skill
- Trigger: one of three runs of action-topology never loaded polywright-finish: it parsed the 12-triangle GLB in Python and swapped the flipped triangle itself, correctly.
- Hypothesis: a fault small enough to read in the raw buffer invites a hand fix.
- Rule: grade such a case on the fixed file; use a real-size mesh when the case must prove the command is used.
- Evidence: T-20261022-1
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-22

## polywright-generate

### L-003 · 2026-10-16 · TRELLIS.2 shapes small figures well but smears their painted markings and shifts their colour
- Trigger: four jointed 13 cm toy figures meshed from clean front views: joints, claws, horns and props came out sharp and upright, but a painted white letter became a blob with a hole, painted red numbers faint smears, an embossed number two dots; a teal body came back slate blue, a teal shoulder plate dark blue.
- Hypothesis: the template crops the figure to 1024 px, so a head is a few dozen pixels wide and a marking a few; the texture stage blurs and re-saturates small details. Thin, flat parts (a shoulder plate) also grow strap-like bits from a three-quarter view.
- Rule: mesh from the front view; then erase the smear on the head's front UV islands and stand a text mesh on the face (`pw.py mark --erase --text`), and move the colour to the photo's measured medians (`--recolour`, limited by `--from-hue`, `--min-sat`, `--min-val` on dark figures). Warm TRELLIS.2 runs took 73 to 190 s (one flat plate 629 s), far under the 377 s cold run: budget the first run, not every run.
- Evidence: 2026-10-16 run on a 16 GB card, ComfyUI 0.38.2; GPU times from ComfyUI history; references/figures-for-video.md.
- Scope: skill (Step 2.5)
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-16

### L-002 · 2026-10-11 · Run templates as saved; Pixal3D output leans with the camera
- Trigger: ComfyUI's TRELLIS.2/Pixal3D template is in the editor's format and there is no server endpoint to convert it; the browser route could not reach the local server; the first result leaned sideways
- Hypothesis: the editor format maps widget values to inputs in definition order (plus a seed's control value and a dynamic combo's sub-values), so the host's /object_info is enough to convert it; Pixal3D reconstructs pixel-aligned in camera space
- Rule: pass the template file to `pw.py gen --workflow` (ui_to_api); when the server rejects a graph, read its node_errors (pw.py prints them); level Pixal3D output before finishing
- Evidence: C-20261011-3, tests/test_pw.py UiToApi, the 331 s run, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-001 · 2026-10-11 · ComfyUI has the TRELLIS.2 nodes but not their weights
- Trigger: object_info on a 0.38.2 host listed Trellis2* and Pixal3D* nodes; models/ had none of the template's files (2026-10-11)
- Hypothesis: Native nodes ship with ComfyUI; models are separate downloads
- Rule: Check the template's model list before promising TRELLIS.2; offer Hunyuan3D-2 or a download (the user's call: several GB)
- Evidence: R-20261011-1, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

## polywright-print

### L-001 · 2026-10-11 · Solidify with even offset makes kilometre spikes at sharp corners
- Trigger: Known Blender issue 110057; seen on car meshes in an earlier printing pipeline
- Hypothesis: Even offset divides by the cosine of the corner angle
- Rule: use_even_offset False, thickness_clamp 1.0, offset -1 (inward) in pw.py printable
- Evidence: C-20261011-1, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-002 · 2026-10-11 · A voxel remesh tiles flat faces as finely as curves
- Trigger: an action eval made two plain 40 mm boxes printable and got 381k triangles in a 19 MB STL (T-20261011-3)
- Hypothesis: the remesh voxel follows the model size, not its shape, and collapse decimation keeps flat areas dense up to the triangle cap
- Rule: after the final decimation, dissolve coplanar faces (0.5 degrees) and triangulate; undo it if the solid breaks (thin organic parts)
- Evidence: C-20261011-3, confirmed 2026-10-11 (boxes 488 triangles, fountain unchanged and watertight)
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-004 · 2026-10-17 · Image-to-3D figures come out of printable hollow
- Trigger: the first wall-thickness check, on a TRELLIS.2 toy figure made printable at 60 mm, found 74% of the surface under 0.9 mm; rays through the legs crossed four walls 0.3 to 0.5 mm thick with air between
- Hypothesis: the generator's mesh is a thin double-walled shell open through gaps of 0.5 to 1 mm, so the voxel remesh keeps both walls, and the cavity is joined to the outer surface, so keeping the largest part does not drop it (a fully closed cavity was already dropped)
- Rule: after the remesh, voxelise, seal gaps up to 1 mm, flood the outside and fill what it cannot reach when that is over a tenth of the volume; check wall thickness after every printable on a generated model. Seals of 0.25 and 0.5 mm left 51% and 27% thin
- Evidence: C-20261017-1; figure 1.76 to 3.43 cm3, thin 74% to 4.8%; test_printable_fills_a_hollow_shell. Amended C-20261017-2: measure the air as cells reachable through the gaps but not once sealed; counting the whole sealed inside sent a solid terrain slab through the fill and broke it
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-17

### L-003 · 2026-10-11 · Re-ground after thickening, before clamping a flat base
- Trigger: a flat terrain sheet made printable came out with 59,198 non-manifold edges and 0 volume (wiki verification run)
- Hypothesis: the model was grounded before the inward solidify, which pushed the sheet 1.2 mm below z=0; the clamp then flattened the whole slab into one plane
- Rule: measure and move the model back to z=0 after the remesh, then clamp; test with an open flat sheet
- Evidence: C-20261011-4, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-005 · 2026-10-17 · The default base cut shaves models whose bottom is already flat
- Trigger: two overlapping boxes made printable at 40 mm came out 26.07 mm tall instead of 26.67 mm; `steps` said "flat base: clamped below 0.60 mm" although the bottom was a flat box face
- Hypothesis: `--base-cut-mm 0.6` always removes 0.6 mm from the lowest point, whether or not the base needs flattening
- Rule: for code-CAD or box-like inputs with a flat underside, pass `--base-cut-mm 0`; candidate fix: skip the clamp when the lowest 0.6 mm already holds a flat face covering most of the footprint
- Evidence: rerun with `--base-cut-mm 0` gave 26.667 mm and 22.518 cm3, the exact union volume (9.5 units3 x 13.33^3)
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-17

## polywright-references

### L-003 · 2026-10-16 · An edit model follows a colour word over the picture
- Trigger: clean views of a toy edited from its photo with "olive-green" in the prompt came back khaki olive; the photo's plastic measured teal (median RGB 61,118,123, hue 185 degrees). The same suite drew a human face under a faceless toy head in every face close-up, painted the front marking on the back of the head in most back views, and turned an embossed number red in one side view.
- Hypothesis: the text conditions colour and anatomy more strongly than the reference latent, and "face" or "portrait" asks for a human face.
- Rule: measure the photo's colour (median hue, saturation, value of the subject's pixels) and say that or no colour at all; colour-match the chosen view to the photo before meshing; skip face views for faceless figures; take markings only from the front view.
- Evidence: 2026-10-16 reference suites for four figures and five accessories (FLUX.2 Klein 4B edits); references/figures-for-video.md, "Failure modes".
- Scope: skill (Step 2)
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-16

### L-001 · 2026-10-11 · A no-shadow prompt still produced a cast shadow
- Trigger: Z-Image Turbo, 'no cast shadow' in the prompt, fountain reference 2026-10-11
- Hypothesis: Product-photo wording pulls in a ground shadow
- Rule: Keep background removal in the path (pw.py gen uses rembg when installed) and do not reject an otherwise good reference for a soft shadow
- Evidence: T-20261011-1, confirmed 2026-10-11
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-11

### L-002 · 2026-10-12 · A designed prop's reference sheet comes from a model, not from prompts
- Trigger: a film's spear: five text-to-image rounds gave half the head per seed (an S-prong without the crescents, or crescents without the S); the owner then gave six notes (swept forward, tips parallel to the head, the fan sheet's proportions, a trigger, missing wings in two views) and each was a seconds-long rebuild and re-render.
- Hypothesis: a generator samples a plausible object near the words; a model is the object, so every view agrees and each note changes only what it names.
- Rule: when a designed prop fails twice as text, build it (polywright-blender L-003) and render the sheet from it: side (raised 10 to 15 degrees for paired parts) and top orthographic on flat mid-grey, Cycles on the CPU, composited with PIL. Keep each superseded sheet with a version suffix so the owner can point at one ("v5 is good").
- Evidence: 2026-10-12 film session: the spear's build, render and camera-match scripts and sheets v1 to v5c, kept in the owner's private notes.
- Scope: skill (Step 2b)
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-10-12

## polywright

### L-010 · 2026-10-22 · Recalculating normals fixes AI meshes' flipped faces, but only on welded topology
- moved 2026-11-18 (budget): [ai-docs/notes/polywright-learnings-archive.md](../../ai-docs/notes/polywright-learnings-archive.md)

### L-011 · 2026-10-22 · A scatter behind the far side shows only in some framings
- moved 2026-11-18 (budget): [ai-docs/notes/polywright-learnings-archive.md](../../ai-docs/notes/polywright-learnings-archive.md)

### L-012 · 2026-10-23 · crowd.blend holds only the last frame's pose: render extra passes inside the frame loop
- moved 2026-11-18 (budget): [ai-docs/notes/polywright-learnings-archive.md](../../ai-docs/notes/polywright-learnings-archive.md)

### L-013 · 2026-10-23 · crowd PNGs differ byte for byte between identical runs: compare decoded pixels
- moved 2026-11-20 (budget): [ai-docs/notes/polywright-learnings-archive.md](../../ai-docs/notes/polywright-learnings-archive.md)

### L-014 · 2026-10-23 · `pw.py bpy` swallows a script flag that shares a name with its own options
- moved 2026-11-20 (budget): [ai-docs/notes/polywright-learnings-archive.md](../../ai-docs/notes/polywright-learnings-archive.md)

## polywright-blender (2026-11-01 to 2026-11-14)

### L-010 · 2026-11-14 · Candidate: warm and cool two-sided light for sheet renders
- Trigger: a modelling book lights review renders with a warm key on one side and a cool fill on the other.
- Hypothesis: it may read better than the current flat sheet light.
- Rule: not adopted; adopt only after a side-by-side judged test on real sheets.
- Evidence: none yet (books track 2026-11-14).
- Scope: global
- Status: candidate · helpful 0 · harmful 0 · last_confirmed 2026-11-14

## polywright (2026-11-20)

### L-023 · 2026-11-20 · A lock eased like a move only holds at its end
- Trigger: a Screen Position Lock over the whole shot left the subject 0.21 off its screen point on early frames; smoothstep eased the lock in from zero.
- Rule: in `pw.py camplan`, locks (Screen Position Lock, Horizon Lock) hold from their start; moves ease. Give a lock `"easing": "smoothstep"` only to blend into it.
- Evidence: tests/test_camplan.py screen-lock case, max uv error 0.21 before, under 0.02 after.
- Scope: skill
- Status: active · helpful 1 · harmful 0 · last_confirmed 2026-11-20

Archived 2026-11-17 to save install size (full text in the repo at ai-docs/notes/polywright-learnings-archive.md, not installed):
- L-022 · 2026-10-25 · Turning off anti-aliasing is not enough for an exact-colour pass: dither adds +-1 noise
- L-021 · 2026-10-25 · A crowd blockout cut down to two figures keeps crowd defaults that hide them
- L-020 · 2026-10-24 · A bank or dyke along a path is one swept profile, not a row of boxes
- L-019 · 2026-10-24 · An inverse-depth pass with a near limit below the nearest surface comes out flat
- L-018 · 2026-10-24 · Take a UI's text bands from its layout file, not from a rule of thumb
- L-017 · 2026-10-24 · At sprite size a thin beam crossing a cylinder's silhouette reads as going through it
- L-016 · 2026-10-24 · A camera fitted to ground diamonds gives the ground scale, not the building's on-screen size
- L-015 · 2026-10-23 · A 16-bit RGBA PNG from Blender reads back as 8 bits in Pillow and imageio; write data passes as TIFF
- L-014 · 2026-10-23 · A game's sprite camera is in its ground diamonds; fit it, do not guess an isometric angle
- L-009 · 2026-10-22 · From behind, the default camera merges the enemy line and its reserves into one band; raise it and aim past the enemy
