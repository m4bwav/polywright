# bpy recipes for hierarchy, motion and repeats (Blender 5.2)

Parenting without a jump, procedural motion with F-modifiers, a first-person camera, drivers, keyframing a rigged character, and a unit repeated along a curve; edge wear and
hand-painted bakes moved to [bpy-recipes-texture.md](bpy-recipes-texture.md). Back to [SKILL.md](../SKILL.md);
also [bpy-recipes.md](bpy-recipes.md). Every block is run by `tests/test_recipes.py` in Blender 5.2.1, asserts
its own result and prints `[pw] ok ...`. Ideas after Acampora, *Python Scripting in Blender* (2023); the code is new.

## Parent and keep the world transform

Setting `child.parent` alone moves the child by the parent's transform. Set `matrix_parent_inverse` to the
parent's inverted world matrix to keep it in place. When you write `matrix_world` on many objects, go parents
first (sort by ancestor count), or children move twice.

```python
# recipe: parent-keep-transform
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
p = bpy.data.objects.new("parent", None); c = bpy.data.objects.new("child", None)
for o in (p, c):
    bpy.context.scene.collection.objects.link(o)
p.location = (2, 0, 1); p.rotation_euler = (0, 0, 0.7); c.location = (0, 3, 0)
bpy.context.view_layer.update()
before = c.matrix_world.copy()                       # a live reference without .copy()
c.parent = p
c.matrix_parent_inverse = p.matrix_world.inverted()
bpy.context.view_layer.update()
assert all(abs(a - b) < 1e-5 for ra, rb in zip(before, c.matrix_world) for a, b in zip(ra, rb))
def depth(o):
    n = 0
    while o.parent:
        o, n = o.parent, n + 1
    return n
assert [o.name for o in sorted((c, p), key=depth)] == ["parent", "child"]
print("[pw] ok parent kept world transform")
```

## Procedural motion with F-modifiers

Noise, loops and steps go on the F-curve as modifiers, not as baked keys. Types: GENERATOR, FNGENERATOR,
ENVELOPE, CYCLES, NOISE, LIMITS, STEPPED, SMOOTH. A modifier can be limited to a frame range
(`use_restricted_range`, `frame_start`, `frame_end`). Convert seconds to frames with `scene.render.fps`.

```python
# recipe: procedural-motion
import bpy
from bpy_extras import anim_utils
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; o = bpy.data.objects.new("bob", None); sc.collection.objects.link(o)
fps = sc.render.fps
for f, z in ((1, 0.0), (1 + fps, 1.0)):              # one rise over one second
    o.location.z = z
    assert o.keyframe_insert("location", index=2, frame=f)   # returns False on failure, does not raise
ad = o.animation_data
fc = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves.find("location", index=2)
fc.modifiers.new("CYCLES")                           # repeat the rise forever; what travels (a walk) needs mode_after = "REPEAT_OFFSET"
n = fc.modifiers.new("NOISE"); n.strength = 0.5
n.use_restricted_range = True; n.frame_start, n.frame_end = 3 * fps, 4 * fps   # shake in second 3 only
plain = fc.evaluate(1 + fps // 2)
assert abs(fc.evaluate(1 + fps + fps // 2) - plain) < 1e-4     # cycled
assert any(abs(fc.evaluate(3 * fps + k) - fc.evaluate(1 + (3 * fps + k - 1) % fps)) > 1e-3 for k in range(1, fps))
print("[pw] ok procedural motion", [m.type for m in fc.modifiers])
```

## First-person camera: glances, focus pulls, footsteps

