"""A small tank with a spinning radar, front on -Y: a model to try `pw.py directions` on.

    pw.py bpy tank.py -- /full/path/tank.blend
    pw.py directions tank.blend --out renders --directions 8 --canvas 64
    pxw.py rendersheet renders out --name tank --keep barrel,antenna --tint team,radar   (pixelwright)
"""
import bpy, json, math, sys
out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def mat(name, rgb, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m
OLIVE, DARK, STEEL, TEAM = mat("olive", (.16, .2, .07)), mat("rubber", (.025, .025, .03)), mat("steel", (.35, .37, .4), .35, .6), mat("team", (.7, .05, .03))
def put(name, m, parent=None):
    o = bpy.context.object; o.name = name; o.data.materials.append(m)
    if parent: o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted()
    return o
def box(name, at, size, m, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at); bpy.context.object.scale = size
    b = bpy.context.object.modifiers.new("b", "BEVEL"); b.width = .06; b.segments = 2
    return put(name, m, parent)
def rod(name, at, r, l, m, rot=(0, 0, 0), parent=None):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=l, location=at, rotation=rot, vertices=24)
    return put(name, m, parent)
for s in (-1, 1):
    box("track_%d" % s, (s * 1.25, 0, .5), (.6, 4.2, 1.0), DARK)
    for y in (-1.5, -.5, .5, 1.5):
        rod("track_wheel_%d_%g" % (s, y), (s * 1.56, y, .42), .36, .08, STEEL, (0, math.pi / 2, 0))
box("hull_main", (0, 0, .95), (2.1, 3.9, .8), OLIVE)
box("team_stripe", (0, 1.35, 1.38), (1.9, .6, .1), TEAM)
rod("turret_base", (0, -.1, 1.65), .95, .7, OLIVE)
rod("barrel_gun", (0, -2.0, 1.72), .1, 2.6, STEEL, (math.pi / 2, 0, 0))
rod("antenna_mast", (.6, .5, 2.7), .035, 1.6, STEEL)
piv = bpy.data.objects.new("radar_pivot", None); piv.location = (-.4, .3, 2.2); sc.collection.objects.link(piv)
bpy.context.view_layer.update()
box("radar_dish", (-.4, .3, 2.25), (1.0, .14, .4), TEAM, piv)
sc["sprite_parts"] = json.dumps({"hull": "hull_", "track": "track_", "turret": "turret_", "barrel": "barrel_", "antenna": "antenna_", "team": "team_", "radar": "radar_dish"})
sc["loop"] = json.dumps([{"object": "radar_pivot", "rotate_axis": "Z", "degrees": 180}])
bpy.ops.wm.save_as_mainfile(filepath=out)
