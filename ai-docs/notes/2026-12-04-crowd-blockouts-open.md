# Crowd blockouts: open items (moved from the skill)

Moved out of skills/polywright/references/crowd-blockouts.md on 2026-12-04 to keep the installed skills folder under the 800 KB budget (PR #104, trim chosen over raising the limit). Text unchanged.

- Animation principles not yet tried on a video model (after Hess, *Tradigital Blender*): a wind-up key 2 to 6
  frames before each strike; hands and feet one or two frames apart; a 1 to 2 cm drift through holds; arced hand
  paths; cloak and blade tip lagging 2 to 4 frames. Test one at a time against the same take.

- Control strength (H3, 2026-10-13): 0.8 released at 60% of the steps gave the exact formation with uniform,
  slightly clone-like soldiers; 0.6 released at 40% kept the layout and timing with more varied figures, and a
  few cloaks crossed sides at the clash. Without control the model drew two blocks from words alone but met
  later and looser than planned.
- Not yet run through Wan VACE or Fun Control; not yet tested with pose, or with a repainted clay start frame.
- Whether a gamma on the depth (more tones for the front ranks) beats plain inverse depth.


## Extending it (moved from crowd-blockouts.md 2026-12-04 for the size budget)

- Your own soldier: `--save-blend`, then replace the part meshes in `crowd.blend` with a rigged figure, or build
  a bank of 6 to 8 animated variants with offset NLA strips and instance them; Quaternius (CC0 animation library)
  and MPFB (CC0 characters) are the free sources.
- A real or generated set (terrain from `pw.py place`, a splat, a castle) goes in the `.blend` before rendering;
  the depth pass then carries the set too.
- Cavalry, siege engines, arrows: not built in; add them as objects in the saved `.blend`.
- Debris, a falling wall, banners and cloaks: bake rigid bodies and cloth headless in the saved `.blend`, then
  render the passes (recipes `rigidbody-bake`, `cloth-bake` in polywright-blender). Birds or a routed crowd: a
  Boids particle system follows a stack of rules (goal, avoid, separate, flock, follow the leader); the rule
  names exist in 5.2, the behaviour is untested here.
