"""Tests for skills/polywright-capture/scripts/scanprep.py (needs ffmpeg for the videos; COLMAP is played by a small script).
harvestwright: barradeau-small-scan https://barradeau.com/blog/?p=1405 tier - 2026-12-31

Run from the repository root: python tests/test_scanprep.py (tests/test_pw.py runs these too).
"""
import contextlib
import importlib.util
import io
import json
import math
import os
import shutil
import sqlite3
import stat
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "skills", "polywright-capture", "scripts", "scanprep.py")
spec = importlib.util.spec_from_file_location("scanprep", SCRIPT)
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)
FF = shutil.which("ffmpeg")


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = sp.main([str(a) for a in args])
    return code, json.loads(out.getvalue())


def rot(q):
    w, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


class Tmp(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)

    def p(self, *n):
        return os.path.join(self.d, *n)


class TestPick(unittest.TestCase):
    def test_best_of_each_window_and_the_rest(self):
        s = [1, 5, 2, 9, 1, 1, 0, 0, 3, 7]
        self.assertEqual(sp.pick(s, 3), [1, 3, 8])          # one frame left over: less than half a window
        self.assertEqual(sp.pick(s, 4), [3, 5, 9])          # two left over: half a window counts; a tie goes to the middle
        self.assertEqual(sp.pick([1], 12), [0])

    def test_tie_takes_the_middle(self):
        self.assertEqual(sp.pick([2] * 5, 5), [2])


class TestPose(unittest.TestCase):
    def test_camera_stands_on_the_circle_and_looks_at_the_middle(self):
        for turn in range(0, 360, 25):
            for el in (-20, 5, 50, 85):
                q, t = sp.pose(math.radians(turn), math.radians(el))
                self.assertAlmostEqual(sum(v * v for v in q), 1, 9)
                R = rot(q)
                C = [-sum(R[r][k] * t[r] for r in range(3)) for k in range(3)]
                want = (math.cos(math.radians(el)) * math.cos(math.radians(turn)), math.cos(math.radians(el)) * math.sin(math.radians(turn)), math.sin(math.radians(el)))
                for a, b in zip(C, want):
                    self.assertAlmostEqual(a, b, 9)
                for a, b in zip(t, (0, 0, 1)):               # the middle lies straight ahead
                    self.assertAlmostEqual(a, b, 9)
                self.assertAlmostEqual(R[0][2], 0, 9)        # level: the picture's x axis is flat
                self.assertLess(R[1][2], 0)                  # its y axis points down

    def test_aim_keeps_the_place_and_the_level(self):
        q, t = sp.pose(1.0, 0.4, aim=0.1)
        R = rot(q)
        self.assertAlmostEqual(R[0][2], 0, 9)
        C = [-sum(R[r][k] * t[r] for r in range(3)) for k in range(3)]
        self.assertAlmostEqual(C[2], math.sin(0.4), 9)
        self.assertGreater(abs(t[0]), 0.05)
        q, _ = sp.pose(1.0, 0.4, roll=0.1)
        self.assertGreater(abs(rot(q)[0][2]), 0.05)


class TestTurn(unittest.TestCase):
    def video(self, period, n):
        return [bytes(int(127 + 60 * math.sin(2 * math.pi * k / period + x * 0.7) + 40 * math.sin(6 * math.pi * k / period + x * x)) for x in range(48)) for k in range(n)]

    def test_period(self):
        for period, n in ((90, 100), (90, 300), (37, 200)):
            T, ratio, edge = sp.full_turn(self.video(period, n))
            self.assertEqual(T, period)
            self.assertLess(ratio, 0.1)
            self.assertFalse(edge)

    def test_less_than_a_turn(self):
        T, ratio, edge = sp.full_turn(self.video(200, 150))
        self.assertTrue(ratio > 0.5 or edge)


def database(path, names, ids=None, matches=True, model=2):
    c = sqlite3.connect(path)
    c.executescript("CREATE TABLE cameras (camera_id INTEGER, model INTEGER, width INTEGER, height INTEGER, params BLOB, prior_focal_length INTEGER);"
                    "CREATE TABLE images (image_id INTEGER, name TEXT, camera_id INTEGER); CREATE TABLE two_view_geometries (pair_id INTEGER, rows INTEGER);")
    c.execute("INSERT INTO cameras VALUES (1, ?, 640, 480, ?, 0)", (model, struct.pack("<4d", 768, 320, 240, 0)))
    for i, n in zip(ids or range(1, len(names) + 1), names):
        c.execute("INSERT INTO images VALUES (?, ?, 1)", (i, n))
    if matches:
        c.execute("INSERT INTO two_view_geometries VALUES (1, 50)")
    c.commit()
    c.close()


