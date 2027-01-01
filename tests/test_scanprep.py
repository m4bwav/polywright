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

    def test_a_count_is_kept(self):
        for n, count in ((100, 60), (100, 7), (5, 9)):
            got = sp.pick([0] * n, None, count)
            self.assertEqual(len(got), min(n, count))
            self.assertEqual(got, sorted(set(got)))

    def test_tie_takes_the_middle(self):
        self.assertEqual(sp.pick([2] * 5, 5), [2])


def angle(A, B):
    """Degrees between two rotations."""
    t = sum(A[i][j] * B[i][j] for i in range(3) for j in range(3))
    return math.degrees(math.acos(max(-1, min(1, (t - 1) / 2))))


class TestCircle(unittest.TestCase):
    names = ["f%04d.png" % (i * 30) for i in range(12)]

    def test_first_circle_stands_right_and_looks_at_the_middle(self):
        for el in (-20, 5, 50, 85):
            for n, (R, C) in sp.first_circle(self.names, 360, 1, el).items():
                a, e = math.radians(sp.frame_number(n)), math.radians(el)
                for got, want in zip(C, (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))):
                    self.assertAlmostEqual(got, want, 9)
                for got, want in zip((sum(r[k] * C[k] for k in range(3)) for r in R), (0, 0, -1)):   # the middle lies straight ahead
                    self.assertAlmostEqual(got, want, 9)
                self.assertAlmostEqual(R[0][2], 0, 9)        # level: the picture's x axis is flat
                self.assertLess(R[1][2], 0)                  # its y axis points down

    def test_quaternion_there_and_back(self):
        for el in (-60, 10, 89):
            for R, _ in sp.first_circle(self.names, 360, -1, el).values():
                q = sp.quaternion(R)
                self.assertAlmostEqual(sum(v * v for v in q), 1, 9)
                self.assertLess(angle(sp.rotation(q), R), 1e-4)

    def test_measure(self):
        for way in (1, -1):
            turned, down, turn, _ = sp.measure({n: p[0] for n, p in sp.first_circle(self.names, 400, way, 33).items()})
            self.assertAlmostEqual(turned[-1], way * 330 * 360 / 400, 6)
            self.assertAlmostEqual(down, 33, 6)
            self.assertAlmostEqual(turn, 400, 6)

    def test_nearest_circle_ignores_a_stray_camera_and_the_world_it_is_in(self):
        true = sp.first_circle(self.names, 360, -1, 33)
        W = sp.times(sp.rotation((0.5, 0.5, -0.5, 0.5)), sp.turned_by(0.7))                          # another world: turned, moved, scaled
        moved = {n: (sp.times(R, tuple(zip(*W))), tuple(5 + 3 * sum(W[i][k] * C[k] for k in range(3)) for i in range(3))) for n, (R, C) in true.items()}
        moved[self.names[4]] = moved[self.names[9]]
        got = sp.nearest_circle(moved, 360, -1)
        for n in self.names:
            rel = lambda P: sp.times(P[n][0], tuple(zip(*P[self.names[0]][0])))
            self.assertLess(angle(rel(got), rel(true)), 0.2)
            self.assertAlmostEqual(math.dist(got[n][1][:2], got[self.names[0]][1][:2]), math.dist(true[n][1], true[self.names[0]][1]) / math.cos(math.radians(33)), 2)


