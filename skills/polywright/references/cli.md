# pw.py command reference

`scripts/pw.py` (Python 3.9+, standard library only) prints one JSON object per command and exits 0 on success,
1 on a failed check or error, 2 on a usage error. `scripts/pw_bpy.py` is the Blender half: pw.py runs it as
`blender --background --factory-startup --python-exit-code 3 --python pw_bpy.py -- <action> <params> <result>`
(without `--python-exit-code` a Python error inside Blender still exits 0).

Back to [SKILL.md](../SKILL.md).
<!-- harvestwright: tripo-game-asset https://github.com/Tripo-Developer/tripo-hermes-plugin tier - 2026-12-01 (check --rig, normalize) --> Checked against Blender 5.2.1 LTS on Windows 11, 2026-10-11.

## Result semantics

`duel` reports clip duration in `seconds` (`frames / fps`), not elapsed runtime. Its successful result has no
`action` or `blender` fields; `--check` returns the same clip metadata without running Blender.

For Blender-backed `inspect`, `watertight` means no boundary or non-manifold edges after welding positions.
It does not certify face orientation or absence of self-intersections. `inside_out` uses the signed volume of
each object, so it can miss a single flipped face. Use `--topology` for `winding_mismatch`, then
`convert --fix-winding` to repair inconsistent winding.

## Finding tools

| Variable | Use |
|---|---|
| `POLYWRIGHT_BLENDER` | path to `blender` / `blender.exe`; otherwise PATH, then install folders (Program Files on any drive, Steam, `/Applications/Blender*.app`, `/snap/bin`, `/opt/blender*`), newest first |
| `POLYWRIGHT_BPY_PYTHON` | a Python that can `import bpy` (the PyPI `bpy` wheel needs exactly the Python Blender bundles: 3.13 for 5.2) |
| `POLYWRIGHT_COMFYUI` | comma-separated ComfyUI URLs for `gen`; default `http://127.0.0.1:8188` |

## Commands

Options and defaults: `pw.py <command> --help`.