# stands in for colmap: many well fitting points near one height, aim and direction, fewer elsewhere
FAKE = '''import math, os, struct, sys
a = dict(zip(sys.argv[2::2], sys.argv[3::2]))
rows = [l.split() for l in open(os.path.join(a["--input_path"], "images.txt")) if l.strip()]
def R(q):
    w, x, y, z = map(float, q)
    return [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]
def where(r):
    M, t = R(r[1:5]), [float(v) for v in r[5:8]]
    C = [-sum(M[k][i] * t[k] for k in range(3)) for i in range(3)]
    f = M[2]
    return math.degrees(math.atan2(C[1], C[0])), math.degrees(math.asin(C[2])), math.degrees(math.atan2(f[1], f[0]) - math.atan2(-C[1], -C[0]))
by = {r[9]: where(r) for r in rows}
names = sorted(by)
step = (by[names[1]][0] - by[names[0]][0] + 540) % 360 - 180
el, aim = by[names[0]][1], (by[names[0]][2] + 540) % 360 - 180
off = math.hypot(el - 31.0, 2 * (aim - 3.0))
good = max(0.05, 1 - off / 40) if step < 0 else 0.1
n, err = int(400 * good), min(3.9, 0.5 + off / 10)
out = struct.pack("<Q", n)
for i in range(n):
    out += struct.pack("<Q3d3BdQ", i, 0, 0, 0, 1, 2, 3, err, 5 if good > .5 else 3) + b"\\0" * 8 * (5 if good > .5 else 3)
open(os.path.join(a["--output_path"], "points3D.bin"), "wb").write(out)
'''


