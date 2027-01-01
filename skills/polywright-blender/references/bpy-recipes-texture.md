# bpy recipes for texture bakes (Blender 5.2)

An edge-wear mask baked from the Bevel node and hand-painted base layers baked to one albedo (by hand or through
Ucupaint). Back to [SKILL.md](../SKILL.md); also [bpy-recipes.md](bpy-recipes.md) and
[bpy-recipes-motion.md](bpy-recipes-motion.md). Every block is run by `tests/test_recipes.py` in Blender 5.2.1,
asserts its own result and prints `[pw] ok ...`.

## Edge-wear mask baked from the Bevel node

The Bevel shader node rounds normals near hard edges; one minus its dot with the true normal is bright only on
the edges. Bevel is Cycles-only, so bake it as Emit into a Non-Color float image, then use it (through a Power
or ColorRamp) to mix worn paint into the base colour, in any engine. Flat-shaded input; the same source.

```python
# recipe: edge-wear-mask
import bpy, os, tempfile
OUT = os.environ.get("PW_OUT", tempfile.gettempdir())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=2); ob = bpy.context.active_object
# flat shading: Bevel rounds the hard edges; the primitive cube already has non-overlapping UVs
img = bpy.data.images.new("wear", 128, 128, float_buffer=True)
img.colorspace_settings.name = "Non-Color"                        # a mask is data, not colour
mat = bpy.data.materials.new("wear"); ob.data.materials.append(mat)
N, L = mat.node_tree.nodes, mat.node_tree.links
for n in list(N):
    N.remove(n)
bev, geo = N.new("ShaderNodeBevel"), N.new("ShaderNodeNewGeometry")
bev.samples = 8; bev.inputs["Radius"].default_value = 0.1
dot = N.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
inv = N.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
emit, out = N.new("ShaderNodeEmission"), N.new("ShaderNodeOutputMaterial")
tex = N.new("ShaderNodeTexImage"); tex.image = img; N.active = tex   # the bake target is the active image node
L.new(bev.outputs["Normal"], dot.inputs[0]); L.new(geo.outputs["Normal"], dot.inputs[1])
L.new(dot.outputs["Value"], inv.inputs[1]); L.new(inv.outputs[0], emit.inputs["Color"])
L.new(emit.outputs[0], out.inputs["Surface"])
sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 4; sc.cycles.device = "CPU"
with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]):
    bpy.ops.object.bake(type="EMIT")                              # Bevel only works in Cycles, so bake it
px = list(img.pixels); vals = px[0::4]
hi = sum(1 for v in vals if v > 0.02)
assert 0 < hi < len(vals) * 0.9, (hi, len(vals))                 # edges light up, faces stay dark
img.filepath_raw = os.path.join(OUT, "edge_wear.exr"); img.file_format = "OPEN_EXR"; img.save()
print("[pw] ok edge wear mask, edge texels", hi, "of", len(vals))
```

## Hand-painted base layers baked to one albedo

Paint over baked masks: a top-light gradient (object Z), the edge mask above, a face-selection mask (FACE
attribute), baked as Emit to one sRGB albedo with an 8 px Extend margin; a colour variant is that image through
Hue/Saturation, baked again. Paint with view transform Standard. Strokes and Quick Edit need a viewport
(R-20261117-2).

