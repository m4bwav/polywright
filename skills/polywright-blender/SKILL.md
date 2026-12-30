---
name: polywright-blender
description: "Use whenever Blender is scripted, automated or debugged, before writing any bpy code: headless runs that report errors (pw.py bpy), the bpy API traps models still write in Blender 5.x (removed importers, renamed sockets, EEVEE names), tested recipes (modifiers, booleans, remesh, UVs, bakes, turntables, depth passes, batch exports), Blender MCP servers and their risks, and other 3D tools per OS. Use on 'write a Blender script', 'automate Blender', 'batch export .blend', any bpy traceback or AttributeError (import_scene.obj and other removed operators), 'Blender MCP', 'headless Blender'. Also 'refresh polywright-blender'."
---

# polywright-blender

Blender is the workhorse: free, every OS, scriptable to the last button. An agent drives it best headless, on
copies, with short text reports, not through screenshots of a live session.
Back to the hub: [../polywright/SKILL.md](../polywright/SKILL.md).
Depth: [references/bpy-api-traps.md](references/bpy-api-traps.md), [references/bpy-recipes.md](references/bpy-recipes.md),
[references/bpy-recipes-scenes.md](references/bpy-recipes-scenes.md) and [references/bpy-recipes-physics.md](references/bpy-recipes-physics.md)
(each recipe is run by the test suite),
[references/mcp-bridges.md](references/mcp-bridges.md),
[references/tools-by-os.md](references/tools-by-os.md).

## Step 1: which Blender

`python ../polywright/scripts/pw.py doctor` finds it (POLYWRIGHT_BLENDER, PATH, install folders on Windows,
macOS and Linux) and prints the version. Target the current LTS (5.2, supported to July 2028). Write the version
into the script's first comment; API facts below are for 5.2.

## Step 2: run scripts headless

```
python ../polywright/scripts/pw.py bpy build.py [--blend in.blend] [--timeout 1800] -- <script args>
```

pw.py's own options may sit before or after the script name; everything after `--` goes to the script.
It runs `blender --background --factory-startup --python-exit-code 3 --python build.py -- args`, strips
Blender's log noise and returns `ok`, the script's own output lines and the traceback. Without
`--python-exit-code` a Python error inside Blender still exits 0: never judge success by exit code alone
otherwise. Print your own `[pw]` lines for the numbers you need (sizes, counts, checks).

Script rules:

- Start from `bpy.ops.wm.read_factory_settings(use_empty=True)` or an explicit `.blend`; never depend on a
  user's startup file.
- Prefer `bpy.data` and `bmesh` over `bpy.ops`. When an operator is needed, set the active object and
  selection first, or use `with bpy.context.temp_override(...)`.
- Viewport operators fail headless (`view3d.*`, `screen.screenshot`, `render.opengl`): frame cameras from
  bounds yourself (as `pw.py render` does).
- Read enum items instead of guessing names: `m.bl_rna.properties["solver"].enum_items`.
- Real size in metres; apply transforms before measuring; glTF imports come in quaternion mode with the axis fix
  on a parent: clear parents keeping transforms, then apply, then measure.
- Write every output path absolute (`os.path.abspath`) and print whether the file exists afterwards: a
  relative `render.filepath` reported success and wrote nothing visible (L-004).
- Save a numbered `.blend` per milestone in `work/`; restart from it rather than carrying a long live session.
- Bake simulations before rendering, with the cache folder next to the `.blend` (the default is temporary and
  lost on exit). Bake progress floods stdout and `pw.py bpy` cuts the middle: write results to a JSON file.
- Two retries on a traceback; then look up the API (traps file, introspection, the official MCP's docs
  search) instead of guessing a third time.

## Step 3: the traps (short list; full list in the traps file)

| Writes (old) | Use in 5.x |
|---|---|
| `bpy.ops.import_scene.obj`, `import_mesh.stl`, `import_mesh.ply`, `wm.collada_*` | `wm.obj_import`, `wm.stl_import`, `wm.ply_import`; Collada is gone |
| `BLENDER_EEVEE_NEXT` | `BLENDER_EEVEE` |
| `import bgl` | the `gpu` module |
| Principled `Specular`, `Subsurface`, `Transmission`, `Emission`, `Clearcoat` | `Specular IOR Level`, `Subsurface Weight`, `Transmission Weight`, `Emission Color`, `Coat Weight` |
| `action.fcurves` | slotted actions: layers, strips, channelbags |
| `mod["Socket_2"] = x` on Geometry Nodes | `mod.properties.inputs.Socket_2.value = x` |
| `import_image.to_plane` | `image.import_as_mesh_planes` |
| Workbench `shading.show_shadow` | `shading.show_shadows` |
| `obj.select = True`, `scene.objects.active`, `mesh.use_auto_smooth`, `scene.node_tree` (2.7x books) | `select_set`, `view_layer.objects.active`, `shade_auto_smooth` or `set_sharp_from_angle`, `scene.compositing_node_group` |
| `transform_apply(scale=True)` alone | also applies location and rotation: pass `location=False, rotation=False` |

## Step 4: common jobs

