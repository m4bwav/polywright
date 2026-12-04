"""Tests for skills/polywright-blender/scripts/vdb_from_numpy.py (stdlib unittest).

Run from the repository root: python tests/test_vdb_from_numpy.py (tests/test_pw.py runs these too). Runs Blender
headless (its bundled numpy and openvdb); skips when `pw.py doctor` finds no Blender. Set POLYWRIGHT_BLENDER to point at one.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "skills", "polywright", "scripts"))
import pw  # noqa: E402

SCRIPT = os.path.join(ROOT, "skills", "polywright-blender", "scripts", "vdb_from_numpy.py")
MAKE = "import numpy as np; a = np.zeros((32, 32, 32), np.float32); a[8:24, 8:24, 8:24] = 1; np.save(%r, a)"


def blender():
    b = pw.backend()
    return b[1] if b and b[0] == "blender" else None


def run_blender(exe, *args):
    p = subprocess.run([exe, "-b", "--factory-startup"] + list(args), capture_output=True, text=True, timeout=600)
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith("{")]
    return p.returncode, (json.loads(lines[-1]) if lines else {"ok": False, "error": p.stdout[-2000:] + p.stderr[-2000:]})


@unittest.skipUnless(blender(), "Blender not found")
class VdbFromNumpy(unittest.TestCase):
    def test_cube_of_ones_gives_4096_active_voxels_and_a_density_grid(self):
        exe, tmp = blender(), tempfile.mkdtemp(prefix="pwvdb_")
        try:
            npy = os.path.join(tmp, "cube.npy")
            subprocess.run([exe, "-b", "--factory-startup", "--python-expr", MAKE % npy], capture_output=True, timeout=300)
            self.assertTrue(os.path.isfile(npy))
            code, out = run_blender(exe, "--python", SCRIPT, "--", "--in", npy, "--out", os.path.join(tmp, "cube.vdb"),
                                    "--voxel", "0.1", "--origin", "1,0,0", "--blend", os.path.join(tmp, "cube.blend"))
            self.assertEqual(code, 0, out)
            self.assertTrue(out["ok"], out)
            self.assertEqual(out["active_voxels"], 4096)                 # the 16^3 cube of ones inside a 32^3 field
            self.assertEqual(out["bbox"], [[1.8, 0.8, 0.8], [3.3, 2.3, 2.3]])  # cell centres, origin + index * voxel
            self.assertEqual(out["grids"], ["density"])
            self.assertTrue(os.path.isfile(os.path.join(tmp, "cube.blend")))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=1)