Three rules that measured better than keying the camera by hand (harvestwright: sqv-gaze-saccades
https://github.com/Zambrini/squirrel-view-opus-5-6 tier A 2026-12-25; the code is new):

- **Focus: interpolate 1 / distance, not metres.** Blur grows with |1/focus - 1/object|. On a 24-frame pull from 0.4 m
  to 12 m, keys in metres put 24 % of the whole blur change into one frame, distance on a log scale 10 %, 1/distance 6 %.
  From 1.5 m to 4 m the three are close (8, 7 and 6 %).
- **Bob: add up speed / stride(speed) for the phase, and scale the height by speed.** The stride grows with speed: 1.9
  steps a second at a walk, 2.8 at a 4 m/s run; one fixed at 0.7 m gives 5.7, which looks like jitter. A bob on the clock
  is 4.7 steps out after 14 s of changing speed and goes on at rest; this one does neither. Never distance / stride(speed
  now): the phase then jumps by whole steps when the speed changes.
- **Gaze: hold, then move for a set time.** List (start second, new angle, duration): 0.1 to 0.2 s for a glance, 0.3 to
  0.6 s for a slow look. The easing curve hardly matters: at 24 fps a glance has two frames between its ends.

```python
# recipe: first-person-camera
import bpy, math
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; fps = sc.render.fps; END = 6.0
cam = bpy.data.objects.new("eyes", bpy.data.cameras.new("eyes")); sc.collection.objects.link(cam); sc.camera = cam
YAW = [(1.0, 25, 0.15), (2.0, -10, 0.4)]                         # degrees: (start s, new value, duration s)
FOCUS = [(2.0, 0.4, 0.5), (4.0, 12.0, 1.0)]                      # metres
SPEED = [(0.5, 1.4, 0.3), (3.0, 4.0, 0.5), (4.5, 0.0, 0.4)]      # metres per second
BOB, EYE = 0.03, 1.65                                            # height at 1.4 m/s, eye height
def stride(v): return 0.35 + 0.27 * v                            # metres per step: 0.73 at a walk, 1.43 at a 4 m/s run
def held(keys, first, t):
    v = first
    for start, new, dur in keys:
        u = min(1.0, max(0.0, (t - start) / dur)); v += (new - v) * u * u * (3 - 2 * u)
    return v
cam.rotation_mode = "XYZ"; cam.data.dof.use_dof = True
walked, phase, rates, bobs, foc = 0.0, 0.0, [], [], []
for k in range(int(END * fps) + 1):
    t = k / fps; v = held(SPEED, 0.0, t); walked += v / fps
    last = phase; phase += 2 * math.pi * v / stride(v) / fps; rates.append((phase - last) * fps / 2 / math.pi)
    amp = BOB * min(1.5, v / 1.4)                                              # no speed, no bob
    bob = amp * math.sin(phase)
    cam.location = (0, walked, EYE + bob)
    cam.rotation_euler = (math.radians(88) - 0.2 * amp * math.cos(phase), 0, math.radians(held(YAW, 0.0, t)))
    cam.data.dof.focus_distance = 1 / held([(s, 1 / m, d) for s, m, d in FOCUS], 1 / 3.0, t)
    for o, path in ((cam, "location"), (cam, "rotation_euler"), (cam.data, "dof.focus_distance")):
        o.keyframe_insert(path, frame=1 + k)
    bobs.append(bob); foc.append(1 / cam.data.dof.focus_distance)
sc.frame_end = 1 + k
steps = sum(a < 0 <= b for a, b in zip(bobs, bobs[1:]))
assert abs(steps - phase / 2 / math.pi) <= 1 and max(map(abs, bobs[-fps:])) < 1e-6   # one bob per step, still at rest
assert abs(rates[2 * fps] - 1.9) < 0.1 and 2.7 < max(rates) < 2.9 and min(rates) >= 0  # steps a second: walk, run, never a jump
pull = foc[4 * fps:5 * fps + 1]
assert max(abs(a - b) for a, b in zip(pull, pull[1:])) < 0.07 * abs(pull[0] - pull[-1])   # no frame carries the pull
sc.frame_set(1 + int(1.5 * fps)); assert abs(math.degrees(cam.rotation_euler.z) - 25) < 1e-3
print("[pw] ok first-person camera: %.1f m, %d steps" % (walked, steps))
```

## Drivers

`driver_add` returns an F-curve; its `.driver` holds the expression. A SCRIPTED expression sees only its own
variables, `frame` and the math functions. Variable types: SINGLE_PROP (one RNA path), TRANSFORMS, ROTATION_DIFF,
LOC_DIFF (distance between two objects), CONTEXT_PROP. A custom property's path is `'["name"]'`. Scripted
expressions that are not "simple" need Python auto-run (see the traps file, Running).

```python
# recipe: drivers
import bpy, math
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
ctl = bpy.data.objects.new("ctl", None); o = bpy.data.objects.new("swing", None)
for x in (ctl, o):
    sc.collection.objects.link(x)
ctl["amp"] = 0.5
d = o.driver_add("rotation_euler", 0).driver
d.type = "SCRIPTED"
v = d.variables.new(); v.name = "amp"; v.type = "SINGLE_PROP"
v.targets[0].id_type = "OBJECT"; v.targets[0].id = ctl; v.targets[0].data_path = '["amp"]'
d.expression = "amp * sin(frame / 10)"
print("simple expression:", d.is_simple_expression)    # True: runs without Python
sc.frame_set(16)
assert abs(o.rotation_euler.x - 0.5 * math.sin(1.6)) < 1e-4, o.rotation_euler.x
print("[pw] ok driver", round(o.rotation_euler.x, 4))
```

## Repeat a unit along a curve (tracks, chains, belts, fences)

Model one unit with its origin at its centre and both it and the curve at the world origin. Array with Fit Curve
comes before the Curve modifier in the stack; the other order bends one unit and then copies it straight. After
Belec, *Blender: Create Incredible Models*; the code is new.

```python
# recipe: curve-array
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.curve.primitive_bezier_circle_add(radius=3); path = bpy.context.active_object
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0)); link = bpy.context.active_object
link.scale = (0.3, 0.6, 0.1)                                       # one track plate, origin at its centre, at the world origin
with bpy.context.temp_override(object=link, active_object=link, selected_objects=[link]):
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
arr = link.modifiers.new("array", "ARRAY"); arr.fit_type = "FIT_CURVE"; arr.curve = path
arr.relative_offset_displace = (1.15, 0, 0)                        # gap between plates along local X
crv = link.modifiers.new("curve", "CURVE"); crv.object = path; crv.deform_axis = "POS_X"
assert [m.type for m in link.modifiers] == ["ARRAY", "CURVE"]       # Array first, or one bent plate
ev = link.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
xs = [v.co.x for v in ev.vertices]; ys = [v.co.y for v in ev.vertices]
assert len(ev.vertices) > 8 * 40 and max(xs) - min(xs) > 5 and max(ys) - min(ys) > 5, (len(ev.vertices), max(xs) - min(xs))
print("[pw] ok curve array, plates", len(ev.vertices) // 8)
```

## Animate an imported rigged character

For a downloaded rig (FBX, glTF, .blend in a zip): import it, find the armature, key pose bones in an action,
then render a few frames as a sheet before tuning. A live MCP session suits tuning by eye; this runs headless.
Source of the idea: a live Blender MCP run that animated a rigged character from one prompt
([r/aigamedev](https://www.reddit.com/r/aigamedev/comments/1xtgir8/)). The test builds its own two-bone rig.

```python
# recipe: animate-rigged-character
import bpy, math
bpy.ops.wm.read_factory_settings(use_empty=True)
# after a real import: arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
ad = bpy.data.armatures.new("rig"); arm = bpy.data.objects.new("rig", ad); bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
b1 = ad.edit_bones.new("root"); b1.head, b1.tail = (0, 0, 0), (0, 0, 1)
b2 = ad.edit_bones.new("arm"); b2.head, b2.tail = (0, 0, 1), (0, 0, 2); b2.parent = b1
bpy.ops.object.mode_set(mode="POSE")
sc = bpy.context.scene; sc.frame_start, sc.frame_end = 1, 48
pb = arm.pose.bones["arm"]; pb.rotation_mode = "XYZ"
for f, deg in ((1, 0), (24, 60), (48, 0)):                      # pose bones, not edit bones, carry animation
    pb.rotation_euler = (math.radians(deg), 0, 0); pb.keyframe_insert("rotation_euler", frame=f)
bpy.ops.object.mode_set(mode="OBJECT")
act = arm.animation_data.action; act.name = "wave"
sc.frame_set(24); bpy.context.view_layer.update()
assert abs(arm.pose.bones["arm"].rotation_euler.x - math.radians(60)) < 1e-4
print("[pw] ok rigged character keyed, action", act.name)
```

Bone names differ per rig (Mixamo `mixamorig:`, Rigify `DEF-`/`ORG-`): list `arm.pose.bones.keys()` first and key
the control bones, never the deform bones of a Rigify rig.

## Rigid box character, one NLA strip per action

Each part is skinned to one bone at weight 1 (no weight painting); each action goes on its own NLA track, because
the glTF exporter otherwise ships only the active action. Idea from Back To Code (YouTube B-vI6rRxfIk).

```python
# recipe: rigid-skin-boxes
import bpy, math
bpy.ops.wm.read_factory_settings(use_empty=True)
ad = bpy.data.armatures.new("rig"); arm = bpy.data.objects.new("rig", ad); bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
for n, z in (("body", 0.5), ("head", 1.2)):
    b = ad.edit_bones.new(n); b.head, b.tail = (0, 0, z - 0.3), (0, 0, z + 0.3)
bpy.ops.object.mode_set(mode="OBJECT")
for n, z in (("body", 0.5), ("head", 1.2)):                     # one box per bone, weight 1.0, armature modifier
    bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 0, z)); box = bpy.context.object; box.name = n
    box.vertex_groups.new(name=n).add([v.index for v in box.data.vertices], 1.0, "REPLACE")
    box.modifiers.new("rig", "ARMATURE").object = arm; box.parent = arm
arm.animation_data_create(); pb = arm.pose.bones["head"]; pb.rotation_mode = "XYZ"
for name, amp in (("idle", 5), ("walk", 20)):
    act = bpy.data.actions.new(name); arm.animation_data.action = act
    for f in range(1, 25, 3):                                     # sine keyed every third frame
        pb.rotation_euler = (math.radians(amp) * math.sin(f / 24 * 2 * math.pi), 0, 0); pb.keyframe_insert("rotation_euler", frame=f)
    act.use_fake_user = True
    arm.animation_data.nla_tracks.new().strips.new(name, 1, act); arm.animation_data.action = None
assert sorted(t.strips[0].action.name for t in arm.animation_data.nla_tracks) == ["idle", "walk"]
print("[pw] ok rigid boxes, NLA strips", len(arm.animation_data.nla_tracks))
```
