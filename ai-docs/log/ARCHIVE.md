# Log

Append-only. Newest last.

## 2026-10-11

- Owner's request: an evergreen "ultimate 3D modelling" plugin that agents and other plugins call when they need a model of a real or imagined thing, for games, prints, AI video and business use; research forums, AI practice, academics, the latest and the time-honoured; Blender tooling; push the repo and do the modernisation steps.
- Five research agents wrote ai-docs/research (reality capture, generative 3D, Blender and tooling, craft and academics, AI agents and 3D). Originals with machine specifics are kept in the owner's private notes; the repository copies are generalised.
- Named the plugin polywright ("meshwright" is taken by two 3D projects). Design: decisions/2026-10-11-hub-and-contract.md.
- Built pw.py and pw_bpy.py, seven skills, references, companions and evals; tests (22 unit and Blender tests, ten recipes) pass with Blender 5.2.1 and with the bpy 5.2.2 wheel on Python 3.13.
- Proven end to end: a neighbourhood park and Central Park's Bethesda Terrace through `place` (bugs found and fixed: unclipped ways, inside-out terrain block dropped by the Manifold union, enclosing areas missing from box queries, multipolygon stitching, water over islands, lidar noise on water); a generated fountain (Z-Image reference, Hunyuan3D-2 mesh in 100 s, Roblox GLB passing check after UVs, watertight 80 mm print, 3MF accepted by Bambu Studio's CLI).
- Recipe tests caught two Blender 5.x changes the research missed: Workbench `show_shadows`, and multilayer EXR needing `media_type` first.
- Pushed to github.com/m4bwav/polywright (public). CI: structure on three OS x Python 3.9/3.14, a Blender job with the bpy 5.2.2 wheel (needed Mesa EGL: PR #1), and the budget; all green. Registered the seven units in the evergreen catalog; installed it from the owner's local marketplace.
- Headless trigger evals (`claude -p`, fresh sessions, Skill calls as evidence): 17/28, then 23/28 after explicit descriptions (0.1.1); every decoy passed both times. On Windows, Python's subprocess needs the full path to `claude.cmd` (shutil.which); a bare "claude" fails with WinError 2 and looks like zero invocations.
- Action evals in a throwaway clone: print passed and found the flat-face tessellation problem (fixed with a guarded planar dissolve); capture ran pw.py correctly without loading the skill because the prompt named the command (prompt rewritten).
- Not tagged: tagging and publishing a release wait for the owner's go-ahead.

## 2026-10-11 (release, TRELLIS.2, wiki)

- Owner approved: release v0.1.1, download the TRELLIS.2 models, and saved the wiki's first page. Released v0.1.1, then v0.1.2.
- The wiki's verification run against the published 0.1.1 found `--version` printing 0.1.0, `printable` crushing open flat surfaces (base clamp before re-grounding), and a ten-minute planar dissolve; fixed in 0.1.2 (PR #3) with a regression test and a VERSION check.
- Downloaded the seven TRELLIS.2/Pixal3D template files (14.5 GB) into the local ComfyUI. The browser could not reach the local ComfyUI, and ComfyUI has no conversion endpoint, so pw.py gained `ui_to_api` (PR #4): the unmodified template ran. GPU times: TRELLIS.2 377 s (upright, best detail), Pixal3D 329 s (camera frame, tilted), Hunyuan3D-2 99 s. Another session's video job held the GPU queue for about 25 minutes; it was left alone.
- Wiki: 11 pages, all outputs from the verification program against 0.1.2, gates clean, live check clean (notes/2026-10-11-github-wiki.md).


## 2026-10-11 (Blender on macOS and Linux)

- Owner did not want to install Blender on the Mac by hand. The Mac refuses SSH (port 22), so macOS was tested on GitHub's macOS runner instead (public repo, free): new CI job `blender-app` installs the Homebrew cask and the Linux tarball, runs `tests/check_discovery.py` (the install-folder search must find it with PATH and env vars ignored for the decision) and `tests/test_pw.py`. Both green: macOS found `/Applications/Blender.app/Contents/MacOS/Blender` (5.2.1), 24 tests in 186 s including render; Linux found `~/blender-5.2.2-linux-x64/blender`.
- Also run locally in WSL (Ubuntu 26.04): Blender 5.2.2 tarball unpacked in `~`, discovery, test_pw.py (24) and test_recipes.py (10) pass.
- download.blender.org answers 403 to curl from the home PC (with or without a browser user agent); the official mirror https://mirrors.ocf.berkeley.edu/blender/release/ works. The CI step tries blender.org first and falls back to that mirror.

## 2026-10-13: pw.py crowd (army blockouts for AI video)

- New `pw.py crowd`: two armies of low-poly soldiers with offset walk cycles, rendered per frame to inverse depth (one range per shot), a side mask, clay and OpenPose skeletons; one mp4 per pass, camera.json, joints.json, sheet.png. Reason: video models fail at crowds; the owner wants Blender to carry the crowd and the model to paint it. Research: cinewright ai-docs/research/2026-10-13-battle-crowd-compositing.md.
- Verified: 240 figures, 81 frames, four passes at 832x480 in 81 s on the CPU (Blender 5.2.1, Windows 11). The depth video drove MiniMax H3 through Fun ControlNet Union 2.0 on a 16 GB card (608x352, 56 frames, 27 to 36 s): formation, direction and timing followed the blockout. Wan VACE untested.
- Defaults were derived, not fixed, after three bad previews (polywright LEARNINGS L-004): camera distance from reach and lens, depth range from nearest ground to farthest figure over the whole shot, clash gap from both sides' speed.
- Checks: tests/test_pw.py 28 OK (two new crowd tests), check_skills ok, budget YELLOW: installed skills folder 380 to 418 KB (green to 400), all from the new code.

## 2026-10-16: pose passes leave out hidden face points; two-fighter previs recipe

The owner asked to update polywright with whatever helps, after a study of driving a duel's video from a 3D blockout (cinewright research note 2026-10-16-fight-3d-route). A two-fighter previs built from the crowd mannequins found that the crowd pose pass draws a nose and eyes on figures seen from behind, which tells a pose control the figure faces the camera. Fixed: `hidden_face_points` in pw_bpy.py (nose and eyes once turned away, an ear behind the head), joints written as (-1, -1), skipped by `draw_pose_frames`. The new test also found `--passes pose` alone failing for want of its output folder; fixed. Reference "Two fighters (previs)" in crowd-blockouts.md, lesson L-005. `pw.py duel` stays unbuilt until the first H3 test with figures in the control shows it pays.

## 2026-10-16: real figures as video references (turnaround, mark, lineup)

A run that turned four photographed toy figures and five accessories into TRELLIS.2 meshes for an AI video found three gaps, now commands: `pw.py turnaround` (grey eye-level reference pictures from a textured mesh), `pw.py mark` (generated textures drift in colour and smear painted letters and numbers: recolour to the photo's measured medians, erase the smear on the head's front UV islands, stand a text mesh on the face, real size) and `pw.py lineup` (figures on a table with teams on fixed sides: colour, clay, inverse depth, team mask, looped control videos). `manifest` gained `--review` and resolves a relative `--add-output` inside the asset folder; `gen` says how to reach a server on another port. Reference page references/figures-for-video.md, lessons hub L-006, generate L-003, references L-003. Open: whether a still lineup depth control freezes the action in a fight (the owner's next render tests it). Budget stays YELLOW: installed skills 425 to 469 KB (green to 400, red at 800).

## 2026-10-17: evals harness, wall thickness, hollow shells, levelling, roofs

- `tests/run_evals.py` (new): the eval cases headless through `claude -p` with the checkout loaded by `--plugin-dir` and the installed copy switched off by `--settings`; Skill calls in the stream-json trace are the evidence. Trigger and decoy cases three times each: 80/87 ($29). Misses: generate trigger-1 named a drawing that did not exist (case fixed, `tests/fixtures/dragon.png`), blender trigger-1 answered from memory (description names the removed OBJ importer), references fired on a wrapping-paper decoy once (description excludes flat patterns), finish trigger-1 went to the hub once. Rerun of those four: 24/24 ($10). A decoy that loaded the ComfyUI image skill ran a real 12-minute GPU job, so trigger runs now cannot run commands or write files.
- `pw.py check`: wall thickness measured for print targets (inward rays from area-weighted surface points, the 3D-Print Toolbox method, written fresh: the toolbox is GPL). 20,000 points on a 400k-triangle figure in about 6 s.
- Its first real run found that `printable` made a TRELLIS.2 figure hollow: 74% of the surface under 0.9 mm, legs as tubes with 0.3 to 0.5 mm walls. The generator's mesh is a double-walled shell open through 0.5 to 1 mm gaps; a fully closed cavity was already dropped as a separate part, this one is joined to the outside. Fix: voxelise, seal gaps up to `--seal-mm` 1, flood the outside, fill what it cannot reach when over a tenth of the volume (1.76 to 3.43 cm3, thin 4.8%). Seals of 0.25 and 0.5 mm left 51% and 27% thin. Grooves narrower than the seal fill too; `--hollow` skips.
- `pw.py convert --level`: largest flat convex-hull face within 45 degrees of down turned down. The Pixal3D fountain of 2026-10-11 stood up by 17.7 degrees in 9 s. `--tilt-deg` for a known angle.
- `pw.py place`: Simple 3D Buildings (OSM wiki, edited 2026-10-15): min_height, building:min_level, building:part replacing outlines, gabled/hipped/pyramidal/skillion roofs on the minimum rectangle (others mapped), 3.2 m storeys and a 30 degree pitch as own defaults. A European old town: 229 buildings, 82 roofs, 11 left flat (not rectangular). Its print tile unions through the voxel fallback with 62 non-manifold edges, the same with flat roofs: owed.
- Sibling pointers to the folder contract merged by subagents in fresh clones: threewright #9, cinewright #48, roblox-agent #14 (also fixed its link check, red since 2026-10-13), unity-agent #12, and a private image-generation skill.
- TRELLIS.2 resolutions not run: the GPU held another session's job.

## 2026-10-17: release 0.2.0

- Owner's go-ahead ("yes, do all the things"). Version 0.2.0 in plugin.json and pw.py; tag v0.2.0 publishes the zip through release.yml.

## 2026-10-17: wiki for 0.2.0

- Wiki updated for 0.2.0 (wiki commit aa2bf87; live: 11 pages, 0 failures); its extended verification program found a `printable` regression on terrain sheets, workaround `--hollow`: [notes/2026-10-17-github-wiki.md](../notes/2026-10-17-github-wiki.md).
- printable fix: the fill counted the solid's own inside as air (found by the 0.2.0 wiki verification: a park sheet came out open). Air is now cells reachable through gaps but not once sealed; the park case is back to 4,610 triangles, watertight, 2.28 cm3; the TRELLIS.2 figure still fills (3.43 cm3).

## 2026-10-17: topic pages from the sibling plugins' research; private-name scrub

- Six pages, drafted from the research each sibling plugin did for its own 3D page (threewright, roblox-agent, unity-agent, cinewright, the image side, the printing side) and written from polywright's side: finish `web-threejs.md`, `roblox.md`, `unity.md`; hub `film-and-video.md`; references `images-for-3d.md`; print `supports-and-slicing.md`. R- and C- entries per skill; one pointer line in each SKILL.md; linked from engines.md, dfam.md, reference-kit.md, crowd-blockouts.md, figures-for-video.md and generators.md.
- targets.json advice updated from that research (numbers unchanged). Found while reading the Unity draft: the game-unity advice said Apply Scalings "FBX All" while pw_bpy.py writes FBX Units Scale; the code was left alone and the advice now says what pw.py writes, with a 1 m cube import test as the judge.
- Scrub: film and toy names, the owner's name in a ruling, a private skill and marketplace name and absolute drive paths replaced by generic wording ("a film", "one toy figure", "the owner's private notes"). New guards in tests/check_skills.py (DRIVE_PATH, PRIVATE_NAMES); run against the old main they report 26 problems, all fixed here. One false positive found and fixed narrowly: a time regex in pw.py (two digits, a colon, a backslash) read as a drive path, so a backslash before the drive letter no longer counts. The research notes' example paths now use placeholders (`D:/<scan>/`).
- Released 0.2.1 (fill fix, topic pages, scrub).

## 2026-10-17: wiki for 0.2.1

- Wiki updated for 0.2.1 (wiki commit 8363f76; live: 11 pages, 0 failures): the terrain regression entry is now "fixed in 0.2.1", printable runs without `--hollow`, new reference pages listed on The-Skills; verify output saved over the 2026-10-17 one ([notes/2026-10-17-github-wiki.md](../notes/2026-10-17-github-wiki.md)).
- Action and outcome evals, three runs each on 0.2.1: 42/42 graded, crowd 3/3 by hand ($16.16); outcome baselines without polywright 20/21 ($5.26), so the outcome cases do not discriminate (owed).

## 2026-10-17: pw.py duel

- `pw.py duel` (owner's go-ahead, "plan then PR"): two posed fighters in a set through the shot's camera, clay, Canny, depth, thick-blade depth and pose controls from one JSON file, generalised from a film's previs prototype; example run end to end in 35 s; plan and result in [plans/2026-10-17-pw-duel.md](../plans/2026-10-17-pw-duel.md).

## 2026-10-22: 0.3.0 release PR merged

- PR #23 had no conflict with main; its structure checks failed because `pw.py` VERSION was still 0.2.1 while plugin.json said 0.3.0. Bumped VERSION, all checks green, merged (1c08f96). Not tagged or published yet: that waits for the owner.

## 2026-10-22: artwright-judge hand-off PR merged

- PR #24 conflicted with main in skills/polywright/CHANGELOG.md (its C-20261022-1 and main's C-20261019-1 both sat on top); kept both, newest first. The auto-merged root CHANGELOG had put the contract.md line into the released 0.3.0 section, so it moved to a new "Unreleased" heading. Checks green, merged (b55b985).

## 2026-10-22: books track 7 (Blender books)

- From the book-learnings build (Ai/books/plugin-learnings, track 7, notes `blender-polywright.md`). Built: `pw.py inspect --topology` and topology warnings in `check` for game, web and AR targets; `convert --fix-winding`; `crowd --scatter`; MP4 through Blender when ffmpeg is missing; sixteen 2.7x-era trap rows; nine recipes in two new files; polywright-finish references/topology.md. Rulings J1-J9 in [decisions/2026-10-22-books-track7.md](../decisions/2026-10-22-books-track7.md).
- Real data: 22 meshes (13 image-to-3D outputs, a downloaded car, a house, a web template model, Blender primitives). Flipped faces in 9 of 13 AI meshes, all cleared by recalculating normals and by `--fix-winding`; the car has 479,007 of 971,730 faces stacked on another; UV spread over 2.5 on 3 of 10 UV-mapped meshes. Every real game or AI mesh was triangles, so the pole rule is not a target rule.
- Found on the way: `transform_apply(scale=True)` applies location and rotation too (blender L-007); Smooth by Angle unapplied comes out all smooth, measured by (position, normal) corners, not vertices (blender L-008); `pw.py bpy` cuts the middle of long bake output, so probes write JSON.
- Not built (J1, J7, J8): one-render passes inside `crowd`/`duel`/`lineup`, the animation principles in `duel`, Boids, headless tracking, a `--lines` pass.
- Checks: check_skills ok; test_pw 56 OK; test_recipes 20 OK; budget YELLOW as before (installed skills folder 668 KB of 800; largest reference still bpy-recipes.md). Evals T-20261022-1: action-scatter 3/3 (baseline also 1/1, the copy holds the repo), action-topology 2/3 (one correct hand fix).
## [2026-10-22] index | rebuilt (7 entries)

## [2026-10-23] test | Mist against inverse depth on H3
- `crowd` (608x352, 73 frames, clash, push) rendered depth; a wrapper added a real Mist pass to the same per-frame Cycles render (depth unchanged byte for byte). Through H3 (0.6/0.4, seeds 11 and 23) the owner picked the Mist render blind both times. film-and-video.md updated; L-012 (crowd.blend holds only the last pose). Owed: `crowd --passes mist` built in.
## [2026-10-23] index | rebuilt (7 entries)

## [2026-10-23] build | crowd --passes mist
- `mist` is a crowd pass now (mist_output in pw_bpy: Mist pass over the shot's range, 1 - mist, File Output 16-bit grey, set as the compositor only for the Cycles frame, renamed per frame). A 17-frame crowd before and after: depth, mask, clay and pose pixel-identical; file hashes differ even between two runs of the old code (Blender's eXIf chunk, L-013). Contact sheet clipped 16-bit frames to white; fixed. Test `test_crowd_mist_pass_beside_unchanged_depth` (fails when the inversion is removed).
## [2026-10-23] index | rebuilt (7 entries)

## [2026-10-24] build | scene illustrations: framecam and scene
- Generalised one loading-screen illustration's working scripts (a scene built around a mill model): `pw.py framecam` (stdlib grid search over position, aim and lens; screen boxes, keep-in-frame, keep-out-of-bands, a size measure; projects once per position and aim and zooms per lens) and `pw.py scene` with its Blender half `scripts/pw_scene.py` (clay, beauty, depth, normal, id, line, optional repainted sky, `scene.json`; `sweep` and `ribbon` importable by build scripts). `bpy_action` takes a script path now.
- Design choices: the depth range is measured with a 48x27 ray grid when the preset has no `depth_near_m`/`depth_far_m` (L-019); the Blender test checks that `scene.json` projections match `pw.pinhole`, so framecam's cameras land where the render puts them. Lessons L-018 (text bands from the real UI), L-019, L-020 (sweep banks).
- Checks: check_skills ok; test_pw 67 OK (7 new); test_recipes 20 OK; budget YELLOW as on main (installed skills folder about 756 KB of 800, hub SKILL.md about 3,270 tokens). Version 0.5.0 in plugin.json and pw.py; not tagged. Evals not re-run.
## [2026-10-25] evidence | second Mist test: a duel through crowd
- `pw.py crowd --ranks 1 --cols 1 --action clash --cam 0,-9,1.7 --aim 0,0,1.0 --move truck --gap 5 --far 30 --passes depth,mist,clay`, 608x352, 73 frames; H3 (the H3 helper script, 4-step LoRA, Fun ControlNet Union 2.0 at 0.6 ending 0.4), seeds 11 and 23; files and blind pairs in <video output>/depthtest2 (key outside it). Both controls held the blockout almost equally; owner's blind pick still to come. Crowd defaults for two figures and the hint fix: L-021. Video-helper side: the H3 script uploads controls under their own name with overwrite, so every pw.py run's depth.mp4/mist.mp4 replaces the last one in ComfyUI's input folder (copy to a unique name first).

## 2026-10-25: rendering books (round 2 books track 17)

- From the round 2 books track (CGPP 3e, Gambetta). `pw.py crowd` mask pass: Workbench AA off still left 6,322 off-colour pixels a frame from dither; with `dither_intensity` 0 too, none (L-022). Depth and clay frames compared pixel for pixel against the old code on a 9-frame clash: identical; masks differ by 110,089 pixels (the blended edges).
- `pw.py texture --delight`: on a checkerboard under a 3:1 light gradient, block means over whole checker periods varied 157% before and 4.4% after; test added.
- LOD switching by projected size (2 px rule) in the finish references; Unity's `LOD.screenRelativeTransitionHeight` (0-1) checked in the scripting reference. polywright-references names `--delight` and the limits of photo normal maps.
- Skipped: `pw.py lods` switch estimates (Y2), an opt-in hard depth for crowd.

## 2026-10-26: wiki for 0.5.0

- Wiki updated from 0.2.1 to 0.5.0 with the wikiwright skill (owner-approved pass): new sections for duel, spritecam, sprite, framecam, scene, topology, crowd Mist, reserves, side B, two figures, texture --delight; 11 pages changed. Program and output: notes/2026-10-26-wiki-verify.py and .out.txt (67 sections, run against the release zip, two runs stable). Details, the shipped-doc inaccuracies and three small findings: notes/2026-10-26-github-wiki.md.
- Found: the CHANGELOG's Unreleased section holds changes that are in the v0.5.0 tag and zip (PR #34), and 0.3.0 was never tagged.
- Checks: check_skills ok; test_pw 69 OK; test_recipes 20 OK; budget YELLOW (767 KB). Wiki: check 0 errors, outputs 76 checked 0 missing, snippets 0 missing, tells 0 strong.

## 2026-10-26: 0.5.1 wiki-findings follow-up prepared

- Fixed crowd's refusal flag names at the CLI boundary, keeping duel JSON-key messages unchanged. Its existing test now runs without Blender. Preserved and documented duel result fields and inspect's edge-based watertight semantics; expanded their existing regression tests.
- Corrected README counts, eval history, CI and video dependencies; moved shipped PR #34 changes under 0.5.0 and marked 0.3.0 untagged. Updated stale HANDOFF release state.
- Prepared version 0.5.1. Validation, merge, release and wiki verification are pending. The hub's research freshness check remains due; no skill triggers or routing changed.

## 2026-10-26: 0.5.1 local validation

- All commands exited 0: check_skills (7 skills), test_pw (69 tests, 254.870 s), test_recipes (20 recipes, 40.115 s), budget and git diff --check. Blender-backed paths ran, including the flipped-face regression. Existing unclosed-file ResourceWarnings were not changed.
- Installed skills folder 768 KB (YELLOW, red limit 800), descriptions 1,053 tokens, hub SKILL.md 3,272 tokens, largest reference 3,915 tokens. No trigger or routing changes, so paid skill evals were not rerun.
- Wiki edits are being prepared from the verified tests and unchanged 0.5.0 examples; published-zip verification follows the release. Hub research remains due since 2026-10-25.

## 2026-10-26: 0.5.1 release and archive verification

- PR #37 merged as 7b589304. GitHub release v0.5.1 is live, with its zip and a green release workflow.
- The wiki verifier downloaded the published zip and exited 0 with empty stderr. Reviewed the version, restored crowd flag dashes, duel clip duration/fields, flipped-face topology and exact mask colours against its output. Numeric wiki examples remain unchanged.
- Wiki diff/gates, publication commit and the docs-only publication PR remain pending. Research freshness remains due; no runtime or skill-routing changes were made after validation.

## 2026-10-26: 0.5.1 wiki published

- Wiki published as d2d34b150e9a7a48852b302d33f8db699264377f: https://github.com/m4bwav/polywright/wiki. PR #37 is merged; release v0.5.1 and its verified GitHub zip are live.
- Final gates: check 11 pages, 0 errors; outputs 76 checked, 0 missing, 3 skipped; snippets 4 blocks, 66 commands, 0 missing, 7 skipped; prose 0 strong, 64 weak; live 11 pages, 0 failures, 73 anchors, 0 broken. Diff against 0.5.0: 67 sections, 64 unchanged, three expected changes.
- Released-zip transcript preserved as notes/2026-10-26-wiki-verify-0.5.1.out.txt. Documentation-only publication PR follows; no source changes after validation.
- The local plugin install stays blocked by another session's uncommitted shared-clone edits, which were left untouched. Hub research remains due since 2026-10-25; no unsupported freshness claim or registry publishing.
## [2026-10-26] index | rebuilt (8 entries)
## [2026-10-26] index | rebuilt (8 entries)

## 2026-11-09: 0.6.0 interior shells and critique rules

- `pw.py inspect --interior` and `convert --drop-interior` (pw_bpy `interior_faces`, `drop_interior`): one voxel grid (256 along the longest side) over every face, flood from the border through empty cells, a face is interior when none of its samples lies within two cells of the outside. bmesh deletes those faces, so UVs and vertex groups stay. Idea from StableGen's "Make Solid" (GPL-3.0), re-implemented with no code copied.
- Measured on three TRELLIS.2 outputs of about 0.7M triangles: a figure 697,900 -> 581,265 (116,635 interior), a hammer 698,861 -> 691,388 (7,473), claws 675,903 -> 661,108 (14,795); 1.1 to 1.9 s for the count, 4 to 5 s for the whole convert. Six-view renders before and after differ in under 70 pixels per view; the sheets looked the same.
- Dead end: sealing gaps by one cell (dilating the surface before the flood), or reaching only one cell, removed visible outer faces (speckled holes on shoulders, 313k to 470k faces dropped). Gaps are left open now: a hole lets the flood in, so an open mesh keeps its faces.
- Large faces need dense samples (k up to 2 x grid per edge) or the flood leaks through them; the nested-cube test caught it.
- polywright Step 4 critique: region by region reference -> model -> difference -> fix, checks never close a look defect, four fix rounds then deliver the best checkpoint (after blender-asset-studio, MIT). Part-interpenetration check parked in the plugin backlog.

## 2026-11-11: Works with section

Added a README "Works with" section and a wiki Works-with page covering artwright, threewright, cinewright, historywright, grindwright, taken from the real handoffs in both plugins' skills (askwright and tokenwright added where they fit). Part of a cross-plugin pass on the owner's request that each pairing be described from both sides.

## [2026-11-14] update | README Works with: fractalwright (new public plugin), mirroring its own section

## [2026-11-15] refresh | evergreen upkeep of 7 skills: Blender 5.3 (2026-11-10) and OrcaSlicer 2.5.1 logged; 5.3 test re-run owed, 5.2 LTS stays default; no SKILL changes

## [2026-11-17] build | Hand-painted texturing: 11 candidates tested headless on 5.2.1 and scored; recipe handpaint-base + finish route line in 0.6.9. Ucupaint 3.0.2 operators look headless-capable from source, untested (install waits on the owner). Installed size at the 800 KB yellow limit.
## [2026-11-17] ask | Ucupaint install question put on askwright set ask/handpaint-ucupaint (one question, guess: throwaway config folder). Nothing else left in the hand-painted work until he answers.
## [2026-11-17] build | Ucupaint 3.0.2 installed (owner's answer: normal profile; online access is off, so installed from the GitHub release zip with `extension install-file -r user_default -e`). Bakes need a VIEW_3D context override in --background; y_bake_channels is deregistered in 3.x, use bake targets. Recipe handpaint-ucupaint shipped in 0.6.10 (PR #66). Hand-painted track closed.
## [2026-11-20] build | `pw.py critique` (0.6.16): per-region silhouette diff against reference views, worst regions ranked, fix rounds capped in a ledger. Technique-harvest verdict #14 (post 1x9z82z). `--align bbox` hides a missing top part as a proportion change; use `--align width` (or height) to locate it.
## [2026-11-20] build | 0.6.17: `pw.py convert`/`lods` --clean-first --verify (RemeshingAgent, arXiv:2611.20533, written fresh). On a 699k-tri generated GLB (UV seams split by the glTF importer): plain collapse at 1% opened 8,869 edges and made 847 parts from 7; clean-first + verify passed on weld 1e-4 of the diagonal (1 open edge, 515 non-manifold = input, 7 parts, Chamfer 0.00052). At 0.5% no weld passes: exact-weld collapse floors near 5,100 faces and the 1e-3 weld adds 243 open and 77 non-manifold edges, so verify exits 1 and keeps the 1e-3 try (Chamfer 0.00085). Plain decimation now warns on tearing.
## [2026-11-20] build | 0.6.18: `pw.py camplan` (FilmFlow, arXiv:2610.30753, written fresh): overlapping timed camera operations to camera.json, camplan.blend and a framing PASS/FAIL; crowd and duel take --camera-file. Planner in scripts/pw_camplan.py (stdlib), Blender side act_camtrack/act_camplan/camfile_set in pw_bpy.py; tests/test_camplan.py (also run by test_pw.py). Locks hold from their start (L-023). Budget: installed 796 KB after moving hub changelog 11-10..11-18, L-013/L-014 to ai-docs and pointing six sibling MAINTENANCE.md files at the hub one (~31 KB saved). Next headroom: pw.py itself (206 KB) is the mass.
- 2026-11-22: render --cull --mannequin, snap, light added (harvest 1y2w5yy). light on a 695,741-tri generated GLB: 19,957 tris, winding mismatches 11 -> 0, 4K bakes 66 s CPU, 108 s total. Installed size now exactly 800 KB (yellow edge); sibling changelog entries to 2026-11-20 moved to ai-docs/archive/changelogs-2026-11-10-to-2026-11-20.md.
