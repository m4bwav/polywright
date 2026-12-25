"""Tests for skills/polywright-blender/scripts/render_lots.py (stdlib unittest).
harvestwright: sqv-render-lots https://github.com/Zambrini/squirrel-view-opus-5-6 tier A 2026-12-25

Run from the repository root: python tests/test_render_lots.py (tests/test_pw.py runs these too). The planning half
needs no Blender; the rest renders 32 x 18 Workbench frames and skips when `pw.py doctor` finds no Blender.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
SCRIPT = os.path.join(ROOT, "skills", "polywright-blender", "scripts", "render_lots.py")
sys.path.insert(0, os.path.dirname(SCRIPT))
import render_lots as rl  # noqa: E402
from test_vdb_from_numpy import blender  # noqa: E402

SCENE = """import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
bpy.ops.mesh.primitive_cube_add(); w = bpy.data.worlds.new("w"); sc.world = w; w.color = (.5, .5, .5)
c = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(c); sc.camera = c; c.location = (0, -6, 0); c.rotation_euler = (1.5708, 0, 0)
r = sc.render; r.engine = "BLENDER_WORKBENCH"; sc.display.shading.background_type = "WORLD"; r.resolution_x, r.resolution_y = 32, 18; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGB"
sc.frame_start, sc.frame_end = 1, 8; bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])
"""
# frame 3 and later are black for good; frame 2 is black only in the first process that renders it
HOOK = """import bpy, os
def pre(sc, *a):
    f, mark = sc.frame_current, r"%s"
    if f == 2 and not os.path.exists(mark):
        with open(mark, "w") as h: h.write(str(os.getpid()))
    bad = f == 2 and open(mark).read() == str(os.getpid())
    c = (0, 0, 0) if bad or f >= FADE else (.5, .5, .5)
    sc.world.color = c; bpy.data.objects["Cube"].hide_render = c[0] == 0
