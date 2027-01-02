# Changelog

Plugin versions. Reasoned changes per skill are in each `skills/<name>/CHANGELOG.md`.

## 1.16.0 (2027-01-02)

- Fixed: `pw.py convert in out.fbx --fbx-bake-axes` put every child of a child in the wrong place, by metres in a model of two metres. The fault is in Blender's FBX exporter (3.6 and 5.2), which warns that the option is experimental; `convert` now works round it. Of 88 public models 21 had been affected, most with all their meshes. **Convert such files again.** Models without nested parts were right and stay as they were.
- FBX files with several moving parts and no rig (a door with two leaves) come out with one clip that moves them all, when each part has one action. Before, every clip moved one part alone. Rigs and parts with more actions are exported as before. FBX files no longer get leaf bones.
- `convert` to FBX names the parts below a camera or lamp: they arrive turned in Unity and in Blender, whatever the settings.
- `pw.py check FILE.fbx --target game-unity` warns before the import about a root turned by 90 degrees, a root scale (Blender's default gives 100, and root motion is multiplied by it), a single top object that moves (its clip takes the place, turn and scale of every placed copy), and clips that each move one part. `inspect` shows the same facts under `fbx`.
- polywright-finish: how an FBX gets from Blender to Unity unharmed, measured in Unity 6.6, and why Unity's Bake Axis Conversion stays off.

## 1.15.0 (2027-01-01)

- `pw.py convert --uv` puts far more of the texture on the model, and `pw.py light` does on models that fall into many islands (on others about as much as before). The gap between UV islands is now a fixed share of the map; before, it grew with the number of islands, and a character of 1,000 islands was left with 3 to 7% of its map (now 32 to 39%). With very many loose pieces the gap is cut until they fit, and `convert` says so, as it does for a model of 100,000 units and more, where Blender's own margin is used. UV layouts differ from those of older versions, so textures painted on an old layout do not fit a new unwrap.
- `pw.py inspect --topology` reports `uv_overlap` and `uv2_overlap` (share of the map that two or more faces cover: fine for mirrored or palette textures, wrong before a bake), `uv_use`, and `uv_outside` for UVs that tile.
- `pw.py check FILE.glb --rig` says how fast a character has to be moved in each walk and run clip so that its feet do not slide (`ground_speed`, with a heading and how steady the feet are). On 731 stretches of motion capture of known speed (walks of many styles, turns, stairs, runs) the middle error was 4 to 5%, nine in ten under 8%, the worst 19%, nearly always low.

## 1.14.1 (2027-01-01)

- `scanprep.py turntable` no longer accepts cameras that rest on too few matches. A check of 1.14.0 on 30 harder videos (low contrast, blur,
  noise) found 3 wrong models among the 7 it accepted, all with fewer than 28 matches in a picture. It now wants 30, and 80 before it believes
  that a table turned unevenly, and it refuses a steady model that lies more than 2 degrees from the freely fitted one (`open_by_deg`).
- `ok: true` is still no proof. On new videos made after these changes 17 of 17 accepted models were right with careful filming, and 10 of 12
  with poor filming. Give `--focal` when you know the lens: that put right the worst of the wrong ones.

## 1.14.0 (2026-12-31)

- Scans from a video (polywright-capture): `scanprep.py frames` keeps the sharpest frame of every window, `turn` finds the length of one
  turn of a turntable, and `turntable` places its cameras with COLMAP's bundle adjustment, held to one steady turn.
  On 30 rendered videos of an independent check it was right 22 times and wrong once without saying so (since fixed); COLMAP's mapper was
  right 14 times. Not yet tried on a real turntable.

## 1.13.0 (2026-12-31)

- `pw.py crowd`: figures walk and run on their feet. A foot stays where it was put down, the heel comes up at the end of a step, a charge has both feet off the ground between steps, and a rank that reaches its line comes to a stand in a quarter of a second. Before, the feet slid about as far as the figure travelled. Places, speeds, timing and seeds are as before; the legs, and so depth, mask and pose, differ from takes rendered with an older version. `--scale-b` of 0 or less is refused.
- polywright-blender: how to render one figure or effect on a layer of its own and keep its shadow, the settings that went with the first EEVEE, and the offset mode for repeated motion that travels.

## 1.12.0 (2026-12-31)

- polywright-blender: recipes for a cable between moving things (`cable-sim`) and for lettering or a panel on a curved surface (`wrap-detail`). `rigidbody-bake` is now a pile that stays up, with plain keys for an export, and says which collision shapes throw a pile apart.
- polywright-blender: three silent traps of Blender 5.2: one tight spot shrinks every bevel of an object, the volume step rate does nothing unless `volume_biased` is on, and Resample Curve stretches the step.
- polywright-blender: Simulation Zones without a window: jumping to a frame gives the first frame's state; how to bake one headless.

## 1.11.0 (2026-12-31)

- `pw.py inspect --skin` names the bones that drag a far part of the body along, such as one leg the foot of the other, and faces that join two far bones. Automatic rigs from generators do that with weights that are otherwise legal. It is a hint in `look` and changes neither `ok` nor the exit code. Capes and robes show up too.
- `pw.py skin-fix --drop-far BONES` cuts such parts loose from the bones you name.

## 1.9.0 (2026-12-30)

- Soft parts that wobble in a game (polywright-blender): `soft_sim.py` simulates a tail, ear or blob with finite elements, `soft_modes.py`
  boils the clip down to a few shape keys with one spring each, and `SoftModes.cs` plays them in Unity. For walks and hard landings it left 18 to
  32 % of the swing wrong, where a jiggle bone at its best left 28 % to more than all of it. It knows nothing of contact and fails in
  fast spins; `check` says when a clip goes there.

## 1.8.3 (2026-12-27)

- Pictures from models: paint for the inside of an open bay, prompt words that paint blotches or stray parts, and a check of the middle of a turn. No command changed.

## 1.8.2 (2026-12-26)

- Pictures from models: paint that turns now covers a body of many parts, with swinging parts, from two paintings. No command changed.

## 1.8.1 (2026-12-26)

- Pictures from models: how a painted round body can roll about its long axis while its light stays put. No command changed.

## 1.8.0 (2026-12-25)

- `pw.py project` puts paintings of a model back onto it. An image model repaints one render per pose, and every pose and frame then carries that paint, so the picture cannot change between frames. The camera is orthographic and known, so the placement is exact. Lamps can blend from an unlit picture to a lit one (`--glow`). Tried on a 38-pose lander: at most 9 of about 2,600 hull pixels changed between poses in which the hull stood still.
- `pw.py directions --once` for one-shots such as a landing or a door: the last frame is the last keyframe. A loop's sampling, still the default, stops one step short.
- `pw.py directions --pivot-px X,Y`: renders of one model with parts hidden or in other poses line up. With its legs hidden, the test model's fitted pivot moved by 2 pixels.
- `pw.py directions --sun-energy` and `--ambient`: the even light was fixed at a level that leaves pixel art pale.

## 1.7.0 (2026-12-25)

- New recipe `soil-round-objects` (polywright-blender): leaves, twigs and other thin things settle on uneven ground
  and the ground gives way round them, so none of them is part buried.
- `camplan`: a frame rate like 23.976 is kept; it was cut to 23, so picture and sound drifted 4 %.
- The `camera.json` of a shot is also the listener of `sfx.py scene` in sfxwright 0.36, for sound that follows the camera.

## 1.6.0 (2026-12-25)

- `pw.py camplan` pulls focus. A `Focus Pull` operation (also `Rack Focus`) goes to a subject, a point or a distance, and the camera takes `focus` and `f_stop`. The pull is eased in 1/distance, a subject in focus stays in focus while it or the camera moves, and `framing.json` says how many pixels the framed subject is blurred. In Cycles the predicted blur was within 0.1 pixels of the measured disc, 5 to 195 pixels wide. A focus target behind the camera is a FAIL.
- `camplan --blend` without a room starts from an empty scene, as documented: Blender's own cube, light and camera were left in it.

## 1.5.0 (2026-12-25)

Three ideas from [squirrel-view-opus-5-6](https://github.com/Zambrini/squirrel-view-opus-5-6) (MIT, a 30-second film made in Blender by code), measured and written fresh in polywright-blender:

- `render_lots.py` renders a long animation that can be killed at any moment. Killed 6 times in each of 5 runs of 24 frames, `-a` with Placeholders left 98 of 120 frames readable and skips the lost ones for good, plain `-a` with Overwrite off left 119, this left 120. So against plain `-a` the gain is mostly elsewhere: every 4th frame comes first and the whole film plays coarsely after about 30 % of the time; Blender starts again every 50 frames and gives its memory back; a frame that is suddenly black is rendered again, and a fade is kept. It records what made each frame and stops, changing nothing, at frames that other settings or another render made, until `--keep` or `--redo` says what to do with them.
- `temporal_clean.py` steadies an animation of 16 samples or fewer after Cycles' denoiser: 34 to 57 % less flicker on surfaces, and 1.1 to 3.1 dB closer to the reference render at 4 samples and 0.6 dB at 16, over three scenes. At 64 samples it makes the picture worse, by 0.4 to 1.7 dB, and it says so. The render seed must be animated: with a still camera and a fixed seed it gained nothing, with an animated one 1.5 dB. Strong depth of field cut the gain to 0.2 dB. Run before the denoiser or instead of it, as in the source, it did not beat the denoiser alone.
- Recipe `first-person-camera`: glances, a head bob locked to steps that grow longer with speed, and focus pulls in 1/distance. Keyed in metres, a pull from 0.4 to 12 m puts 24 % of its blur change into one frame; this way 6 %.

## 1.4.0 (2026-12-25)

- `pw.py directions` renders a model in 4, 8, 16 or any number of facings, with its animation, for a 2D game: one camera, one sun, one scale and one pivot pixel for the whole set; the shadow, part colours and normals as images of their own. This is how Factorio's sprites are made. pixelwright 1.49.0 (`rendersheet`) turns the folder into a pixel art sheet.
- A file with several animation clips needs `--clip NAME`; Blender alone would play the first one.
- `pw.py inspect` and `check` measure rigged glTF files right. They counted a 2 m sphere that Blender's importer adds for the bones: a 1.81 m figure was 2.81 m tall.

## 1.3.2 (2026-12-23)

- `pw.py critique` keeps its rounds per set of reference pictures. Two models that shared an `--out` folder shared one round cap: the second stopped early and was told to deliver the first one's file. Such a run is refused now and names the ledger.

## 1.3.1 (2026-12-23)

- `pw.py printable` keeps the height you ask for. The flat base came off it: a 28 mm figure was printed 27.4 mm high, and 26 mm with `--base-cut-mm 2`. Width and depth were right.

## 1.3.0 (2026-12-23)

- `pw.py partdiff OLD NEW --allow-change PART` lists what changed between two versions of a model, part by part, and exits 1 when anything outside the named parts moved, was added or is gone. For the case that an agent fixes one part by rerunning its build script. `.glb` and `.gltf` need no Blender (#132).
- `pw.py gen --workflow` puts every value of an editor file on its own input, names missing nodes and subgraphs, and records models, seeds, steps and sets; new `--unset NODE.input`. On 34 public templates 593 of 5,062 values were lost or misplaced, now 21 (#135).
- `pw.py gen` cuts out the background with a named MIT or Apache-2.0 model. It used rembg's default, which has been a non-commercial model since rembg 2.0.80 (#135).
- polywright-generate: a route to finer surface on a mesh you have (Direct3D-V3, read and not run), December 2026 models and hosted prices (#135).
- `pw.py` gives ffmpeg no standard input: a `q` there cut a video or a check short without an error, and a shell loop lost file names (#136).
- `overlaps`, `lods`, `crowd`, `duel` and `lineup` end with exit code 1 when a check failed or a file they were asked for was not written (#137).
- Values such as `-33.9,151.1` work on Python before 3.14; `contacts` and `compare` work with manifold3d 4 (#135).

## 1.2.3 (2026-12-22)

- `pw.py gen` copes with a busy ComfyUI. One unanswered request no longer ends the run: it is asked again, and no graph is queued twice. `--timeout` counts from the start of the job, so time behind other jobs no longer uses it up.
- A job that failed is reported with the node and its message, and a server that stopped or was restarted within a minute. The round trip is in the new `scripts/comfy_queue.py`, with its own tests.

## 1.2.2 (2026-12-17)

- polywright-generate: the TRELLIS.2/Pixal3D ComfyUI template loads a DINOv3 encoder under Meta's DINOv3 License (commercial use allowed; no military or weapons use; a "Built with DINOv3" notice when redistributing the weights). Rerun of both models on four images: Pixal3D faster and lighter, TRELLIS.2 stays the default.

## 1.2.1 (2026-12-17)

- polywright-references: step 4 names Comfy Tatami (Apache-2.0) for normal, height and AO from a texture photo, measured against `pw.py texture` on CC0 materials; roughness stays with `pw.py`.
- skin-fix, twist joints and rigged LODs. Step 5 points at `pw.py skin-fix` after `inspect --skin`. topology.md covers twist helper joints (how SOMA-X drives them, what dropping them costs) and keeping one skeleton across the LODs of a rigged body. Because: `inspect --skin` found faults that nothing fixed without Blender (R-20261214-1, https://github.com/NVlabs/SOMA-X).

## 1.2.0 (2026-12-13)

- polywright-generate: code-modeling.md gains "Mechanical limbs that move" (housing and rod split for telescoping parts, origins at joints, joint stops). From a harvest of The Wandering House on patch.gg, method only.

## 1.1.1 · 2026-12-13

- polywright-generate: code-modeling reference covers vehicles players ride (train cars with door openings; doors and floor left to the engine as moving parts; shared door constants). From the moving trains in gm_penn_modern 0.7.0.

## 1.1.0 · 2026-12-12

- polywright-blender: `scripts/toon_light.py` builds a light-driven toon material with Blender 5.3's Material Lighting nodes, headless (`blender -b --python toon_light.py -- --demo|--object NAME [--bands 2] [--threshold 0.5] [--rim 0.6] --render out.png`): flat bands per light on the light's colour and a rim on lights whose custom property `rim` is 1. On the demo sphere 95 % of the object's pixels sit on 4 flat levels against 24 % for a Principled BSDF, and moving the sun moves the band edge. The test skips below Blender 5.3. Idea from a Reddit post on 5.3 lighting nodes; written fresh.

## 1.0.1 · 2026-12-07

- polywright-generate: a route for add-on parts on a model that exists (armour plates, a helmet, clip-on kit) in the new `references/add-on-parts.md`: draw the add-on onto a render of the real base, split it into pieces, gate each piece picture with `pw.py critique --renders <folder> --ref front=<cut> --align width --color-weight 1` before a mesh job, one mesh per piece, fit, and a review sheet of look, bare base, front and rear. On synthetic piece pictures the gate passed a faithful redraw (0.030, 0 of 16 regions) and failed outline, proportion and colour drift (10 to 14 regions); it does not see marks moved inside an unchanged outline (0.021), and the default colour weight lets a colour swap through (0.058). Route from a solo developer's field report on r/ClaudeGameDev (ideas only; their paid image and mesh steps were not rerun).

## 1.0.0 · 2026-12-05

- 1.0: the commands, recipes and references are stable, every `# recipe:` block runs in Blender 5.2.1 under `tests/test_recipes.py`, and the size budget is under control. The designed-prop recipe (lathe, sweep, mirror) moved from `bpy-recipes.md` to the new `bpy-recipes-props.md`, so the largest reference is no longer `bpy-recipes.md` (4,100 tokens before the move, now under the 3,500 green line). `bpy-recipes-scenes.md` stays yellow at 3,627.

## 0.9.2 · 2026-12-05

- The size budget counts only what an agent reads. The installed-folder KB row is now "readable markdown in skills/, KB" (.md and .txt under skills/, evals and fixtures excluded; green 400, yellow 650, 301 KB today). Raw installed size, tracked repository size and the largest file under skills/ are info rows: printed, never yellow, red only past an accident ceiling (installed 5 MB, repository 20 MB, any file under skills/ 1 MB). No skill content changed.

## 0.9.1 · 2026-12-05

- Size budget back from red: hub SKILL.md 3,343 to 2,334 tokens (compose, sprite and scene-illustration steps moved to `references/pictures-from-models.md`); edge-wear and hand-painted bake recipes moved from `bpy-recipes-motion.md` to `bpy-recipes-texture.md` (still run by `tests/test_recipes.py`); the hub MAINTENANCE.md by-hand protocol summary replaced by a link to the published protocol; every skill's RESEARCH.md findings log to 2026-12-01 archived in `ai-docs/archive/`. Installed folder 805 (with 0.9.0) to 800 KB.

## 0.9.0 · 2026-12-05

- Hub: `pw.py specs FILE --specs brief.md [--tol 0.05] [--up z] [--unit-scale N] [--proportions]` checks a model against the 3-5 sourced real specs listed under `## Verified specs` in brief.md (length, width, height, counts such as parts); a spec without a source, an unknown name or a line it cannot read fails. `pw.py new` adds the heading. On 7 held-out 20 ft container boxes (6 wrong): `check --real-size-m` caught 1 of 6, `specs` 6 of 6, the correct box passes. Idea from Visualize by Aaryan1524 (MIT, https://github.com/Aaryan1524/Visualize), its VERIFIED_ARCHITECTURE header, written fresh.

## 0.8.0 · 2026-12-04

- Hub: `pw.py contacts FILE [--contact D] [--near D]` labels every part pair of a multi-part GLB, glTF, OBJ or 3MF as intersecting (with the overlap volume), contact, near-gap or disjoint, with the smallest gap (manifold3d's `min_gap` for closed parts, surface samples otherwise) and lists floating parts. On a geared assembly it matched forma's own `clearance()` (0.071 mm and 0.400 mm). `pw.py compare MODEL REF [--align center] [--min-iou X] [--max-h99-rel X]` gives Chamfer, Hausdorff-99, volume IoU and watertight for both. Both need trimesh and manifold3d and fail soft without them.
- polywright-generate: the forma CLI (npm `forma-3d`, GPL-3.0, run as a tool) as a code route with its exact command, and solid-modelling habits (long cut tools, small union overlap, round before shell, batched hole cuts, mm and 64 segments for printed bores). polywright-print: `contacts` in the check step.
- Ideas from a technique harvest of forma by wrong-nebula (GPL-3.0, https://github.com/wrong-nebula/forma); no code taken, everything written fresh.

## 0.7.0 · 2026-12-03

- Hub: `pw.py exposure <img|frames...> [--day] [--key low|normal] [--json out]`, a per-still exposure gate for renders and frames (ffmpeg decodes at 320x180, videos at 1 fps): p5/p50/p95, clipped %, near-white %, colourfulness, PASS or named FAIL reasons, exit 2 on any fail. Low-key frames (median luma under 0.08, or `--key low`) skip the flat and dull checks; a dead frame (p99 luma under 0.02) fails even when low-key. Idea from escapement by Leonxlnx (MIT, https://github.com/Leonxlnx/escapement), written fresh. Three blown-out stills: 3 of 3 FAIL; escapement's 10 stills: 2 FAIL (5 low-key exempted); held-out banner PASS (clipped 0.00 %), brightened copy FAIL (clipped 5.50 %). polywright-blender points at it.

## 0.6.34 · 2026-12-03

- polywright-blender: new `scripts/vdb_from_numpy.py` writes a 3D numpy field to an OpenVDB fog volume (grid `density`, voxel size and origin as a linear transform) with Blender's bundled openvdb, prints one JSON stats line, and with `--blend` saves a Volume object with an absorption shader. Method after Leonxlnx/ink-dragon (MIT), written fresh. Recipe section "Volumes from numpy (OpenVDB)" in bpy-recipes-physics.md; test in tests/test_vdb_from_numpy.py.
- Hub: size trim so the installed skills fit the 800 KB budget: cli.md lists command names only (flags: `pw.py <command> --help`) with shorter camplan, crowd, duel and critique rows; the SKILL.md crowd section points to crowd-blockouts.md; that file's untested ideas moved to ai-docs/notes/2026-12-04-crowd-blockouts-open.md.

## 0.6.33 · 2026-12-01

- Hub: `render --views auto:N` fixes from an independent check: `auto:0` is an error (N from 1 to 16); picking stops once nothing new is seen (`coverage.count` gives the views kept); visibility is two-sided like the clay render, so a plane facing down counts as seen from `top`; `coverage.fixed_each` gives each fixed view alone. Provenance lines in the pw.py and pw_bpy.py headers. Soldier.glb, figure and building numbers unchanged.

## 0.6.32 · 2026-12-01

- Hub: `uvpad --heal` and the `edge_ring_delta` warning removed; uvpad is back to its 0.6.28 behaviour. A second independent check made --heal worse (27.14 to 53.61) and it still healed clean high-frequency edges; findings kept in polywright RESEARCH.md (R-20261201-2). polywright-capture RESEARCH.md: note on accelerated Gaussian rasterization for colour-only refits.

## 0.6.31 · 2026-12-01

- Hub: `pw.py render FILE --views auto:N` picks N views by newly seen surface: 6000 area-uniform samples, BVH visibility from the front and 64 sphere directions, greedy (front first), each labelled by its nearest standard name (`~back-left-top`); `coverage` in the JSON gives cumulative % and the fixed six for comparison. Idea from CoVeR (arXiv 2609.08345, no code released), written fresh. Figure: auto:3 94.9% vs fixed six 91.9%; building: 85.5% vs 63.9%. Held-out three r186 `Soldier.glb`: fixed six 97.3%, auto:3 96.5% (half the images), auto:6 98.0%.
- Each skill's evals/evals.json now holds one case per line (same data) to keep the installed size under 800 KB.

## 0.6.30 · 2026-12-01

- Hub: `uvpad --heal PX` rewritten after an independent check found it worse on islands not aligned to the texture's detail (59.25 to 62.59), firing on clean high-frequency edges (delta 66.77, 4326 texels healed) and silently healing nothing for `--heal 999`. It now works inside out, one texel row at a time: a row heals only when most of its texels moved the same fraction toward white (or black) from the row inside, and that fraction is divided out (un-compositing, as OmniFabric does against white); a fully white row takes the inner colour. `edge_ring_delta` uses the same test (0 on clean edges); a `--heal` deeper than every island is an error. Checker build 59.25 to 52.51, clean texture untouched (healed 0), our held-out 67.00 to 4.40.

## 0.6.29 · 2026-12-01

- Hub: `pw.py uvpad MODEL --out OUT --heal PX` first replaces texels within PX of an island edge by the nearest safe-interior colour, then pads as before; without `--heal`, uvpad reports `edge_ring_delta` and warns above 24 (a washed or dark bake edge). Idea from OmniFabric's UV panel dilation (humansensinglab/OmniFabric, Apache-2.0), written fresh. Washed 2 px ring: mip-3 border error 95.58 to 24.39; held-out checker (6 islands, 3 px ring 50% white, seed 7): 67.00 to 44.88. Opt-in because healing costs a little on clean edges.

## 0.6.28 · 2026-12-01

- polywright-generate generators.md: TripoSplat, SkinTokens and DetailGen3D tested on the RTX 5060 Ti 16 GB (VRAM, time, Windows install fixes, verdicts). TripoSplat's template is a subgraph that `pw.py gen` can't convert; DetailGen3D smooths carved relief, so it is not a default.

## 0.6.27 · 2026-12-01

- Research refresh of polywright (quiet) and polywright-generate: Rodin Gen-2.5 default geometry_instruct_mode is now creative and a low-poly API exists; Hunyuan 3D 3.6 is hosted. Older findings archived to stay under the 800 KB budget.

## 0.6.26 · 2026-12-01

- Hub: `pw.py normalize IN.glb --out OUT.glb [--height M] [--ground] [--origin bottom|center]` scales to a height and puts the pivot at the feet with one new root node (stdlib, no Blender; the scale comes from world bounds so node scales count once, and a rerun composes instead of stacking). `pw.py check FILE.glb --rig` adds `pivot_grounded`, `clip_roles` (idle, walk, run and more by name, missing roles listed) and `clip_root_travel`. Ideas from Tripo's Blender add-on (MIT) and game-asset skill (no licence, ideas only), written fresh. Held-out three.js Soldier.glb: height 1.8322 to 1.8000, min-y -0.00037 to 0, roles idle/walk/run found (TPose unmatched), root travel at most 0.055 m (in place).
- polywright-generate generators.md: Tripo row refreshed for API v3 (model ids, rig version by body type with the v1.0 biped-only default trap, Studio credit estimates, knobs) and a line on idempotent paid submits. polywright-finish Step 5: Tripo rig versions and spec targets, `check --rig` and `normalize`.
- Older LEARNINGS, RESEARCH, CHANGELOG and TESTS entry text moved to ai-docs/archive (headings stay) and pw.py's usage docstring now points at references/cli.md, to keep the skills folder under 800 KB.

## 0.6.25 · 2026-11-29

- polywright-capture places.md: facade textures for OSM buildings route, street-level 360 panoramas cut with photowright 0.28.0 `phw facade` (metric, multi-view median; harvest of louis-e/orthofacade, Apache-2.0, idea only).

## 0.6.24 · 2026-11-29

- Hub: OSM buildings with no `height` or `building:levels` get a height from their building type (expected storeys, or a fixed hall height for churches, sheds, warehouses) and, for untyped and office buildings, from footprint area; the old flat 3/5/8 m defaults ran far too low. Idea from louis-e/arnis (Apache-2.0), values written fresh. Mean absolute error on OSM buildings that do carry a height: Amsterdam 8.50 to 4.35 m (n=13708), held-out NYC 24.42 to 19.45 m (n=4298), held-out Vienna 18.64 to 12.30 m (n=180).

## 0.6.23 · 2026-11-28

- Hub: `pw.py uvpad MODEL [--px 8] [--out FILE]` checks the gutter around UV islands in the base-colour texture and dilates island colours into it, the UV-padding step of threestudio's mesh exporter (Apache-2.0), written fresh with plain neighbour dilation. `pw.py light` atlas: gutter 77% filled, mip-3 border bleed 3.10 to 2.18; held-out product-viewer palette atlas 130 to 60; TRELLIS.2 GLB already padded (10.26 to 10.22).

## 0.6.22 · 2026-11-28

- Hub: `pw.py inspect FILE.glb --skin [--max-influences 4]` checks an auto-rig's weights with no Blender: verts over the bone-influence limit, unweighted verts, weight sums off 1, root offset; exit 1 on any fault. Three tests on built GLBs. Held-out on three.js example rigs: Xbot clean, Soldier 11 verts off by up to 0.02, RobotExpressive 734 of 1108 verts with float weights summing as low as 0.25 (the glTF spec requires 1; three.js renormalizes silently, other engines may not).
- polywright-finish Step 5: SkinTokens (MIT, 14 GB, GLB in, rigged GLB out) as the local auto-rig, UniRig as its predecessor, and `inspect --skin` after every auto-rig.
- polywright-generate generators.md: rows for TripoSplat (official ComfyUI template), SkinTokens, UniRig, DetailGen3D, HoloPart + GeoSAM2 and AniGen (18 GB, non-commercial CUBVH); MIDI-3D whole-scene note; SeqTex to the avoid list. All marked untested on this machine where they are.
- Harvest of the VAST-AI-Research organisation (https://github.com/VAST-AI-Research, MIT and Apache repos), written fresh from notes.

## 0.6.21 · 2026-11-28

- Hub: `pw.py critique --align world --m-per-px M --axis-col C --ground-row R [--stage blockout|forms]` renders through an orthographic camera pinned to the reference's world window and adds IoU, reference-only and model-only area, 10 band width differences and a world diff image per view; the gate passes at IoU 0.85 (forms 0.90). On a 0.4 x 1.8 m box reference, bbox alignment scored a 10% short box 0.0013 (better than the exact one, 0.0022) and could not see a 2 cm offset; world IoU 1.000, 0.972 (2.8% short), 0.882 (2 cm off), 0.900 (10% short).
- Hub: `pw.py manifest DIR --verify [--height H --height-tol 0.01]` re-imports every output and diffs tris, bone names, clip lengths, unloaded images and height against the record; `--inspect` now records bones, clips and images. A 1.75 m export of a 1.80 m brief, passed by `check`'s 10% real_scale, fails at -2.8%.
- polywright-finish and polywright-generate RESEARCH: bake lessons (name-prefix HIGH to LOW, transparent shells out of the bake, metallic through emission) and paid-request recovery (find the earlier task id before paying again).
- Ideas from blender-game-skills by Majid Manzarpour (MIT), written fresh. Install size: test runs before 2026-11-01 moved to `ai-docs/archive/`.

## 0.6.20 · 2026-11-22

- Hub: `pw.py render --cull --mannequin M` (back faces culled as game engines do, a human-height figure beside the model), `pw.py snap FILE --points pts.json` (raycast hardpoint markers onto the surface) and `pw.py light FILE --out DIR --tris N --size PX` (voxel remesh, decimate, shrinkwrap, Smart UV, bake base colour, normal and ORM into one atlas, GLB). On a 695,741-triangle generated GLB: 19,957 triangles, 0 winding mismatches (source 11), bakes 66 s on CPU at 4096 px. After a solo developer's routine on r/ClaudeGameDev (ideas only).

## 0.6.19 · 2026-11-21

- Hub routes: vinish.dev free 3D models (469, CC BY 4.0) and Poly Pizza, Smithsonian, NASA, BlenderKit and store free sections added to the find table, with a biggest-libraries line.

## 0.6.18 · 2026-11-20

- Hub: `pw.py camplan SHOT.json --check | --out DIR [--blend [ROOM.blend]]` plans timed camera operations whose intervals may overlap (dolly, orbit, truck, pedestal, follow, pan, tilt, roll, zoom, frame subject, screen lock, handheld, horizon lock) into a per-frame camera.json, a keyframed camera in camplan.blend (headless Blender 5.x) and framing.json with PASS/FAIL against a subject-height target and points in frame. `crowd` and `duel` take `--camera-file camera.json`. On a walk with follow, dolly in, a late orbit and a pedestal: subject height 0.459 to 0.573, 0 frames out, FAIL at 0.45 +-0.12; Blender's projection matches within 1e-5. Operation names, defaults and overlap rules from FilmFlow, arXiv:2610.30753 (no code released; written fresh).
- Install size: hub changelog entries 2026-11-10 to 2026-11-18 and learnings L-013, L-014 moved to `ai-docs/` (pointers kept); the six sibling MAINTENANCE.md files now point to the hub's.

## 0.6.17 · 2026-11-20

- Hub: `pw.py convert` and `pw.py lods` take `--clean-first` (weld UV-seam splits, drop dust parts, then collapse) and `--verify` (open and non-manifold edges, parts, faces within 20% of the target, Chamfer against the input; a ladder of weld distances, best kept, exit 1 if none passes). `--drop-interior` now runs before decimation, and plain decimation warns when it tears the mesh. On a 699k-triangle generated GLB at 1%: open edges 8,869 and 847 parts before, 1 and 7 after (Chamfer 0.0005 of the diagonal). polywright-finish route row names the flags. Idea from RemeshingAgent, arXiv:2611.20533 (clean before decimating, verify after), written fresh.
- October research findings (hub, finish) and polywright-blender learnings L-001 to L-009 moved to `ai-docs/` (pointers kept) to stay under the 800 KB install limit.

## 0.6.16 · 2026-11-20

- Hub: `pw.py critique` renders the model from each reference's view, scores every grid region (shape, plus colour for non-clay renders), ranks the worst regions with crop boxes and a diff image, and caps fix rounds in a ledger that names the best model to deliver. Reason: harvest of Reddit post 1x9z82z (blender-asset-studio, MIT; method only, written fresh).
- Skill changelog entries before 2026-11-10 moved to `ai-docs/archive/` (pointers kept) so the installed size stays under the 800 KB limit.

## 0.6.15 · 2026-11-19

- polywright-finish: PBR value ranges and specular aliasing (Real-Time Rendering 4e) (#75).

## 0.6.14 · 2026-11-18

- polywright-references: a blockout's depth pass can be painted with MOSS-Image depth control (layout agreement 0.84-0.89 vs 0.72). Find route: search owned packs with AssetCat before downloading or generating (17/25 hits in the top 5). Reason: harvest GPU test.

## 0.6.13 · 2026-11-18

- polywright-references: prefer per-view renders over one-prompt sheets (6/24 vs 10/24 wrong views, FLUX.3), name one-sided features with their side, render the side view from the side that shows it or write "not visible from this side", check every view, mirror a wrong view instead of re-rolling. Hub: three long learnings moved out of the install to stay under the size budget. Reason: harvest GPU test.

## 0.6.12 · 2026-11-18

- polywright-references: name each asymmetric feature (side, count) in the prompt and check it in every view. polywright-capture: ringed terrain resolution and a median plus 95th-percentile point-cloud distance check. polywright-blender: motion blur on for beauty turntables of thin lattices. Reason: technique harvest of two Reddit posts.

## 0.6.11 · 2026-11-17

- Hub: `pw.py texture` prints `seam_rank` (h, v) and warns above 90%. polywright-blender: palette-atlas and rigid-skin-boxes recipes. polywright-finish: Godot glTF loop note. polywright-references: seam_rank named in Step 4. Reason: Back To Code video (YouTube B-vI6rRxfIk), ideas re-implemented.

## 0.6.10 · 2026-11-17

- polywright-blender: handpaint-ucupaint recipe (Ucupaint 3.0.2 layer, curvature bake and bake-all run headless under a 3D-view override) and its traps. polywright-finish: route line names it. Hub: nine long learnings moved out of the install (pointers kept) to stay under the size budget.

## 0.6.9 · 2026-11-17

- polywright-blender: handpaint-base recipe (gradient, edge and face masks baked to one albedo with Extend margin, hue variant). polywright-finish: route line. Reason: Craft Reaper hand-painting guide, tested on 5.2.1.

## 0.6.8 · 2026-11-17

- polywright-blender: previs fact-list rule (VibePrevisBench), animate-rigged-character recipe, live-vs-headless line in mcp-bridges. polywright-capture: Blender 5.3 released with native splat import. Hub routes: patch.gg aggregator row (unverified). Reason: technique harvest 2026-11-17.

## 0.6.7 · 2026-11-14

- polywright-blender: curve-array and edge-wear-mask recipes (tested in 5.2.1), cutter normals before a boolean, Sky Texture plus sun warning, scatter vertex budget. polywright-finish: bevels as baked normals. Hub routes: scatter pointer. Reason: books track (two Blender modelling books).

## 0.6.6 · 2026-11-12

- crowd-blockouts: LTX-2.3 3DREAL clay-to-real note (strong-v2 over light; crowds stay on the depth route). Reason: technique harvest 2026-11-12.

## 0.6.5 · 2026-11-12

- polywright-references: ISO 17840 rescue sheets in the vehicle row. references/cli.md: `place` prefers LoD2 CityGML and a 1 m DGM where a state publishes them. Reason: technique harvest 2026-11-12.

## 0.6.4 · 2026-11-11

- `pw.py overlaps`: intersecting boxes in a scene dump (JSON of name, min/max or center/size, group, filler). Filler that crosses a feature and feature-vs-feature clashes are reported apart; touching is not a clash. First user: madnesswright's generated Project Nexus rooms (struts across doors, crates in doorways).

## 0.6.3 (2026-11-10)

- polywright-generate: orbit-video splat route (H3 orbit LoRA, COLMAP, Brush); pseudo-views only, props morph.

## 0.6.2 (2026-11-10)

- polywright-finish: de-light tested on TRELLIS.2 with no gain (no pw.py delight); drop interior shells before any AO bake.

## 0.6.1 (2026-11-09)

- polywright-finish: "de-light the base colour" bake step, marked untested (after Effigy, MIT).
- polywright-generate: Idol row (one image to a splat, Apache-2.0, gated deps); polywright-capture splats.md points to it.
- Research notes: review on the game ground (open question), Idol, Effigy.

## 0.6.0 (2026-11-09)

- `pw.py inspect --interior` counts faces no path from outside reaches (the hidden shells image-to-3D meshes carry); `pw.py convert --drop-interior` deletes them by an exterior voxel flood fill, keeping UVs and skin weights. polywright-finish and polywright-generate say to drop them before rigging, baking or printing. Idea after StableGen's "Make Solid" (GPL-3.0); re-implemented, no code copied.
- polywright Step 4: list look defects region by region (reference, model, difference, fix); passing checks never close a look defect; cap fix rounds and deliver the best checkpoint with what is left. After blender-asset-studio (MIT).
- crowd: `--stab` and `--stab-max`, spears that enter side B figures, which then fall.

## 0.5.3 (2026-11-02)

- polywright-blender: context, selection and re-runnable-script traps; 5.x key reads through the slot channelbag; auto-exec and drivers; parent-keep-transform, F-modifier motion, drivers (new bpy-recipes-motion.md) and armature-bind recipes; image-map colour space and node layout; temp_override and modal rules for live sessions. After Acampora, Python Scripting in Blender (2023); every API claim probed on Blender 5.2.1.

## 0.5.2 (2026-11-01)

- polywright-finish Step 5: animation clip rules (shared core poses, matching loop ends, root motion per clip, separate additive clips), after Gregory, Game Engine Architecture 2e (2014), sec. 11.6.

## 0.5.1 (2026-10-26)

- `pw.py crowd`: restore `--size` and `--frames` in size-refusal messages. The regression test now runs without Blender; `duel` still names JSON keys without dashes.
- Correct the README's recipe and test counts, eval history, Blender-app CI coverage, video dependencies and size-budget status. Document `duel`'s clip-length `seconds` and `inspect`'s edge-based `watertight` result without changing their JSON contracts.
- Correct the release history: PR #34's mask, delight and LOD-reference changes shipped in 0.5.0; 0.3.0 was never tagged.

## 0.5.0 (2026-10-24; tagged 2026-10-26)

- `pw.py crowd`: the mask pass renders with Workbench anti-aliasing and dither off, so its frames hold only the two side colours and black (a 9-frame test had 110,089 off-colour pixels before); depth, Mist and clay frames are pixel-identical to before.
- `pw.py texture --delight`: divides out broad light baked into a photo (a wide blur of linear luminance, rescaled to the median) before the other maps; writes `<name>_albedo.png`.
- polywright-finish: when to switch LOD levels (projected size, the 2-pixel rule) in web-threejs.md, engines.md and unity.md. polywright-references: the delight route and what photo normal maps cannot do. From the round 2 books track (CGPP 3e).

- Scene illustrations from a model: `pw.py framecam` grid-searches perspective cameras (position, aim, lens) that put named world points in screen boxes, keep others in frame and out of the UI's text bands, and maximise a hero's size on screen; it prints the best as `cameras.json` presets and names the rule that blocks an impossible search. Standard library only. `pw.py scene` renders a scene through one preset into clay, beauty, depth (inverse distance, its range measured from the scene unless set), normal, a flat id pass per part with the sky transparent, line art, an optional repainted sky, and `scene.json` with rings and named points projected to pixels. Its Blender half, `scripts/pw_scene.py`, also offers `sweep` and `ribbon` to scripts that build scenes. Made for a loading-screen illustration built around a game's mill model.
- `pw.py crowd`: side B can differ from side A: `--jitter-b` (a loose swarm that runs up to the line), `--kit-b`, `--scale-b`, `--stagger-b`; each figure now carries only its own side's kit.
- `pw.py crowd`: the `next` hint names only the passes the run wrote (it always said depth.mp4 and pose.mp4); film-and-video adds a second Mist test (a duel, close to a coin flip) and crowd-blockouts the `--gap` and `--far` a two-figure clash needs.

## 0.4.0 (2026-10-23)

- `pw.py spritecam`: fit a game's orthographic sprite camera (yaw, elevation, pixels per tile) from the ground diamonds (`groundBase` front, left and right corners) in any JSON, such as a building registry; median over the sprites that fit, misfits dropped, `--like` takes one sprite's footprint centre. Standard library only.
- `pw.py sprite`: render a model through that camera at a sprite's canvas size times a scale: beauty, clay, depth, normal, a flat ID pass per part, a 16-bit object-position pass (TIFF), line art from the data passes, loop frames for the scene's pivots (a wheel turning one spoke interval, a saw moving on a cos wave), the footprint's projected `groundBase` and each ring's projected rim, all in `sprite.json`. Made for a game's waterwheel sawmill that image models kept drawing wrong.
- `pw.py crowd --passes depth,mist`: Blender's Mist pass from the same render as the depth frames, near white, 16-bit, `mist.mp4` beside `depth.mp4`; the depth frames do not change.
- `pw.py crowd --scatter N`: standing reserves behind each side's last rank, scattered by Geometry Nodes (instances, no added render time); `--scatter-gap`, `--scatter-depth`.
- `pw.py inspect --topology`: face sides, poles, flipped faces (winding mismatches), stacked faces, loose parts and UV texel spread, on welded positions. `pw.py check` warns on them for the game, web and AR targets. `pw.py convert --fix-winding` flips faces that wind against their neighbours, keeping vertices and UVs.
- `crowd` and `duel` videos: with no ffmpeg on PATH they are encoded through Blender's own FFmpeg.
- polywright-blender: 2.7x-era API traps (sixteen rows, among them `transform_apply`'s defaults), and two new recipe files (scenes: Geometry Nodes scatter, inverse depth and masks from one render, clay override, Line Art, MP4; physics: rigid-body and cloth bakes, Rigify export, volume remesh). polywright-finish: references/topology.md, Rigify and Smooth by Angle export rules. From the Blender books, checked on Blender 5.2.1.
- `references/contract.md`: concept art before image-to-3D and turnaround renders can go to artwright's judge, which writes `artwright/verdict.json` (one row in "Which plugin takes what").

## 0.3.0 (2026-10-18)

Never tagged or released separately; these changes first shipped in 0.4.0.

- `pw.py duel`: a two-fighter previs for AI video controls. A JSON file names the set (a `.blend`, a room script or a floor), the shot's camera, two fighters with marks, facing and poses keyed in seconds (a built-in pose library plus your own, base plus overrides), blades on the wrists and thrown props. Each frame it renders clay, a Canny of the clay, inverse depth with real and with thick blades, and COCO-18 skeletons with face points turned from the lens left out, then one `<name>_<pass>.mp4` per pass and a sheet at chosen seconds; it warns when a fighter's end state is out of frame. `--check` validates a file without Blender. Shared with `crowd`: the mannequin, the depth material, the skeleton drawer (now capped in width, and hidden ankles no longer skew it), the video encoder and the sheet (now labelled). Example `skills/polywright/examples/duel.json`.
- polywright lesson L-008: the duel passes hold where the fighters stand and which way they face, but not a kneeling or lying pose; pin those with a guide still.

## 0.2.1 (2026-10-17)

- `pw.py printable`: 0.2.0's hollow-shell fill also ran on solid models and terrain slabs (it counted the solid's own inside as air) and could leave them open: a park tile that was watertight in 0.1.2 came out with 393k triangles and boundary edges. Only air the outside reaches through the gaps counts now. `check --no-thickness` says it was skipped instead of "needs Blender".
- Six topic pages, each the 3D artist's side of a sibling plugin's subject (sources in each skill's RESEARCH.md, R-20261017): polywright-finish `references/web-threejs.md` (threewright), `references/roblox.md` (roblox-agent) and `references/unity.md` (unity-agent); polywright `references/film-and-video.md` (cinewright); polywright-references `references/images-for-3d.md` (what an image-to-3D generator needs from a picture); polywright-print `references/supports-and-slicing.md` (orientation, supports, splitting, slicing from the modeller's side). Each skill's SKILL.md points at its page.
- `targets.json` advice (no rule numbers changed): web-threejs keeps named parts (`--join-named false`); game-roblox gets the verified texture sizes (4096 px uploads, 1024 px ceiling, 256 px rigid-accessory maps), the emissive mask and stud or Scale Unit export; game-unity says what pw.py's FBX export writes, how LOD files become an LOD Group, the 255-triangle convex hull limit and glTFast's own shaders; video-blockout builds from the shot cameras and keeps passes grey. engines.md: the 4,000-triangle Roblox accessory budget is verified. generators.md names Pixal3D's multi-view model.
- Private names and machine paths generalised across changelogs, lessons, a reference page, the hub skill and the `lineup` hint; `tests/check_skills.py` now also fails on absolute drive paths with two real segments (placeholders such as `D:/<folder>/` pass) and on the owner's private project names. `tests/run_evals.py` switches off any installed polywright plugin instead of one named marketplace.

## 0.2.0 (2026-10-17)

- `pw.py place`: buildings follow OpenStreetMap's Simple 3D Buildings. `min_height` and `building:min_level` lift a part off the ground (a print stands it on the ground), `building:part` areas replace their outline, and `roof:shape` gabled, hipped, pyramidal and skillion are built (other shapes mapped to the nearest) from `roof:height`, `roof:levels`, `roof:angle` or a 30 degree pitch; `counts.roofs` says what was built. A European old town: 229 buildings, 82 roofs.
- `pw.py convert --level`: stands a leaning model on its base, the largest flat face of its convex hull within 45 degrees of down (Pixal3D builds in the camera's frame and leans by the camera's elevation: the test fountain stood up by 17.7 degrees in 9 s). `--tilt-deg D` rotates by a known angle instead.
- `pw.py check`: with Blender found, print targets now measure wall thickness (inward rays from 20,000 area-weighted surface points, the 3D-Print Toolbox method) instead of reporting `min_feature` as unchecked; it warns when over 0.5% of the surface is thinner than the target's minimum and lists the thinnest spots. `--thickness-samples`, `--no-thickness`.
- `pw.py printable`: image-to-3D meshes that are thin double-walled shells came out hollow, with walls of 0.3 to 0.5 mm (found by the new check on a TRELLIS.2 figure). It now seals gaps up to `--seal-mm` (1 mm), floods the outside and fills what the outside cannot reach; `--hollow` keeps the old behaviour.
- `tests/run_evals.py`: runs the skills' eval cases headless with `claude -p` in a throwaway copy, with this checkout loaded and an installed polywright switched off, and grades on trace evidence. Trigger descriptions: polywright-blender names the removed OBJ importer, polywright-references excludes flat graphic patterns; polywright-generate's trigger-1 points at a real drawing (`tests/fixtures/dragon.png`).
- `pw.py lineup`: its closing hint and references/figures-for-video.md now say the looped still control freezes moving figures and doubles them (tested on a four-figure toy fight, 2026-10-17); pass `colour.png` as a guide frame instead. LEARNINGS L-006: taking an accessory off a TRELLIS.2 mesh piece by piece.
- `pw.py turnaround`, `pw.py mark`, `pw.py lineup`: real figures or toys as video references. `turnaround` renders eye-level views of a textured model on flat mid-grey (a video model's reference pictures); `mark` moves a generated texture's colour to measured photo values, erases a smeared painted marking on the head's front UV islands and stands a clean text mesh on the face, at real size; `lineup` stands a few figures on a table with teams on fixed sides and writes colour, clay, inverse depth, a team mask, screen boxes and looped control videos. Reference references/figures-for-video.md.
- `pw.py manifest`: `--review RENDER --verdict V` records a look; a relative `--add-output` path written from inside the asset folder resolves there. `pw.py gen` says how to reach a ComfyUI server on another port.
- `pw.py crowd`: an army blockout for AI video. Two sides of low-poly soldiers (spear, shield, helmet) with offset walk cycles march, advance, charge, clash or hold; per frame it renders inverse depth (one range per shot), a side mask, clay and OpenPose skeletons, then encodes one video per pass and writes camera.json and a contact sheet. Hub section "Crowd and battle blockouts", references/crowd-blockouts.md.
- `pw.py match`: render a model from an existing picture's camera (fixed lens, horizon row, an anchor pixel at a depth, an exact aim pixel), RGBA; with `--still` it also pastes the render and writes a blend mask (`--hide` boxes in front of the model, `--mask-add` for the hands). Hub section "Compose a model into a picture".
- `pw.py bpy SCRIPT --blend X`: options written after the script name went to the script; they now reach pw.py.
- polywright-blender: tested recipe for a designed prop from a written description; polywright-references: Step 2b, sheets from the model.

## 0.1.2 (2026-10-11)

- `pw.py printable`: an open surface lying on the ground (a terrain sheet) was crushed by the base clamp after the inward wall pushed it below zero; the model now sits on the ground again before the clamp. The planar dissolve runs on a 100k-triangle copy and is kept only when it watertightly halves that copy (minutes became seconds; organic models keep full detail).
- `pw.py --version` printed 0.1.0 in 0.1.1; it now matches plugin.json, and `tests/check_skills.py` fails when they differ.
- Both found by the wiki's verification run against the published 0.1.1.
- `pw.py gen --workflow` takes workflows saved by ComfyUI's editor (template files) and converts them with the host's node definitions; `--save-api` writes the graph sent; a rejected graph prints ComfyUI's node_errors. Pixal3D ran through the unmodified TRELLIS.2/Pixal3D template on a 16 GB card in 331 s.
- `check` names its backend when Blender inspected the file; `place` rounds `center`.

## 0.1.1 (2026-10-11)

- Skill descriptions say when to fire; the hub only takes requests no sibling owns. Headless trigger evals went from 17/28 to 23/28 with every decoy passing (each skill's TESTS.md, T-20261011-2).
- `pw.py printable` merges coplanar faces after the remesh (undone when it breaks the solid): two plain boxes went from 381k to 488 triangles; `--no-planar` keeps the old output.
- CI: Mesa EGL so the Linux Blender job can render.

## 0.1.0 (2026-10-11)

First release.

- Seven evergreen skills: polywright (hub), polywright-references, -capture, -generate, -blender, -finish, -print.
- `pw.py`: doctor, inspect, render (contact sheet), convert, lods, printable, union, 3mf, check (ten targets in `targets.json`), new, manifest, bpy, gen (Hunyuan3D-2 built in, any ComfyUI API workflow), place (OpenStreetMap and USGS or terrain-tile elevation into a game scene and a print tile), texture.
- Ten Blender 5.2 recipes, each run by `tests/test_recipes.py`.
- Research notes of 2026-10-11 in `ai-docs/research`.