class TestTurntable(Tmp):
    def colmap(self, text=FAKE):
        py = self.p("fake.py")
        with open(py, "w") as f:
            f.write(text)
        exe = self.p("colmap.bat" if os.name == "nt" else "colmap")
        with open(exe, "w") as f:
            f.write('@"%s" "%s" %%*\n' % (sys.executable, py) if os.name == "nt" else '#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, py))
        os.chmod(exe, os.stat(exe).st_mode | stat.S_IEXEC)
        return exe

    def test_finds_height_aim_and_direction(self):
        names = ["f%04d.png" % (i * 30) for i in range(12)]
        ids = [5, 3, 12, 1, 7, 2, 9, 4, 11, 6, 10, 8]
        database(self.p("db #1.db"), names, ids)
        code, r = run("turntable", self.p("db #1.db"), "--images", self.d, "--turn", 360, "--out", self.p("m"), "--colmap", self.colmap())
        self.assertEqual(code, 0, r)
        self.assertEqual(r["direction"], "cw")
        self.assertAlmostEqual(r["elevation_deg"], 31, delta=0.5)
        self.assertAlmostEqual(r["aim_deg"], 3, delta=0.5)
        self.assertTrue(os.path.getsize(self.p("m", "points3D.bin")) > 100)

    def test_model_uses_the_ids_of_the_database(self):
        cams = {1: (2, 640, 480, (768.0, 320.0, 240.0, 0.0))}
        sp.write_model(self.p("m"), cams, [(5, "f0000.png", 1), (3, "f0090.png", 1)], 360, 1, 20, 0, 0)
        with open(self.p("m", "images.txt")) as f:
            rows = [l.split() for l in f if l.strip()]
        self.assertEqual([(r[0], r[9]) for r in rows], [("5", "f0000.png"), ("3", "f0090.png")])
        with open(self.p("m", "cameras.txt")) as f:
            self.assertEqual(f.read(), "1 SIMPLE_RADIAL 640 480 768 320 240 0\n")

    def test_no_clear_circle_is_said(self):
        database(self.p("d.db"), ["f%04d.png" % (i * 30) for i in range(12)])
        flat = FAKE.replace("good = max(0.05, 1 - off / 40) if step < 0 else 0.1", "good = 0.3")
        code, r = run("turntable", self.p("d.db"), "--images", self.d, "--turn", 360, "--out", self.p("m"), "--colmap", self.colmap(flat))
        self.assertEqual(code, 1)
        self.assertIn("no circle fits", r["error"])

    def test_clear_errors(self):
        exe = self.colmap("import sys; print('bad thing'); sys.exit(3)")
        names = ["f0000.png", "f0030.png"]
        base = lambda db, turn=360: run("turntable", self.p(db), "--images", self.d, "--turn", turn, "--out", self.p("m"), "--colmap", exe)
        self.assertIn("no database", base("none.db")[1]["error"])
        database(self.p("a.db"), names, matches=False)
        self.assertIn("exhaustive_matcher", base("a.db")[1]["error"])
        database(self.p("b.db"), names)
        self.assertIn("same place", base("b.db", 30)[1]["error"])
        self.assertIn("bad thing", base("b.db")[1]["error"])
        database(self.p("c.db"), ["left.png", "f0030.png"])
        self.assertIn("no frame number", base("c.db")[1]["error"])
        with open(self.p("e.db"), "w") as f:
            f.write("text, not a database, but long enough to look at" * 9)
        self.assertIn("not a COLMAP database", base("e.db")[1]["error"])


@unittest.skipUnless(FF, "ffmpeg not found")
class TestVideo(Tmp):
    def video(self, vf, name="v.mp4", n=48, src="testsrc2=s=320x240:r=24"):
        subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", src, "-vf", vf, "-frames:v", str(n), "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "12", self.p(name)], check=True)
        return self.p(name)

    def test_keeps_the_only_sharp_frame_of_each_window(self):
        v = self.video("gblur=sigma=4:enable='not(eq(mod(n,12),7))'")
        code, r = run("frames", v, "--out", self.p("o"))
        self.assertEqual((code, r["kept"], r["window"]), (0, 4, 12), r)
        self.assertEqual(sorted(os.listdir(self.p("o"))), ["f0007.png", "f0019.png", "f0031.png", "f0043.png"])
        code, r = run("frames", v, "--out", self.p("o"))
        self.assertEqual(code, 1)
        self.assertIn("--force", r["error"])
        code, r = run("frames", v, "--out", self.p("o"), "--count", 2, "--force")
        self.assertEqual((code, len(os.listdir(self.p("o")))), (0, 2))

    def test_written_picture_is_that_frame(self):
        v = self.video("gblur=sigma=4:enable='not(eq(mod(n,12),7))'")
        run("frames", v, "--out", self.p("o"), "--start", 1)          # frame 24 on
        self.assertEqual(sorted(os.listdir(self.p("o"))), ["f0031.png", "f0043.png"])
        raw = lambda *a: subprocess.run([FF, "-v", "error"] + list(a) + ["-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, check=True).stdout
        one, all_ = raw("-i", self.p("o", "f0031.png")), raw("-i", v)
        size = 320 * 240
        diff = [sum(abs(a - b) for a, b in zip(one[::97], all_[k * size:(k + 1) * size:97])) for k in range(48)]
        self.assertEqual(diff.index(min(diff)), 31)

    def test_frame_without_edges_never_wins(self):
        v = self.video("drawbox=c=gray:t=fill:enable='lt(mod(n,12),6)'")
        code, r = run("frames", v, "--out", self.p("o"))
        self.assertEqual(code, 0, r)
        self.assertTrue(all(int(f[1:5]) % 12 >= 6 for f in os.listdir(self.p("o"))))

    def test_soft_stretch_is_named(self):
        v = self.video("gblur=sigma=6:enable='between(n,24,35)'", n=60)
        r = run("frames", v, "--out", self.p("o"))[1]
        self.assertEqual(len(r["soft"]), 1)
        self.assertTrue(24 <= r["soft"][0] <= 35)

    def test_many_pictures(self):
        r = run("frames", self.video("null", n=200), "--out", self.p("o"), "--window", 1)[1]
        self.assertEqual(sorted(os.listdir(self.p("o"))), ["f%04d.png" % i for i in range(200)], r)

    def test_missing_file(self):
        code, r = run("turn", self.p("none.mp4"))
        self.assertEqual((code, "no file" in r["error"]), (1, True))


if __name__ == "__main__":
    unittest.main()
