"""Tests for skills/polywright-blender/scripts/temporal_clean.py (stdlib unittest).
harvestwright: sqv-temporal-reproject https://github.com/Zambrini/squirrel-view-opus-5-6 tier A 2026-12-25

Run from the repository root: python tests/test_temporal_clean.py (tests/test_pw.py runs these too). Renders five tiny
Cycles frames on the CPU; skips when `pw.py doctor` finds no Blender.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from test_vdb_from_numpy import blender, run_blender  # noqa: E402

SCRIPT = os.path.join(ROOT, "skills", "polywright-blender", "scripts", "temporal_clean.py")
SCENE = """import bpy, sys, os
out = sys.argv[-1]; bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
bpy.ops.mesh.primitive_plane_add(size=30); bpy.ops.mesh.primitive_cube_add(location=(0, 1, 1))
m = bpy.data.materials.new("m"); m.use_nodes = True; nt = m.node_tree
b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); t = nt.nodes.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = 3
c = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(c.outputs["Object"], t.inputs["Vector"]); nt.links.new(t.outputs[0], b.inputs["Base Color"])
for o in bpy.data.objects: o.data.materials.append(m)
l = bpy.data.lights.new("a", "AREA"); l.size = 3; l.energy = 600; o = bpy.data.objects.new("a", l); sc.collection.objects.link(o); o.location = (2, -2, 5)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.rotation_euler = (1.2, 0, 0)
for f, x in ((1, -.4), (5, .4)): cam.location = (x, -7, 3.5); cam.keyframe_insert("location", frame=f)
sc.frame_start, sc.frame_end = 1, 5; r = sc.render; r.resolution_x, r.resolution_y = 128, 72; r.engine = "CYCLES"; sc.cycles.use_adaptive_sampling = False
v = sc.view_layers[0]; v.use_pass_z = v.use_pass_mist = v.use_pass_vector = True
w = bpy.data.worlds.new("w"); sc.world = w; w.mist_settings.start = 0; w.mist_settings.depth = 60; w.mist_settings.falloff = "LINEAR"
f = r.image_settings; f.media_type = "MULTI_LAYER_IMAGE"; f.file_format = "OPEN_EXR_MULTILAYER"; f.color_depth = "32"
for name, spp, seed, ortho in (("low", 2, 1, 0), ("ref", 256, 7, 0), ("ortho", 2, 1, 1)):
    cam.data.type = "ORTHO" if ortho else "PERSP"; cam.data.ortho_scale = 9; sc.cycles.samples = spp; sc.cycles.seed = seed; sc.cycles.use_animated_seed = True
    sc.cycles.use_denoising = spp < 9; sc.cycles.denoiser = "OPENIMAGEDENOISE"
    r.filepath = os.path.join(out, name, "f####"); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, name + ".blend"), copy=True); bpy.ops.render.render(animation=True)
# no Vector pass, and a Mist range that ends inside the scene; then a camera at rest with one seed for all frames
sc.cycles.samples = 2; cam.data.type = "PERSP"; v.use_pass_vector = False; w.mist_settings.start = 8; w.mist_settings.depth = 6
for name in ("novec", "rest"):
    if name == "rest": cam.animation_data_clear(); sc.cycles.use_animated_seed = False; sc.frame_end = 2
    r.filepath = os.path.join(out, name, "f####"); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, name + ".blend"), copy=True); bpy.ops.render.render(animation=True)
"""
# mean squared error of the display values against the reference, frame 3
ERROR = """import sys, json, glob, os, re, numpy as np, OpenImageIO as o
def rd(p):
    f = o.ImageInput.open(p); n = f.spec().channelnames; a = f.read_image(0, 0, 0, len(n), "float"); f.close()
    return np.clip(np.stack([a[..., n.index([c for c in n if c.endswith("Combined." + k)][0])] for k in "RGB"], -1), 0, 1) ** (1 / 2.2), len(n)