class TestTurn(unittest.TestCase):
    def video(self, period, n):
        return [bytes(int(127 + 60 * math.sin(2 * math.pi * k / period + x * 0.7) + 40 * math.sin(6 * math.pi * k / period + x * x)) for x in range(48)) for k in range(n)]

    def test_period(self):
        for period, n in ((90, 100), (90, 300), (37, 200)):
            T, ratio, edge, more = sp.full_turn(self.video(period, n))
            self.assertEqual(T, period)
            self.assertLess(ratio, 0.1)
            self.assertFalse(edge)
            self.assertEqual(more, [k for k in range(2 * period, n - 3, period)])

    def test_less_than_a_turn(self):
        T, ratio, edge, _ = sp.full_turn(self.video(200, 150))
        self.assertTrue(ratio > 0.5 or edge)

    def test_slow_table(self):   # its next frames look alike, which is not a turn
        self.assertEqual(sp.full_turn(self.video(700, 760))[0], 700)

    def test_light_that_drifts(self):
        v = [bytes(min(255, int(p * (0.6 + 0.4 * k / 130) + k / 5)) for p in f) for k, f in enumerate(self.video(90, 130))]
        self.assertAlmostEqual(sp.full_turn(v)[0], 90, delta=1)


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


# stands in for colmap: it knows where the cameras stood. The more they are off, the fewer and worse the points; adjusting
# brings cameras home that go round the right way, and makes nothing of the others.
FAKE = '''import json, math, os, struct, sys
sys.path.insert(0, SCRIPTS)
import scanprep as sp
a = dict(zip(sys.argv[2::2], sys.argv[3::2]))
src, dst = a["--input_path"], a["--output_path"]
TURN, WAY, EL, JUMP, SEEN = 360, -1, 31, 0, 5
if os.path.isfile(os.path.join(src, "images.bin")):
    cams, poses = sp.read_model(src)
    ids = {n: i + 1 for i, n in enumerate(sorted(poses))}
else:
    rows = [l.split() for l in open(os.path.join(src, "images.txt")) if l.strip()]
    poses = {r[9]: (sp.rotation([float(v) for v in r[1:5]]), [float(v) for v in r[5:8]]) for r in rows}
    poses = {n: (R, tuple(-sum(R[k][i] * t[k] for k in range(3)) for i in range(3))) for n, (R, t) in poses.items()}
    c = open(os.path.join(src, "cameras.txt")).read().split()
    cams = {1: (sp.MODELS.index(c[1]), int(c[2]), int(c[3]), tuple(map(float, c[4:])))}
true = {}
for n in poses:
    true[n] = sp.round_axis(*sp.first_circle(["0"], 1, 1, EL)["0"], ["%d" % (sp.frame_number(n) + (JUMP if sp.frame_number(n) > 150 else 0))], TURN, WAY).popitem()[1]
first = min(poses)
rel = lambda P, n: sp.times(P[n][0], tuple(zip(*P[first][0])))
def angle(A, B):
    return math.degrees(math.acos(max(-1, min(1, (sum(A[i][j] * B[i][j] for i in range(3) for j in range(3)) - 1) / 2))))
off = sum(angle(rel(poses, n), rel(true, n)) for n in poses) / len(poses)
if sys.argv[1] == "bundle_adjuster":
    if sp.measure({n: p[0] for n, p in poses.items()})[0][-1] * WAY > 0:
        poses, cams = true, {1: cams[1][:3] + ((900.0,) + cams[1][3][1:],)}
    pts = []
else:
    good = max(0.05, 1 - off / 40)
    pts = [(min(3.9, 0.5 + off / 5), SEEN if good > 0.5 else 3)] * int(400 * good)
with open(os.path.join(dst, "images.bin"), "wb") as f:
    f.write(struct.pack("<Q", len(poses)))
    for i, (n, (R, C)) in enumerate(sorted(poses.items())):
        t = [-sum(r[k] * C[k] for k in range(3)) for r in R]
        f.write(struct.pack("<I7dI", i + 1, *sp.quaternion(R), *t, 1) + n.encode() + b"\\0" + struct.pack("<Q", 0))
with open(os.path.join(dst, "cameras.bin"), "wb") as f:
    m, w, h, p = cams[1]
    f.write(struct.pack("<QIiQQ4d", 1, 1, m, w, h, *p))
with open(os.path.join(dst, "points3D.bin"), "wb") as f:
    f.write(struct.pack("<Q", len(pts)))
    for i, (err, k) in enumerate(pts):
        f.write(struct.pack("<Q3d3BdQ", i, 0, 0, 0, 1, 2, 3, err, k) + b"\\0" * 8 * k)
'''.replace("SCRIPTS)", repr(os.path.dirname(SCRIPT)) + ")")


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

    names = ["f%04d.png" % (i * 30) for i in range(12)]

    def go(self, db, *more, text=FAKE, turn=360):
        return run("turntable", self.p(db), "--images", self.p("i"), "--turn", turn, "--out", self.p("m"), "--colmap", self.colmap(text), *more)

    def setUp(self):
        Tmp.setUp(self)
        os.mkdir(self.p("i"))
        for n in self.names + ["left.png", "g0030.png"]:
            open(self.p("i", n), "w").close()

    def test_finds_height_direction_and_focal_length(self):
        database(self.p("db #1.db"), self.names, [5, 3, 12, 1, 7, 2, 9, 4, 11, 6, 10, 8])
        code, r = self.go("db #1.db")
        self.assertEqual(code, 0, r)
        self.assertEqual((r["direction"], r["steady"], r["focal_px"]), ("cw", True, 900), r)
        self.assertAlmostEqual(r["looks_down_deg"], 31, delta=0.2)
        self.assertAlmostEqual(r["turn_measured"], 360, delta=0.5)
        self.assertNotIn("note", r)
        self.assertEqual(sorted(os.listdir(self.p("m"))), ["cameras.bin", "images.bin", "points3D.bin"])   # and no leftovers

    def test_two_focal_lengths_are_held_together(self):
        database(self.p("a.db"), self.names, model=1)
        text = FAKE.replace("((900.0,) + cams[1][3][1:],)", "((900.0, 400.0) + cams[1][3][2:],)")
        self.assertEqual(self.go("a.db", text=text)[1]["focal_px"], 600)

    def test_matches_still_in_the_wal_file_count(self):
        database(self.p("a.db"), self.names, matches=False)
        c = sqlite3.connect(self.p("a.db"))
        self.addCleanup(c.close)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA wal_autocheckpoint=0")
        c.execute("INSERT INTO two_view_geometries VALUES (1, 50)")
        c.commit()
        text = FAKE.replace("    pts = [(min", "    import sqlite3\n    assert sqlite3.connect(a['--database_path']).execute('SELECT COUNT(*) FROM two_view_geometries').fetchone()[0] == 1\n    pts = [(min")
        self.assertEqual(self.go("a.db", text=text)[0], 0)

    def test_a_wrong_turn_is_put_right_and_said(self):
        database(self.p("a.db"), self.names)
        code, r = self.go("a.db", turn=340)
        self.assertEqual((code, r["steady"]), (0, True), r)
        self.assertAlmostEqual(r["turn_measured"], 360, delta=0.5)
        self.assertIn("not 340", r["note"])

    def test_missing_frames(self):
        database(self.p("a.db"), self.names)
        code, r = self.go("a.db", text=FAKE.replace("JUMP, SEEN = 360, -1, 31, 0", "JUMP, SEEN = 360, -1, 31, 25"))
        self.assertEqual((code, r["steady"]), (0, False), r)
        self.assertIn("did not turn steadily", r["note"])

    def test_matches_that_settle_nothing_are_refused(self):
        database(self.p("a.db"), self.names)
        code, r = self.go("a.db", text=FAKE.replace("31, 0, 5", "31, 0, 2"))
        self.assertEqual(code, 1)
        self.assertIn("do not settle", r["error"])

    def test_few_matches_are_never_believed(self):
        database(self.p("a.db"), self.names)
        code, r = self.go("a.db", text=FAKE.replace("int(400", "int(60"))        # 24 in a picture, and the cameras fit them well
        self.assertEqual((code, r["steady"]), (1, True), r)
        self.assertIn("too few matches (24", r["error"])
        # 62 in a picture would do for a steady turn, not for one that left it: the steady one stays, and is not believed
        code, r = self.go("a.db", text=FAKE.replace("int(400", "int(150").replace("JUMP, SEEN = 360, -1, 31, 0", "JUMP, SEEN = 360, -1, 31, 25"))
        self.assertEqual((code, r["steady"]), (1, True), r)
        self.assertIn("uneven table", r["error"])
        self.assertNotIn("uneven_deg", r)

    def test_steady_and_free_cameras_that_differ_are_not_believed(self):
        database(self.p("a.db"), self.names)
        text = FAKE.replace("JUMP, SEEN = 360, -1, 31, 0", "JUMP, SEEN = 360, -1, 31, 6")   # a small jump, and points that hardly mind it
        code, r = self.go("a.db", text=text.replace("off / 5)", "off / 60)").replace("off / 40", "off / 400").replace("int(400", "int(240"))
        self.assertEqual((code, r["steady"]), (1, True), r)
        self.assertAlmostEqual(r["open_by_deg"], 3, delta=0.3)
        self.assertIn("only to about 3 degrees", r["error"])

    def test_apart(self):
        names = ["f%d.png" % i for i in range(0, 360, 30)]
        a = {n: p[0] for n, p in sp.first_circle(names, 360, 1, 20).items()}
        moved = {n: sp.times(R, sp.rotation([0.5, 0.5, -0.5, 0.5])) for n, R in a.items()}
        self.assertAlmostEqual(sp.apart(a, moved), 0, delta=1e-4)          # another world, the same cameras
        ten = sp.turned_by(math.radians(10))
        half = {n: sp.times(ten, R) if i % 2 else R for i, (n, R) in enumerate(a.items())}
        self.assertGreater(sp.apart(a, half), 4)

    def test_model_uses_the_ids_of_the_database(self):
        cams = {1: (2, 640, 480, (768.0, 320.0, 240.0, 0.0))}
        sp.write_model(self.p("m"), cams, [(5, "f0000.png", 1), (3, "f0090.png", 1)], sp.first_circle(["f0000.png", "f0090.png"], 360, 1, 20))
        with open(self.p("m", "images.txt")) as f:
            rows = [l.split() for l in f if l.strip()]
        self.assertEqual([(r[0], r[9]) for r in rows], [("5", "f0000.png"), ("3", "f0090.png")])
        with open(self.p("m", "cameras.txt")) as f:
            self.assertEqual(f.read(), "1 SIMPLE_RADIAL 640 480 768 320 240 0\n")

    def test_clear_errors(self):
        bad, three = "import sys; print('bad thing'); sys.exit(3)", self.names[:3]
        says = lambda db: self.go(db, text=bad)[1]["error"]
        self.assertIn("no database", says("none.db"))
        self.assertFalse(os.path.exists(self.p("m")))
        for db, names, want in (("b", three, "bad thing"), ("c", ["left.png"] + three, "no frame number"), ("d", three + ["g0030.png"], "same frame number"),
                                ("e", three + ["f9999.png"], "1 of 4 pictures"), ("f", three[:2], "three pictures")):
            database(self.p(db + ".db"), names)
            self.assertIn(want, says(db + ".db"))
        database(self.p("a.db"), three, matches=False)
        self.assertIn("exhaustive_matcher", says("a.db"))
        self.assertFalse(os.path.exists(self.p("m")))       # no empty folder after a failure
        with open(self.p("t.db"), "w") as f:
            f.write("text, not a database, but long enough to look at" * 9)
        self.assertIn("not a COLMAP database", says("t.db"))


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

    def test_a_percent_sign_in_the_folder(self):
        code, r = run("frames", self.video("null", name="50%d.mp4"), "--out", self.p("50% done"))
        self.assertEqual((code, len(os.listdir(self.p("50% done")))), (0, 4), r)

    def test_window_starts_at_one(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            sp.main(["frames", "v.mp4", "--out", "o", "--window", "0"])

    def test_missing_file(self):
        code, r = run("turn", self.p("none.mp4"))
        self.assertEqual((code, "no file" in r["error"]), (1, True))


if __name__ == "__main__":
    unittest.main()
