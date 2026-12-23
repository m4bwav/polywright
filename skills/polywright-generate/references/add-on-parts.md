# Add-on parts for a model that exists

<!-- harvestwright: 1yein18 https://www.reddit.com/r/ClaudeGameDev/comments/1yein18/my_claude_concept_to_3d_pipeline/ tier - 2026-12-07 -->
<!-- harvestwright: 1ydut24 https://old.reddit.com/r/TopologyAI/comments/1ydut24/the_barrier_to_making_games_is_insanely_low_now_i/ tier - 2026-12-08 (A model that must move) -->
Back to [SKILL.md](../SKILL.md). Generators and what they cost: [generators.md](generators.md). What a picture
must give the mesher: [images-for-3d.md](../../polywright-references/references/images-for-3d.md).

Armour plates on a vehicle, a helmet or pack on a character, clip-on kit for a prop: pieces that must come off,
swap or move on a base model you already have. Generating base and add-on in one shot gives one fused mesh, and
nothing can be taken off it or bolted to it. Make one mesh per piece, and let a picture of the real base carry
position and size through every step. The route is a solo developer's field report (r/ClaudeGameDev post
1yein18, 2026-12: post, clip and comments read). Their image and mesh steps ran on paid services and were not
rerun here; what was measured is at the end.

## Steps

1. **Look.** Render or capture the real base from the review camera (`pw.py render <base> --out renders/base
   --views front,back`, or the engine's own screenshot). An image-edit model draws the add-on onto that picture.
   The base is not redrawn, so the picture fixes where each piece sits and how big it is. Draw two looks, pick one.
2. **Split.** Cut the approved look into pieces at its seams and put each piece alone on a plain backdrop. Keep
   the look's own pixels wherever the piece was visible; ask the image model only for what the base or a
   neighbour hid. A piece redrawn whole drifts away from the look that was approved.
3. **Gate each piece picture before a mesh is paid for.** Save the redrawn piece as `view_front.png` in a folder
   and score it against the piece cut from the look:
   `pw.py critique --renders <folder> --ref front=<cut.png> --out <folder> --align width --color-weight 1`.
   It stops with every region under `--pass` for a faithful redraw and names the regions that changed otherwise.
4. **Views.** Three-quarter, front, side and back of each piece on the same backdrop, then one multi-image job
   per piece (hosted services take several images; locally Hunyuan3D-2mv). Pieces multiply the price: say the
   total before spending it.
5. **Fit.** `pw.py inspect` each piece, then `pw.py critique <piece.glb> --ref front=<piece picture> --out <dir>`
   for its shape. Scale it to the base in metres, place it on its mount (`pw.py snap` puts hardpoints read off a
   render onto the surface) and run `pw.py contacts` on the assembly: a floating piece or a deep intersection is
   a placement error.
6. **Review sheet** per base, one camera: the look, the bare base, the base with the add-on from the front, and
   from the rear. A person moves the last of the fit by hand.
7. Keep the pieces as separate objects under the base in the export; the engine side turns a set on or off as
   one item (unity-agent, roblox-agent, threewright).

## Where it breaks (the report's own account)

- The last of the fit is manual: the agent gets a piece close, a person finishes it in the editor.
- About one headless fit in five went back for a redo, by the author's estimate after tuning the scripts on
  earlier misses.
- The bases were mostly bought modular prefabs. The report walks through the add-ons only; it does not show how a
  whole articulated model would be generated, beyond saying that a thing that must move is built part by part
  (a second report does: [A model that must move](#a-model-that-must-move)).
- Animation is outside the route: clips came from a library of owned asset packs, and the author calls the result rough.
- Cost grows with the piece count; the author runs two paid plans on one hosted generator.

## What is measured

The step 3 gate, on synthetic 512 px piece pictures (a brown plate with a window on mid grey; total score and
regions at or over `--pass 0.1`, of 16): faithful redraw 0.030, 0; a tab removed and the window filled 0.265, 13;
20% taller 0.236, 10; brown swapped for olive 0.116, 14. At the default colour weight (0.5) the colour swap
passes (0.058, 0), so set `--color-weight 1`. Two dark colours are closer: a brown to olive swap passed even then (0.078,
0), and `--pass 0.05` caught it with 14 regions while a faithful redraw still had none. Marks moved inside an unchanged outline score 0.021, 0: critique
compares outline and mean colour per region and does not see interior lines, so read those against the look by
eye. A piece whose colour is within `--threshold` (30) of the backdrop reads as missing (0.581, 16): pick a
backdrop far from every piece colour. Steps 1, 2 and 4 to 7 are untested here.

## A model that must move

A vehicle with wheels and suspension, a door, a turret: the same rule, one mesh per moving part. From a second
field report, a 3D modeller's driveable buggy (r/TopologyAI post 1ydut24, 2026-12: post and comments read). Its
first mesh came back with the wheels fused to the frame, so it was rebuilt from separate parts. The image and
mesh steps ran on paid services and were not rerun here.

1. **One picture per moving part, with its joint in view** (the hub, the hinge pin, the plate it bolts to). Two
   parts in one picture come back as one mesh: the report's suspension arm and its mounting plate did.
2. **Check every round part that turns before it is rigged.** `pw.py inspect FILE --interior` counts a second
   shell inside it; `pw.py check FILE.glb --spin` measures an oval rim and a pivot off the rim centre. The
   report's generated tyre had a shell inside and was slightly oval.
3. **Rebuild a round part that fails; do not repair it.** Revolve its profile (the lathe in polywright-blender's
   [bpy-recipes-props.md](../../polywright-blender/references/bpy-recipes-props.md)) and bake the generated
   surface onto it. The report's wheel went from about 48,000 to 4,800 triangles that way.
4. **Assemble one repeating unit by hand, then script the rest.** One suspension corner with its pivots set, its
   parts baked into one shared atlas, then repeated for the other wheels by a script. Keep that script: it
   rebuilds the model from its part files, so one part can be swapped without redoing the others.
5. Renders of the assembled model are the reference for the next part (step 1 of the route above).

Measured here, on synthetic tyres only: `--spin` reads a 3% oval as 2.96% whichever way it is turned, where the
bounding box shows 2.96% along an axis and 0.00% at 45 degrees; a round tyre of 12, 48 or 200 sides reads 0.00%.
Steps 1 and 3 to 5 are untested here.