d = sys.argv[-1]; R = rd(os.path.join(d, "ref", "f0003.exr"))[0]; a, na = rd(os.path.join(d, "low", "f0003.exr")); b, nb = rd(os.path.join(d, "out dir", "f0003.exr"))
print(json.dumps({"before": float(((a - R) ** 2).mean()), "after": float(((b - R) ** 2).mean()), "channels": [na, nb]}))
"""

# still camera, flat grey, one broken pixel: it is filled from the neighbours, nothing else changes
BROKEN = """import sys, json, os, numpy as np
sys.path.insert(0, os.path.dirname(sys.argv[-1])); import temporal_clean as t
cam = t.Cam(np.eye(4), [[1, 1, -2], [1, -1, -2], [-1, -1, -2], [-1, 1, -2]]); fr = {}
for i in (1, 2, 3): fr[i] = {"color": np.full((20, 20, 3), .5, np.float32), "distance": np.full((20, 20), 4., np.float32)}
fr[2]["color"][9, 9] = np.nan; fr[1]["color"][4, 4] = np.inf
out, rep = t.clean(2, fr, {i: cam for i in fr}, axial=True)
print(json.dumps({"finite": bool(np.isfinite(out).all()), "off": float(np.abs(out - .5).max()), "repaired": rep["repaired"]}))
"""


@unittest.skipUnless(blender(), "Blender not found")
class TemporalClean(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe, cls.tmp = blender(), tempfile.mkdtemp(prefix="pwtemp_")
        p = subprocess.run([cls.exe, "-b", "--factory-startup", "--python-exit-code", "3", "--python-expr", SCENE, "--", cls.tmp],
                           capture_output=True, text=True, timeout=900)
        if p.returncode:
            shutil.rmtree(cls.tmp, ignore_errors=True)
            raise AssertionError(p.stdout[-2000:] + p.stderr[-1500:])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def go(self, inp, out, *extra, blend="low.blend"):
        return run_blender(self.exe, os.path.join(self.tmp, blend), "--python", SCRIPT, "--", "--in", os.path.join(self.tmp, inp),
                           "--out", os.path.join(self.tmp, out), *extra)

    def test_beats_the_denoiser_alone_and_keeps_every_pass(self):
        for distance in ("depth", "mist"):
            code, out = self.go("low", "out dir", "--distance", distance)      # a path with a space
            self.assertEqual((code, out.get("frames")), (0, 5), out)
            self.assertGreater(out["still_share"], 0.9)                        # the camera maths agrees with Cycles' own Vector pass
            self.assertGreater(out["mean_weight"], 2)
            e = run_blender(self.exe, "--python-expr", ERROR, "--", self.tmp)[1]
            self.assertLess(e["after"], 0.85 * e["before"], e)
            self.assertEqual(e["channels"][0], e["channels"][1])
            self.assertEqual(out["warnings"], [])

    def test_depth_is_preferred_and_a_short_mist_range_is_reported(self):
        out = self.go("novec", "o5", blend="novec.blend")[1]
        self.assertEqual(out["distance"], "depth", out)
        self.assertTrue(any("no Vector pass" in w for w in out["warnings"]), out)
        self.assertFalse(any("Mist range" in w for w in out["warnings"]), out)
        out = self.go("novec", "o5", "--distance", "mist", blend="novec.blend")[1]
        self.assertTrue(any("Mist range" in w for w in out["warnings"]), out)

    def test_one_seed_for_every_frame_is_reported_when_the_camera_rests(self):
        out = self.go("rest", "o6", blend="rest.blend")[1]
        self.assertTrue(any("use_animated_seed" in w for w in out["warnings"]), out)

    def test_orthographic_camera_is_followed(self):
        code, out = self.go("ortho", "o2", blend="ortho.blend")
        self.assertEqual(code, 0, out)
        self.assertGreater(out["still_share"], 0.9)

    def test_wrong_camera_is_reported(self):
        out = self.go("low", "o3", blend="ortho.blend")[1]
        self.assertTrue(any("camera" in w for w in out["warnings"]), out)

    def test_one_frame_is_written_unchanged_and_said_so(self):
        os.makedirs(os.path.join(self.tmp, "one"), exist_ok=True)
        shutil.copy(os.path.join(self.tmp, "low", "f0003.exr"), os.path.join(self.tmp, "one"))
        code, out = self.go("one", "o4")
        self.assertEqual((code, out["frames"]), (0, 1), out)
        self.assertTrue(any("nothing was changed" in w for w in out["warnings"]), out)
        self.assertFalse(any("Vector" in w for w in out["warnings"]), out)     # it has one

    def test_a_broken_pixel_is_filled_from_its_neighbours(self):
        out = run_blender(self.exe, "--python-expr", BROKEN, "--", SCRIPT)[1]
        self.assertEqual((out.get("finite"), out.get("repaired")), (True, 1), out)
        self.assertLess(out["off"], 1e-4)

    def test_bad_input_is_refused_in_one_line(self):
        os.makedirs(os.path.join(self.tmp, "empty"), exist_ok=True)
        os.makedirs(os.path.join(self.tmp, "flat"), exist_ok=True)
        make = "import OpenImageIO as o, numpy as n, sys; f = o.ImageOutput.create(sys.argv[-1]); f.open(sys.argv[-1], o.ImageSpec(8, 8, 3, 'float')); f.write_image(n.zeros((8, 8, 3), 'f')); f.close()"
        subprocess.run([self.exe, "-b", "--factory-startup", "--python-expr", make, "--", os.path.join(self.tmp, "flat", "f0001.exr")], capture_output=True, timeout=300)
        for inp, out, extra, word in (("empty", "x", (), "no EXR frames"), ("missing", "x", (), "no such folder"), ("low", "low", (), "another folder"),
                                      ("flat", "x", (), "Combined"), ("low", "x", ("--start", "90"), "no EXR frames"), ("low", "x", ("--layer", "Nope"), "Combined")):
            code, res = self.go(inp, out, *extra)
            self.assertEqual((code, res["ok"]), (1, False), res)
            self.assertIn(word, res["error"])

    def test_numbers_out_of_range_are_refused(self):
        for extra in (["--reach", "0"], ["--reach", "-2"], ["--smooth", "nan"], ["--smooth", "-1"], ["--color-tol", "0"], ["--dist-tol", "nan"]):
            p = subprocess.run([self.exe, "-b", "--factory-startup", "--python", SCRIPT, "--", "--in", "a", "--out", "b"] + extra,
                               capture_output=True, text=True, timeout=300)
            self.assertIn("must be", p.stdout + p.stderr, extra)


if __name__ == "__main__":
    unittest.main(verbosity=1)