bpy.app.handlers.frame_change_pre.append(pre)
"""
# frame 3 kills Blender every time
CRASH = """import bpy, os
bpy.app.handlers.render_pre.append(lambda sc, *a: os._exit(11) if sc.frame_current == 3 else None)
"""


class Plan(unittest.TestCase):
    def test_coarse_to_fine_order_covers_every_frame_once(self):
        self.assertEqual([f for _, f in rl.order(1, 9, 4)], [1, 5, 9, 3, 7, 2, 4, 6, 8])
        for step in (1, 2, 3, 5, 8, 50):
            self.assertEqual(sorted(f for _, f in rl.order(-3, 20, step)), list(range(-3, 21)), step)
        self.assertEqual(rl.order(7, 7, 4), [(0, 7)])

    def test_samples_per_range_last_match_wins(self):
        rules = [rl.plan("32"), rl.plan("1-48:64"), rl.plan("40-50:8")]
        self.assertEqual([rl.samples_for(f, rules) for f in (1, 45, 50, 51)], [64, 8, 8, 32])
        self.assertIsNone(rl.samples_for(1, []))

    def test_black_share_is_judged_against_the_neighbours(self):
        self.assertFalse(rl.suspicious(0.01, 2, {}, 0.02))
        self.assertTrue(rl.suspicious(0.4, 2, {1: 0.0, 3: 0.1}, 0.02))
        self.assertFalse(rl.suspicious(0.4, 2, {1: 0.39}, 0.02))              # a night scene
        self.assertFalse(rl.suspicious(1.0, 2, {}, 1.0))                      # switched off

    def test_bad_options_are_refused(self):
        for extra in (["--step", "0"], ["--lot", "-1"], ["--retries", "-1"], ["--max-black", "nan"], ["--max-black", "2"], ["--samples", "0"], ["--samples", "9-1:4"],
                      ["--samples", ""], ["--name", "f"], ["--name", "../f#"], ["--start", "5", "--end", "1"], ["--frame-timeout", "nan"]):
            with self.assertRaises(SystemExit, msg=extra), contextlib.redirect_stderr(io.StringIO()):
                rl.parse(["a.blend", "--out", "o"] + extra)

    def test_missing_scene_gives_one_json_line(self):
        p = subprocess.run([sys.executable, SCRIPT, "no such.blend", "--out", "x"], capture_output=True, text=True, timeout=60)
        self.assertEqual((p.returncode, json.loads(p.stdout)["ok"]), (1, False))


@unittest.skipUnless(blender(), "Blender not found")
class Lots(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pw lots_")                       # a path with a space
        self.blend, self.out = os.path.join(self.tmp, "s.blend"), os.path.join(self.tmp, "out")
        subprocess.run([blender(), "-b", "--factory-startup", "--python-expr", SCENE, "--", self.blend], capture_output=True, timeout=300)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def go(self, *extra, hook=None):
        if hook:
            with open(os.path.join(self.tmp, "hook.py"), "w") as f:
                f.write(hook)
            extra += ("--setup", os.path.join(self.tmp, "hook.py"))
        p = subprocess.run([sys.executable, SCRIPT, self.blend, "--out", self.out, "--blender", blender()] + list(extra), capture_output=True, text=True, timeout=600)
        return p.returncode, json.loads(p.stdout.splitlines()[-1])

    def names(self):
        return sorted(n for n in os.listdir(self.out) if n.endswith(".png"))

    def test_lots_resume_and_replace_half_files(self):
        code, r = self.go("--lot", "3")
        self.assertEqual((code, r["rendered"], r["processes"], r["complete"]), (0, 8, 3, 8), r)
        self.assertEqual(self.names(), ["f%04d.png" % i for i in range(1, 9)])
        self.assertEqual(sorted(os.listdir(self.out))[-2:], ["preview.ffconcat", "render_lots.json"])
        os.remove(os.path.join(self.out, "f0002.png"))
        open(os.path.join(self.out, "f0005.png"), "w").close()                # Blender's own empty placeholder
        os.remove(os.path.join(self.out, "render_lots.json"))                 # frames of unknown origin are read once
        with open(os.path.join(self.out, "f0007.png"), "r+b") as f:
            f.truncate(os.path.getsize(f.name) // 2)
        code, r = self.go()
        self.assertEqual((code, r["rendered"], r["complete"]), (0, 3, 8), r)
        self.assertEqual(self.go()[1]["rendered"], 0)

    def test_a_lost_frame_is_rendered_again_and_a_fade_is_kept(self):
        code, r = self.go("--step", "1", hook=HOOK.replace("FADE", "6") % os.path.join(self.tmp, "mark"))
        self.assertEqual((code, r["complete"], r["failed"]), (0, 8, {}), r)
        self.assertEqual(r["black_retries"], 2)                               # frame 2 (a fault) and frame 6 (the fade), then never again
        with open(os.path.join(self.out, "render_lots.json")) as f:
            state = json.load(f)["done"]
        self.assertEqual(state["2"], 0)
        self.assertGreater(min(state["6"], state["8"]), 0.9)

    def test_a_frame_that_kills_blender_does_not_stop_the_rest(self):
        code, r = self.go("--retries", "1", hook=CRASH)
        self.assertEqual((code, list(r["failed"]), r["complete"]), (1, ["3"], 7), r)
        self.assertFalse([n for n in os.listdir(self.out) if ".part" in n])

    def test_a_hanging_blender_is_stopped(self):
        code, r = self.go("--retries", "0", "--end", "1", "--frame-timeout", "5",
                          hook="import bpy, time\nbpy.app.handlers.render_pre.append(lambda *a: time.sleep(600))\n")
        self.assertEqual((code, r["complete"]), (1, 0), r)
        self.assertIn("no output", r["failed"]["1"])

    def test_an_error_in_the_scene_ends_the_run(self):
        code, r = self.go(hook="raise ValueError('no')\n")
        self.assertEqual((code, r["ok"], r["processes"]), (1, False, 1), r)


if __name__ == "__main__":
    unittest.main(verbosity=1)
