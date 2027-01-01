# Research: polywright-blender

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Driving Blender 5.x from agents: headless runs, API traps, tested recipes, MCP bridges, other 3D tools per OS. Tier `moderate`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- Blender 5.2 LTS (2026-07-14, supported to July 2028); 5.3 out about 2026-11-11 (Vulkan default on Windows and Linux; no remesh, Solidify or STL export change, R-20261218-1).
- A Python error inside `blender --background --python` exits 0 unless --python-exit-code is given (verified 2026-10-11).
- 5.x traps: wm.* importers, no Collada, BLENDER_EEVEE, no bgl, renamed Principled sockets, slotted actions, Geometry Nodes inputs through mod.properties.inputs, show_shadows, multilayer EXR through media_type.
- Two MCP servers (official Blender Lab 1.0.3, community mcp-for-blender 2.1.9) both run unsandboxed code on port 9876.
- Ten recipes in references/bpy-recipes.md pass in Blender 5.2.1 (tests/test_recipes.py, 2026-10-11).

- Animation renders (R-20261225-1): Blender's `-a` with Placeholders loses the frame a kill interrupts, a kill during a write can leave a half file under its final name (rarely: 1 frame in 120, R-20261225-2), and Blender's own OptiX animation denoiser did not beat OpenImageDenoise per frame.

## Open questions

- Which official Blender Lab MCP tools have _for_cli variants usable headless?
- Does pw.py's discovery find Blender on macOS (/Applications) and Linux (snap, tarball)?
- Can CI run Blender tests through the bpy wheel on Python 3.13?

## Search plan

Subject:

- blender.org/download/releases/5-3 and later: Python API changes
- developer.blender.org release notes (behind a browser check: use search snippets plus local probes)

Tooling:

- mcp-for-blender and Blender Lab MCP releases
- `path:SKILL.md bpy` on GitHub; skills.sh `blender`

Practice:

- Blender Artists and Blender Stack Exchange on LLM scripts; HN `blender mcp`

Testing:

- tests/test_recipes.py on each new Blender LTS

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

Entries before 2026-11-15: [archive](../../ai-docs/research/archive-polywright-blender-research.md).

### R-20261231-5 · 2026-12-31 · UVs: margins that eat the map, and faces that share it (Valenza, Kuhn, Caudron; Guevarra)
- Books: Enrico Valenza, Christopher Kuhn, Romain Caudron and others, *Blender 3D: Characters, Machines, and Scenes for Artists* (module 2, ch. 10: mirrored halves on one UV space spoil an uneven bake and turn lettering round); Ezra Thess Mendoza Guevarra, *Creating Game Environments in Blender 3D* (ch. 4: look for shared areas after an automatic unwrap). Both rules were measured before they went in.
- `uv.smart_project` packs with `margin_method="SCALED"`: the margin grows with the number of islands. Ours was 0.02. On 53 public models the middle one had 11% of the map in use, with 0.003 it was 40%. Characters of about 1,000 islands kept 3 to 7%, and 32 to 39% with `FRACTION` at 2/1024, which leaves at least 4 texels between islands at 1024.
- A colour field with a known value everywhere, baked at 1024 and read back at 20,000 points: with the old margin 1.2 to 9 times the error of the new one on eight models (a fox of 576 loose faces 0.027 for 0.005, a soldier 0.045 for 0.005).
- `pw.py light` at 4096 px: a generated mesh went from 5% of the map in use to 26%, a clothed character from 19% to 29%; two more characters at 8,000 triangles hardly moved (28% to 33%, 34% to 33%).
- FRACTION has a limit of its own: with 60,000 loose triangles 0.05% of the map was left, with 150,000 the packer wrote UVs up to 10.4 and shrank four fifths of the faces to nothing. So `smart_uv` in `pw_bpy.py` looks at the result and cuts the margin to a quarter until it fits. Thirty boxes at a scale of 100,000 and more came out at UVs of 870,000 whatever the margin (at 10,000 all was well), so the last try is SCALED at 0.003: 64% of the map. On 27 more public models the map in use was 0 to 41% before and 7 to 70% now, more on every one.
- Shared area matters as the books say: the same field baked into a model's own mirrored UVs came back wrong by 0.08 to 0.20 where faces share a cell, and by 0.002 to 0.05 elsewhere (values from 0 to 1). On public models sharing is normal (mirrored uniforms, colour palettes), so `inspect --topology` reports it and `check` does not warn.
- The angle limit stays at 66 degrees: of 45, 66 and 89 (the books disagree), 66 used the most map in the middle of 53 models (40% for 35 and 39), and 89 made texel density uneven (p95/p5 3.6 for 1.5).
- Tried and left out: naming small loose parts of a rig with mixed weights (eyes, teeth, plates): 19 of 49 public files were named, most of them for boots, knuckles, belts and a tongue that are meant to bend. Flat normals where a bake hit a back face: in `pw.py light` 6% of the surface of a generated mesh, 61 to 64 degrees off as baked and 85 or more when made flat; of seven cage distances from 0.05 to 2% of the diagonal our 1% gave the fewest.
- magnitude: minor

