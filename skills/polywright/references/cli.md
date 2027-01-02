# pw.py command reference

`scripts/pw.py` (Python 3.9+, standard library only) prints one JSON object per command and exits 0 on success,
1 on a failed check or error, 2 on a usage error. A part marked `skipped` needs an optional program or module
that is missing; the exit code stays 0. `scripts/pw_bpy.py` is the Blender half: pw.py runs it as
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
| `POLYWRIGHT_COMFYUI` | comma-separated ComfyUI addresses for `gen`; default `http://127.0.0.1:8188` |

<!-- harvestwright: geomeshy https://github.com/LucasLuchetta/GeoMeshy tier - 2026-12-22 (partdiff) -->
## Commands

Fuller rows: ai-docs/notes/2026-12-04-cli-long-rows.md (repository).

Options and defaults: `pw.py <command> --help`.

| Command | Needs | What it does |
|---|---|---|
| `doctor` | nothing | Blender, Python mesh modules, CLIs (gltf-transform, gltfpack, colmap, openscad, slicers, ffmpeg), ComfyUI hosts and their 3D models, `can`: which commands work |
| `inspect` | Blender, else trimesh, else stdlib | tris, objects, size, materials, images, UVs, scale, armatures, open/non-manifold edges, parts, volume; `--topology` (Blender) face-quality counts |
| `render` | Blender | one PNG per view plus `sheet.png`; ortho views report metres per pixel; `auto:N` picks N views by new surface (`coverage` %) |
| `spritecam` | nothing | an orthographic sprite camera fitted from the JSON's `groundBase` diamonds: yaw, elevation, px per tile, spread, per-sprite fit |
| `sprite` | Blender (numpy and Pillow for the line pass) | the model through a sprite camera: beauty, clay, depth, normal, ID per part, `pos.tif`, `line.png`, loop frames, `sprite.json` |
| `directions` | Blender | the model turned to N facings (and loop or clip frames) under one fixed camera and sun: beauty, id, shadow on its own canvas, normal, clay; `directions.json` with the pivot pixel, scale and part colours. `--once` ends on the last keyframe (a door, a landing), `--pivot-px` lines up renders with parts hidden, `--ambient` and `--sun-energy` set the light. Exit 1 when the model leaves the canvas |
| `project` | Blender | paintings of a model put back onto it by the camera of a one-facing `directions` folder, so every pose carries the same paint: `--layer KEYFRAME:picture[:prefixes]`, `--glow PREFIX=KEYFRAME:unlit.png` for lamps. Cuts a flat background off and grows the colours past the outline |
| `camplan` | nothing (Blender for `--blend`) | timed camera moves and focus pulls to a per-frame camera; `framing` PASS/FAIL; `camera.json` ([crowd-blockouts.md](crowd-blockouts.md)) |
| `framecam` | nothing | grid-searches perspective cameras so named points land in screen boxes and stay clear of UI bands; biggest `size_measure` wins; presets `<name>_1..n` |
| `scene` | Blender (numpy, Pillow) | a scene through a camera preset: clay, beauty, depth, normal, id, line, sky passes, `scene.json`; helpers in `pw_scene.py` |
| `match` | Blender (Pillow for `--still`) | the model rendered from a picture's camera with anchor and aim on given pixels; `--still` adds paste and mask. Forward +X, up +Z |
| `crowd` | Blender (Pillow, ffmpeg) | two armies of low-poly walkers as control videos, camera and joints JSON, `sheet.png` ([crowd-blockouts.md](crowd-blockouts.md)) |
| `duel` | Blender (Pillow, ffmpeg) | two posed fighters from a JSON shot: clay, Canny, depth, COCO-18 joints, `sheet.png` ([crowd-blockouts.md](crowd-blockouts.md)) |
| `convert` | Blender | format in and out; scale, decimate, Smart UV, compress; `--level`, `--tilt-deg`, `--fix-winding`. FBX: `--fbx-bake-axes` for an upright root in Unity; parts that move by one action each become one clip |
| `lods` | Blender | `<name>_LOD0..n` files by decimation |
| `printable` | Blender | any mesh to one watertight solid: drop parts, scale, thicken shells, voxel remesh, largest part, fill hollows, flat base, decimate |
| `union` | Blender 4.5+ | boolean-union the closed shells of a file; falls back to EXACT when Manifold silently drops operands |
| `check --target / --list` | as inspect | rules from [targets.json](targets.json): tris, materials, textures, UVs, watertight, parts, bed size, units, walls; face-quality warnings for game, web and AR (Blender) |
| `check --spin [x\|y\|z]` | nothing | glTF wheels, gears and other round parts that turn: `spin_centred` (pivot on the rim centre), `spin_round` (longest against shortest diameter), both within 1% (`--spin-tol`); facets, treads and lugs do not count; `--spin-node NAME` picks the wheels in an assembly |
| `check --rig` | nothing | glTF characters: `pivot_grounded`, `clip_roles` (idle, walk, run, jump, attack, hurt, death by name), `clip_root_travel` (root motion over 0.1 x height), `clip_ground_speed` (walk and run clips: how fast to move the character so the planted foot holds) |
| `skin-fix` | nothing | glTF skins: keeps the strongest `--max-influences` bones per vertex (default 4) and renormalizes to 1; `--drop REGEX` removes helper joints (twist, non-deform) from the skin and hands their weight to the nearest kept ancestor; reports `check` as `inspect --skin` |
| `normalize` | nothing | one new root node scales to M metres and moves the feet to y=0, x/z centred (or the box centre to 0); reruns compose; `before`/`after` bounds |
| `turnaround` | Blender | eye-level views of a textured model on mid-grey, Cycles CPU, `sheet.png`: a video model's reference pictures ([figures-for-video.md](figures-for-video.md)) |
| `mark` | Blender (numpy) | fix a generated figure: base colour to measured photo values, a smeared marking erased, a clean one added as a text mesh, real size |
| `lineup` | Blender (ffmpeg for videos) | figures on a table, teams on fixed sides: colour, clay, depth, team mask, `lineup.json`, looped control MP4s |
| `new` | nothing | the asset folder and `manifest.json` ([contract.md](contract.md)) |
| `manifest` | nothing (Blender for `--inspect`, `--verify`) | provenance, outputs, reviews; checks licences, files, hashes; `--licence` belongs to the source, or to the tool when no source is added; an option that would record nothing is refused; `--verify` re-imports and diffs outputs |
| `bpy` | Blender | runs your bpy script headless; condensed output and traceback. Options before or after SCRIPT; after `--` goes to the script |
| `gen --image` | ComfyUI with Hunyuan3D-2 checkpoints | built-in Hunyuan3D-2 single or multi-view graph to a .glb; background cut out when rembg is installed (`prep` names the model), padding; `X.gen.json` with host, model, seed, licence |
| `gen --workflow` | ComfyUI with the workflow's nodes | any workflow, API format or as saved by the editor (one with subgraphs is refused: export it); `--set`, `--unset NODE.input`; `--seed` goes into every seed input; picks a host with every node, else names `missing_nodes`; prints node_errors on rejection; exit 1 when no file of the kind of `--out` was made; `X.gen.json` with models, seeds, steps, sets, warnings |
| `place` | network (Overpass, elevation) | `scene.glb` (terrain, buildings, roads, water, trees), `place.json` with credits, a print tile; prefer state LoD2 and 1 m DGM where published |
| `critique` | Blender (stdlib with `--renders`) | scores grid regions of renders against `--ref VIEW=IMG` pictures; diffs, rounds in `--ledger` (one per model: other reference pictures are refused); `--align world` adds IoU for a scaled reference. Silhouette only |
| `texture` | numpy, Pillow | quick height, normal and roughness maps from a photo; a seamless albedo; `--delight` divides out baked light first (`<name>_albedo.png`) |
| `exposure` | ffmpeg | per-still luma percentiles, clipping, colourfulness; exit 2 on fail |
| `contacts` | trimesh, manifold3d | part pairs: intersecting, contact, near-gap or disjoint, with gaps; floating parts |
| `specs` | none (trimesh or Blender for counts) | size and counts vs brief.md's `## Verified specs` lines (`- name: value [m] [+-N%] \| source`); unsourced spec fails |
| `compare` | trimesh, manifold3d | model vs reference mesh: Chamfer, Hausdorff-99, volume IoU; optional gates |
| `partdiff OLD NEW` | nothing for .glb and .gltf, else Blender | what an edit changed, part by part; `--allow-change PART` (name or `leg_*`, repeat) and `--allow-remove PART` make any other change exit 1; vertex order, seams and re-exports do not count |