| Command | Needs | What it does |
|---|---|---|
| `doctor` | nothing | Blender path and version, Python mesh modules, CLIs (gltf-transform, gltfpack, colmap, openscad, slicers, ffmpeg), ComfyUI hosts and their 3D checkpoints, and `can`: which commands will work |
| `inspect` | Blender, else trimesh, else stdlib (GLB, binary STL) | triangles, objects, size, materials, images, UV-less objects, unapplied scale, armatures; boundary and non-manifold edges, parts, volume on welded positions (glTF/STL split vertices per face); `--topology` (Blender) adds tris, quads, n-gons, poles by edge count, flipped faces (winding mismatches), faces stacked on the same corners, loose edges and vertices, and UV texel spread (p95/p5) |
| `render` | Blender | one PNG per view plus `sheet.png`; orthographic views report metres per pixel (compare with blueprints); `auto:N` picks N views by newly seen surface and reports `coverage` % |
| `spritecam` | nothing | an orthographic sprite camera fitted from the ground diamonds (`groundBase` front, left, right corners, image pixels, y down) found anywhere in the JSON (a building registry): median yaw, elevation and pixels per tile over the sprites of that footprint that fit, the spread, and every sprite's own fit; `--like` takes one sprite's footprint centre |
| `sprite` | Blender (numpy and Pillow for the line pass) | the model through a sprite camera at canvas size x scale: lit beauty, clay, depth, camera-space normal, flat ID colour per part (scene property `sprite_parts`: name to object-name prefix), `pos.tif` (16-bit object coordinates of the visible surface: for parts built in their pivot's space, the point on the moving body), `line.png`, loop frames for the scene's `loop` property, and `sprite.json` with the projected `groundBase`, each `rings` entry's rim in pixels and the ID colours (linear; the PNG is sRGB) |
| `camplan` | nothing (Blender for `--blend` and object subjects) | timed, overlapping camera operations to a per-frame camera; `framing` PASS or FAIL (exit 1 on FAIL); `camera.json` for `crowd`/`duel --camera-file`, `framing.json`, `camplan.blend` ([crowd-blockouts.md](crowd-blockouts.md), "Camera moves") |
| `framecam` | nothing | grid-searches perspective cameras (position, aim, lens; each a number or `[low, high, step]` under `search`) for a scene illustration: every point in `boxes` lands in its screen box (`x`, `y` fraction ranges, y down), every `keep_in_frame` point inside the frame (less `margin`), every `keep_out_of_bands` point outside each of `bands` (the UI's text areas), all in front; the biggest `size_measure` (two points' screen distance in pixels) wins. Prints the best as presets `<name>_1..n` (merged into `--out`), `passed_alone` per rule, `best_at_search_edge`; fails naming a rule no camera met |
| `scene` | Blender (numpy and Pillow for line and sky) | a scene through one perspective preset (`pos`, `target`, `lens_mm`, optional `sensor_mm`, `depth_near_m`, `depth_far_m`; `sun` and `sky` beside `cameras`): clay (Workbench), beauty (Cycles), depth (inverse distance, near white; the range measured by a ray grid unless the preset sets it), camera-space normal, id (flat colour per part of the scene property `scene_parts`, sky transparent), `line.png`, with `--sky` a `beauty_sky.png`, and `scene.json`: `rings` rims and hubs and `scene_points` projected to pixels, id colours as written (sRGB). Scripts that build scenes can import `sweep` and `ribbon` from `pw_scene.py` |
| `match` | Blender (Pillow for `--still`) | the model rendered RGBA from a picture's camera: the anchor point (a grip) lands on one pixel at `--depth`, the aim point (a tip) exactly on another; with `--still`, also `<out>_paste.png` and a blend mask `<out>_mask.png`. Model forward +X, up +Z. Write negative coordinates as `--aim-local=-0.8,0,0` |
| `crowd` | Blender (Pillow for pose and the sheet; ffmpeg, else Blender's FFmpeg) | two armies of low-poly soldiers with offset walk cycles: depth, mist, side mask, clay and OpenPose control videos, `camera.json`, `joints.json`, `sheet.png`; `--scatter N` adds standing figures behind the ranks. Refuses sizes Wan cannot take unless `--any-size` ([crowd-blockouts.md](crowd-blockouts.md)) |
| `duel` | Blender (Pillow, ffmpeg; `--check` needs nothing) | two posed fighters in a set through the shot's camera, from a JSON of marks, keyed poses, blades and thrown props: clay, Canny, depth (real and thick blades), COCO-18 joints, `sheet.png`, `in_frame` per fighter; `seconds` is clip duration ([crowd-blockouts.md](crowd-blockouts.md), "Two fighters") |
| `convert` | Blender | any of glb/gltf/obj/fbx/stl/ply/usd(a/c/z)/abc/blend in and out; scale, decimate, Smart UV, compress; `--level` stands a leaning model on its base (the largest flat hull face within `--max-tilt-deg` 45 of down turned down; `level` in the output gives the angle), `--tilt-deg` rotates about X by a known camera elevation (positive tips the top toward -Y, the front view's camera); `--fix-winding` flips faces that wind against their neighbours (per connected part the larger surface wins; vertices, UVs and normals kept), `faces_flipped` in the output |
| `lods` | Blender | `<name>_LOD0..n` files by decimation |
| `printable` | Blender | any mesh to one watertight solid: drop parts, scale, thicken open shells inward, voxel remesh, keep the largest part, fill a hollow shell's inside, flat base, decimate, clean |
| `union` | Blender 4.5+ | boolean-union the closed shells of a file; falls back to EXACT when Manifold silently drops operands |
| `check --target / --list` | as inspect | rules from [targets.json](targets.json): triangles, materials, texture size, UVs, watertight, parts, bed size, unit sanity, wall thickness (Blender); game, web and AR targets also warn on flipped faces, stacked faces, n-gons (game) and UV texel spread over 2.5 (Blender) |
| `check --rig` | nothing | glTF only, game characters: `pivot_grounded` (lowest point within 1% of height of y=0, x/z centre within 5%), `clip_roles` (clips matched to idle, walk, run, jump, attack, hurt, death by name; warns when idle, walk or run is missing), `clip_root_travel` (root or hips horizontal travel per clip over 0.1 x height means root motion); adds `rig` with roles, missing roles and travel |
| `normalize` | nothing | one new root node scales to M metres (from world bounds, so existing node scales count once) and moves the feet to y=0 with x/z centred (bottom) or the box centre to 0; a rerun composes into that node; `before`/`after` bounds |
| `turnaround` | Blender | eye-level perspective views of a textured model on flat mid-grey (a white world lights it, a grey one is seen), Cycles on the CPU, and `sheet.png`: a video model's reference pictures ([figures-for-video.md](figures-for-video.md)) |
| `mark` | Blender (numpy) | fix a generated figure: base colour moved to measured photo values, a smeared painted marking erased on the head's front UV islands, a clean one put on as a thin text mesh, real size; the fixed texture lands beside the output |
| `lineup` | Blender (ffmpeg for videos) | figures on a table with teams on fixed sides: colour, clay, inverse depth, team mask, `lineup.json` with screen boxes and `left_to_right`, looped `control_<card>_<pass>_<n>f.mp4` |
| `new` | nothing | the asset folder and `manifest.json` ([contract.md](contract.md)) |
| `manifest` | nothing (Blender for `--inspect`, `--verify`) | record provenance, outputs and reviews; validate licences, files on disk and hashes. `--inspect` also records bones, clips and images; `--verify` re-imports each output and fails on changed tris or bones, a clip off by over a frame, an unloaded image, or height off the tolerance (default vs `real_size_m`). A relative `--add-output` or `--review` path may be written from inside the asset folder |
| `bpy` | Blender | runs your bpy script headless; returns condensed output and the traceback, not 300 lines of Blender log. pw.py's options may come before or after SCRIPT; everything after `--` goes to the script |
| `gen --image` | ComfyUI with Hunyuan3D-2 checkpoints | built-in Hunyuan3D-2 single or multi-view graph; background removal (rembg if installed), padding; writes `X.gen.json` with host, model, seed, licence note |
| `gen --workflow` | ComfyUI with the workflow's nodes | any workflow, API format or as saved by the editor (a template file works as is: converted with the host's node definitions); picks a host that has every node; a rejected graph prints ComfyUI's node_errors |
| `place` | network (Overpass, elevation) | `scene.glb` (terrain coloured by land use, buildings with OSM heights, roads, paths, waterways, trees), `place.json` with counts and credits, and a print tile. Where a state publishes LoD2 CityGML and a 1 m DGM (Bavaria and other German states), prefer them over OSM heights and the global DEM |
| `critique` | Blender (stdlib with `--renders`) | renders the model from each `--ref VIEW=IMG` view (or reads `view_<view>.png` from `--renders`), splits subject from background by the corner colour, aligns both (`bbox` stretches; `width`/`height` keep one scale, so a missing part shows) and scores every grid region (shape, plus colour for non-clay renders); prints the worst regions with a hint and crop boxes, writes a diff image per view (red only in the reference, blue only in the model) and appends the round to `--ledger` (at `--max-rounds`: `deliver` the best). `--align world` pins an ortho camera to the reference's world window and adds IoU and 10 band widths; passes at IoU 0.85, bands 0.05 (`--stage forms`: 0.90, 0.03). Use it when the reference has a scale. A low score measures the silhouette only |
| `texture` | numpy, Pillow | quick height, normal and roughness maps from a photo; a seamless albedo; `--delight` first divides out broad baked light (a blur of 1/8 the image in linear light, rescaled to the median) and writes `<name>_albedo.png`, which the other maps then use |
| `exposure` | ffmpeg | per-still luma percentiles, clipping, colourfulness; exit 2 on fail |

## Reading results

- `ok: false` always carries `error`; Blender failures add `log` or `traceback` (condensed).
- `inspect` sizes are Blender units: metres unless the source used other units. An STL in millimetres reads
  1000 times too big; `check --real-size-m` flags it.
- `render` returns `sheet.path`; read that one image.
- `check` returns `status` pass, warn or fail and one row per rule. For targets with `min_feature` (prints) and
  Blender found, it measures wall thickness: `inspect.thickness` has `thin_fraction`, `thinnest`, `p05` and up
  to five `thin_spots`; `--thickness-samples N` (20,000) and `--no-thickness`. Without Blender the row is
  `unchecked`: look at the render.
