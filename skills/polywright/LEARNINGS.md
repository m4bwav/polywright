# Learnings: polywright

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md. Retired entries go to LEARNINGS-ARCHIVE.md with a reason; long entries kept but moved out of the install go to ai-docs/notes/polywright-learnings-archive.md.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first. Trigger and Hypothesis are required.

## Active

### L-030 · 2026-12-26 · `name-the-pose`: the text can beat the reference picture
- Trigger: an upright rocket's side render was repainted lying flat by all four seeds (overlap 0.21 to 0.31) when the text called it "a small space shuttle seen from its side".
- Hypothesis: a named thing brings its usual pose with it, and the words win over the picture.
- Rule: describe what stands in the picture ("tall, narrow, upright, nose at the top, engine bells at the bottom"), not the thing's name and view. Then compare outlines before projecting.
- Evidence: the same render, seeds and model with the new text: overlap 0.98 to 0.99 in all four.
- Scope: skill (repainting a render before pw.py project)
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-26

### L-029 · 2026-12-26 · `light-out-before-turning`: divide the painted light out, then turn the model
- Trigger: a rocket painted by L-027 had to roll while landing. Turned as it was, its bright stripe went round with the hull.
- Hypothesis: on a round body the painted light depends only on the angle to the camera, so a median over many rows gives it and leaves the details behind.
- Rule: one light curve per painting and per colour channel, divided out, and the front's curve put back at the angle after the turn. A curve of brightness alone left the rim's blue in the paint. Paint the flanks with the style sprites as references, never with the finished front: its door came along and two plates vanished (outline overlap 0.90 to 0.94, against 0.96 and 0.97).
- Evidence: 23 poses over 92 degrees; the highlight stayed left of the middle and the mean brightness changed by less than 3% per pose at the change to the front view.
- Scope: skill (references/pictures-from-models.md)
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-26

### L-028 · 2026-12-25 · `one-shot-needs-its-end`: loop sampling never renders the last pose
- Trigger: a landing rendered with `--frames N` ended before its parts had arrived.
- Hypothesis: samples at i/N are right for a loop, where the end equals the start, and wrong for a motion that stops.
- Rule: `--once` for anything that ends on a pose. Render each distinct pose once and let the 2D side repeat, hold and move it in whole pixels; travel in 3D shifts every edge by a fraction of a pixel and the sprite shimmers.
- Evidence: test_a_one_shot_ends_on_its_last_pose_and_a_loop_does_not.
- Scope: skill (pw.py directions)
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-25

### L-027 · 2026-12-25 · `paint-once-project`: let the image model paint one picture per state, then project it
- Trigger: a render with flat materials looked like plastic next to a game's painted sprites; repainting it matched them, but only as a single still.
- Hypothesis: an image model given the render as its last reference keeps the shape (outline overlap 0.95 to 0.99 with FLUX.2 Klein 4B, 4 steps) but draws new details on every run, so frames painted one by one crawl.
- Rule: one painting per state that shows other surfaces: the closed model with the parts in front hidden, and the open one. Hidden parts must be left out of the render, or their paint lands on the hull behind them. Pick a painting by its overlap first, its look second.
- Evidence: 38 poses from two paintings; at most 9 of about 2,600 hull pixels changed between poses with a still hull; test_a_painting_lands_back_on_the_model_and_follows_its_parts.
- Scope: skill (pw.py project)
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-25

### L-026 · 2026-12-25 · `bone-sphere`: a rigged glTF brings a 2 m sphere into the scene
- Trigger: a walking figure came out small, 9 px above its own shadow, with every gate green. `inspect` called the 1.81 m figure 2.81 m tall.
- Hypothesis: Blender's importer draws bones as an "Icosphere" kept in the collection glTF_not_exported, which is hidden from renders but not from a list of the scene's meshes.
- Rule: `load()` deletes it. When measuring what a render shows, skip objects whose collections are switched off for renders. Try every new command on a rigged file, not only on props.
- Evidence: test_a_rigged_glb_leaves_the_importers_bone_sphere_out; Blender 5.2.1.
- Scope: skill (every command that loads a glTF)
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-25

### L-025 · 2026-12-25 · `gltf-plays-one-clip`: Blender imports every clip of a glTF and plays only the first
- Trigger: a GLB with two animated parts rendered with one of them standing still; exit code 0, all gates green.
- Hypothesis: the importer stores each clip as a muted NLA track and makes the first one the active action, so sampling frames shows that clip alone. A character asked to walk may stand idle.
- Rule: in a file with several NLA track names, unmute the one wanted and clear the active action, or refuse and list the names. Never take the frame range from all actions.
- Evidence: `play_clip` in pw_bpy.py; test_a_file_with_several_clips_needs_one_named_and_plays_that_one; Blender 5.2.1.
- Scope: skill (pw.py directions; any command that samples frames)
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-25

### L-024 · 2026-12-25 · `normals-need-raw`: a normal pass rendered through "Standard" is gamma-encoded
- Trigger: a flat top face came out as (170, 220, 220) where (128, 218, 218) was right.
- Hypothesis: the Standard view transform writes linear values through sRGB, which bends every vector but the extremes. Edges found in such a pass still work, lighting does not.
- Rule: view transform Raw for a pass an engine reads as vectors. `pw.py sprite` still writes its normal pass through Standard (its line pass is tuned on it): do not light a sprite with that one.
- Evidence: test_the_nose_points_where_the_facing_says_and_light_and_shadow_stay checks (127.5, 209.5, 225.2) at 50 degrees.
- Scope: skill (pw.py directions, sprite)
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-25

Archived: L-008, L-007, L-006, L-001, L-002, L-006, L-005, L-004, L-003 in [ai-docs/archive/polywright-learnings-2026-10.md](../../ai-docs/archive/polywright-learnings-2026-10.md); L-023, L-010, L-011, L-012, L-013, L-014 in [ai-docs/archive/learnings-2026-10-all-skills.md](../../ai-docs/archive/learnings-2026-10-all-skills.md).