## Reading results

- `partdiff` names a part by its glTF node (Blender object). `changed[].what`: `geometry` (triangles, sizes, open edges as
  `[before, after]`), or on unmoved triangles `material`, `uv`, `vertex colour`, `normals`. A part whose triangles moved
  gets only `geometry`: look at its material yourself. `errors` (exit 1): `outside_scope`, `added`, `removed`
  (`same_mesh_as` means renamed). `warnings` never fail: `allowed_but_unchanged` (the edit did nothing), `triangle_loss`,
  `open_edges_up`, `matches_no_part` (a mistyped name).
  Trust it for "did this part change". It cannot judge whether a change is good, and it skips what `not_compared`
  lists (skin weights, animation, morph targets) and texture files beside a `.gltf`, which compare by name.

- `ok: false` always carries `error`; Blender failures add `log` or `traceback` (condensed).
- `inspect` sizes are Blender units: metres unless the source used other units. An STL in millimetres reads
  1000 times too big; `check --real-size-m` flags it.
- `render` returns `sheet.path`; read that one image.
- `check` returns `status` pass, warn or fail and one row per rule. For targets with `min_feature` (prints) and
  Blender found, it measures wall thickness: `inspect.thickness` has `thin_fraction`, `thinnest`, `p05` and up
  to five `thin_spots`; `--thickness-samples N` (20,000) and `--no-thickness`. Without Blender the row is
  `unchecked`: look at the render.
