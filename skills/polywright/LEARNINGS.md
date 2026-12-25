# Learnings: polywright

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md. Retired entries go to LEARNINGS-ARCHIVE.md with a reason; long entries kept but moved out of the install go to ai-docs/notes/polywright-learnings-archive.md.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first. Trigger and Hypothesis are required.

## Active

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