### R-20261231-4 · 2026-12-31 · Feet that stay put, one element per layer, dead EEVEE names
- Books: Sam Brubaker, *Realizing 3D Animation in Blender* (2024; ch. 8); Sammie Crowder, *Shading, Lighting, and Rendering with Blender EEVEE* (2022; ch. 4, 9, 12); Michelangelo Manrique, *Blender for Animation and Film-Based Production* (2015; nothing taken). Tried in 5.2.1.
- Crowd figures (`pw.py crowd`): ankles within 5 mm of the ground slid 8.17 m on 7.80 m of march, 13.02 on 12.00 (advance), 28.14 on 29.99 (charge). With feet placed first and the hip moved over them: 0.13, 0.16, 0.31. Coming to a stand moved a joint at 167 m/s for one frame, now 7. Not tried: whether a video model driven by the depth pass shows the difference.
- Layers, mean difference in 255 to a single render (ball behind a pillar on a floor): the text in the scenes file has the numbers; stage excluded instead of holdout 1.0 in Cycles. A second check (mirror and glass, two lights, nested collection, depth of field, smoke): Cycles no more than its noise in all seven; EEVEE 0.05 without ray tracing, 0.4 to 0.9 with it (the element's underside), and smoke came in twice.
- EEVEE volume range: a smoke cube had the same error at 32, 64 and 128 samples with 0.1 to 100 m as with its own depth, 3.8 when the range ended inside it. World fog, 64 against 256 samples: 9.7 of 255 with any range while `use_volume_custom_range` is off, 2.1 with it at 0.1 to 100 m. So the book's advice holds for world fog only, and behind a switch.
- Magnitude: 0.3

### R-20261231-3 · 2026-12-31 · Simulation Zone without a window
- Book: Siemen Lens, *Procedural 3D Modeling Using Geometry Nodes in Blender*, 2nd ed. (2025; ch. 13 to 21, for Blender 4.5), tried in 5.2.1 with a point emitter.
- Points at frame 40: 80 after a jump, 880 when the range starts at 30, 1,920 stepped from 1 or baked, also after saving and opening again. `simulation_nodes_cache_calculate_to_frame` returned PASS_THROUGH in the background and helped nothing. With Delta Time the lowest point after 1.5 s is at -0.96 with 24 frames a second and -1.00 with 48, but twice as many points are born.
- Proximity to a cube 4.5 m away: 0.000 while it is an instance, 4.500 realized. Instances on a ball, angle to the surface normal: 93 degrees in the median with yaw only and with the raw normal, 2.5 with the `Rotation` output (Align Rotation to Vector the same).
- Magnitude: 0.2

### R-20261231-2 · 2026-12-31 · Five rules from two Blender books, tried in Blender 5.2.1
- Books: Michael Bridges, *Blender 5 Best Practices* (2026; ch. 1, 9, 10); Jan van den Hemel, *Blender Secrets: Modeling, Booleans, Low Poly, Cables and Pipes* (2025; p. 122-124, 320-322, 463-514).
- Piles: ten touching crates, moved after 60 frames in crate sizes. 30 cm: BOX 0.00, hull 0.01, hull with `use_margin` at the default 0.04 14, MESH 112 (margin off as well), with 200 substeps and 50 iterations 3,560. 3 cm: 23 with 10 substeps, 0.005 with 60. Drums, bricks and L shapes gave the same order. MESH bricks with margin 0.001 and 3 mm between them: 0.01. `rigidbody.bake_to_keyframes` fails its poll in the background.
- Cable, 2 m, ends moving, over a bar: Hooks above Cloth 2.00 m long at the end, Cloth above Hooks 3.20 m with the ends exactly on their objects both times; edges without faces 0.24 m deep in the bar.
- Part on a curved surface, height wanted 0.040: Shrinkwrap 0, the book's Surface Deform bind 0.0397 to 0.0403 on a saddle and on bumps and 0 to 1.13 on a ball, one ray per vertex 0.0400 on all three; also on a scaled torus and a monkey head.
- Even fog cube, 16 samples: noise 0.0031 at any step rate, 0.0010 biased, same mean. Checked on clumpy fog under an area lamp (error against 2,048 samples): 0.0062 at any step rate; biased 0.0049, 0.0043 at step rate 0.1, 0.0091 and 5% too bright at 10.
- Checked on other inputs: a wall of 57 bricks stands with BOX and hull at 24 and 60 frames a second, with MESH it flies apart; crates on a passive MESH floor rest 0.040 m above it at every size. The part laid on a surface now follows the target's modifiers and stays outside when the target's normals are flipped.
- Tried and left out: Shrinkwrap or copied normals after a hole in a cylinder (32 sides: a plain EXACT cut is off by 2.4 degrees in the median, copied normals ruin the hole's walls); a guard on `--fbx-bake-axes` for rigs (six public rigs came back in the same pose either way, Blender only; its tooltip says it is known to break armatures); the switch of a Child Of constraint (needs no Set Inverse from Python; a script can write the matrix per frame).
- Magnitude: 0.2

### R-20261230-1 · 2026-12-30 · Reduced soft-body motion for games
- Summary: the post proposes simulating soft tissue offline with finite elements, keeping the main deformation shapes and replaying them in Unity; no code or numbers given. Own tests on a dome, a block and a tail against a finite-element simulation, RMS error over the swing of a stiff part: walk 0.18 to 0.20, hard landing 0.25 to 0.32; one jiggle bone with the best weights and its own gain per axis 0.28 to 1.10; eight fresh cases by an independent check 0.15 to 0.48 against 0.52 to 0.91; a tuned four-bone spring chain on the tail 0.80 and up. What mattered: training with hard stops on every axis (without it the landing left 0.66 on the dome and 2.38 on the block; walks and the tail did as well or better without), acceleration applied as a kick, frequency refined past a 9 % grid, squares of the first two shapes fitted together with the springs, and turning like-sized principal components to the angle where single springs fit (an ear that bends both ways: 0.74 to 0.14). What did not: more springs per shape and channels for the outward pull of spinning (both fitted noise). Turning at 0.7 of the slowest spring's rate or more breaks it (0.65 to 0.78). Blender 5.3.1's soft body with Goal is a poor source (0.45 to 0.50 left on its own training clips). Unity 6000.6.8f1 with glTFast 6.14.1: negative and above-1 weights work and the clamp setting is off by default; shapes and frame exact on a bare and a skinned mesh, with an empty turned (90, 0, 0) under the bone.
- Sources: https://www.reddit.com/r/TopologyAI/comments/1yx6z6k/nextgen_body_physics_on_a_realtime_performance/ ; https://doi.org/10.1145/1073204.1073300 (abstract only) ; http://www2.eecs.berkeley.edu/Pubs/TechRpts/2021/EECS-2021-30.html ; https://docs.unity3d.com/ScriptReference/PlayerSettings-legacyClampBlendShapeWeights.html
- Magnitude: 0.2 (new scripts; nothing on record changes)

### R-20261225-3 · 2026-12-25 · Thin objects on uneven ground (squirrel-view-opus-5-6)
- summary: Blender 5.2.1, own scenes, share of each object's underside, mean of 9 objects. Origin on the surface: 0.63 (twigs), 0.45 (3 cm leaves), 0.39 (7 cm leaves, rough ground) is more than 0.5 mm inside the soil. Tilted to the slope and lowered to first contact: 0, but 0.68, 0.75 and 0.95 hang more than 3 mm over it. Ground shaped round them as well: 0 inside, 0.44, 0.60 and 0.83 over 3 mm, within 1 mm 0.27, 0.15 and 0.09 against 0.11, 0.05 and 0.01 lowered; steepest 1.22 to 1.91 on ground of 0.98 to 1.93. An independent check on seven more scenes (coins, twisted strips, twigs with side twigs, thick leaves) found 0.000 to 0.001 inside, and that a bank limit on the absolute slope eats ground steeper than 0.92: the limit now applies to the change only, and a coin on a 45 degree slope stays 0.8 mm from the soil (5.1 before). For stones lowering is enough.
- track: subject, practice
- sources: https://github.com/Zambrini/squirrel-view-opus-5-6 (commit 58a137c, MIT)
- magnitude: 0.2
- applied: recipe soil-round-objects

### R-20261225-2 · 2026-12-25 · An independent check of the animation scripts
- summary: Blender 5.3.1. Kills, 5 runs of 24 frames with 6 kills each, readable frames: `-a` with Placeholders 98 of 120, `-a` with Overwrite off 119, render_lots.py 120. temporal_clean.py on a third scene (hall, with a tumbling object): +1.1 dB at 4 samples, +0.6 at 16, +0.2 at 32, -0.4 at 64, so 1.1 to 3.1 dB at 4 and -0.4 to -1.7 at 64 over three scenes. Camera at rest: 42.27 to 42.25 dB with a fixed seed, +1.46 dB with an animated one; with a moving camera the fixed seed cost nothing (+1.09). Strong depth of field: +0.19 with Depth, +0.23 with Mist. No Vector pass and Blender's Mist range (5 to 30 m): +0.26 with Mist, +0.96 with Depth. With motion blur at 4 samples: Depth +0.96, Mist with a range past the scene +1.09, Mist with Blender's range -0.26; so Depth is the default. Blender 5 reads `{name}` in an output path as a template and `{{` as a brace: `{resolution_x}` in a folder name silently writes elsewhere, an unknown name is an error. It prints nothing while a frame renders. A thread of a script does run during a render, so a closed stdin can end Blender with its driver. Simulations that are not baked come out wrong when a new process starts in the middle.
- track: subject, practice
- sources: own measurements
- magnitude: 0.2
- applied: scripts/render_lots.py, scripts/temporal_clean.py, recipe first-person-camera, SKILL.md step 4

### R-20261225-1 · 2026-12-25 · Long and low-sample animation renders, camera keys (squirrel-view-opus-5-6)
- summary: measured in Blender 5.3.1 on own scenes. Killed renders: `-a` with Placeholders lost 5 frames in 6 kills, `-a` without them kept 1 unreadable frame in 6 kills during a write, Overwrite on rendered 67 to 75 frames for 24. Temporal averaging through the known camera, per region against a 4,096-sample render (display values): on raw frames it stays 5.6 to 6.4 dB below OpenImageDenoise per frame; after OpenImageDenoise it gains 3.1 and 1.9 dB at 4 samples, 0.6 and 0.6 at 16, and loses 1.6 and 1.7 at 64; surface flicker falls 57, 51, 34 and 36 %. Going from 4 to 16 samples gains 5.4 to 5.6 dB. Before the denoiser it gained nothing (0.0 and 0.1 dB). Blender's own animation denoiser (`cycles.denoise_animation`, OptiX with motion passes) scored 0.8 to 2.0 dB below OpenImageDenoise per frame. Dividing by the albedo pass first helped at 16 samples and hurt at 4, where that pass is noisy itself. Focus pulls: see the recipe.
- track: subject, practice
- sources: https://github.com/Zambrini/squirrel-view-opus-5-6 (commit 58a137c, MIT)
- magnitude: 0.3
- applied: scripts/render_lots.py, scripts/temporal_clean.py, recipe first-person-camera

### R-20261218-1 · 2026-12-18 · Blender 5.3 and MCP bridges
- summary: Blender 5.3 is out (about 2026-11-11): Vulkan is now the default backend on Windows (not ARM) and Linux, plus the new gpu.capabilities.ray_query_support_get(); no change to remesh, Solidify or STL export was found, so 5.2 LTS stays the tested target and the recipes stand. mcp-for-blender is now published on PyPI as blender-mcp 2.0.0 (renamed); dcc-mcp-blender (in-Blender Streamable HTTP) and blender-studio-mcp are new third-party options, none adopted. Practice/testing: BlenderWorld and AgentReconArena benchmarks (see polywright:R-20261218-2).
- track: subject, tooling
- sources: https://developer.blender.org/docs/release_notes/5.3/eevee/ ; https://pypi.org/project/blender-mcp/ ; https://pypi.org/project/dcc-mcp-blender/
- magnitude: 0.2
- applied: none (note; check Vulkan-default against headless background renders when 5.3 is installed)

### R-20261212-1 · 2026-12-12 · Blender 5.3 Material Lighting nodes (EEVEE)
- Summary: 5.3 adds Light Evaluation (inputs Position, Normal, Roughness; outputs Factor, Mask, Direction, Distance; mode DIFFUSE or GLOSSY), Light Info (Color, Power, Position), Shadow Raycast, Light Accumulation (Diffuse, Glossy, Transmission Light and Color, Weight) and a LIGHT type on Attribute and Vector Transform; nodes between them run once per light with no zone to place by hand. Checked headless in 5.3.1: Factor carries the light's falloff (about 1e-3 for a 400 W point light at 2.4 m, 0 to 1 for a sun) and Light Info Color excludes power, so cut bands on dot(Normal, Direction), not on Factor. Known issue from the forum: darkening when mixed with Transparent BSDF. Idea from a Reddit post (one shader, lights change the look); written fresh.
- Sources: https://www.reddit.com/comments/1yhse6o/ ; https://code.blender.org/2026/12/material-lighting-nodes-eevee/ ; https://developer.blender.org/docs/release_notes/5.3/eevee/
- Magnitude: 0.2 (new script; the 5.2 API facts stand)

### Findings to 2026-12-01
- archived 2026-12-05: [ai-docs/archive/research-findings-all-skills-to-2026-12-01.md](../../ai-docs/archive/research-findings-all-skills-to-2026-12-01.md)
