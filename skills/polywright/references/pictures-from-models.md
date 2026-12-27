# Pictures from a model

Read on demand from the polywright hub (SKILL.md) when an image model keeps drawing a designed object wrong.

- [Compose a model into a picture](#compose-a-model-into-a-picture)
- [Game sprites from a model](#game-sprites-from-a-model)
- [A unit in every direction](#a-unit-in-every-direction)
- [Paint a model once, animate it for ever](#paint-a-model-once-animate-it-for-ever)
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

## A unit in every direction

A tank, a worker or a turret that turns in a 2D game: build it once in 3D and render every facing. Factorio's objects
are made this way: rendered from 3D models into sprites, in layers the engine puts together again (R-20261225-1). No
image model is needed, so the unit cannot change shape between facings.

1. Model at real size, front on -Y (a glTF's front lands there; `--front x` for another), a name prefix per part in
   the scene property `sprite_parts` or `--parts barrel=barrel_,team=team_`. Exaggerate thin things: a rod narrower
   than about 0.6 game pixels disappears. Few flat materials reduce better than textures.
2. `pw.py directions unit.glb --out renders --directions 8 --canvas 64`. The model turns; camera, sun, scale and the
   pivot's pixel stay, so every facing is lit from the same side and does not hop. `--elevation 45` is the default,
   30 gives 2:1 isometric tiles (with `--directions 4 --offset-deg 45` for the four diagonals), and
   `--camera camera.json` takes a game's own angle, scale and sun from `pw.py spritecam`.
3. A set of units: find the scale of the largest one, then give all of them that `--px-per-m`.
4. Motion: `--frames 8` samples the scene's `loop` property or the keyframes. A file with several clips (walk, idle)
   needs `--clip walk`: Blender plays only the first one of a glTF by itself.
5. Pixel art: pixelwright's `pxw.py rendersheet renders out --keep barrel --tint team`. Smooth sprites: downscale
   every image by `render_scale` and pack them, keeping `pivot_px`.

Shadows are their own images (`shadow_*.png`), because the engine draws them under every unit and they are longer than
the body; they have their own canvas and pivot. `--passes beauty,id,shadow,normal` adds camera-space normals written
linearly. Many smooth rotations cost memory: for tumbling asteroids Factorio's team counted about 7,680 frames and used
normal maps with a shader for the light instead, turning few images in the engine.

A model to try it on: [examples/tank.py](../examples/tank.py). Cost: 32 images at 512 x 512 (8 facings, 4 passes) took 23 to 41 seconds on a desktop processor.

## Paint a model once, animate it for ever

For a building that unfolds, a door, a landing: the model holds the shape, an image model gives it the look of the
game's sprites, and no frame is ever painted by itself.

1. Key every distinct pose on its own keyframe and nothing else: no travel, no holds, no fire. Details must span 2
   game pixels or more; finer slats, cells and rods scramble in the reduction. Movement that shows (a hull settling on
   its legs) goes in steps of whole game pixels.
2. Render the states that show different surfaces with one camera, `--pivot-px` the same for all:
   `pw.py directions m.blend --out renders/open --directions 1 --offset-deg 180 --elevation 6 --canvas 96x216
   --px-per-m 8 --pivot-px 48,206 --frames 2 --once --frame-range 0,37 --ambient 0.35`, and the closed pose with
   `--hide` for the parts that stand in front of the hull.
3. Repaint each at the same size: the game's sprites as style references, the render as the last one, on a flat key
   colour the model does not use. Compare outlines: an overlap under 0.96 shifts the details.
4. `pw.py project m.blend --renders renders/open --layer "37:open.png:leg_,door_" --layer 13:closed.png
   --glow "window_=13:closed.png" --out painted.blend`. The layer without prefixes takes the rest; `--glow` names lamps
   whose material has a keyframed emission strength.
5. `pw.py directions painted.blend --frames 38 --once` with the camera of step 2, then pixelwright's `rendersheet`.
   Travel, exhaust and dust are drawn on the pixel grid afterwards.

The paint has its light in it: a part that turns far keeps the highlight it was painted with. Fine for legs and
panels. For a round body that rolls about its long axis (a rocket, a tank turret, a barrel), take the light out:

- Paint the flanks too: `directions --offset-deg` 90 and 270 besides 180, same canvas and lamps. Style sprites as references;
  the finished front as a reference leaks its layout into the flank.
- Per painting, measure the light on a plain stretch: the median colour per column against the sine of the angle to the camera, for
  each channel. Divide it out, blend the views by the angle each one saw, and multiply by the front's curve at the angle after the turn.
- Use a neutral curve while the body turns, or a tinted rim colours a whole flank.
- In Blender this is one emission material that reads the unturned position from a vertex attribute and a keyframed turn.

A body of many parts (a winged rocket with side tanks) works too, tried on a 70 degree roll:

- Make the second painting from the pose the turn ends in, not at 90 degrees. Two paintings then cover the whole turn.
- Cast a ray per pixel of each render: it names the part and its surface direction there. Give every part its own cut-out of each
  painting, without the dark line at its edge and grown outwards, or a hull that comes out from behind a tank carries the tank's paint.
- Store the unturned position and normal per painting as attributes. The light is a curve over the sideways share of the normal, measured on the
  round parts only. Parts that swing on a hinge shade by the same rule. Cap the brightening near 1.45: dark paint turns to white dashes above it.
- Blend to the untouched painting where the turn starts and ends, so the lines between parts are there at rest.
- The text can beat the reference picture: "a shuttle seen from its side" drew one lying flat (overlap 0.3); "a tall upright rocket standing vertically, nose at
  the top" kept the render (0.98). Describe the pose in the picture, not what the thing usually does.
- An open bay or hatch needs a painting of its own, with everything in front hidden. Without it the back wall inside takes the front's paint.
- Adjectives land as texture: "weathered" gave blotches over the whole hull. Name no part the model lacks either: "a pipe up the side" painted a stray pipe beside it.
- Look at the poses in the middle of the turn, too. What only they show (the back of a hull) stays black until it is a separate part with paint of its own.

A body that turns end over end needs its light read again for the tip, or lit materials.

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
