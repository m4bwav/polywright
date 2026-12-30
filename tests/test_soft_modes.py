"""Tests for soft_modes.py and soft_sim.py in skills/polywright-blender/scripts (stdlib unittest).

Run from the repository root: python tests/test_soft_modes.py (tests/test_pw.py runs these too). Needs numpy; the simulation
needs scipy; the shape keys need Blender. What is missing is skipped.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
D = os.path.join(ROOT, "skills", "polywright-blender", "scripts")
sys.path.insert(0, D)
from test_vdb_from_numpy import blender, run_blender  # noqa: E402
try:
    import numpy as np
    import soft_modes as S
except ImportError:
    np = S = None
try:
    import scipy  # noqa: F401
except ImportError:
    scipy = None


def pose(T, seed, fps=60.0):
    """Straight dashes and turns between random poses, after a still start."""
    r = np.random.default_rng(seed)
    pts = r.uniform(-1, 1, (T, 6))
    pts[0] = 0
    B = np.tile(np.eye(4), (T, 1, 1))
    for f in range(T):
        i, a = divmod(max(f - 6, 0) / 20, 1)
        q = pts[int(i)] * (1 - a) + pts[int(i) + 1] * a
        c, s, d, e = np.cos(.3 * q[3]), np.sin(.3 * q[3]), np.cos(.2 * q[4]), np.sin(.2 * q[4])
        B[f, :3, :3] = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, d, -e], [0, e, d]])
        B[f, :3, 3] = 0.15 * q[:3]
    return B


def fake(path, seed, T=240, fps=60.0, gain=200, **more):
    """A part that really is two springs: 3 Hz sideways, 5 Hz along x."""
    X = np.random.default_rng(0).uniform(0, .2, (30, 3))
    B = pose(T, seed)
    u = S.drive(B, fps)[0].copy()
    u[0] -= u[0, 0].copy()
    a = S.spring(u, 3.0, .1, 1 / fps)[:, 1] / 100
    b = S.spring(u, 5.0, .2, 1 / fps)[:, 0] / gain
    loc = X + a[:, None, None] * X[:, 2:3] * [0, 5, 0] + b[:, None, None] * X[:, 2:3] * [5, 0, 0]
    V = np.einsum("tij,tvj->tvi", B[:, :3, :3], loc) + B[:, None, :3, 3]
    np.savez(path, **{**dict(verts=V, base=B, fps=fps, faces=np.array([[0, 1, 2], [3, 4, 5]])), **more})


def box(path, T=60):
    """A closed box standing on a moving base, pinned at the bottom."""
    n = 5
    g = [(i, j, k) for i in range(n) for j in range(n) for k in range(n) if {i, j, k} & {0, n - 1}]
    at, F = {p: m for m, p in enumerate(g)}, []
    for ax in range(3):
        for side in (0, n - 1):
            for a in range(n - 1):
                for b in range(n - 1):
                    q = [at[tuple(np.insert([a + x, b + y], ax, side))] for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
                    F += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
    X = np.array(g) / (n - 1) * 0.2 - [0.1, 0.1, 0]
    B = pose(T, 4)
    V = np.einsum("tij,vj->tvi", B[:, :3, :3], X) + B[:, None, :3, 3]
    np.savez(path, verts=V, base=B, fps=60.0, faces=np.array(F), pin=(X[:, 2] < 1e-9).astype(float))


def cli(script, *args):
    p = subprocess.run([sys.executable, os.path.join(D, script)] + list(args), capture_output=True, text=True, timeout=600)
    return p.returncode, json.loads(p.stdout.strip().splitlines()[-1])


@unittest.skipUnless(S, "numpy not installed")
class SoftModes(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="pwsoft_")
        self.p = lambda n: os.path.join(self.d, n)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_finds_the_springs_a_part_was_made_of_and_follows_a_new_clip(self):
        for n in (1, 2, 3):
            fake(self.p(f"{n}.npz"), n)
        code, r = cli("soft_modes.py", "fit", self.p("1.npz"), self.p("2.npz"), "--out", self.p("rig.npz"))
        self.assertEqual((code, r["ok"], r["modes"]), (0, True, 2))
        for got, want in zip(sorted(r["hz"]), (3.0, 5.0)):
            self.assertAlmostEqual(got, want, delta=.15)
        c = cli("soft_modes.py", "check", self.p("rig.npz"), self.p("3.npz"))[1]["clips"][0]
        self.assertLess(c["error"], .06)

    def test_two_swings_of_like_size_are_told_apart(self):
        turn = np.array([[np.cos(.7), -np.sin(.7), 0], [np.sin(.7), np.cos(.7), 0], [0, 0, 1]])
        rng = np.random.default_rng(3)
        us, a = [np.stack([np.zeros((400, 6)), rng.normal(0, 1, (400, 6)) * (rng.random((400, 6)) < .05)])], []
        for hz, ch in ((3.1, 1), (4.1, 0)):
            y = S.spring(us[0], hz, .05, 1 / 60)[:, ch]
            a.append(y / np.sqrt((y ** 2).sum()))
        Q, P = S.untangle(us, np.stack(a, 1) @ turn[:2, :2], np.eye(2), 2, 60.0)
        for m in range(2):  # each column is one of the two swings again, not a mix
            self.assertGreater(max(abs(Q[:, m] @ x) for x in a), .995)
        self.assertLess(np.abs(P.T @ P - np.eye(2)).max(), 1e-9)

    def test_three_swings_of_like_size_are_told_apart_when_every_pair_may_turn(self):
        rng = np.random.default_rng(5)
        us = [np.stack([np.zeros((500, 6)), rng.normal(0, 1, (500, 6)) * (rng.random((500, 6)) < .05)])]
        a = np.stack([S.spring(us[0], hz, .05, 1 / 60)[:, ch] for hz, ch in ((3.0, 0), (4.0, 1), (5.5, 2))], 1)
        a = np.linalg.qr(a)[0]
        turn = np.linalg.qr(rng.normal(0, 1, (3, 3)))[0]
        Q = S.untangle(us, a @ turn, np.eye(3), 2, 60.0, mix_all=True)[0]
        for m in range(3):
            self.assertGreater(np.abs(Q[:, m] @ a).max(), .99)

    def test_gravity_reaches_the_engine_and_a_bad_rig_spares_the_old_json(self):
        fake(self.p("g.npz"), 1, gravity=np.array([0, -9.81, 0]))
        cli("soft_modes.py", "fit", self.p("g.npz"), "--out", self.p("rig"))  # .npz is added
        out = self.p("rig.json")
        self.assertTrue(cli("soft_modes.py", "json", self.p("rig.npz"), "--out", out)[1]["ok"])
        with open(out, encoding="utf-8") as fh:
            keep = fh.read()
        self.assertEqual(json.loads(keep)["gravity"], [0, -9.81, 0])
        self.assertEqual(cli("soft_modes.py", "json", self.p("g.npz"), "--out", out)[0], 1)
        with open(self.p("empty.npz"), "wb"):
            pass
        self.assertIn("not a readable", cli("soft_modes.py", "json", self.p("empty.npz"), "--out", out)[1]["error"])
        with open(out, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), keep)

    def test_a_steady_push_settles_on_its_value_at_any_frame_rate(self):
        for h in (1 / 30, 1 / 240):
            u = np.zeros((2, int(6 / h), 1))
            u[0, 1:] = 2.0
            self.assertAlmostEqual(float(S.spring(u, 2.0, .3, h)[-1, 0]), 2.0, places=5)

    def test_fast_turning_is_reported(self):
        fake(self.p("a.npz"), 1)
        cli("soft_modes.py", "fit", self.p("a.npz"), "--out", self.p("rig.npz"))
        z = dict(np.load(self.p("a.npz")))
        loc = np.einsum("tji,tvj->tvi", z["base"][:, :3, :3], z["verts"] - z["base"][:, None, :3, 3])
        t = np.arange(len(loc)) / 60 * 14
        z["base"] = np.tile(np.eye(4), (len(loc), 1, 1))
        z["base"][:, 0, 0] = z["base"][:, 1, 1] = np.cos(t)
        z["base"][:, 1, 0], z["base"][:, 0, 1] = np.sin(t), -np.sin(t)
        z["verts"] = np.einsum("tij,tvj->tvi", z["base"][:, :3, :3], loc)
        np.savez(self.p("spin.npz"), **z)
        self.assertRegex(" ".join(cli("soft_modes.py", "check", self.p("rig.npz"), self.p("spin.npz"))[1]["clips"][0]["past_training"]), r"turns at 1[34]")

    def test_bad_clips_are_refused_with_a_reason(self):
        fake(self.p("ok.npz"), 1)
        z = dict(np.load(self.p("ok.npz")))
        still = np.einsum("tij,vj->tvi", z["base"][:, :3, :3], z["verts"][0]) + z["base"][:, None, :3, 3]
        nan = z["verts"].copy()
        nan[40:] = np.nan
        big = z["base"].copy()
        big[:, :3, :3] *= 2
        for name, change, word in (("still", dict(verts=still), "nothing moves"), ("nan", dict(verts=nan), "from frame 40"), ("scale", dict(base=big), "scale"),
                                   ("short", dict(verts=z["verts"][:5], base=z["base"][:5]), "10 frames"), ("fps", dict(fps=0.0), "fps"),
                                   ("shape", dict(base=z["base"][:9]), "verts must be")):
            np.savez(self.p(name + ".npz"), **{**z, **change})
            code, r = cli("soft_modes.py", "fit", self.p(name + ".npz"), "--out", self.p("x.npz"))
            self.assertEqual((code, r["ok"]), (1, False), name)
            self.assertIn(word, r["error"], name)
        self.assertEqual(cli("soft_modes.py", "fit", self.p("ok.npz"), "--out", self.p("x.npz"), "--modes", "0")[0], 1)
        self.assertEqual(cli("soft_modes.py", "fit", self.p("gone.npz"), "--out", self.p("x.npz"))[0], 1)

    def test_json_names_what_the_engine_script_reads(self):
        fake(self.p("a.npz"), 1)
        cli("soft_modes.py", "fit", self.p("a.npz"), "--out", self.p("rig.npz"))
        cli("soft_modes.py", "json", self.p("rig.npz"), "--out", self.p("rig.json"))
        with open(self.p("rig.json"), encoding="utf-8") as fh:
            j = json.load(fh)
        with open(os.path.join(ROOT, "skills", "polywright-blender", "references", "SoftModes.cs"), encoding="utf-8") as fh:
            fields = re.findall(r"\[Serializable\] public class \w+ \{([^}]*)\}", fh.read())
        names = lambda t: set(re.findall(r"(\w+)(?=[,;])", t))
        self.assertLessEqual(names(fields[0]), set(j["modes"][0]))
        self.assertLessEqual(names(fields[1]), set(j))
        self.assertEqual(len(j["modes"][0]["square"]), j["lead"] * (j["lead"] + 1) // 2)

    @unittest.skipUnless(scipy, "scipy not installed")
    def test_the_simulation_moves_the_part_and_holds_the_pin(self):
        box(self.p("box.npz"))
        code, r = cli("soft_sim.py", self.p("box.npz"), "--out", self.p("sim.npz"), "--cells", "4")
        self.assertEqual((code, r["ok"], r["frames"]), (0, True, 60))
        self.assertTrue(.01 < r["largest_swing_of_size"] < .6, r)
        a, b = np.load(self.p("box.npz")), np.load(self.p("sim.npz"))
        pin = a["pin"] > .5
        self.assertLess(np.abs(a["verts"][:, pin] - b["verts"][:, pin]).max(), 2e-3)
        stiff = cli("soft_sim.py", self.p("box.npz"), "--out", self.p("s2.npz"), "--cells", "4", "--young", "5e6")[1]
        self.assertLess(stiff["largest_swing_of_size"], r["largest_swing_of_size"] / 5)
        self.assertEqual(cli("soft_sim.py", self.p("box.npz"), "--out", self.p("x.npz"), "--young", "0")[0], 1)
        z = dict(a)
        np.savez(self.p("open.npz"), **{**z, "faces": z["faces"][:-1]})
        self.assertIn("not closed", cli("soft_sim.py", self.p("open.npz"), "--out", self.p("x.npz"))[1]["error"])
        np.savez(self.p("back.npz"), **{**z, "fps": -60.0})
        self.assertEqual(cli("soft_sim.py", self.p("back.npz"), "--out", self.p("x.npz"))[0], 1)
        del z["pin"]
        np.savez(self.p("nopin.npz"), **z)
        self.assertIn("pin", cli("soft_sim.py", self.p("nopin.npz"), "--out", self.p("x.npz"))[1]["error"])

    @unittest.skipUnless(blender(), "Blender not found")
    def test_shape_keys_reach_the_glb(self):
        fake(self.p("a.npz"), 1)
        cli("soft_modes.py", "fit", self.p("a.npz"), "--out", self.p("rig.npz"))
        r = run_blender(blender(), "--python-exit-code", "3", "--python", os.path.join(D, "soft_modes.py"), "--", "shapes", self.p("rig.npz"), "--out", self.p("a.glb"))[1]
        self.assertTrue(r["ok"], r)
        with open(self.p("a.glb"), "rb") as fh:
            raw = fh.read()
        g = json.loads(raw[20:20 + int.from_bytes(raw[12:16], "little")])
        self.assertEqual(len(g["meshes"][0]["primitives"][0]["targets"]), r["shape_keys"])
        self.assertEqual(g["meshes"][0]["extras"]["targetNames"][0], "soft_00")


if __name__ == "__main__":
    unittest.main()