`pw.py` already does inspect, render, convert, LODs, printable and union. For anything else take a recipe from
[references/bpy-recipes.md](references/bpy-recipes.md): reference images at scale, modifiers and apply, Boolean
with the Manifold solver and an EXACT fallback, voxel remesh, QuadriFlow, Smart UV and lightmap UVs, normal and
AO bake from high to low, materials with 5.x sockets, turntable stills, depth and normal passes for video,
exports per engine. A designed prop from a written description (lathe, sweep, mirror; L-003), and soil that gives way round leaves and twigs:
[references/bpy-recipes-props.md](references/bpy-recipes-props.md). Scenes:
[references/bpy-recipes-scenes.md](references/bpy-recipes-scenes.md): Geometry Nodes scatter, inverse depth,
masks, Mist and normals from one render, clay by material override, Line Art, MP4 through Blender's own FFmpeg.
Toon shading in EEVEE (Blender 5.3+ Material Lighting nodes): `scripts/toon_light.py` builds one light-driven material
(flat bands per light, light-coloured, a rim gated per light by a custom property `rim`); only the lights change the look.
Long renders: bake simulations first, then `python scripts/render_lots.py scene.blend --out DIR`: survives a kill at any moment,
shows the whole film coarsely after about 30 % of the time, catches black frames, and stops at frames other settings made (`--keep` or `--redo`). Never `-a` with Placeholders on: a killed frame stays empty and is skipped for good.
Flicker at 16 samples or fewer: `scripts/temporal_clean.py` after Cycles' denoiser: 1.1 to 3.1 dB at 4 samples, 0.6 at 16, a loss at 64.
Render with `cycles.use_animated_seed` on (a fixed seed and a still camera gain nothing); strong depth of field leaves 0.2 dB.
Parts that wobble in a game (tail, ear, belly, jelly, antenna): [references/soft-modes.md](references/soft-modes.md). `scripts/soft_sim.py` simulates the part once, `scripts/soft_modes.py`
turns that into 6 to 8 shape keys with springs, and `SoftModes.cs` plays them in Unity for about a microsecond a frame. Not for contact or fast spins.
Physics and rigs: [references/bpy-recipes-physics.md](references/bpy-recipes-physics.md): rigid-body and cloth
bakes, why a Rigify rig is not a game skeleton, binding to an armature by hand, volume remesh, volumes from numpy (`scripts/vdb_from_numpy.py`). Parenting, F-modifier
motion, a first-person camera (glances, focus pulls in 1/distance, step-locked bob), drivers, Array-then-Curve repeats: [references/bpy-recipes-motion.md](references/bpy-recipes-motion.md); edge-wear and hand-painted bakes: [references/bpy-recipes-texture.md](references/bpy-recipes-texture.md). Sheets of
a model with mirror-image parts: raise the side camera 10 to 15 degrees, or one part hides the other (L-005).
Previs or blockout from a brief: write the brief as a fact list per shot (who stands where, facing, what moves, camera path),
assert each fact from scene data in bpy after the build, then check the render fact by fact; a glance at a render is not a check;
`pw.py exposure RENDERS` gates clipping and exposure
(VibePrevisBench, [arXiv 2611.15789](https://arxiv.org/abs/2611.15789): agents look at their renders but miss their errors).

## Step 5: live sessions (MCP)

Two servers exist: Blender Lab's official MCP (v1.0.3, Blender 5.1+, scene analysis and API docs search) and the
community mcp-for-blender (formerly blender-mcp; asset search and generator hooks). Both run any Python the
model sends, with no sandbox, on port 9876. Use one, never both; only when the user is watching Blender and
wants live edits; never paste text from downloaded files into its code. Setup and failure modes:
[references/mcp-bridges.md](references/mcp-bridges.md). In a live session, wrap editor-bound operators in
`context.temp_override(window=w, area=a, region=r)`; modal operators and `bpy.app.timers` run only there, never under `-b`.

## Other tools

Mesh checks and repairs without Blender: trimesh + manifold3d (+ PyMeshLab); web delivery: gltf-transform or
gltfpack; solids: OpenSCAD, build123d, CadQuery, FreeCAD; slicers have CLIs. Versions and what runs on which OS:
[references/tools-by-os.md](references/tools-by-os.md). On macOS, Blender 5.x and the bpy wheel are Apple
Silicon only; the bpy wheel needs exactly the Python Blender bundles (3.13 for 5.2).

## YouTube videos

Blender tutorials give working bpy recipes (one was followed headless in Blender 5.2 and passed); check the tutorial's Blender version against the traps above. Use fetchwright's `yt.py read URL` (captions, chapters, `&t=` links; opt-in route) and `yt.py clip URL A-B "question"` (Gemini reads the screen for spans of 2 minutes or less). Cite the `&t=` link and check numbers against a written source: auto-captions drop decimals.

## Maintenance

Evergreen unit, tier `moderate` (a Blender release every four months; check at each one). Companions:
[RESEARCH.md](RESEARCH.md), [CHANGELOG.md](CHANGELOG.md), [LEARNINGS.md](LEARNINGS.md), [TESTS.md](TESTS.md)
with `evals/evals.json`, [MAINTENANCE.md](MAINTENANCE.md), state in `evergreen.json`. Read `evergreen.json` at
each use; refresh when due.
