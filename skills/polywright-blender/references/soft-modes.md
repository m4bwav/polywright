# Soft parts that wobble in a game: simulate once, play back with springs

<!-- harvestwright: 1yx6z6k https://www.reddit.com/r/TopologyAI/comments/1yx6z6k/nextgen_body_physics_on_a_realtime_performance/ tier - 2026-12-30 -->

A finite-element simulation of a tail, ear, belly, blob or tentacle costs tens of milliseconds a frame. Its motion is mostly a few shapes
swinging at a few rates, so bake it, keep 6 to 8 shapes as shape keys, and give each a damped spring. Playback costs about a microsecond of
CPU per part, plus the blend shapes themselves on the GPU.

## When to use it, and when not

| Part | Take |
|---|---|
| Squat and springy: jelly, belly, hump, ear, cushion, antenna | this. 19 to 32 % of the swing left wrong for a walk and a hard landing; a jiggle bone left 28 to 110 % |
| Long and floppy: tail, tentacle | this for walks and landings (18 to 25 %; a tuned four-bone spring chain left 80 % or more), though `fit` warns about the swing. Not for fast turns (65 to 78 %) |
| Falls over, folds, swings through more than 0.6 of its size | a bone chain or a live simulation |
| Must react to touch: pressed, squeezed, lying on something | live physics. These springs know the bone's motion and nothing else |
| Small, far away, or only ever walking | one jiggle bone may do: with its own gain on each axis it left 28 to 48 % on squat parts for a walk |

Measured against the simulation itself, as RMS vertex error over the RMS swing of the part held stiff. The jiggle bone is a strong one:
best frequency, best weight per vertex, its own gain on each axis. On four more parts and two busier motions, made by someone else after the tool was finished, it left 15 to 48 %
and the jiggle bone 52 to 91 %; the worst cases were pushed harder than their training, and `check` had said so.
**Turning speed is the limit to check first**: turning at 0.4 of the slowest spring's rate (2 pi x Hz, in rad/s) was fine, at 0.7 it failed (a squat block: 71 %).

## Steps

Put the vertices that stick to the bone into a vertex group `pin` with weight 1. The mesh must be closed. Remove physics from the part
and turn off modifiers that add vertices (Subdivision, Mirror).

1. Animate the bone (or an empty) for training, 60 fps, 4 to 6 s a clip. Clip A: smooth random sways on all six axes. Clip B: straight
   dashes between random poses, about three a second, so every axis gets hard stops. For a part of 0.2 to 0.8 m, 0.2 m and 15 degrees
   either way did; `check` names an axis on which the game pushes harder. Without clip B the
   block's hard landing came out at 2.4 times the error of no wobble (0.32 with it) and the dome's at 0.66 (0.26); `check` flags such kicks. A part that only ever sways can do without clip B: walks came out slightly better. Start each clip upright and still. Make a third clip of real game motion, for the check only.
2. `blender -b scene.blend --python scripts/soft_modes.py -- bake --object Tail --base Rig --bone tail_01 --out a.npz`
   (leave `--bone` out when the base is an empty or any other object).
3. `python scripts/soft_sim.py a.npz --out a-sim.npz --young 50000` (needs scipy). Aim for `largest_swing_of_size` 0.1 to 0.4;
   change `--young` until it is there. Another simulator is fine: write its vertices to the same `.npz` (`verts`, `base`, `fps`, `faces`).
4. `python scripts/soft_modes.py fit a-sim.npz b-sim.npz --out rig.npz`, then `check rig.npz game-sim.npz`. Read `error` and
   `past_training`. `shapes_alone` is the error with perfect springs: when it is high add `--modes`, when it is low more shapes will not help.
5. `blender -b scene.blend --python scripts/soft_modes.py -- shapes rig.npz --object Tail --out tail.glb` puts the shapes on the real mesh
   as shape keys and keeps its UVs, materials and skin (`--out copy.blend` saves the file instead of exporting). On a part that is not skinned to the
   bone, the first training frame must be the rest pose. Without `--object` it writes a bare mesh in the bone's frame. Then `python scripts/soft_modes.py json rig.npz --out rig.json`

## Playing it

**Unity**: [SoftModes.cs](SoftModes.cs) on the object with the `SkinnedMeshRenderer`. Its `frame` is what moves the part. For a skinned character
from a glTF export, make an empty under the bone with local rotation (90, 0, 0) and give it that: the bone's own axes are not Blender's.
For a bare mesh written without `--object`, put the mesh under such an empty and leave `frame` empty. Give it `rig.json` and set `full` to
`Mesh.GetBlendShapeFrameWeight(0, 0)` (1 for a glTFast import, 100 for FBX). Weights go below 0 and above 1: leave Player Settings >
Clamp BlendShapes off (its default). Checked in Unity 6000.6 with glTFast 6.14: same weights as Python, shapes and frame exact on a skinned mesh and a bare one. An FBX import has
other axes; change the three `Put` lines. Call `Teleported()` after a cut or a respawn, or the jump becomes one huge kick.

**Anything else** (three.js, Godot, Unreal): port the class `SoftSprings`; it has no Unity types. Per frame, in the rig's space (right-handed,
z up), it needs the rotation, the position and the time step. For each spring, with `o = 2 pi hz`:

- steady push: the `gravity` of the rig turned into the bone's frame, less `rest_push`, times `push[0..2]`
- kick: minus the change of the bone's velocity (`push[0..2]`) plus the change of its turning speed (`push[3..5]`), both in the
  previous frame's axes, times `o * o`, added to the spring's speed before the step. Smearing it over the frame shifts a landing by half a frame
- then the exact damped step, and last the squares of the first `lead` springs, each held to -1..1, times `square`

In glTF engines the weights are the morph target weights `soft_00`, `soft_01`...

## Sources

The recipe (simulate offline, keep the main shapes, play them back) is model reduction: Barbic and James, "Real-Time Subspace Integration
for St. Venant-Kirchhoff Deformable Models" (SIGGRAPH 2005, [doi 10.1145/1073204.1073300](https://doi.org/10.1145/1073204.1073300)). They
integrate the reduced elastic forces; this fits springs to the baked clip, which needs no access to the solver. For shapes that depend on
the pose and not on motion (muscle bulge), learned deformers are the other route: Bailey, "Applications of Machine Learning for Character
Animation" ([UCB/EECS-2021-30](http://www2.eecs.berkeley.edu/Pubs/TechRpts/2021/EECS-2021-30.html)), which says itself that it does not handle dynamics.
