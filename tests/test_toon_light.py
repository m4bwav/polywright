"""Tests for skills/polywright-blender/scripts/toon_light.py (stdlib unittest).
harvestwright: rd-blender-lighting-nodes https://www.reddit.com/comments/1yhse6o/ tier - 2026-12-12

Run from the repository root: python tests/test_toon_light.py (tests/test_pw.py runs these too). Renders the demo sphere
headless with EEVEE; skips unless `pw.py doctor` (or POLYWRIGHT_BLENDER) finds Blender 5.3 or later.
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

SCRIPT = os.path.join(ROOT, "skills", "polywright-blender", "scripts", "toon_light.py")
# luma clusters on fully covered pixels, computed with Blender's own Python (numpy, imbuf) so the test needs no Pillow
LEVELS = """import bpy, json, sys, numpy as np
im = bpy.data.images.load(sys.argv[-1]); a = np.array(im.pixels[:]).reshape(im.size[1], im.size[0], 4)
m = a[..., 3] >= 0.999; l = np.round(255 * (0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2])).astype(int)[m]
v, n = np.unique(l, return_counts=True); k = v[n >= 0.01 * m.sum()]; c = 0; last = -9
for x in k:
    c += x - last > 2; last = x
mid = np.round(255 * a[a.shape[0] // 2, :, 1]).astype(int)
print(json.dumps({"clusters": int(c), "share": float(n[n >= 0.01 * m.sum()].sum() / m.sum()),
                  "steps": [int(i) for i in np.nonzero(np.abs(np.diff(mid)) > 8)[0]]}))
"""


def b53():
    exe = blender()
    if not exe:
        return None
    p = subprocess.run([exe, "-b", "--factory-startup", "--python-expr", "import bpy; print('V', *bpy.app.version[:2])"],
                       capture_output=True, text=True, timeout=300)
    v = [ln.split() for ln in p.stdout.splitlines() if ln.startswith("V ")]
    return exe if v and (int(v[0][1]), int(v[0][2])) >= (5, 3) else None


@unittest.skipUnless(b53(), "Blender 5.3+ not found")
class ToonLight(unittest.TestCase):
    def levels(self, exe, png):
        code, out = run_blender(exe, "--python-expr", LEVELS, "--", png)
        return out

    def test_sphere_renders_flat_bands_that_follow_the_light(self):
        exe, tmp = b53(), tempfile.mkdtemp(prefix="pwtoon_")
        try:
            res = {}
            for name, extra in (("toon", []), ("plain", ["--plain"]), ("moved", ["--sun", "40,0,-20"])):
                png = os.path.join(tmp, name + ".png")
                code, out = run_blender(exe, "--python", SCRIPT, "--", "--demo", "--size", "128", "--render", png, *extra)
                self.assertEqual(code, 0, out)
                self.assertTrue(out["ok"], out)
                res[name] = self.levels(exe, png)
            self.assertLessEqual(res["toon"]["clusters"], 2 + 1 + 1)       # 2 bands, the unlit fill, the rim
            self.assertGreater(res["toon"]["share"], 0.9)                  # nearly every pixel sits on a flat level
            self.assertLess(res["plain"]["share"], 0.5)                    # the Principled sphere is a gradient
            self.assertNotEqual(res["toon"]["steps"], res["moved"]["steps"])  # moving the sun moves the band edge
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=1)
