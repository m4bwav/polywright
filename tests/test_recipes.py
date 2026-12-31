"""Runs every `# recipe:` block in skills/polywright-blender/references/bpy-recipes*.md in Blender.

Run from the repository root: python tests/test_recipes.py
Skips when no Blender is found (pw.py doctor). A recipe passes when Blender exits cleanly and the script printed
a line starting with "[pw] ok".
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "skills", "polywright", "scripts"))
import pw  # noqa: E402

DOCS = sorted(glob.glob(os.path.join(ROOT, "skills", "polywright-blender", "references", "bpy-recipes*.md")))
BLOCKS = [b for d in DOCS for b in re.findall(r"```python\n(# recipe: ([\w-]+)\n.*?)```", open(d, encoding="utf-8").read(), re.S)]


@unittest.skipUnless(pw.backend(), "Blender not found")
class Recipes(unittest.TestCase):
    pass


def make(code, name):
    def test(self):
        tmp = tempfile.mkdtemp(prefix="pwrecipe_")
        try:
            path = os.path.join(tmp, name + ".py")
            with open(path, "w", encoding="utf-8") as f:
                f.write(code)
            os.environ["PW_OUT"] = tmp
            r = pw.run_blender_script(path, [], timeout=600)
            out = (r.get("stdout") or "") + (r.get("stderr") or "")
            self.assertTrue(r.get("ok"), "\n".join(pw.condense(out, 30)))
            self.assertRegex(out, r"\[pw\] ok", "\n".join(pw.condense(out, 30)))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return test


for code, name in BLOCKS:
    setattr(Recipes, "test_" + name.replace("-", "_"), make(code, name))

# wrap-detail on what its own ball does not show: normals turned inside out, and a modifier that moves the surface
WRAP = """
def lay_twice(target, r):
    bpy.ops.mesh.primitive_cube_add(size=0.3, location=(0, 0, 3)); p = bpy.context.active_object
    p.data.transform(Matrix.Diagonal((1, 1, 0.1, 1)) @ Matrix.Translation((0, 0, 0.15))); lay_on(p, target, 0.03)
    bm = bmesh.new(); bm.from_mesh(p.data); vol = bm.calc_volume(signed=True); bm.free()
    return vol, [r(p.matrix_world @ v.co) for v in p.data.vertices]
ball.data.flip_normals(); vol, high = lay_twice(ball, lambda c: c.length - 1.2)
assert vol > 0 and min(high) > -0.003 and abs(max(high) - 0.03) < 0.003, ("flipped", vol, min(high), max(high))
ball.data.flip_normals(); ball.modifiers.new("up", "DISPLACE").strength = 0.5; ball.modifiers["up"].mid_level = 0
vol, high = lay_twice(ball, lambda c: c.length - 1.7)
assert vol > 0 and min(high) > -0.003 and abs(max(high) - 0.03) < 0.003, ("modifier", vol, min(high), max(high))
print("[pw] ok both targets")
"""
Recipes.test_wrap_detail_targets = make(next((c for c, n in BLOCKS if n == "wrap-detail"), "").replace('print("[pw] ok', 'print("') + WRAP,
                                        "wrap-detail-targets")


if __name__ == "__main__":
    print("%d recipes in %s" % (len(BLOCKS), ", ".join(os.path.relpath(d, ROOT) for d in DOCS)))
    assert len({n for _, n in BLOCKS}) == len(BLOCKS), "two recipes share a name"
    unittest.main(verbosity=2)
