"""Tests for skills/polywright-blender/scripts/render_lots.py (stdlib unittest).
harvestwright: sqv-render-lots https://github.com/Zambrini/squirrel-view-opus-5-6 tier A 2026-12-25

Run from the repository root: python tests/test_render_lots.py (tests/test_pw.py runs these too). Plan and Folder need
no Blender (Folder drives tests/fake_blender.py); Lots renders 32 x 18 frames and skips when `pw.py doctor` finds none.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
SCRIPT = os.path.join(ROOT, "skills", "polywright-blender", "scripts", "render_lots.py")
sys.path.insert(0, os.path.dirname(SCRIPT))
import render_lots as rl  # noqa: E402
from test_vdb_from_numpy import blender  # noqa: E402

FAKE = os.path.join(ROOT, "tests", "fake_blender.py")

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


class Folder(unittest.TestCase):
    """What the driver does to a folder, with a stand-in for Blender whose frames are small JSON files."""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pw lots_")
        self.out = os.path.join(self.tmp, "out")
        self.scene()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def scene(self, **k):
        with open(os.path.join(self.tmp, "s.blend"), "w") as f:
            json.dump(k, f)

    def cmd(self, *extra):
        return [sys.executable, FAKE, "--drive", os.path.join(self.tmp, "s.blend"), "--out", self.out] + list(extra)

    def go(self, *extra, hook=None):
        if hook:
            with open(os.path.join(self.tmp, "hook.py"), "w") as f:
                f.write(hook)
            extra += ("--setup", os.path.join(self.tmp, "hook.py"))
        p = subprocess.run(self.cmd(*extra), capture_output=True, text=True, timeout=300)
        self.assertTrue(p.stdout, p.stderr)
        return p.returncode, json.loads(p.stdout.splitlines()[-1])

    def put(self, name, text="mine"):
        os.makedirs(self.out, exist_ok=True)
        with open(os.path.join(self.out, name), "w") as f:
            f.write(text)

    def files(self):
        out = {}
        for n in os.listdir(self.out):
            with open(os.path.join(self.out, n)) as f:
                out[n] = f.read()
        return out

    def made(self, key="samples"):
        return [json.loads(v)[key] for n, v in sorted(self.files().items()) if n.endswith(".png")]

    def refused(self, *words, extra=(), hook=None):
        """The run stops, names both ways on, and leaves every file as it was."""
        before = self.files()
        code, r = self.go(*extra, hook=hook)
        self.assertEqual((code, r["ok"], self.files()), (1, False, before), r)
        for w in ("--keep", "--redo") + words:
            self.assertIn(w, r["error"])
        self.assertNotIn("Traceback", r["error"])

    def silent(self, *extra):
        """The same job again: nothing rendered, nothing said."""
        code, r = self.go(*extra)
        self.assertEqual((code, r["rendered"], r["warnings"], r["complete"]), (0, 0, [], 8), r)

    def test_samples_outside_the_range_stay_the_scenes(self):
        self.go("--samples", "1-3:9")
        self.assertEqual(self.made(), [9, 9, 9, 2, 2, 2, 2, 2])

    def test_frames_of_unknown_origin_stop_the_run(self):
        for i in range(1, 9):
            self.put("f%04d.png" % i, '{"samples": 1, "black": 0}')
        self.refused("1-8")
        code, r = self.go("--keep")
        self.assertEqual((code, r["rendered"], self.made()), (0, 0, [1] * 8), r)
        self.silent()                                                          # kept once is kept
        os.remove(os.path.join(self.out, "render_lots.json"))
        code, r = self.go("--redo")
        self.assertEqual((code, r["rendered"], self.made()), (0, 8, [2] * 8), r)
        self.silent()

    def test_other_settings_stop_the_run(self):
        self.go()
        self.silent()
        self.refused("samples 2, now 9", "1-3", extra=("--samples", "1-3:9"))
        code, r = self.go("--samples", "1-3:9", "--redo")
        self.assertEqual((code, r["rendered"], self.made()), (0, 3, [9, 9, 9, 2, 2, 2, 2, 2]), r)      # only the frames that differ
        self.silent("--samples", "1-3:9")
        size = "import bpy; bpy.context.scene.render.resolution_percentage = 50"
        self.refused("--setup", "32 x 18, now 16 x 9", extra=("--samples", "1-3:9"), hook=size)
        self.scene(look="new")
        self.refused(".blend", extra=("--samples", "1-3:9"))
        code, r = self.go("--samples", "1-3:9", "--keep")
        self.assertEqual((code, r["rendered"], self.made("look")), (0, 0, [None] * 8), r)
        self.silent("--samples", "1-3:9")

    def test_a_touched_or_copied_scene_is_still_the_same(self):
        self.go()
        os.utime(os.path.join(self.tmp, "s.blend"), (1, 1))
        for n in os.listdir(self.out):
            os.utime(os.path.join(self.out, n), (1, 1))
        self.silent()
        self.put("f0004.png", '{"samples": 7, "black": 0, "other": "file"}')
        self.refused("4")

    def test_a_driver_killed_at_any_moment_leaves_a_silent_resume(self):
        self.scene(slow=0.05, end=30)
        for wait in (0.5, 0.7, 0.9, 1.1, 1.3):
            p = subprocess.Popen(self.cmd(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(wait)
            p.kill()                                                           # the driver alone; its Blender must follow
            p.wait()
        left = len([n for n in os.listdir(self.out) if n.endswith(".png") and ".part" not in n])
        code, r = self.go()
        self.assertEqual((code, r["complete"], r["rendered"], r["warnings"]), (0, 30, 30 - left, []), r)
        self.assertEqual(sorted(n for n in os.listdir(self.out) if not n.endswith(".png")), ["preview.ffconcat", "render_lots.json"])

    def test_a_crash_right_after_the_rename_loses_nothing(self):
        hook = "import os\nreal = os.replace\ndef then_die(a, b):\n    real(a, b)\n    if b.endswith('f0005.png'): os._exit(9)\nos.replace = then_die"
        code, r = self.go(hook=hook)
        self.assertEqual((code, r["complete"], r["failed"], r["rendered"]), (0, 8, {}, 7), r)

    def test_files_of_the_user_survive(self):
        mine = ["scan.7.part.rar", "f0003.png.77.part.png", "notes.part", "preview.ffconcat", "render_lots.txt"]
        for n in mine:
            self.put(n)
        for extra in ((), ("--redo", "--samples", "5")):
            code, r = self.go(*extra)
            left = self.files()
            self.assertEqual((code, {n: left.get(n) for n in mine}), (0, {n: "mine" for n in mine}), r)
        self.assertNotEqual(r["preview"], os.path.join(self.out, "preview.ffconcat"))
        self.assertTrue(os.path.isfile(r["preview"]))

    def test_a_frame_that_appears_meanwhile_is_not_overwritten(self):
        hook = "import bpy\nbpy.app.handlers.render_pre.append(lambda sc: open(r'%s', 'w').write('mine') if sc.frame_current == 5 else None)" % os.path.join(self.out, "f0005.png")
        code, r = self.go("--retries", "0", hook=hook)
        self.assertEqual((code, self.files()["f0005.png"]), (1, "mine"), r)

    def test_a_scene_saved_during_the_run_stops_it(self):
        hook = "import bpy\nbpy.app.handlers.render_pre.append(lambda sc: open(r'%s', 'w').write('{\"look\": \"new\"}') if sc.frame_current == 5 else None)" % os.path.join(self.tmp, "s.blend")
        code, r = self.go("--lot", "2", hook=hook)
        self.assertEqual((code, r["rendered"], self.made("look")), (1, 2, [None, None]), r)
        self.assertIn("changed while", r["error"])

    def test_bad_frames_do_not_starve_the_rest_of_a_resume(self):
        self.go("--end", "1")
        os.remove(os.path.join(self.out, "render_lots.json"))
        code, r = self.go("--keep", "--retries", "0", hook="import bpy\ndef no(sc):\n    if sc.frame_current in (2, 3, 5, 7): raise RuntimeError('Error: no')\nbpy.app.handlers.render_pre.append(no)")
        self.assertEqual((code, r["complete"], sorted(r["failed"])), (1, 4, ["2", "3", "5", "7"]), r)

    def test_braces_in_the_folder_name(self):
        self.out = os.path.join(self.tmp, "o {x} {{y}}")
        code, r = self.go()
        self.assertEqual((code, r["complete"]), (0, 8), r)
        self.silent()

    def test_a_fault_of_every_frame_stops_early_with_blenders_words(self):
        code, r = self.go(hook="import bpy\ndef no(sc): raise RuntimeError('Error: GPU went away, frame %d' % sc.frame_current)\nbpy.app.handlers.render_pre.append(no)")
        self.assertEqual((code, r["rendered"]), (1, 0), r)
        self.assertLessEqual(r["processes"], 3)
        self.assertIn("GPU went away", r["error"])
        self.assertNotIn("script failed", json.dumps(r))

    def test_scene_faults_are_said_in_one_plain_line(self):
        for scene, extra, word in (({}, ("--start", "40"), "1 to 8"), ({"format": "FFMPEG"}, (), "still format"), ({"camera": False}, (), "no camera")):
            self.scene(**scene)
            code, r = self.go(*extra)
            self.assertEqual((code, r["ok"]), (1, False), r)
            self.assertIn(word, r["error"])
            for bad in ("Traceback", 'File "', "raise ", "script failed", "exit code"):
                self.assertNotIn(bad, r["error"])
        self.scene()
        r = self.go(hook="raise KeyError('Sun')")[1]
        self.assertIn("KeyError: 'Sun'", r["error"])
        self.assertNotIn('File "', r["error"])

    def test_two_drivers_in_one_folder(self):
        self.scene(slow=0.4)
        a = subprocess.Popen(self.cmd("--end", "4"), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        try:
            for _ in range(500):
                if os.path.isfile(os.path.join(self.out, "render_lots.job.json")):
                    break
                time.sleep(0.02)
            code, r = self.go("--start", "5")
            self.assertEqual((code, r["ok"]), (1, False), r)
            self.assertIn("process %d" % a.pid, r["error"])
            r = json.loads(a.communicate(timeout=60)[0].splitlines()[-1])
            self.assertEqual((r["ok"], r["rendered"], r["processes"]), (True, 4, 1), r)
            a = subprocess.Popen(self.cmd(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            time.sleep(1)
        finally:
            a.kill()
            a.communicate()
        code, r = self.go()                                                    # the lock of a dead process holds nobody up
        self.assertEqual((code, r["complete"], r["warnings"]), (0, 8, []), r)

    def test_damaged_state_loses_no_frame(self):
        self.go()
        with open(os.path.join(self.out, "render_lots.json")) as f:
            good = json.load(f)
        name = sorted(good.get("frames", {"f0001.png": 0}))[0]
        for bad in ('{"done":{"x":1}}', "[]", "null", "", '{"frames":', json.dumps(dict(good, frames={name: 5})), json.dumps(dict(good, jobs=7)),
                    json.dumps(dict(good, frames={name: {"for": [[99, 2]], "black": 0, "size": 1, "mtime": 1, "crc": 1}}))):
            self.put("render_lots.json", bad)
            self.refused("render_lots.json", "damaged")
            code, r = self.go("--keep")
            self.assertEqual((code, r["rendered"], r["complete"]), (0, 0, 8), (bad, r))
            self.assertIn(bad, [v for n, v in self.files().items() if n.startswith("render_lots.json.damaged")])
            self.silent()

    def test_the_time_limit_is_per_frame_and_off_by_default(self):
        self.assertEqual(rl.parse(["a.blend", "--out", "o"]).frame_timeout, 0)
        self.scene(slow=3, chat=True, end=1)
        code, r = self.go("--retries", "0", "--frame-timeout", "1")
        self.assertEqual((code, r["complete"]), (1, 0), r)                     # what Blender prints meanwhile does not count
        self.assertIn("--frame-timeout", r["failed"]["1"])
        self.assertEqual(self.go()[0], 0)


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
        self.assertEqual((code, r["ok"]), (1, False), r)
        self.assertIn("--keep", r["error"])
        code, r = self.go("--keep")
        self.assertEqual((code, r["rendered"], r["complete"]), (0, 3, 8), r)
        self.assertEqual(self.go()[1]["rendered"], 0)

    def test_samples_per_range_and_braces_in_real_blender(self):
        self.out = os.path.join(self.tmp, "o {x}")
        look = "import OpenImageIO as o, json, sys, os; d = sys.argv[-1]; print(json.dumps([[a.value for a in o.ImageInput.open(os.path.join(d, n)).spec().extra_attribs if a.name.endswith('.samples')] for n in sorted(os.listdir(d)) if n.endswith('.exr')]))"
        cycles = "import bpy; s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.samples = 2; s.render.image_settings.file_format = 'OPEN_EXR'"
        code, r = self.go("--samples", "1-2:3", "--end", "4", hook=cycles)
        self.assertEqual((code, r["complete"]), (0, 4), r)
        p = subprocess.run([blender(), "-b", "--factory-startup", "--python-expr", look, "--", self.out], capture_output=True, text=True, timeout=300)
        self.assertEqual(json.loads([ln for ln in p.stdout.splitlines() if ln.startswith("[[")][0]), [["3"], ["3"], ["2"], ["2"]])

    def test_a_lost_frame_is_rendered_again_and_a_fade_is_kept(self):
        code, r = self.go("--step", "1", hook=HOOK.replace("FADE", "6") % os.path.join(self.tmp, "mark"))
        self.assertEqual((code, r["complete"], r["failed"]), (0, 8, {}), r)
        self.assertEqual(r["black_retries"], 2)                               # frame 2 (a fault) and frame 6 (the fade), then never again
        with open(os.path.join(self.out, "render_lots.json")) as f:
            state = json.load(f)["frames"]
        self.assertEqual(state["f0002.png"]["black"], 0)
        self.assertGreater(min(state["f0006.png"]["black"], state["f0008.png"]["black"]), 0.9)

    def test_a_frame_that_kills_blender_does_not_stop_the_rest(self):
        code, r = self.go("--retries", "1", hook=CRASH)
        self.assertEqual((code, list(r["failed"]), r["complete"]), (1, ["3"], 7), r)
        self.assertFalse([n for n in os.listdir(self.out) if ".part" in n])

    def test_a_hanging_blender_is_stopped(self):
        code, r = self.go("--retries", "0", "--end", "1", "--frame-timeout", "5",
                          hook="import bpy, time\nbpy.app.handlers.render_pre.append(lambda *a: time.sleep(600))\n")
        self.assertEqual((code, r["complete"]), (1, 0), r)
        self.assertIn("--frame-timeout", r["failed"]["1"])

    def test_a_missing_camera_in_real_blender(self):
        code, r = self.go(hook="import bpy; bpy.context.scene.camera = None")
        self.assertEqual((code, r["ok"]), (1, False), r)
        self.assertIn("no camera: set one", r["error"])

    def test_an_error_in_the_scene_ends_the_run(self):
        code, r = self.go(hook="raise ValueError('no')\n")
        self.assertEqual((code, r["ok"], r["processes"]), (1, False, 1), r)


if __name__ == "__main__":
    unittest.main(verbosity=1)
