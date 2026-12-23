# Modelling with code

Back to [SKILL.md](../SKILL.md). Sources: polywright research notes `2026-10-11-ai-agents-and-3d.md` (agent
benchmarks: LL3M arXiv 2508.08228, 3DCodeBench 2606.01057, 3DHarnessBench 2609.06535, BlenderGym) and
`2026-10-11-generative-3d.md` section 5.

## Why code

An agent writing code gets exact dimensions, sharp edges, named parts, repeatable output and something it can
edit. Benchmarks found feeding tracebacks back raised scripts that run from 0.70 to 0.97, but shape quality
barely moved: shape errors are fixed by measuring and looking, not by retrying.

## Pattern: named parts plus checks

```python
# build.py: run with  python pw.py bpy build.py -- --out work/bench.blend
import bpy, sys, math
args = sys.argv[sys.argv.index("--") + 1:]
out = args[args.index("--out") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)

DIMS = {"length": 1.8, "seat_h": 0.45, "seat_d": 0.42, "slat_t": 0.035, "leg_w": 0.06}   # metres, real size

def box(name, size, loc):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    return o

parts = []
for i, y in enumerate((-0.15, -0.05, 0.05, 0.15)):
    parts.append(box("seat_slat_%d" % i, (DIMS["length"], 0.09, DIMS["slat_t"]), (0, y, DIMS["seat_h"])))
for x in (-0.8, 0.8):
    parts.append(box("leg_%+.1f" % x, (DIMS["leg_w"], DIMS["seat_d"], DIMS["seat_h"]), (x, 0, DIMS["seat_h"] / 2)))

# checks, printed for the agent to read
xs = [v.co.x for o in parts for v in o.data.vertices]
zs = [v.co.z for o in parts for v in o.data.vertices]
print("[pw] check length %.3f m (want %.2f)" % (max(xs) - min(xs), DIMS["length"]))
print("[pw] check seat top %.3f m" % max(zs))
print("[pw] parts", len(parts))
bpy.ops.wm.save_as_mainfile(filepath=out)
```

Then `pw.py render work/bench.blend --out renders/v01` and look. Units are metres; origins at the base;
one object per material if it will be painted or printed in colour.

## Solids for printing and CAD

- **build123d** (Python 3.12+, OCCT): context builders, fillets and chamfers that work, STEP and STL export. 0.15.0
  (2026-12-18, the last before 1.0) breaks older scripts: write points out (`Line((-5, 0), (5, 0))`, not `Line(-5, 5)`),
  give everything after `path` in `sweep` by keyword, and `align` of `Circle` and `mode` of `JernArc` too; code that goes
  through `.wrapped` imports `nanocct`, not `OCP`. What warns as deprecated today is gone in 1.0.
- **CadQuery** (Python, OCCT): fluent API, large example base.
- **OpenSCAD**: CSG language; `openscad -o out.stl model.scad` (and `--backend=manifold` on recent builds for
  speed); watertight by construction. The last stable release is 2021.01; 2026.11 is in release candidates (RC1
  2026-12-15).
- **FreeCAD** headless (`freecadcmd`): when an existing FCStd model must be edited.

Rules: model at real size in millimetres; chamfer bed-facing edges; 0.3 mm clearance between parts that
move; walls at least 1.2 mm; export STEP for CAD users and STL or 3MF for slicers; check the STL with
`pw.py check --target print-fdm`.

## Stairs and rails (architecture checks)

Add these to the checks of any building, station or interior script. Every flight has clear floor in front of its foot (at least the flight width deep, facing the space it serves) and a landing at its head; a foot or head against a wall is a modelling error, not a style. Risers about 7 in (178 mm), treads about 11 in (280 mm) or more, a landing every 12 ft (3.7 m) of rise. Guards 42 in (1.07 m) high; handrails 34-38 in (0.86-0.97 m). Glass balustrades usually get a top rail or handrail cap. Most real ones have one, above all in public buildings, because people must see that a drop is guarded. Frameless glass with no cap exists but is rare: model it only when the reference shows it, and give the glass a visible edge, tint or base shoe. Check it in the contact sheet: if you cannot see the rail, neither can the viewer.

## Vehicles with doors (train cars, buses, lifts)

When players ride the vehicle in an engine, the model is only the skin. Cut real openings in the shell for each door: jambs, head and sill as solid strips, about as deep as the wall, with the sill at platform height. Keep the doors and the floor out of the mesh. The engine builds them as separate moving parts (Source: `func_door` brushes parented to a `func_tracktrain`). Store the door centres and opening sizes as constants in one place and have the level script read them, so the openings and the door parts line up. A moving model must be dynamic (Source: no `$staticprop`). Check in a shot from inside the car that each opening sits over its door and the sill meets the platform edge. Worked example: `pmcar()` in `tools/pm_models.py` of m4bwav/penn-modern-gmod (0.7.0).

## Mechanical limbs that move (walkers, cranes, pistons)

Build a limb that will be animated as separate named parts, each with its origin at the joint it turns on, so a rotation in the engine needs no offset. Split a telescoping part in two: a housing (bearing, drum, rings, bolts) that never scales, and a rod that stretches along its own axis from the joint. Stretching one combined mesh squashes the bolts and rings and reads as rubber. Give each joint its mechanical stops (the angle range the real part allows) in the brief, and check renders at both stops. In a web or game target, merge the many small trim parts of a rigid piece into one mesh per material, keeping the moving pieces separate. [The Wandering House by blendi, patch.gg, read 2026-12-13; one model, method only] <!-- harvestwright: patch-wandering-house https://patch.gg/blendi/the-wandering-house tier B 2026-12-13 -->

## Procedural (variations)

Geometry Nodes or plain bpy loops for fences, buildings, scattered rocks and trees. Seeded randomness, so the same
seed rebuilds the same scene. Set a Geometry Nodes input in Blender 5.2 with
`mod.properties.inputs.Socket_2.value = x` (the 4.x `mod["Socket_2"] = x` fails; see polywright-blender).

## Agent loop that works

Plan (named parts and dimensions in the brief), act (script), critique (measure plus a contact sheet against the
reference) as separate passes; save a numbered .blend per milestone; after a fix, `pw.py partdiff` old against new with
`--allow-change` for the parts you meant to edit, since a rerun script can move or drop others unseen; spend more on checking than on generating
when the budget is large (BlenderGym).
