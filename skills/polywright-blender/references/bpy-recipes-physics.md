# bpy recipes for physics, rigs and volumes (Blender 5.2)

Rigid-body, cloth and cable bakes, why a Rigify rig is not a game skeleton, binding by hand, and volume remeshing. Back to
[SKILL.md](../SKILL.md); also [bpy-recipes.md](bpy-recipes.md) and [bpy-recipes-scenes.md](bpy-recipes-scenes.md).
Every block is run by `tests/test_recipes.py` in Blender 5.2.1, asserts its own result and prints
`[pw] ok ...`. Ideas credited to the books they came from; the code is new.

## Rigid bodies, baked headless

Falling debris or a toppled wall for a set piece. Apply scale first and put each origin at the centre of mass,
or collisions misbehave and bodies drift (after Pearson, *Learn Blender Simulations the Right Way*, rigid bodies).
Bake before rendering, with the cache next to the `.blend`, not in the temporary folder.

A pile that bursts at frame 1 starts with overlapping shapes (after Bridges, *Blender 5 Best Practices*, ch. 9). Use BOX or
CONVEX_HULL with the margin off: such piles stand even when they touch. MESH always adds `collision_margin` (0.04 m), also with
`use_margin` off, and ten touching crates flew more than 100 crate sizes; more substeps made it worse.
A passive MESH floor lifts what stands on it by that margin: use a BOX floor. If a hollow shape
needs MESH, set the margin to 0.001 and leave 3 mm between bodies. Props of a few centimetres topple by themselves at
10 substeps and stand at 60 (R-20261231-2).

```python
# recipe: rigidbody-bake
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.frame_end = 60
bpy.ops.mesh.primitive_plane_add(size=10); bpy.ops.rigidbody.object_add(type="PASSIVE")
bpy.context.active_object.rigid_body.collision_shape = "BOX"      # a flat floor: the default hull lets bodies through
crates = []
for i in range(10):                                                # a pile of 3 cm crates, touching
    bpy.ops.mesh.primitive_cube_add(size=0.03, location=(0, 0, 0.015 + 0.03 * i)); box = bpy.context.active_object
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)  # all three default to True:
    # applying location too moves the origin (the centre of mass) to the world origin, inside the floor
    bpy.ops.rigidbody.object_add(type="ACTIVE"); box.rigid_body.collision_shape = "BOX"; crates.append(box)
w = sc.rigidbody_world; w.substeps_per_frame = 60                  # 10 by default: this pile topples
w.point_cache.frame_end = sc.frame_end                             # the cache has its own range (250 by default)
with bpy.context.temp_override(scene=sc, point_cache=w.point_cache):
    bpy.ops.ptcache.bake(bake=True)
path = {}
for f in range(1, sc.frame_end + 1):
    sc.frame_set(f); path[f] = [c.matrix_world.copy() for c in crates]
moved = max((a.translation - b.translation).length for a, b in zip(path[1], path[60]))
assert moved < 0.003, moved                                        # a tenth of a crate
# plain keys for an export: rigidbody.bake_to_keyframes fails without a window
bpy.ops.object.select_all(action="DESELECT")
for k, c in enumerate(crates):
    bpy.context.view_layer.objects.active = c; bpy.ops.rigidbody.object_remove()
    for f in path:
        c.matrix_world = path[f][k]
        c.keyframe_insert("location", frame=f); c.keyframe_insert("rotation_euler", frame=f)
sc.frame_set(60); top = crates[-1].matrix_world.translation
assert (top - path[60][-1].translation).length < 1e-4 and crates[-1].rigid_body is None
print("[pw] ok pile of crates moved %.4f m, now plain keys" % moved)
```

## Pinned cloth, baked headless

Banners and cloaks: a pin vertex group holds one edge, the Cloth modifier comes before Subdivision, never after
(after Pearson, the cloth chapters; *Squeaky Clean Topology in Blender* wants even, near-square quads for cloth).

```python
# recipe: cloth-bake
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.frame_end = 30
bpy.ops.mesh.primitive_grid_add(x_subdivisions=20, y_subdivisions=20, size=1, location=(0, 0, 2))
flag = bpy.context.active_object
pin = flag.vertex_groups.new(name="pin")
pin.add([v.index for v in flag.data.vertices if v.co.y > 0.49], 1.0, "REPLACE")  # one edge
cloth = flag.modifiers.new("cloth", "CLOTH"); cloth.settings.vertex_group_mass = "pin"
flag.modifiers.new("smooth", "SUBSURF")                            # after the cloth
with bpy.context.temp_override(scene=sc, active_object=flag, point_cache=cloth.point_cache):
    bpy.ops.ptcache.bake(bake=True)
sc.frame_set(30)
me = flag.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
zs = [(flag.matrix_world @ v.co).z for v in me.vertices]
assert min(zs) < 1.8 and max(zs) > 1.99, (min(zs), max(zs))       # it hangs from the pinned edge
print("[pw] ok cloth lowest z %.2f, pinned edge %.2f" % (min(zs), max(zs)))
```

