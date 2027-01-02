# Changelog: polywright

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `C-YYYYMMDD-n · date · summary`, then `because:`, `files:` and what changed.

### C-20270102-1 · 2027-01-02 · convert writes FBX files that arrive in Unity as they left; check names four import faults (1.16.0)
- because: R-20270102-1 in [polywright-finish](../polywright-finish/RESEARCH.md)
- files: `scripts/pw_bpy.py` (`mended_fbx_bake`, `one_movement`, `export_fbx`, `fbx_facts`), `scripts/pw.py` (`check`), `references/cli.md`, `references/targets.json` (`fbx_import`)
- What: `--fbx-bake-axes` keeps a child of a child in place; several moving parts come out as one clip; no leaf bones; `inspect` of an FBX has a field `fbx`.

### C-20261231-2 · 2026-12-31 · convert --uv and light use the map; inspect --topology counts shared UVs; check --rig gives ground speed (1.15.0)
- because: R-20261231-5 in [polywright-blender](../polywright-blender/RESEARCH.md), R-20261231-2 in [polywright-finish](../polywright-finish/RESEARCH.md)
- files: `scripts/pw_bpy.py` (`smart_uv`, `uv_share`, `topology_total`), `scripts/pw.py` (`ground_speed`, `joint_paths`), `references/cli.md`
- What: the gap between UV islands is a fixed share of the map and is cut when it does not fit; new fields `uv_use`, `uv_overlap`, `uv2_overlap`, `uv_outside`.

### C-20261231-1 · 2026-12-31 · Crowd figures walk on their feet (1.13.0)
- because: R-20261231-4 of polywright-blender (Brubaker, *Realizing 3D Animation in Blender*, ch. 8: the curve of a planted foot is flat)
- files: `scripts/pw_bpy.py` (`crowd_gait`, `crowd_pose`), `references/crowd-blockouts.md` (Actions)
- What: feet are placed first and the hip moves over them, where legs used to swing by a sine; a rank that halts takes a quarter of a second.

### C-20261227-1 · 2026-12-27 · Paint that turns: open bays, prompt words, hidden backs (1.8.3)
- What: `references/pictures-from-models.md`: a third painting for the inside of an open bay, words that paint blotches or stray parts, and a look at the middle of the turn.
- Why: a rocket with a cargo bay and sliding doors showed all three faults in its first round; a second round without them came out clean.

### C-20261226-2 · 2026-12-26 · Paint that turns, for a body of many parts (1.8.2)
- What: `references/pictures-from-models.md`: a cut-out per part, light over the surface direction, the second painting from the last pose, and a prompt that names the pose.
- Why: the reference said a body that is not round needs lit materials. A winged rocket with side tanks rolled 70 degrees with two paintings and kept its paint and light.

### C-20261226-1 · 2026-12-26 · A painted model that rolls (1.8.1)
- because: L-029. The page said that a model which turns needs lit materials; a round body does not, once the light is out of its paint.
- files: references/pictures-from-models.md, LEARNINGS.md, version fields

### C-20261225-4 · 2026-12-25 · `project` paints every pose at once; `directions` renders one-shots (1.8.0)
- because: L-027, L-028. A flat-material render looks like plastic beside painted sprites, and an image model asked for each frame draws a different object each time.
- files: scripts/pw.py (`cmd_project`, `directions` flags), scripts/pw_bpy.py (`act_project`, `bleed_paint`, `act_directions`: `once`, and `pivot_m` and `turn_deg` in directions.json), SKILL.md, references/pictures-from-models.md, references/cli.md, tests/test_pw.py
- Default renders are unchanged; directions.json only gained two keys. `project` needs renders made by this version.

### C-20261225-3 · 2026-12-25 · `camera.json` as a listener (1.7.0)
- because: sfxwright 0.36.0 reads the file as it is, so sound can follow a shot's camera without a conversion
- `camplan` keeps a frame rate like 23.976 (it was cut to 23), found by an independent check of the listener.
- files: references/crowd-blockouts.md (output table), scripts/pw.py (version), scripts/pw_camplan.py `load`, scripts/pw_bpy.py `act_camplan`, `act_camtrack`, tests/test_camplan.py

### C-20261225-2 · 2026-12-25 · `camplan` pulls focus (1.6.0)
- because: the `first-person-camera` recipe (1.5.0) showed that 1/distance is the even scale for a pull, and `camplan` had no focus at all: its `.blend` was sharp everywhere.
- files: scripts/pw_camplan.py (`focus_at`, `blur_px`, `focus_problem`, method `focuspull`), scripts/pw_bpy.py (`act_camplan` keys the focus distance), scripts/pw.py, references/crowd-blockouts.md, references/cli.md, tests/test_camplan.py
- Shots without focus write the same `camera.json` as before.

### C-20261225-1 · 2026-12-25 · `directions`: a model in N facings for a sprite sheet (1.4.0)
- because: user request; R-20261225-1. `sprite` renders one facing and needs a camera fitted to a game's existing art.
- files: scripts/pw.py (`cmd_directions`), scripts/pw_bpy.py (`act_directions`, `play_clip`, `direction_name`; `_normal_build` moved out of `act_sprite` unchanged), SKILL.md, references/pictures-from-models.md, references/cli.md, tests/test_pw.py, LEARNINGS.md (L-024, L-025, L-026)
- **Fixes `inspect` and `check` on rigged glTF files** (L-026): `load` now drops the importer's bone sphere. A 1.81 m figure was reported as 2.81 m, with one object and 80 triangles too many.
- Tests read the pixels: the nose lies where the facing says, the shadow falls to the same side in every facing, a flat top has the right normal, each clip of a two-clip GLB moves only its own part.

