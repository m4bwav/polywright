# Pictures from a model

Read on demand from the polywright hub (SKILL.md) when an image model keeps drawing a designed object wrong.

- [Compose a model into a picture](#compose-a-model-into-a-picture)
- [Game sprites from a model](#game-sprites-from-a-model)
- [Scene illustrations from a model](#scene-illustrations-from-a-model)

## Compose a model into a picture

When an image or video model keeps drawing a designed prop wrong (a storyboard still, a set reference, a
poster), take the composition from the picture and the shape from the model:

1. Pick the picture for composition only: where people stand, the light, the aim. A plain stand-in prop is fine.
2. `pw.py match model.blend --still pic.png --out work/match.png --anchor-px X,Y --anchor-local=X,Y,Z
   --aim-px X,Y --aim-local=X,Y,Z --depth M --horizon ROW --hide BOX --mask-add BOX`: the model's anchor (a
   grip) lands on the hand, its aim point (a tip) on the exact pixel, rendered RGBA with the picture's lens and
   horizon. Set `--depth` so its width in pixels matches the stand-in's (width = f_px x diameter / depth;
   `f_px` is in the result). `--hide` drops the part behind a hand; `--mask-add` adds the hands to the mask.
3. Read `match_paste.png` cropped at 3x: shape, size in frame, aim. Fix depth and pixels, re-run (seconds).
4. Blend inside `match_mask.png` with a masked low-denoise image edit (FLUX.2 Klein or any inpaint model:
   denoise 0.3 to 0.5, low cfg), then paste the result back through the mask so every pixel outside stays the
   picture's own. A whole-picture edit redraws everything (HDR colour, a bigger prop).
5. Check at full size; keep two or more seeds.

Reference sheets of the prop come from the model too (polywright-references, Step 2b).

## Game sprites from a model

When an image model keeps getting a mechanism wrong in a game sprite (a wheel that is not round, a blade on the
roof), build the model, render it through the game's own camera and let the image model only paint:

1. `pw.py spritecam <registry.json> --like <sprite> --out camera.json`: the orthographic camera fitted from the
   game's ground diamonds (L-014). Set `tile_m` in it to the model's metres per tile.
2. Build the model with a part prefix per object (`wheel_`, `roof_`...) in the scene property `sprite_parts`,
   moving parts under a pivot empty built in the pivot's space, and the motion in the scene property `loop`.
3. `pw.py sprite model.blend --camera camera.json --out renders/L1 --scale 10.6667` (1024 px for a 96 px sprite):
   read `sheet`-style the passes and the beauty at 1x beside the game's sprites; `--frames N --frame-passes id,pos`
   for an animated part, `--hide wheel_` for a plate without it.
   Then check the size against the game's neighbours before painting: `aw.py sprite <beauty at 96> --refs <same-class
   sprites>` fails a coverage under 0.9 of their median. The diamond fit sets the ground scale, not how big the
   building reads: add massing and props first (taller walls, a lean-to, a yard), then raise `px_per_tile` and move
   `footprint_centre_px` so the bounding box spans the canvas like the neighbours (L-016). Keep thin beams off a
   cylinder's silhouette: a level log over sloping rails reads as passing above and below them (L-017).
4. Paint the beauty with Canny of the clay as control (an image model with a ControlNet), cut it with the render's alpha so the
   framing and `groundBase` stay exact, then check the painting against the ID and rim data in `sprite.json`.

## Scene illustrations from a model

A loading screen, a key art or a cover around a model that already exists (a building, a machine): build the
scene in Blender and let the image model paint it, so the mechanism and the layout stay right.

1. Build the scene around the model with a part prefix per object in the scene property `scene_parts`, wheels and
   discs in `rings`, key points or paths in `scene_points`. Banks, dykes and walls along a path are one `sweep`
   each (import it from `scripts/pw_scene.py` in a `pw.py bpy` script), not a row of boxes (L-020).
2. `pw.py framecam problem.json --out cameras.json`: world points with screen boxes, points kept in frame and out
   of the UI's text bands, a size measure to maximise; prints the best cameras as presets. Take the bands from the
   real UI file (its padding and anchors), not a rule of thumb (L-018).
3. `pw.py scene scene.blend --cameras cameras.json --camera framecam_1 --out renders/v1 --size 1280x720` (the
   paint workflow's first-pass size): clay, beauty, depth, normal, id, line and `scene.json`. Read clay and depth
   first; leave the depth range to the scene's own measurement unless a preset needs it fixed (L-019).
4. Paint with control (depth or line), then gate the painting against `scene.json`: ring rims, points, id colours.