## A cable between moving things

A cable that only hangs is a catenary curve with a bevel. When its ends move or it lies over something, simulate a
flat ribbon and let the round cable follow it by Surface Deform (after van den Hemel, *Blender Secrets*, cables). Hooks
stand above Cloth: below it the ends still sit on their objects, but the cloth never feels the pull and the cable
stretches (3.2 m for 2). A chain of edges without faces falls through colliders. Pin the hooked vertices and no others.

```python
# recipe: cable-sim
import bpy, math
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.frame_end = 80
N, L, W, R = 41, 2.0, 0.03, 0.02                                   # rows, length, ribbon width, cable radius
def add(name, verts, faces):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
xs = [L * (i / (N - 1) - 0.5) for i in range(N)]
rib = add("ribbon", [(x, s * W / 2, 2) for x in xs for s in (-1, 1)], [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(N - 1)])
rib.hide_render = True
tube = add("cable", [(x, R * math.cos(a * math.pi / 4), 2 + R * math.sin(a * math.pi / 4)) for x in xs for a in range(8)],
           [(8 * i + a, 8 * i + (a + 1) % 8, 8 * i + 8 + (a + 1) % 8, 8 * i + 8 + a) for i in range(N - 1) for a in range(8)])
bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=2, location=(0, 0, 1.6), rotation=(math.pi / 2, 0, 0))
bar = bpy.context.active_object; bar.modifiers.new("hit", "COLLISION"); bar.collision.thickness_outer = R  # room for the round cable
pin, ends = rib.vertex_groups.new(name="pin"), []
for side, z in ((-1, 2.6), (1, 1.7)):
    ids = [v.index for v in rib.data.vertices if abs(v.co.x - side * L / 2) < 1e-4]; pin.add(ids, 1, "REPLACE")
    e = bpy.data.objects.new("end", None); sc.collection.objects.link(e); e.location = (side * L / 2, 0, 2)
    e.keyframe_insert("location", frame=1); bpy.context.view_layer.update()
    h = rib.modifiers.new("hook", "HOOK"); h.object = e; h.vertex_indices_set(ids); h.matrix_inverse = e.matrix_world.inverted()
    e.location = (side * L / 4, 0, z); e.keyframe_insert("location", frame=40); ends.append((e, ids))
sc.frame_set(1); bpy.context.view_layer.objects.active = tube
sd = tube.modifiers.new("follow", "SURFACE_DEFORM"); sd.target = rib
bpy.ops.object.surfacedeform_bind(modifier="follow"); assert sd.is_bound  # at frame 1, both straight
cl = rib.modifiers.new("cloth", "CLOTH"); cl.settings.vertex_group_mass = "pin"; cl.settings.quality = 10  # below the hooks
cl.collision_settings.distance_min = 0.01; cl.point_cache.frame_end = sc.frame_end
with bpy.context.temp_override(scene=sc, active_object=rib, point_cache=cl.point_cache):
    bpy.ops.ptcache.bake(bake=True)
sc.frame_set(80); dg = bpy.context.evaluated_depsgraph_get()
r = [v.co.copy() for v in rib.evaluated_get(dg).data.vertices]; t = [v.co.copy() for v in tube.evaluated_get(dg).data.vertices]
length = sum((r[2 * i + 2] - r[2 * i]).length for i in range(N - 1))
off = max((sum((r[i] for i in ids), e.location * 0) / len(ids) - e.location).length for e, ids in ends)
sunk = 0.25 - min(math.hypot(p.x, p.z - 1.6) for p in t)
assert abs(length - L) < 0.05 and off < 1e-3 and sunk < 0.005, (length, off, sunk)
print("[pw] ok cable %.2f m long, ends off %.4f, in the bar %.4f" % (length, off, sunk))
```

## A Rigify rig is not a game skeleton

Rigify builds a full animation rig in one call (after *Blender 3D By Example*, Rigify), but its export keeps far
more bones than the deform set: the deform bones' non-deform parents come along even with
`use_armature_deform_only`. Unity Humanoid, Roblox and a Madness `Character_Ref` want a deform-only hierarchy:
build one from the DEF bones, or start from the plain metarig, Mixamo or AccuRIG.

```python
# recipe: rigify-export
import bpy, importlib.util, os, tempfile
OUT = os.environ.get("PW_OUT", tempfile.gettempdir())
if importlib.util.find_spec("addon_utils") is None:               # the bpy module from PyPI ships no add-ons
    print("[pw] ok rigify skipped: needs the Blender app (bundled Rigify add-on)")
else:
    import addon_utils
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable("rigify", default_set=True)
    bpy.ops.object.armature_human_metarig_add(); meta = bpy.context.active_object
    bpy.ops.pose.rigify_generate()
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE" and o is not meta)
    deform, total = sum(1 for b in rig.data.bones if b.use_deform), len(rig.data.bones)
    for o in bpy.context.scene.objects:
        o.select_set(o is rig)
    bpy.context.view_layer.objects.active = rig
    path = os.path.join(OUT, "rig.fbx")
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE"},
                             use_armature_deform_only=True, add_leaf_bones=False)
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=path)
    back = sum(len(o.data.bones) for o in bpy.data.objects if o.type == "ARMATURE")
    assert back > deform, (back, deform)                          # the caveat: more than the deform set
    print("[pw] ok rigify", total, "bones,", deform, "deform,", back, "after a deform-only FBX export")
```