```python
# recipe: handpaint-base
import bpy, os, tempfile
OUT = os.environ.get("PW_OUT", tempfile.gettempdir())
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 4; sc.cycles.device = "CPU"
sc.view_settings.view_transform = "Standard"
bpy.ops.mesh.primitive_cube_add(); ob = bpy.context.active_object  # adapt: your prop
att = ob.data.attributes.new("mask_top", "FLOAT", "FACE")
att.data.foreach_set("value", [1.0 if p.normal.z > 0.9 else 0.0 for p in ob.data.polygons])
mat = bpy.data.materials.new("hp"); ob.data.materials.append(mat); N, L = mat.node_tree.nodes, mat.node_tree.links.new
for n in list(N):
    N.remove(n)
out, em = N.new("ShaderNodeOutputMaterial"), N.new("ShaderNodeEmission"); L(em.outputs[0], out.inputs["Surface"])
tc, sp = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeSeparateXYZ"); L(tc.outputs["Generated"], sp.inputs[0])
grad = N.new("ShaderNodeMix"); grad.data_type = "RGBA"; L(sp.outputs["Z"], grad.inputs["Factor"])
grad.inputs["A"].default_value, grad.inputs["B"].default_value = (0.2, 0.1, 0.05, 1), (0.55, 0.32, 0.15, 1)
att_n = N.new("ShaderNodeAttribute"); att_n.attribute_name = "mask_top"
top = N.new("ShaderNodeMix"); top.data_type = "RGBA"; top.blend_type = "SCREEN"
L(att_n.outputs["Fac"], top.inputs["Factor"]); L(grad.outputs["Result"], top.inputs["A"])
top.inputs["B"].default_value = (0.4, 0.3, 0.2, 1); L(top.outputs["Result"], em.inputs["Color"])
def bake(name):
    img = bpy.data.images.new(name, 128, 128); tex = N.new("ShaderNodeTexImage"); tex.image = img; N.active = tex
    bpy.ops.object.bake(type="EMIT", margin=8, margin_type="EXTEND")
    img.filepath_raw = os.path.join(OUT, name + ".png"); img.file_format = "PNG"; img.save(); return img, tex
alb, alb_tex = bake("albedo")
hs = N.new("ShaderNodeHueSaturation"); hs.inputs["Hue"].default_value = 0.85
L(alb_tex.outputs["Color"], hs.inputs["Color"]); L(hs.outputs[0], em.inputs["Color"])
var, _ = bake("albedo_variant")
a, b = list(alb.pixels), list(var.pixels)
assert abs(sum(a[0::4]) - sum(b[0::4])) > 1.0, "variant did not change"
print("[pw] ok albedo + variant, red sums", round(sum(a[0::4])), round(sum(b[0::4])))
```

The same with Ucupaint 3.x (GPL extension, layer stack and baked masks in one node group): node setup,
a layer, a curvature bake, then a bake target baked to one image. Bakes need a 3D view in the context,
so load the factory screens and override. Skips when the extension is not installed (R-20261117-3).

```python
# recipe: handpaint-ucupaint
import bpy, os, tempfile, addon_utils
OUT = os.environ.get("PW_OUT", tempfile.gettempdir())
mod = next((m.__name__ for m in addon_utils.modules() if m.__name__.endswith(".ucupaint")), None)
if not mod:
    print("[pw] ok skipped: Ucupaint not installed"); raise SystemExit
addon_utils.enable(mod, default_set=True)
bpy.ops.wm.read_homefile(use_factory_startup=True)  # its screens give bakes a 3D view
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.mesh.primitive_cube_add(); ob = bpy.context.active_object  # adapt: your prop
m = ob.modifiers.new("b", "BEVEL"); m.width, m.segments = 0.15, 3; bpy.ops.object.modifier_apply(modifier="b")
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.smart_project(margin_method="FRACTION", island_margin=2/128); bpy.ops.object.mode_set(mode="OBJECT")
sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 4; sc.cycles.device = "CPU"
scr, area = next((s, a) for s in bpy.data.screens for a in s.areas if a.type == "VIEW_3D")
ctx = dict(screen=scr, area=area, region=next(r for r in area.regions if r.type == "WINDOW"), object=ob, active_object=ob)
with bpy.context.temp_override(**ctx):  # without it bakes fail: space_data is None
    bpy.ops.wm.y_quick_ypaint_node_setup(type="BSDF_PRINCIPLED")
    bpy.ops.wm.y_new_layer(name="Base", type="COLOR", uv_map="UVMap")
    bpy.ops.wm.y_bake_to_layer(type="CURVATURE", width=128, height=128)  # also AO, CAVITY, DUST
    bpy.ops.wm.y_new_bake_target(); bpy.ops.wm.y_bake_all_targets()  # y_bake_channels is gone in 3.x
img = max((i for i in bpy.data.images if i.has_data), key=lambda i: i.size[0])
r = list(img.pixels)[0::4]
assert max(r) - min(r) > 0.2, "flat bake"
img.filepath_raw = os.path.join(OUT, "ucupaint_color.png"); img.file_format = "PNG"; img.save()
print("[pw] ok", img.name, tuple(img.size), "red %.2f-%.2f" % (min(r), max(r)))
```
