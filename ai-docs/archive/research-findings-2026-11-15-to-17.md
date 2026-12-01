# RESEARCH archive: findings 2026-11-15 to 2026-11-17, all skills

Full text moved out of the installed skills folder on 2026-12-01 to keep it under the 800 KB budget. Headings stay in each skill's RESEARCH.md.

## polywright-blender

### R-20261117-3 · 2026-11-17 · Ucupaint 3.0.2 run headless
- Installed from the GitHub release zip (no-auto-update build) into Blender 5.2.1 with the owner's OK. Headless: y_quick_ypaint_node_setup, y_new_layer, y_bake_to_layer (AO, CURVATURE) and y_bake_all_targets run under a VIEW_3D context override; y_bake_channels is deregistered (Bake.py, "Deprecated"). Source: https://github.com/ucupumar/ucupaint/releases/tag/3.0.2. applied: recipe handpaint-ucupaint, trap line. Ucupaint: MAYBE -> KEEP as an optional route.

### R-20261117-2 · 2026-11-17 · Hand-painted texturing (Craft Reaper Ucupaint guide)
- Tested on 5.2.1: Extend margin 8 reaches 8 px past islands; pointiness flat on low poly; `image.project_edit` fails headless. Ucupaint 3.0.2 (GPL-3, ucupumar/ucupaint, Blender >=4.2) operators run from bpy per its source, untested here. Notes: ai-docs/research/2026-11-17-hand-painted-texturing.md. applied: recipe handpaint-base.

### R-20261117-1 · 2026-11-17 · Previs fact lists and live rig animation
- VibePrevisBench (https://arxiv.org/abs/2611.15789): agents pass staging but miss spatial and camera errors they could see in their own renders; assert facts from scene data. A Reddit demo (https://www.reddit.com/r/aigamedev/comments/1xtgir8/) animated a rigged character through Blender MCP; video only. Track: subject. applied: SKILL Step 4 line, recipe animate-rigged-character, mcp-bridges line.

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- Blender 5.3 (2026-11-10): native Gaussian splat import/render (PLY, SPZ, glTF), layered compositor, optional Blender Projects, Principled BSDF dispersion, DLSS 4.5 denoiser. Recipes not yet re-probed on 5.3; check https://docs.blender.org/api/current/change_log.html for 5.2 to 5.3 API breaks. Apply Transform on splats reportedly corrupts attributes (secondary source, unconfirmed). Track: subject. Source: https://developer.blender.org/docs/release_notes/5.3/core/ . m 0.4. applied: none (re-run tests/test_recipes.py on 5.3 owed).

## polywright-capture

### R-20261117-1 · 2026-11-17 · Blender 5.3 released
- Release announcement https://www.blender.org/download/releases/5-3/ (2026-11-10; page 403 to a script fetch, claim via HN and the 5.3 notes): splat import native. applied: splats.md row marked released.

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- Blender 5.3 imports and renders Gaussian splats natively (no export yet): a local viewing route beside splat-transform. RealityScan, COLMAP: nothing new. Track: tooling. Source: https://developer.blender.org/docs/release_notes/5.3/core/ . m 0.4. applied: none (note; point in SKILL after a 5.3 probe).

## polywright-finish

### R-20261115-1 · 2026-11-15 · Quiet check
- Quiet (thin pass); glTF, meshopt, KTX2, Roblox, Unity import: nothing new found; tooling: nothing new; testing: nothing new. m 0.

## polywright-generate

### R-20261115-1 · 2026-11-15 · Quiet check
- Quiet; hosted Meshy 7.1 and Tripo H3.1 seen only on aggregators (unconfirmed); no new open-weights model past TRELLIS.2 / Hunyuan3D 2.1. tooling: nothing new; testing: nothing new. m 0.1.

Older findings (2026-10): [ai-docs/archive/research-findings-2026-10.md](../../ai-docs/archive/research-findings-2026-10.md).

## polywright-print

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- OrcaSlicer 2.5.0 then 2.5.1 (2026-11-14): plug-ins, parametric CAD, texture mapping, Bambu H2C/A2L; 2.5.1 slicing fixes. CLI/3MF changes unverified. Bambu Studio: nothing past 2.8.4 beta. Track: tooling. Source: https://github.com/OrcaSlicer/OrcaSlicer/releases . m 0.3. applied: none (note).

Older findings (2026-10): [ai-docs/archive/research-findings-2026-10.md](../../ai-docs/archive/research-findings-2026-10.md).

## polywright-references

### R-20261115-1 · 2026-11-15 · Quiet check
- Quiet; tooling: nothing new; testing: nothing new (Blender 5.3 version bump only). m 0.

Older findings (2026-10): [ai-docs/archive/research-findings-2026-10.md](../../ai-docs/archive/research-findings-2026-10.md).

## polywright

### R-20261117-1 · 2026-11-17 · Testing: VibePrevisBench and an asset aggregator
- VibePrevisBench (https://arxiv.org/abs/2611.15789): 242 previs tasks in Blender, checked against hidden scene facts and a VLM screen check; agents look at their renders but fail to fix errors. Fact-list rule added to polywright-blender Step 4. Running the benchmark needs Docker and paid VLM calls: not run. m 0.5.
- patch.gg toolbox (https://www.reddit.com/r/aigamedev/comments/1xt0uwn/): vendor claim of ~50k aggregated assets with CLI/MCP search; licences per source store, sign-in to download. Added to routes.md as unverified. applied: routes.md row.

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- Blender 5.3 released 2026-11-10 (not LTS; Vulkan default on Windows). pw.py verified on 5.2.1 only; re-run Blender tests on 5.3 before claiming it. Track: subject. Sources: https://developer.blender.org/docs/release_notes/5.3/core/ . m 0.3. applied: none (5.2 LTS stays the pinned default; 5.3 test run owed).

## polywright-generate

### R-20261128-1 · 2026-11-28 · Practice: paid request recovery (blender-game-skills, MIT, majidmanzarpour)
- After a timeout or unclear submit to a paid generator, find the earlier task id and poll it before paying for a new request; retry transient errors with bounded backoff, and only the failed stage.
- magnitude: minor

## polywright

### R-20261121-1 · 2026-11-21 · Sources: vinish.dev free 3D models and the big free libraries
- vinish.dev/free-3d-models (fetched 2026-11-21): 469 models, 42 categories, GLB/glTF/OBJ/STL, no login, "Every model is original, made by vinish.dev, and free for personal and commercial projects under CC BY 4.0". No AI disclosure either way. Verdict: usable with credit; small solo site, so record author and URL in the manifest.
- Added rows for Poly Pizza, Smithsonian 3D, NASA 3D, BlenderKit and store free sections from recall; flagged in routes.md to confirm at use.

### R-20261120-1 · 2026-11-20 · Subject: camera operation plans (FilmFlow)
- FilmFlow (https://arxiv.org/abs/2610.30753, CC BY 4.0, no code): a shot is a JSON list of 22 camera operations with overlapping intervals; translations add, angles add (aim, pan, tilt, roll), radius and focal ratios multiply, orbit and dolly before truck and pedestal, smoothstep easing; defaults dolly 0.72/1.35, orbit 28, pan 20, tilt 15, zoom 50 mm, frame subject 0.65. Ablations: sequential-only and no critic each cost about 0.05 probe score; no framing metric in the paper. applied: `pw.py camplan` with our geometric framing check in place of the VLM critic. magnitude: minor