## Volume remesh and smooth merge (prints)

Mesh to Volume then Volume to Mesh rebuilds one closed surface at a chosen voxel size: overlapping parts merge
and gaps under the voxel close (after the Geometry Nodes book, the volume chapters). Keep the exterior band at
its default; a wider band grows the result.

```python
# recipe: volume-remesh
import bpy, bmesh
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(radius=1); a = bpy.context.active_object
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.8, location=(1.2, 0, 0)); b = bpy.context.active_object
for o in (a, b): o.select_set(True)
bpy.context.view_layer.objects.active = a; bpy.ops.object.join()  # two overlapping shells, one object
ng = bpy.data.node_groups.new("volume_remesh", "GeometryNodeTree")
ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
gi, go = ng.nodes.new("NodeGroupInput"), ng.nodes.new("NodeGroupOutput")
m2v, v2m = ng.nodes.new("GeometryNodeMeshToVolume"), ng.nodes.new("GeometryNodeVolumeToMesh")
m2v.inputs["Voxel Size"].default_value = 0.05                    # adapt: smaller keeps more detail
ng.links.new(gi.outputs[0], m2v.inputs["Mesh"]); ng.links.new(m2v.outputs[0], v2m.inputs["Volume"])
ng.links.new(v2m.outputs[0], go.inputs[0])
mod = a.modifiers.new("remesh", "NODES"); mod.node_group = ng
bpy.ops.object.modifier_apply(modifier=mod.name)
bm = bmesh.new(); bm.from_mesh(a.data)
open_edges = sum(1 for e in bm.edges if not e.is_manifold)
seen, parts = set(), 0
for v in bm.verts:                                                 # connected pieces
    if v in seen:
        continue
    parts += 1; stack = [v]; seen.add(v)
    while stack:
        for e in stack.pop().link_edges:
            for w in e.verts:
                if w not in seen:
                    seen.add(w); stack.append(w)
assert open_edges == 0 and parts == 1, (open_edges, parts)
print("[pw] ok volume remesh", len(bm.faces), "faces, one closed piece")
```

## Bind a mesh to an armature by hand

Without automatic weights: one vertex group per bone, named exactly like the bone, filled with
`vg.add(indices, weight, "REPLACE")`, and an ARMATURE modifier whose `.object` is the rig. Build bones in edit
mode (`edit_bones.new`) and leave edit mode before binding.

```python
# recipe: armature-bind
import bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
arm = bpy.data.objects.new("rig", bpy.data.armatures.new("rig")); bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
b = arm.data.edit_bones.new("arm"); b.head, b.tail = (0, 0, 0), (0, 0, 1)
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5)); me = bpy.context.active_object
vg = me.vertex_groups.new(name="arm")
vg.add([v.index for v in me.data.vertices], 1.0, "REPLACE")
me.modifiers.new("rig", "ARMATURE").object = arm
arm.pose.bones["arm"].location = (0, 0.5, 0)           # bone-local: moves along the bone's Y, i.e. world Z
bpy.context.view_layer.update()
ev = me.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
z = [v.co.z for v in ev.vertices]
assert abs(min(z)) < 1e-4, min(z)                      # mesh-local: the bottom rose from -0.5 to 0
print("[pw] ok armature bind, lowest vertex z", round(min(z), 3))
```

## Volumes from numpy (OpenVDB)

A density field simulated outside Blender (numpy) renders once written as an OpenVDB fog volume with Blender's
bundled `openvdb`. [scripts/vdb_from_numpy.py](../scripts/vdb_from_numpy.py) prints one JSON line (active voxels,
world bbox of cell centres, min, max); `--blend` adds a Volume object with Attribute `density` x `DensityScale`
into Volume Absorption. One file per frame for a sequence. After Leonxlnx/ink-dragon (MIT), written fresh;
tested by `tests/test_vdb_from_numpy.py`.

```bash
blender -b --factory-startup --python vdb_from_numpy.py -- --in field.npy --out out.vdb --voxel 0.01 --origin -0.64,-0.64,0 --tolerance 1e-4 --blend preview.blend
```

Traps: axes are (x, y, z); values at or below `--tolerance` stay inactive (0 keeps a Gaussian's whole tail); outside
Blender on Windows, `import openvdb` needs `os.add_dll_directory('<Blender>/blender.shared')` first.

