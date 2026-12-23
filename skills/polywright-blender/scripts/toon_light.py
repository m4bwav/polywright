"""Light-driven toon material for EEVEE with Blender 5.3's Material Lighting nodes, built headless.
harvestwright: rd-blender-lighting-nodes https://www.reddit.com/comments/1yhse6o/ tier - 2026-12-12 (ideas and node names only, written fresh)

blender -b [scene.blend] --factory-startup --python toon_light.py -- [--object NAME | --demo] [--bands 2]
  [--threshold 0.5] [--rim 0.6] [--rim-light NAME ...] [--color r,g,b] [--ambient 0.08] [--render out.png]
  [--size 256] [--save out.blend] [--plain]
One shader for every render: only the lights change it. Per light (the nodes between Light Evaluation and Light
Accumulation run once per light), the diffuse factor is cut into flat bands by Greater Than steps, tinted by the
light's colour, and a fresnel rim is added where the light reaches, only on lights whose custom property 'rim' is
1 (Attribute node, Light type). --plain renders the same scene with a Principled BSDF instead (the before case).
--demo builds a UV sphere, a sun and a camera. Prints one JSON line. Needs Blender 5.3 or later (EEVEE).
"""
import argparse
import json
import re
import sys


class Parser(argparse.ArgumentParser):
    """Python before 3.14 refuses a value such as -30,0,45 ("expected one argument")."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._negative_number_matcher = re.compile(r"-\.?\d")


def parse(argv):
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    ap = Parser(prog="toon_light.py")
    ap.add_argument("--object", help="mesh object to give the material")
    ap.add_argument("--demo", action="store_true", help="build a sphere, sun and camera scene")
    ap.add_argument("--bands", type=int, default=2, help="lit bands per light (1 = cel: lit or not)")
    ap.add_argument("--threshold", type=float, default=0.5, help="factor where the top band starts")
    ap.add_argument("--rim", type=float, default=0.6, help="fresnel cut for the rim; 0 turns the rim off")
    ap.add_argument("--rim-light", action="append", default=[], help="light object(s) that get rim=1")
    ap.add_argument("--color", default="0.8,0.35,0.2", help="base colour r,g,b")
    ap.add_argument("--ambient", type=float, default=0.08, help="flat fill so unlit sides are not black")
    ap.add_argument("--sun", default="40,0,30", help="demo sun rotation in degrees x,y,z")
    ap.add_argument("--mask", choices=["Mask", ""], default="Mask", help="gate by Light Evaluation's Mask (shadow) output; '' for none")
    ap.add_argument("--render", help="write an EEVEE render here")
    ap.add_argument("--size", type=int, default=256)
    ap.add_argument("--save", help="save the .blend here")
    ap.add_argument("--plain", action="store_true", help="Principled BSDF instead (comparison render)")
    a = ap.parse_args(argv)
    a.color = [float(v) for v in a.color.split(",")]
    if a.bands < 1 or not (a.object or a.demo):
        ap.error("--bands must be at least 1, and give --object or --demo")
    return a


def demo_scene(a):
    import bpy
    import math
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.0)
    obj = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    rot = [math.radians(float(v)) for v in a.sun.split(",")]
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = rot
    bpy.context.scene.collection.objects.link(sun)
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    cam.location = (0.0, -4.0, 0.0)
    cam.rotation_euler = (math.radians(90), 0.0, 0.0)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    world = bpy.data.worlds.new("World")
    world.color = (0.0, 0.0, 0.0)
    bpy.context.scene.world = world
    a.rim_light = a.rim_light or ["Sun"]
    return obj


def toon_material(a):
    import bpy
    m = bpy.data.materials.new("ToonLight")
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    L = nt.links.new
    out = N("ShaderNodeOutputMaterial")
    acc = N("ShaderNodeLightAccumulation")
    ev = N("ShaderNodeLightEvaluation")
    ev.mode = "DIFFUSE"
    info = N("ShaderNodeLightInfo")
    # Light Evaluation's Factor carries the light's falloff (about 1e-3 for a 400 W point light at 2.4 m, 0..1 for
    # a sun), so bands cut on the cosine between the normal and the light direction, gated by the Mask output
    geo = N("ShaderNodeNewGeometry")
    dot = N("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    L(geo.outputs["Normal"], dot.inputs[0])
    L(ev.outputs["Direction"], dot.inputs[1])
    vis = N("ShaderNodeMath")
    vis.operation = "MULTIPLY"
    L(dot.outputs["Value"], vis.inputs[0])
    L(ev.outputs[a.mask], vis.inputs[1]) if a.mask else None
    if not a.mask:
        vis.inputs[1].default_value = 1.0
    fac = vis.outputs[0]
    # bands: sum of (factor > threshold * k / bands) / bands, k = 1..bands
    band = None
    for k in range(1, a.bands + 1):
        gt = N("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        L(fac, gt.inputs[0])
        gt.inputs[1].default_value = a.threshold * k / a.bands
        if band is None:
            band = gt.outputs[0]
        else:
            add = N("ShaderNodeMath")
            add.operation = "ADD"
            L(band, add.inputs[0])
            L(gt.outputs[0], add.inputs[1])
            band = add.outputs[0]
    norm = N("ShaderNodeMath")
    norm.operation = "DIVIDE"
    L(band, norm.inputs[0])
    norm.inputs[1].default_value = float(a.bands)
    tint = N("ShaderNodeMix")
    tint.data_type = "RGBA"
    tint.blend_type = "MULTIPLY"
    tint.inputs["Factor"].default_value = 1.0
    L(norm.outputs[0], tint.inputs["A"])
    L(info.outputs["Color"], tint.inputs["B"])
    L(tint.outputs["Result"], acc.inputs["Diffuse Light"])
    acc.inputs["Diffuse Color"].default_value = (*a.color, 1.0)
    if a.rim > 0:
        fres = N("ShaderNodeLayerWeight")
        fres.inputs["Blend"].default_value = 0.5
        rim = N("ShaderNodeMath")
        rim.operation = "GREATER_THAN"
        L(fres.outputs["Facing"], rim.inputs[0])
        rim.inputs[1].default_value = a.rim
        lit = N("ShaderNodeMath")
        lit.operation = "GREATER_THAN"
        L(fac, lit.inputs[0])
        lit.inputs[1].default_value = 0.0
        gate = N("ShaderNodeAttribute")
        gate.attribute_type = "LIGHT"
        gate.attribute_name = "rim"
        m1 = N("ShaderNodeMath")
        m1.operation = "MULTIPLY"
        L(rim.outputs[0], m1.inputs[0])
        L(lit.outputs[0], m1.inputs[1])
        m2 = N("ShaderNodeMath")
        m2.operation = "MULTIPLY"
        L(m1.outputs[0], m2.inputs[0])
        L(gate.outputs["Factor"], m2.inputs[1])
        rimc = N("ShaderNodeMix")
        rimc.data_type = "RGBA"
        rimc.blend_type = "MULTIPLY"
        rimc.inputs["Factor"].default_value = 1.0
        L(m2.outputs[0], rimc.inputs["A"])
        L(info.outputs["Color"], rimc.inputs["B"])
        L(rimc.outputs["Result"], acc.inputs["Glossy Light"])
        acc.inputs["Glossy Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    amb = N("ShaderNodeEmission")
    amb.inputs["Color"].default_value = (*a.color, 1.0)
    amb.inputs["Strength"].default_value = a.ambient
    add = N("ShaderNodeAddShader")
    L(acc.outputs["Shader"], add.inputs[0])
    L(amb.outputs["Emission"], add.inputs[1])
    L(add.outputs["Shader"], out.inputs["Surface"])
    return m


def plain_material(a):
    import bpy
    m = bpy.data.materials.new("Plain")
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*a.color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.6
    return m


def main():
    a = parse(sys.argv)
    import bpy
    if tuple(bpy.app.version[:2]) < (5, 3):
        print(json.dumps({"ok": False, "error": f"needs Blender 5.3+ (Material Lighting nodes); this is {bpy.app.version_string}"}))
        return 1
    obj = demo_scene(a) if a.demo else bpy.data.objects.get(a.object)
    if obj is None or obj.type != "MESH":
        print(json.dumps({"ok": False, "error": f"no mesh object {a.object!r}"}))
        return 1
    for name in a.rim_light:
        lo = bpy.data.objects.get(name)
        if lo is None or lo.type != "LIGHT":
            print(json.dumps({"ok": False, "error": f"no light object {name!r}"}))
            return 1
        lo.data["rim"] = 1.0
    m = plain_material(a) if a.plain else toon_material(a)
    obj.data.materials.clear()
    obj.data.materials.append(m)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = True
    res = {"ok": True, "blender": bpy.app.version_string, "material": m.name, "object": obj.name,
           "bands": a.bands, "threshold": a.threshold, "rim": a.rim, "rim_lights": a.rim_light, "plain": a.plain}
    if a.render:
        sc.render.resolution_x = sc.render.resolution_y = a.size
        sc.render.resolution_percentage = 100
        sc.render.filepath = a.render
        sc.render.image_settings.file_format = "PNG"
        bpy.ops.render.render(write_still=True)
        res["render"] = a.render
    if a.save:
        bpy.ops.wm.save_as_mainfile(filepath=a.save)
        res["blend"] = a.save
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