### C-20261223-3 · 2026-12-23 · critique's rounds belong to their reference pictures (1.3.2)
- because: with a shared `--out` the second model hit the first one's cap, and the reply said to deliver the first model's file
- files: scripts/pw.py (`cmd_critique`: the ledger holds the sha256 of each view's picture), references/cli.md, tests/test_pw.py
- One picture in common is enough, so a view can be added between rounds. A ledger of 1.3.1 or older has no pictures yet and takes those of the next round.

### C-20261223-2 · 2026-12-23 · A failed answer never ends with exit code 0
- because: references/cli.md promises 1 on a failed check or error. `overlaps` with clashing boxes and `lods` with a level that was refused (`--verify` too, whose help names exit 1) answered `ok: false` and ended with 0. `crowd`, `duel` and `lineup --frames` answered `ok: true` when ffmpeg refused a video, as a build without libx264 does. An export that was cancelled, which raises nothing in Blender ([finding](../../ai-docs/research/2026-10-11-blender-and-tooling.md)), was `bytes: null` with 0
- files: scripts/pw.py (`emit`, `emit_videos`), scripts/pw_bpy.py (`export`), references/cli.md (what `skipped` means), tests/test_pw.py

### C-20261223-1 · 2026-12-23 · ffmpeg gets no standard input
- because: ffmpeg reads key presses from the standard input of the script that starts it. With a `q` there `exposure` judged 126 of the 600 frames of a clip and did not say so; inside a shell's `while read` loop it also takes names off the list
- files: scripts/pw.py (`run` starts every program), tests/test_pw.py. The videos of `lineup`, `crowd` and `duel` were open to the same

### C-20261222-3 · 2026-12-22 · `partdiff` compares a model with its own last version, part by part (1.3.0)
- because: when an agent fixes one part by rerunning a build script, another part can move, lose faces or vanish unnoticed; `compare` gives one distance for the whole model. The idea is GeoMeshy's (https://github.com/LucasLuchetta/GeoMeshy, MIT), the code is new.
- files: scripts/pw.py, SKILL.md (step 4), references/cli.md, ../polywright-generate/references/code-modeling.md, ../../tests/test_pw.py
- 40 planted side effects in two models, 39 found, no false alarm on clean versions. Points are matched within a tolerance, because rounded coordinates called 70 of 113 unchanged parts changed after a move.

### C-20261222-2 · 2026-12-22 · `gen`, `manifest` and `doctor` say what they did
- because: polywright-generate:R-20261222-2 and polywright-generate:R-20261222-3 ([its findings](../polywright-generate/RESEARCH.md))
- files: scripts/pw.py, tests/test_pw.py, references/cli.md, references/contract.md
- `gen --workflow`: every value of an editor file lands on its own input (crops, lists in lists, sockets; the names newer files hold are used). Subgraphs are refused with the way out, missing nodes and unknown inputs are named, options of the built-in graph are refused. New: `--unset NODE.input`. `--seed` goes into every seed input. A file of another kind than `--out` keeps its own ending and the exit code is 1. The record holds models, seeds, steps and what `--set` was given.
- `gen` built in: .glb only, the `_fp16` names of ComfyUI's templates, the background cut out with a named MIT or Apache-2.0 model, no temporary folder left behind.
- `manifest --licence` reaches the tool too, and an option that would record nothing is refused. `doctor` also reads `models/diffusion_models`. A host needs no `http://`. Values such as `-33.9,151.1` are read by Python before 3.14. `contacts` and `compare` work with manifold3d 4.

### C-20261222-1 · 2026-12-22 · `gen` waits for a busy ComfyUI (1.2.3)
- because: L-005 in [polywright-generate](../polywright-generate/LEARNINGS.md)
- files: scripts/pw.py (`comfy_run`, `comfy_upload`, `comfy_fetch`), scripts/comfy_queue.py (new), tests/test_pw.py, tests/test_comfy_queue.py (new). No skill text changed.

### C-20261205-2 · 2026-12-05 · size budget
- because: user request (installed folder red)
- files: SKILL.md, references/pictures-from-models.md (new), MAINTENANCE.md.
### C-20261205-1 · 2026-12-05 · pw.py specs (Visualize harvest, MIT)
- because: harvest viz-verified-spec; `check --real-size-m` tests only the longest side at 10 %
- files: SKILL.md (Step 4 item 0), references/cli.md, scripts/pw.py.

### C-20261204-1 · 2026-12-04 · pw.py contacts and compare
- because: user request (forma harvest)
- files: SKILL.md, references/cli.md (long rows condensed for the size budget), scripts/pw.py.

### C-20261203-1 · 2026-12-03 · exposure gate (escapement harvest, MIT)
- because: harvest escapement
- files: scripts/pw.py, references/cli.md

### C-20261201-2, C-20261201-1, C-20261128-1
- archived 2026-12-03: [ai-docs/archive/polywright-changelog-2026-11-28-to-2026-12-01.md](../../ai-docs/archive/polywright-changelog-2026-11-28-to-2026-12-01.md)

### C-20261121-1 · 2026-11-21 · routes.md: vinish.dev and more free model libraries
- archived 2026-12-01: [ai-docs/archive/companions-2026-11-02-to-21.md](../../ai-docs/archive/companions-2026-11-02-to-21.md)
