"""Tests for skills/polywright/scripts/pw.py (stdlib unittest, Python 3.9+).
harvestwright: mm-world-registered-silhouette-gate https://github.com/majidmanzarpour tier - 2026-11-28
harvestwright: mm-export-roundtrip-verify https://github.com/majidmanzarpour tier - 2026-11-28
harvestwright: vast-skintokens https://github.com/VAST-AI-Research/SkinTokens tier - 2026-11-28
harvestwright: vast-unirig https://github.com/VAST-AI-Research/UniRig tier - 2026-11-28
harvestwright: louis-e-arnis https://github.com/louis-e/arnis tier A 2026-11-29
harvestwright: escapement https://github.com/Leonxlnx/escapement tier A 2026-12-03
harvestwright: forma-contact-graph https://github.com/wrong-nebula/forma tier - 2026-12-04 (contacts, written fresh)
harvestwright: forma-ref-verify https://github.com/wrong-nebula/forma/tree/main/bench tier - 2026-12-04 (compare, written fresh)
harvestwright: viz-verified-spec https://github.com/Aaryan1524/Visualize tier A 2026-12-05
harvestwright: nvlabs-soma-x https://github.com/NVlabs/SOMA-X tier - 2026-12-14 (skin-fix, written fresh)
harvestwright: geomeshy https://github.com/LucasLuchetta/GeoMeshy tier - 2026-12-22 (partdiff, written fresh)

Run from the repository root: python tests/test_pw.py
Pure-Python parts (geometry, file formats, manifest, check, an offline `place`) always run. Tests that need
Blender skip when `pw.py doctor` finds none; set POLYWRIGHT_BLENDER to point at one.
"""
import contextlib
import glob
import importlib.util
import io
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import types
import unittest
import zlib
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "skills", "polywright", "scripts"), os.path.join(ROOT, "tests")]
import pw  # noqa: E402
from test_comfy_queue import Server, done, failed  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures")


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = pw.main(list(argv))
    return code, json.loads(buf.getvalue())


def closed_and_outward(verts, faces):
    """Every directed edge appears once and its reverse once; signed volume positive."""
    seen = {}
    for f in faces:
        for i in range(3):
            e = (f[i], f[(i + 1) % 3])
            seen[e] = seen.get(e, 0) + 1
    for (a, b), n in seen.items():
        if n != 1 or seen.get((b, a)) != 1:
            return False, "edge %s->%s used %d times, reverse %s" % (a, b, n, seen.get((b, a)))
    vol = 0.0
    for a, b, c in faces:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = verts[a], verts[b], verts[c]
        vol += x1 * (y2 * z3 - z2 * y3) - y1 * (x2 * z3 - z2 * x3) + z1 * (x2 * y3 - y2 * x3)
    return vol > 0, "volume %.6f" % (vol / 6)


def make_png(w, h, rgb_rows, filt=1):
    raw = b""
    for row in rgb_rows:
        line = bytes(row)
        if filt == 1:  # Sub filter, to exercise un-filtering
            line = bytes((line[i] - (line[i - 3] if i >= 3 else 0)) & 255 for i in range(len(line)))
        raw += bytes([filt]) + line

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def make_tiff(w, h, vals):
    data = struct.pack("<%df" % len(vals), *vals)
    entries = [(256, 3, 1, w), (257, 3, 1, h), (258, 3, 1, 32), (259, 3, 1, 1), (273, 4, 1, 0), (278, 3, 1, h), (279, 4, 1, len(data)), (339, 3, 1, 3)]
    ifd_off = 8
    ifd = struct.pack("<H", len(entries))
    data_off = ifd_off + 2 + 12 * len(entries) + 4
    for tag, typ, n, v in entries:
        if tag == 273:
            v = data_off
        ifd += struct.pack("<HHI", tag, typ, n) + (struct.pack("<HH", v, 0) if typ == 3 else struct.pack("<I", v))
    return b"II*\x00" + struct.pack("<I", ifd_off) + ifd + b"\x00\x00\x00\x00" + data


class Geometry(unittest.TestCase):
    def test_earclip_l_shape_covers_the_area(self):
        ring = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 3), (0, 3)]
        tris = pw.earclip(ring)
        self.assertEqual(len(tris), len(ring) - 2)
        area = sum(abs(pw.poly_area([ring[a], ring[b], ring[c]])) for a, b, c in tris)
        self.assertAlmostEqual(area, abs(pw.poly_area(ring)))

    def test_prism_is_closed_and_outward_for_both_windings(self):
        for ring in ([(0, 0), (2, 0), (2, 1), (0, 1)], [(0, 0), (0, 1), (2, 1), (2, 0)]):
            if pw.poly_area(ring) < 0:
                ring = ring[::-1]
            v, f = pw.prism(ring, 0, 3)
            ok, why = closed_and_outward(v, f)
            self.assertTrue(ok, why)

    def test_terrain_block_is_closed_and_outward(self):
        nx, ny = 5, 4
        vgrid = [(c * 1.0, -r * 1.0, (c * r) % 3 * 0.2) for r in range(ny) for c in range(nx)]
        tile = pw.terrain_block(vgrid, nx, ny, 1.0, lambda z: 2 + z)
        ok, why = closed_and_outward(tile.v, tile.f)
        self.assertTrue(ok, why)

    def test_clip_ring_to_rectangle(self):
        r = pw.clip_ring([(-2, -2), (2, -2), (2, 2), (-2, 2)], 1, 1)
        self.assertAlmostEqual(abs(pw.poly_area(r)), 4.0)
        self.assertEqual(pw.clip_ring([(5, 5), (6, 5), (6, 6)], 1, 1), [])

    def test_clip_line_splits_at_the_edges(self):
        pieces = pw.clip_line([(-3, 0), (3, 0), (3, 5), (0, 0.5)], 1, 1)
        self.assertEqual(len(pieces), 2)
        self.assertAlmostEqual(pieces[0][0][0], -1)
        self.assertAlmostEqual(pieces[0][-1][0], 1)

    def test_stitch_rings_joins_split_members(self):
        rings = pw.stitch_rings([[1, 2, 3], [5, 4, 3], [5, 6, 1], [7, 8]])
        self.assertEqual(len(rings), 1)
        self.assertEqual(rings[0][0], rings[0][-1])
        self.assertEqual(sorted(set(rings[0])), [1, 2, 3, 4, 5, 6])

    def test_clean_ring_drops_repeats_and_collinear_points(self):
        r = pw.clean_ring([(0, 0), (0, 0), (1, 0), (2, 0), (2, 2), (0, 2), (0, 0)])
        self.assertEqual(len(r), 4)

    def test_ribbon_closed_slab(self):
        v, f = pw.ribbon([(0, 0), (5, 0), (8, 3)], 0.5, lambda x, y: 0.0, 0.4, closed_depth=1.0)
        ok, why = closed_and_outward(v, f)
        self.assertTrue(ok, why)


class Formats(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pwtest_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_png_decode_with_sub_filter(self):
        rows = [[(x * 10 + y) % 256 for x in range(6) for _ in range(3)] for y in range(4)]
        w, h, ch, px = pw.png_decode(make_png(6, 4, rows))
        self.assertEqual((w, h, ch), (6, 4, 3))
        self.assertEqual(list(px[:18]), rows[0])
        self.assertEqual(list(px[-18:]), rows[3])

    def test_tiff_f32_strips(self):
        vals = [float(i) / 4 for i in range(12)]
        w, h, got = pw.read_tiff_f32(make_tiff(4, 3, vals))
        self.assertEqual((w, h), (4, 3))
        self.assertEqual(got, vals)

    def test_glb_and_stl_round_trip(self):
        m = pw.Mesh("box", (1, 0, 0))
        m.v, m.f = pw.prism([(0, 0), (2, 0), (2, 1), (0, 1)], 0, 3)
        g = os.path.join(self.tmp, "b.glb")
        pw.write_glb(g, [m])
        q = pw.glb_quick(g)
        self.assertEqual(q["tris"], 12)
        self.assertEqual([round(x, 4) for x in q["dims_mesh_space"]], [2, 3, 1])  # ENU -> glTF: y is up
        s = os.path.join(self.tmp, "b.stl")
        self.assertEqual(pw.write_stl(s, [m]), 12)
        self.assertEqual([round(x, 4) for x in pw.stl_quick(s)["dims"]], [2, 1, 3])

    def test_grid_bilinear(self):
        g = pw.Grid(0, 0, 1, 1, 2, 2, [0.0, 2.0, 0.0, 2.0])  # row 0 north
        self.assertAlmostEqual(g.at(0.5, 0.5), 1.0)
        self.assertAlmostEqual(g.at(0.5, 1.0), 2.0, places=2)


class UiToApi(unittest.TestCase):
    INFO = {
        "LoadImage": {"input": {"required": {"image": [["a.png"], {"image_upload": True}]}}, "input_order": {"required": ["image"]}},
        "KSampler": {"input": {"required": {"model": ["MODEL", {}], "seed": ["INT", {"control_after_generate": True}], "steps": ["INT", {}],
                                            "latent_image": ["LATENT", {}]}}, "input_order": {"required": ["model", "seed", "steps", "latent_image"]}},
        "Remesh": {"input": {"required": {"mesh": ["MESH", {}], "mode": ["COMFY_DYNAMICCOMBO_V3", {"options": [
            {"key": "udf", "inputs": {"required": {"qef": ["BOOLEAN", {}]}}}]}], "smooth": ["INT", {"default": 2}]}},
                   "input_order": {"required": ["mesh", "mode", "smooth"]}},
        "Blur": {"input": {"required": {"image": ["IMAGE", {}]}}, "input_order": {"required": ["image"]}},
        "PreviewImage": {"input": {"required": {"images": ["IMAGE", {}]}}, "input_order": {"required": ["images"]}},
    }

    def test_widgets_links_bypass_and_defaults(self):
        ui = {"nodes": [
            {"id": 1, "type": "LoadImage", "mode": 0, "widgets_values": ["fountain.png", "image"], "outputs": [{"type": "IMAGE"}]},
            {"id": 2, "type": "Blur", "mode": 4, "inputs": [{"name": "image", "type": "IMAGE", "link": 10}], "outputs": [{"type": "IMAGE"}]},
            {"id": 3, "type": "PreviewImage", "mode": 0, "inputs": [{"name": "images", "type": "IMAGE", "link": 11}]},
            {"id": 4, "type": "KSampler", "mode": 0, "widgets_values": [42, "fixed", 12], "inputs": [{"name": "model", "link": None}]},
            {"id": 5, "type": "Remesh", "mode": 0, "widgets_values": ["udf", True], "inputs": [{"name": "mesh", "link": None}]},
            {"id": 6, "type": "Note", "mode": 0, "widgets_values": ["hello"]}],
            "links": [[10, 1, 0, 2, 0, "IMAGE"], [11, 2, 0, 3, 0, "IMAGE"]]}
        api = pw.ui_to_api(ui, self.INFO)
        self.assertEqual(api["1"]["inputs"], {"image": "fountain.png"})
        self.assertNotIn("2", api)                               # bypassed
        self.assertNotIn("3", api)                               # an unused preview is dropped
        self.assertNotIn("6", api)                               # notes never reach the server
        self.assertEqual(api["4"]["inputs"], {"seed": 42, "steps": 12})  # "fixed" is the seed's control value
        self.assertEqual(api["5"]["inputs"], {"mode": "udf", "mode.qef": True, "smooth": 2})  # default filled in

    def test_bypass_passes_the_link_through(self):
        ui = {"nodes": [
            {"id": 1, "type": "LoadImage", "mode": 0, "widgets_values": ["a.png", "image"], "outputs": [{"type": "IMAGE"}]},
            {"id": 2, "type": "Blur", "mode": 4, "inputs": [{"name": "image", "type": "IMAGE", "link": 10}], "outputs": [{"type": "IMAGE"}]},
            {"id": 3, "type": "Blur", "mode": 0, "inputs": [{"name": "image", "type": "IMAGE", "link": 11}], "outputs": [{"type": "IMAGE"}]}],
            "links": [[10, 1, 0, 2, 0, "IMAGE"], [11, 2, 0, 3, 0, "IMAGE"]]}
        self.assertEqual(pw.ui_to_api(ui, self.INFO)["3"]["inputs"], {"image": ["1", 0]})

    def test_each_value_lands_on_its_own_input(self):
        """The editor's list has no names. Sockets have no value in it, a crop is followed by its four numbers, a list
        by the inputs of the chosen option: ComfyUI's Pixal3D multi-view template was sent without its crops."""
        crop = {"x": 1652, "y": 0, "width": 1492, "height": 2688}
        loop = {"options": [{"key": "still", "inputs": {}}, {"key": "loop", "inputs": {"required": {"fps": ["FLOAT", {}]}}}]}
        png = {"required": {"overlay": ["IMAGE", {}], "mode": ["COMFY_DYNAMICCOMBO_V3", loop]}, "optional": {"channels": ["COMBO", {}]}}
        info = {"Crop": {"input": {"required": {"image": ["IMAGE", {}], "crop_region": ["BOUNDING_BOX", {}], "padding": ["INT", {}]}}},
                "Save": {"input": {"required": {
                    "format": ["COMFY_DYNAMICCOMBO_V3", {"options": [{"key": "png", "inputs": png}]}], "text": ["STRING", {"forceInput": True}],
                    "seed": ["INT", {}], "view": ["STRING", {"widgetType": "SOME_VIEW"}], "scale": ["FLOAT", {}]}}}}
        nodes = [{"id": 1, "type": "Crop", "widgets_values": [crop, 0, 0, 512, 512, 8]},
                 {"id": 2, "type": "Save", "widgets_values": ["png", "loop", 12.5, "grey", 7, "randomize", "", 2.0]}]
        api = pw.ui_to_api({"nodes": nodes, "links": []}, info)
        self.assertEqual(api["1"]["inputs"], {"crop_region": crop, "padding": 8})
        self.assertEqual(api["2"]["inputs"], {"format": "png", "format.mode": "loop", "format.mode.fps": 12.5, "format.channels": "grey",
                                              "seed": 7, "view": "", "scale": 2.0})

    def test_names_in_the_file_are_used(self):
        """Newer editors store the names beside the list: right for kinds of input pw.py does not know. The list holds the
        value that counts (the editor reads it), and a value that is a list travels wrapped, as a bare one is a link."""
        info = {"Paint": {"input": {"required": {"strokes": ["NEW_KIND", {}], "size": ["INT", {}]}}}}
        node = {"id": 1, "type": "Paint", "widgets_values": [["1", 2], 9, "image"],
                "widgets_values_named": {"strokes": ["1", 2], "size": 5, "upload": "image"}}
        api = pw.ui_to_api({"nodes": [node], "links": []}, info)
        self.assertEqual(api["1"]["inputs"], {"strokes": {"__value__": ["1", 2]}, "size": 9})

    def test_a_node_the_host_lacks_stays_visible(self):
        ui = {"nodes": [
            {"id": 1, "type": "LoadImage", "mode": 0, "widgets_values": ["a.png", "image"], "outputs": [{"type": "IMAGE"}]},
            {"id": 2, "type": "NewSampler", "mode": 0, "inputs": [{"name": "image", "type": "IMAGE", "link": 10}], "outputs": [{"type": "IMAGE"}]},
            {"id": 3, "type": "Blur", "mode": 0, "inputs": [{"name": "image", "type": "IMAGE", "link": 11}], "outputs": [{"type": "IMAGE"}]},
            {"id": 4, "type": "Label (editor only)", "mode": 0}],
            "links": [[10, 1, 0, 2, 0, "IMAGE"], [11, 2, 0, 3, 0, "IMAGE"]]}
        api = pw.ui_to_api(ui, self.INFO)
        self.assertEqual(sorted(api), ["1", "2", "3"])  # the label, linked to nothing, is the editor's own
        self.assertEqual((api["2"]["class_type"], api["3"]["inputs"]), ("NewSampler", {"image": ["2", 0]}))


class NegativeValues(unittest.TestCase):
    def test_a_value_may_be_a_list_that_starts_with_a_minus(self):
        """argparse refused these before Python 3.14 ("expected one argument"): every place south of the equator."""
        code, r = run("place", "--bbox", "-33.9,151.1,-33.9,151.2", "--out", "unused")
        self.assertEqual((code, r["error"]), (2, "bbox must be S,W,N,E with S<N and W<E"))  # read, and south is not below north
        with mock.patch.object(sys, "path", [os.path.join(ROOT, "skills", "polywright-blender", "scripts")] + sys.path):
            import toon_light
            import vdb_from_numpy
        self.assertEqual(toon_light.parse(["--", "--demo", "--sun", "-30,0,45"]).sun, "-30,0,45")
        a = vdb_from_numpy.parse(["--", "--in", "f.npy", "--out", "o.vdb", "--voxel", "0.01", "--origin", "-0.64,-0.64,0"])
        self.assertEqual(a.origin, [-0.64, -0.64, 0])


class ChildPrograms(unittest.TestCase):
    def test_they_leave_standard_input_alone(self):
        # `while read f; do python pw.py ...`: ffmpeg took the list for key presses, and a q in it ended a video early with exit code 0
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import pw; "
                "print(repr(pw.run([sys.executable, '-c', 'import sys; print(sys.stdin.read())'], text=True).stdout.strip()), repr(sys.stdin.read().strip()))")
        p = subprocess.run([sys.executable, "-c", code, os.path.dirname(pw.__file__)], input="next.glb\n", capture_output=True, text=True)
        self.assertEqual((p.stdout.strip(), p.returncode), ("'' 'next.glb'", 0), p.stderr)
        with open(pw.__file__, encoding="utf-8") as fh:
            self.assertEqual(fh.read().count("subprocess.run("), 1, "start programs with run()")


class ExitCodes(unittest.TestCase):
    """`ok: false`, and a file that was asked for and not written, must not end with exit code 0."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pwtest_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def save(self, name, data):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        return path

    def test_a_level_of_detail_that_was_not_written(self):
        with mock.patch.object(pw, "bpy_action", lambda action, params, **kw: {"ok": params["ratio"] is None, "error": "refused"}):
            code, out = run("lods", "crate.glb", "--out", self.tmp, "--ratios", "1,0.5")
        self.assertEqual((code, out["ok"], [r["ok"] for r in out["lods"]]), (1, False, [True, False]))

    def test_boxes_that_clash(self):
        for shift, want in ((2, 0), (0.5, 1)):
            code, out = run("overlaps", self.save("boxes.json", [{"name": "door", "min": [0] * 3, "max": [1] * 3},
                                                                 {"name": "strut", "min": [shift] * 3, "max": [shift + 1] * 3}]))
            self.assertEqual((code, out["ok"], len(out["clashes"])), (want, not want, want))

    def test_a_video_that_was_not_written(self):
        layout = self.save("layout.json", {"figures": [{"file": "layout.json"}], "cam": [0, 0, 1], "aim": [0, 0, 0]})
        self.save("joints.json", {"size": [8, 8], "frames": []})
        commands = (["lineup", "--layout", layout, "--frames", "24"], ["crowd", "--passes", "depth"], ["duel", EXAMPLE_DUEL])
        rendered = {"ok": True, "passes": {"depth": "depth.png"}, "boxes_px": {}}
        for video, want in (("depth.mp4", 0), ({"skipped": "ffmpeg not found"}, 0), ({"error": "Unknown encoder 'libx264'"}, 1), ({"error": ""}, 1)):
            with mock.patch.object(pw, "bpy_action", lambda *a, **kw: dict(rendered)), mock.patch.object(pw, "loop_still", lambda *a: video), \
                    mock.patch.object(pw, "encode_passes", lambda *a, **kw: {"depth": video}):
                for command in commands:
                    code, out = run(*command, "--out", self.tmp)
                    self.assertEqual((code, out["ok"], out.get("error", "")[:24]), (want, not want, "video not written: depth" if want else ""), out)
        with mock.patch.object(pw, "bpy_action", lambda *a, **kw: dict(rendered)), mock.patch.object(pw, "encode_passes", lambda *a, **kw: {"error": "no encoder"}):
            code, out = run(*commands[1], "--out", self.tmp)
        self.assertEqual((code, out["error"]), (1, "video not written: no encoder"))

    def test_an_export_that_wrote_nothing(self):
        """An operator of Blender's that is cancelled raises nothing; the answer was `bytes: null` with exit code 0."""
        with mock.patch.dict(sys.modules, {n: mock.MagicMock() for n in ("bpy", "bmesh", "mathutils")}):
            import pw_bpy
            path = os.path.join(self.tmp, "crate.stl")
            with self.assertRaisesRegex(RuntimeError, "export wrote nothing"):
                pw_bpy.export(path, {})
            with open(path, "wb") as fh:
                fh.write(b"solid")
            self.assertEqual(pw_bpy.export(path, {}), {"path": path, "bytes": 5})


class Commands(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pwtest_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_check_lists_targets(self):
        code, out = run("check", "--list")
        self.assertEqual(code, 0)
        for t in ("game-roblox", "game-unity", "print-fdm", "web-threejs", "ar-usdz", "video-blockout"):
            self.assertIn(t, out["targets"])

    def test_new_and_manifest(self):
        d = os.path.join(self.tmp, "asset")
        code, out = run("new", d, "--name", "Fountain", "--kind", "imagined", "--route", "generate", "--targets", "game-roblox,print-fdm")
        self.assertEqual(code, 0, out)
        for sub in ("refs", "work", "out", "renders"):
            self.assertTrue(os.path.isdir(os.path.join(d, sub)))
        m = pw.Mesh("box", (1, 0, 0))
        m.v, m.f = pw.prism([(0, 0), (1, 0), (1, 1), (0, 1)], 0, 1)
        stl = os.path.join(d, "out", "box.stl")
        pw.write_stl(stl, [m])
        code, out = run("manifest", d, "--add-output", stl, "--target", "print-fdm")
        self.assertEqual(code, 0, out)
        code, out = run("manifest", d, "--add-source", "https://example.org/ref.png", "--what", "reference")
        self.assertEqual(code, 1)  # a source without a licence is a problem
        self.assertTrue(any("licence" in p for p in out["problems"]))
        with open(stl, "ab") as f:
            f.write(b"x")
        code, out = run("manifest", d, "--validate")
        self.assertTrue(any("changed" in p for p in out["problems"]))

    def test_manifest_records_the_licence_of_a_model(self):
        d = os.path.join(self.tmp, "owl")
        run("new", d, "--name", "Owl", "--kind", "imagined", "--route", "generate", "--targets", "web-threejs")
        for _ in range(2):  # once per run of the generator, one entry in the record
            code, out = run("manifest", d, "--add-tool", "TRELLIS.2", "--tool-version", "int8", "--licence", "MIT")
            self.assertEqual(code, 0, out)
        with open(os.path.join(d, "manifest.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["tools"], [{"name": "TRELLIS.2", "version": "int8", "licence": "MIT"}])
        for idle in (("--licence", "MIT"), ("--tool-version", "2"), ("--verdict", "good"), ("--target", "web-threejs")):
            code, out = run("manifest", d, *idle)
            self.assertEqual((code, out["ok"]), (2, False), out)
            self.assertIn(idle[0] + " records nothing without --", out["error"])

    def test_verify_outputs_diffs_bones_clips_images_and_height(self):
        d = os.path.join(self.tmp, "verify")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "a.glb"), "wb") as f:
            f.write(b"x")
        rec = {"path": "a.glb", "tris": 12, "bones": ["hip", "spine"], "clips": {"walk": 1.0}, "fps": 24}
        now = {"ok": True, "backend": "blender", "tris": 12, "bones": ["hip", "spine_01"], "clips": {"walk": 1.5}, "fps": 24,
               "images": [{"name": "base", "loaded": False}], "dims": [0.4, 0.3, 1.75]}
        real = pw.inspect_file
        pw.inspect_file = lambda *a, **k: now
        try:
            rows = {r["rule"]: r for r in pw.verify_outputs(d, [rec], 1.80, 0.01)}
        finally:
            pw.inspect_file = real
        self.assertEqual(rows["tris"]["status"], "pass")
        for rule in ("bones", "clips", "images", "height"):
            self.assertEqual(rows[rule]["status"], "fail", rows[rule])
        self.assertIn("-2.8%", rows["height"]["detail"])

    def test_manifest_output_relative_to_the_asset_and_reviews(self):
        d = os.path.join(self.tmp, "fig")
        run("new", d, "--name", "Figure", "--kind", "real", "--route", "generate", "--targets", "video-blockout")
        m = pw.Mesh("box", (1, 0, 0))
        m.v, m.f = pw.prism([(0, 0), (1, 0), (1, 1), (0, 1)], 0, 1)
        pw.write_stl(os.path.join(d, "out", "fig.stl"), [m])
        cwd = os.getcwd()
        try:
            os.chdir(self.tmp)  # out/fig.stl does not exist here, only inside the asset folder
            code, out = run("manifest", d, "--add-output", "out/fig.stl", "--target", "video-blockout",
                            "--review", "renders/turnaround/sheet.png", "--verdict", "good: markings readable")
        finally:
            os.chdir(cwd)
        self.assertEqual(code, 0, out)
        with open(os.path.join(d, "manifest.json")) as f:
            man = json.load(f)
        self.assertEqual(man["outputs"][0]["path"], "out/fig.stl")
        self.assertEqual(man["reviews"][-1]["verdict"], "good: markings readable")
        self.assertEqual(man["reviews"][-1]["render"], "renders/turnaround/sheet.png")

    def test_snap_rejects_bad_points(self):
        pts = os.path.join(self.tmp, "bad.json")
        with open(pts, "w") as f:
            json.dump([{"at": [1, 2]}], f)
        code, out = run("snap", os.path.join(self.tmp, "none.glb"), "--points", pts)
        self.assertEqual(code, 1)
        self.assertIn("points must be", out["error"])

    def test_mark_rejects_a_bad_colour(self):
        code, out = run("mark", os.path.join(self.tmp, "none.glb"), "--out", os.path.join(self.tmp, "x.glb"), "--colour", "1,0")
        self.assertEqual(code, 2)
        self.assertIn("3 comma-separated", out["error"])

    def test_bpy_options_after_script(self):
        import argparse
        a = argparse.Namespace(script="s.py", blend=None, timeout=1800, lines=40,
                               args=["--blend", "x.blend", "--timeout=60", "--", "--out", "v"])
        pw.split_bpy_args(a)
        self.assertEqual((a.blend, a.timeout, a.args), ("x.blend", 60, ["--out", "v"]))
        a = argparse.Namespace(script="s.py", blend="y.blend", timeout=1800, lines=40, args=["--", "--blend", "z"])
        pw.split_bpy_args(a)  # after `--` everything belongs to the script
        self.assertEqual((a.blend, a.args), ("y.blend", ["--blend", "z"]))

    def test_texture_delight_flattens_a_baked_light_gradient(self):
        try:
            import numpy as np
            from PIL import Image
        except ImportError:
            self.skipTest("numpy and Pillow not installed")
        h, w = 128, 256
        yy, xx = np.mgrid[0:h, 0:w]
        lin = np.where((xx // 16 + yy // 16) % 2 == 0, 0.6, 0.3) * np.linspace(1 / 3, 1, w)[None, :]  # light 3:1 across
        srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
        src = os.path.join(self.tmp, "lit.png")
        Image.fromarray((np.dstack([srgb] * 3) * 255).round().astype("uint8")).save(src)

        def spread(path):  # block means over whole checker periods, in linear light
            a = np.asarray(Image.open(path).convert("L"), dtype=float) / 255
            a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
            m = a.reshape(h, w // 32, 32).mean(axis=(0, 2))
            return m.max() / m.min() - 1

        code, out = run("texture", src, "--out", os.path.join(self.tmp, "t"), "--delight")
        self.assertEqual(code, 0, out)
        self.assertGreater(spread(src), 1.0)
        self.assertLess(spread(out["maps"]["albedo_delit"]), 0.10)
        code, plain = run("texture", src, "--out", os.path.join(self.tmp, "p"))
        self.assertNotIn("albedo_delit", plain["maps"])  # off by default

    def test_texture_seam_rank_flags_an_unwrapped_tile(self):
        try:
            import numpy as np
            from PIL import Image
        except ImportError:
            self.skipTest("numpy and Pillow not installed")
        ramp = np.tile(np.linspace(0, 255, 128)[None, :], (64, 1))  # dark left edge, bright right edge
        src = os.path.join(self.tmp, "ramp.png")
        Image.fromarray(np.dstack([ramp] * 3).astype("uint8")).save(src)
        code, out = run("texture", src, "--out", os.path.join(self.tmp, "s"))
        self.assertEqual(code, 0, out)
        self.assertGreater(out["seam_rank"]["h"], 90)
        self.assertIn("warning", out["seam_rank"])
        wave = np.tile((127.5 + 127.5 * np.cos(np.arange(128) / 128 * 2 * np.pi))[None, :], (64, 1))  # periodic: tiles cleanly
        Image.fromarray(np.dstack([wave] * 3).astype("uint8")).save(src)
        code, out = run("texture", src, "--out", os.path.join(self.tmp, "s2"))
        self.assertLess(out["seam_rank"]["h"], 90)
        self.assertNotIn("warning", out["seam_rank"])

    def test_pose_leaves_out_hidden_joints(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow not installed")
        pts = [[50, 20], [50, 40], [35, 42], [30, 60], [28, 80], [65, 42], [70, 60], [72, 80], [42, 90], [42, 120],
               [42, 150], [58, 90], [58, 120], [58, 150], [-1, -1], [-1, -1], [44, 22], [56, 22]]
        pts[0] = [-1, -1]  # a figure seen from behind: no nose, no eyes
        jp = os.path.join(self.tmp, "joints.json")
        with open(jp, "w") as f:
            json.dump({"size": [100, 160], "frames": [{"frame": 1, "people": [[5.0, pts]]}]}, f)
        out = pw.draw_pose_frames(jp, os.path.join(self.tmp, "pose"))
        self.assertEqual(out, {"frames": 1, "skeletons": 1})
        im = Image.open(os.path.join(self.tmp, "pose", "0001.png"))
        self.assertEqual(im.getpixel((0, 0)), (0, 0, 0))  # no limb drawn to a hidden joint at (-1, -1)
        self.assertNotEqual(im.getpixel((50, 40)), (0, 0, 0))  # the neck is drawn
        self.assertEqual(im.getpixel((50, 25)), (0, 0, 0))  # nothing where a nose limb would run

    def test_roof_solids_are_closed_and_outward(self):
        ring = [(0, 0), (12, 0), (12, 6), (0, 6)]
        for shape in ("gabled", "hipped", "pyramidal", "skillion"):
            for direction in (None, 0, 90, 180, 270):
                v, f = pw.roof_solid(shape, ring, 5, 3, True, direction)
                ok, why = closed_and_outward(v, f)
                self.assertTrue(ok, "%s %s: %s" % (shape, direction, why))
                self.assertAlmostEqual(max(z for _, _, z in v), 8)
        v, f = pw.roof_solid("pyramidal", [(0, 0), (4, 0), (6, 3), (2, 5), (-1, 3)], 0, 2)  # convex: on the ring
        self.assertTrue(closed_and_outward(v, f)[0])
        self.assertEqual(len(v), 6)
        v, f = pw.roof_solid("hipped", [(0, 0), (5, 0), (5, 5), (0, 5)], 0, 2)  # square: a pyramid
        self.assertTrue(closed_and_outward(v, f)[0])
        # skillion: the low edge faces roof:direction (90 = east, +x)
        v, f = pw.roof_solid("skillion", ring, 0, 3, True, 90)
        self.assertEqual({round(x) for x, _, z in v if z > 0}, {0})

    def test_building_heights_follow_simple_3d_buildings(self):
        ring = [(0, 0), (10, 0), (10, 8), (0, 8)]
        top = lambda v: round(max(z for _, _, z in v), 3)
        v, f, info = pw.building_mesh(ring, 0, {"building": "yes", "height": "12", "roof:shape": "gabled", "roof:height": "4"})
        self.assertEqual((top(v), info["roof"]), (12, "gabled"))  # height includes the roof
        walls = [z for x, y, z in v if (x, y) == (0, 0)]
        self.assertIn(8, [round(z, 3) for z in walls])  # eaves at 12 - 4
        v, f, info = pw.building_mesh(ring, 0, {"building": "yes", "building:levels": "2", "roof:shape": "hipped", "roof:levels": "1"})
        self.assertEqual(top(v), round(2 * pw.LEVEL_M + 1 + pw.LEVEL_M, 3))  # roof levels sit on top
        v, f, info = pw.building_mesh(ring, 0, {"building:part": "yes", "height": "20", "min_height": "15"})
        self.assertEqual(round(min(z for _, _, z in v), 3), 15)  # a part above the ground
        v, f, info = pw.building_mesh(ring, 0, {"building:part": "yes", "height": "20", "min_height": "15"}, bottom=-1)
        self.assertEqual(round(min(z for _, _, z in v), 3), -1)  # prints stand it on the ground
        L = [(0, 0), (10, 0), (10, 3), (3, 3), (3, 10), (0, 10)]
        v, f, info = pw.building_mesh(L, 0, {"building": "yes", "roof:shape": "gabled"})
        self.assertTrue(info["roof"].startswith("flat"), info)  # an L footprint is far from its rectangle
        v, f, info = pw.building_mesh(ring, 0, {"building": "yes", "roof:shape": "dome"})
        self.assertEqual(info["roof"], "dome as pyramidal")

    def test_untagged_height_from_type_and_footprint(self):
        self.assertEqual(pw.parse_height({"building": "apartments"})[0], 4.5 * pw.LEVEL_M + 1)
        self.assertEqual(pw.parse_height({"building": "church"}), (15.0, "default"))
        self.assertLess(pw.parse_height({"building": "yes"}, 30)[0], pw.parse_height({"building": "yes"}, 3000)[0])
        self.assertEqual(pw.parse_height({"building": "yes", "height": "7"}, 3000), (7.0, "osm height"))

    def test_place_offline_from_fixture(self):
        out = os.path.join(self.tmp, "place")
        os.makedirs(os.path.join(out, "data"))
        shutil.copy(os.path.join(FIX, "osm-small.json"), os.path.join(out, "data", "osm.json"))
        code, res = run("place", "--bbox", "40.0000,-75.0000,40.0010,-74.9987", "--out", out, "--dem", "flat", "--res", "2",
                        "--print-mm", "60", "--no-union")
        self.assertEqual(code, 0, res)
        self.assertEqual(res["counts"]["buildings"], 1)
        self.assertGreaterEqual(res["counts"]["trees"], 1)
        self.assertIn("park", res["counts"]["ground_cells"])
        self.assertTrue(os.path.isfile(res["scene"]))
        self.assertGreater(pw.glb_quick(res["scene"])["tris"], 100)
        self.assertTrue(os.path.isfile(res["print"]["parts_stl"]))
        self.assertTrue(any("OpenStreetMap" in c for c in res["credits"]))


EXAMPLE_DUEL = os.path.join(ROOT, "skills", "polywright", "examples", "duel.json")


def duel_spec(**over):
    s = {"camera": {"pos": [-3, 0, 1.6], "aim": [1, 0, 1.2]},
         "fighters": {"A": {"mark": [0, 0], "facing": "B", "weapons": {"right": 0.9}, "keys": [[0, "guard"], [1, "guard_low"]]},
                      "B": {"mark": [2, 0], "facing": 270, "keys": [[0, "stand"]]}}}
    s.update(over)
    return s


class VideoSizes(unittest.TestCase):
    def test_crowd_rejects_a_height_of_nothing(self):
        for bad in ("0", "-1", "nan", "inf"):
            code, r = run("crowd", "--out", "unused", "--scale-b=" + bad)
            self.assertEqual(code, 2, bad)
            self.assertIn("--scale-b", r["error"])

    def test_crowd_rejects_sizes_wan_cannot_take(self):
        code, out = run("crowd", "--out", "unused", "--size", "830x480", "--frames", "80")
        self.assertEqual(code, 2)
        self.assertIn("--size 830x480:", out["error"])
        self.assertIn("--frames 80:", out["error"])
        self.assertIn("4n+1", out["error"])
        self.assertEqual(out["hint"], "--any-size skips this check")


class Duel(unittest.TestCase):
    def test_pose_keys_smoothstep_between_held_ends(self):
        pool = dict(pw.DUEL_POSES)
        keys = [[0, "guard"], [1, "guard_low"]]
        z = lambda t: pw.duel_pose_at(keys, t, pool)["rhand"][2]  # noqa: E731
        self.assertAlmostEqual(z(-1), -0.12)  # held before the first key
        self.assertAlmostEqual(z(0.5), (-0.12 - 0.3) / 2)
        self.assertAlmostEqual(z(0.25), -0.12 + (-0.3 + 0.12) * 0.15625)  # smoothstep(0.25)
        self.assertAlmostEqual(z(5), -0.3)  # held after the last key
        self.assertEqual(pw.duel_resolve("guard_low", pool)["pelvis_z"], 0.88)  # inherited from guard

    def test_a_blade_that_goes_switches_halfway(self):
        pool = dict(pw.DUEL_POSES, empty={"base": "guard", "rblade": None})
        keys = [[0, "guard"], [1, "empty"]]
        self.assertEqual(pw.duel_pose_at(keys, 0.4, pool)["rblade"], [1, 0, 0.15])
        self.assertIsNone(pw.duel_pose_at(keys, 0.6, pool)["rblade"])

    def test_frames_for_preview_and_sheet(self):
        render, sheet = pw.duel_frames({"frames": 73, "fps": 24, "check_s": [1.0, 2.0, 9.0]}, preview=True)
        self.assertEqual(sheet, [0, 24, 48, 72])  # first, each check second (clamped), last
        self.assertEqual(render, sheet)
        self.assertEqual(len(pw.duel_frames({"frames": 73, "fps": 24}, preview=False)[0]), 73)

    def test_load_fills_defaults_facing_and_origin(self):
        s, problems = pw.duel_load(duel_spec(origin=[10, -30]))
        self.assertEqual(problems, [])
        self.assertEqual(s["fighters"]["A"]["mark"], [10, -30])
        self.assertAlmostEqual(s["fighters"]["A"]["facing"], 90.0)  # toward B, along +X
        self.assertEqual((s["frames"], s["fps"], s["size"]), (73, 24, [864, 480]))
        self.assertAlmostEqual(pw.bearing((0, 0), (0, -1)), 180.0)

    def test_load_reports_every_problem(self):
        bad = duel_spec(size=[830, 480], frames=80, camera={},
                        poses={"loop1": {"base": "loop2"}, "loop2": {"base": "loop1"}, "half": {"spine": [0, 1]}},
                        fly=[{"fighter": "B", "parts": ["rblade"], "t0": 1, "t1": 2, "to": [0, 0]}])
        bad["fighters"]["A"]["keys"] = [[1, "guard"], [0, "loop1"], [2, "nope"]]
        bad["fighters"]["B"]["keys"] = [[0, "half"]]
        bad["fighters"]["C"] = {"keys": [[0, "stand"]]}
        _, problems = pw.duel_load(bad)
        text = " | ".join(problems)
        for want in ("4n+1", "divisible by 16", "camera needs", "out of time order", "loops", "unknown pose nope",
                     "pose half: spine must be 3 numbers", "C: mark", "B cannot throw rblade"):
            self.assertIn(want, text)
        self.assertIn("size 830x480:", text)
        self.assertIn("frames 80:", text)
        self.assertNotIn("--size", text)
        self.assertNotIn("--frames", text)

    def test_face_points_hidden_by_the_camera_side(self):
        # a head at (0, 0, 1.6) facing +X: nose, right eye (-Y), left eye, right ear, left ear
        j = [(0, 0, 0)] * 18
        j[0], j[14], j[15] = (0.12, 0, 1.6), (0.1, -0.045, 1.63), (0.1, 0.045, 1.63)
        j[16], j[17] = (0, -0.12, 1.6), (0, 0.12, 1.6)
        self.assertEqual(pw.hidden_face_points(j, (5, 0, 1.6)), [])  # front
        self.assertEqual(pw.hidden_face_points(j, (-5, 0, 1.6)), [0, 14, 15])  # back: no nose, no eyes
        self.assertEqual(pw.hidden_face_points(j, (0, 5, 1.6)), [14, 16])  # profile from the left: far eye and ear

    def test_duel_check_runs_without_blender(self):
        code, out = run("duel", EXAMPLE_DUEL, "--check")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["sheet_frames"], [1, 20, 32, 47, 59, 73])
        self.assertEqual(set(out["fighters"]), {"A", "B"})
        self.assertEqual(out["seconds"], round(out["frames"] / out["fps"], 2))
        self.assertNotIn("action", out)
        self.assertNotIn("blender", out)
        code, out = run("duel", os.path.join(FIX, "missing.json"), "--check")
        self.assertEqual(code, 2)


class TopologyRules(unittest.TestCase):
    def test_pole_rule_only_judges_quad_meshes(self):
        tri = {"quad_share": 0.0, "max_pole_valence": 12, "poles": {"12": 1}}
        quad = {"quad_share": 0.9, "max_pole_valence": 6, "poles": {"6": 3}}
        self.assertEqual(pw.topology_rule("max_pole_valence", 5, tri)[0], "pass")
        self.assertFalse(pw.topology_rule("max_pole_valence", 5, quad)[0])
        self.assertTrue(pw.topology_rule("max_pole_valence", 6, quad)[0])

    def test_uv_spread_and_winding_rules(self):
        self.assertFalse(pw.topology_rule("max_uv_spread", 2.5, {"uv_spread": 3.4})[0])
        self.assertTrue(pw.topology_rule("max_uv_spread", 2.5, {"uv_spread": 1.2})[0])
        self.assertEqual(pw.topology_rule("max_uv_spread", 2.5, {})[0], "pass")
        self.assertFalse(pw.topology_rule("max_winding_mismatch", 0, {"winding_mismatch": 3})[0])
        self.assertTrue(pw.topology_rule("max_winding_mismatch", 0, {"winding_mismatch": 0})[0])

    def test_game_and_web_targets_carry_topology_rules(self):
        t = pw.load_targets()["targets"]
        for k in ("game-roblox", "game-unity", "game-unreal", "web-threejs", "ar-usdz", "commerce-gltf"):
            self.assertEqual(t[k]["rules"].get("max_winding_mismatch"), 0, k)
        self.assertNotIn("max_winding_mismatch", t["print-fdm"]["rules"])


class CoverPick(unittest.TestCase):
    # harvestwright: hsl-cover https://github.com/humansensinglab/CoVeR tier - 2026-12-01
    def test_greedy_keeps_front_then_adds_most_unseen(self):
        sets = [{0, 1}, {0, 1, 2}, {3, 4, 5}, {5, 6, 7}]
        chosen, cov = pw.cover_pick(sets, 3)
        self.assertEqual(chosen, [0, 2, 3])  # {3,4,5} adds three, then {5,6,7} two beats {0,1,2} one
        self.assertEqual(cov, [25.0, 62.5, 87.5])
        self.assertEqual(pw.cover_pick(sets, 3), (chosen, cov))

    def test_stops_when_everything_is_seen(self):
        self.assertEqual(pw.cover_pick([{0, 1}, {0}, {1}, {0, 1}], 4), ([0], [100.0]))

    def test_view_names(self):
        self.assertEqual(pw.view_name((0.1, -0.98, 0.1)), "front")
        self.assertEqual(pw.view_name((-0.6, 0.6, 0.5)), "back-left-top")
        self.assertEqual(len(pw.fib_dirs(64)), 64)


@unittest.skipUnless(pw.backend(), "Blender not found")
class WithBlender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="pwtest_b_")
        a, b = pw.Mesh("a", (1, 0, 0)), pw.Mesh("b", (0, 1, 0))
        a.v, a.f = pw.prism([(0, 0), (2, 0), (2, 2), (0, 2)], 0, 1)
        b.v, b.f = pw.prism([(1, 1), (3, 1), (3, 3), (1, 3)], 0.5, 2)
        cls.glb = os.path.join(cls.tmp, "two.glb")
        pw.write_glb(cls.glb, [a, b])
        cls.stl = os.path.join(cls.tmp, "two.stl")
        pw.write_stl(cls.stl, [a, b])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_light_bakes_an_atlas_on_a_smaller_mesh(self):
        out = os.path.join(self.tmp, "light")
        code, res = run("light", self.glb, "--out", out, "--tris", "300", "--size", "128", "--samples", "2")
        self.assertEqual(code, 0, res)
        self.assertLessEqual(res["light_tris"], 300)
        for k in ("basecolor", "normal", "orm"):
            self.assertTrue(os.path.isfile(res["maps"][k]), k)
        self.assertTrue(os.path.isfile(res["glb"]))
        self.assertGreater(run("inspect", res["glb"], "--topology")[1]["topology"]["uv_use"], 0.5)

    def test_snap_lands_a_marker_on_the_top(self):
        pts = os.path.join(self.tmp, "pts.json")
        with open(pts, "w") as f:
            json.dump([{"name": "mast", "at": [1.5, 1.5, 10]}, {"name": "keel", "at": [1.5, 1.5, -10], "dir": [0, 0, -1]}], f)
        code, res = run("snap", self.glb, "--points", pts)
        self.assertEqual(code, 0, res)
        top, keel = res["points"]
        self.assertEqual(top["how"], "ray")
        self.assertAlmostEqual(top["at"][2], 2.0, places=3)  # the taller box's top
        self.assertEqual(keel["how"], "ray_back")  # below the model, cast back up
        self.assertAlmostEqual(keel["at"][2], 0.0, places=3)

    def test_render_cull_and_mannequin(self):
        code, res = run("render", self.glb, "--out", os.path.join(self.tmp, "rc"), "--views", "front",
                        "--size", "64", "--cull", "--mannequin", "1.78", "--no-sheet")
        self.assertEqual(code, 0, res)
        self.assertGreaterEqual(res["dims"][2], 2.0)  # the model is 2 tall, the figure 1.78
        self.assertGreater(res["dims"][0], 3.0)  # the figure stands beside it

    def test_match_lands_the_aim_and_writes_paste_and_mask(self):
        rod = pw.Mesh("rod", (0.1, 0.1, 0.1))
        rod.v, rod.f = pw.prism([(0, -0.03), (2, -0.03), (2, 0.03), (0, 0.03)], -0.03, 0.03)
        stl = os.path.join(self.tmp, "rod.stl")
        pw.write_stl(stl, [rod])
        still = os.path.join(self.tmp, "still.png")
        with open(still, "wb") as f:
            f.write(make_png(320, 180, [[128, 128, 130] * 320] * 180))
        out = os.path.join(self.tmp, "m.png")
        code, res = run("match", stl, "--still", still, "--out", out, "--anchor-px", "100,120", "--aim-px", "220,90",
                        "--aim-local", "2,0,0", "--depth", "3", "--samples", "4", "--hide", "0,0,95,180")
        if code and "Pillow" in res.get("error", ""):
            self.skipTest("Pillow not installed")
        self.assertEqual(code, 0, res)
        self.assertAlmostEqual(res["aim_lands"][0], 220, delta=0.5)
        self.assertAlmostEqual(res["aim_lands"][1], 90, delta=0.5)
        self.assertAlmostEqual(res["anchor_lands"][0], 100, delta=0.5)
        for k in ("out", "paste", "mask"):
            self.assertTrue(os.path.isfile(res[k]), k)
        self.assertGreaterEqual(res["mask_bbox"][0], 95 - 10)  # the hidden box stays out of the mask

    def test_critique_renders_the_model_and_finds_the_missing_top(self):
        base, head = pw.Mesh("base", (1, 1, 1)), pw.Mesh("head", (1, 1, 1))
        base.v, base.f = pw.prism([(0, 0), (4, 0), (4, 2), (0, 2)], 0, 2)
        head.v, head.f = pw.prism([(1, 0.5), (3, 0.5), (3, 1.5), (1, 1.5)], 2, 4)
        tower, stump = os.path.join(self.tmp, "tower.glb"), os.path.join(self.tmp, "stump.glb")
        pw.write_glb(tower, [base, head])
        pw.write_glb(stump, [base])
        refdir = os.path.join(self.tmp, "crit_ref")
        code, out = run("render", tower, "--out", refdir, "--views", "front", "--size", "160", "--no-sheet")
        self.assertEqual(code, 0, out)
        ref = os.path.join(refdir, "view_front.png")
        d = os.path.join(self.tmp, "crit")
        code, same = run("critique", tower, "--ref", "front=" + ref, "--out", d, "--size", "160", "--align", "width")
        self.assertEqual(code, 0, same)
        self.assertLess(same["total"], 0.02, same)
        code, res = run("critique", stump, "--ref", "front=" + ref, "--out", d, "--size", "160", "--align", "width")
        self.assertEqual(code, 0, res)
        self.assertEqual(res["round"], 2)
        self.assertGreater(res["total"], 0.1, res)
        self.assertTrue(res["worst"][0]["where"].startswith("upper"), res["worst"][0])
        self.assertEqual(res["best_round"], 1)

    def box_glb(self, h, dx=0.0):
        m = pw.Mesh("box", (0.5, 0.5, 0.5))
        m.v, m.f = pw.prism([(dx - 0.2, -0.15), (dx + 0.2, -0.15), (dx + 0.2, 0.15), (dx - 0.2, 0.15)], 0, h)
        path = os.path.join(self.tmp, "box_%g_%g.glb" % (h, dx))
        pw.write_glb(path, [m])
        return path

    def test_critique_world_gate_ranks_scale_and_offset(self):
        # a 300x700 matte at 3 mm per pixel: a 0.4 x 1.8 m box on the axis at column 150, ground at row 650
        ref = os.path.join(self.tmp, "matte.png")
        rows = [[0 if 50 <= y < 650 and 83.33 < x + 0.5 < 216.67 else 255 for x in range(300) for _ in range(3)]
                for y in range(700)]
        with open(ref, "wb") as f:
            f.write(make_png(300, 700, rows))
        got = {}
        for h, dx in ((1.8, 0.0), (1.75, 0.0), (1.75, 0.02), (1.62, 0.0)):
            code, res = run("critique", self.box_glb(h, dx), "--ref", "front=" + ref, "--out", os.path.join(self.tmp, "wg_%g_%g" % (h, dx)),
                            "--align", "world", "--m-per-px", "0.003", "--axis-col", "150", "--ground-row", "650", "--stage", "forms")
            self.assertEqual(code, 0, res)
            got[(h, dx)] = res["views"]["front"]["world"]["iou"]
        for key, want in (((1.8, 0.0), 1.0), ((1.75, 0.0), 0.972), ((1.75, 0.02), 0.882), ((1.62, 0.0), 0.900)):
            self.assertAlmostEqual(got[key], want, delta=0.005, msg=got)
        self.assertLess(got[(1.62, 0.0)], got[(1.8, 0.0)])  # bbox alignment scores the short box better than the exact one
        self.assertLess(got[(1.75, 0.02)], 0.90)  # 2 cm off axis fails the forms floor

    def test_manifest_verify_catches_a_short_export(self):
        d = os.path.join(self.tmp, "vasset")
        code, out = run("new", d, "--name", "Post", "--real-size-m", "1.8")
        self.assertEqual(code, 0, out)
        short = os.path.join(d, "out", "post.glb")
        shutil.copy(self.box_glb(1.75), short)
        code, out = run("manifest", d, "--add-output", short, "--inspect")
        self.assertEqual(code, 0, out)
        code, out = run("manifest", d, "--verify")
        self.assertEqual(code, 1, out)
        rows = {r["rule"]: r for r in out["verify"]}
        self.assertEqual(rows["tris"]["status"], "pass")
        self.assertEqual(rows["height"]["status"], "fail")
        code, out = run("manifest", d, "--verify", "--height", "1.75")
        self.assertEqual(code, 0, out)

    def write_obj(self, name, verts, faces, uvs=None):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as f:
            for v in verts:
                f.write("v %g %g %g\n" % v)
            for t in uvs or []:
                f.write("vt %g %g\n" % t)
            for face in faces:
                f.write("f " + " ".join(("%d/%d" % (i + 1, i + 1)) if uvs else str(i + 1) for i in face) + "\n")
        return path

    def test_topology_finds_a_flipped_face_and_convert_fixes_it(self):
        m = pw.Mesh("box", (1, 1, 1))
        m.v, m.f = pw.prism([(0, 0), (1, 0), (1, 1), (0, 1)], 0, 1)
        good = os.path.join(self.tmp, "good.glb")
        pw.write_glb(good, [m])
        m.f[3] = tuple(reversed(m.f[3]))
        bad = os.path.join(self.tmp, "flipped.glb")
        pw.write_glb(bad, [m])
        code, out = run("inspect", good, "--topology")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["topology"]["winding_mismatch"], 0)
        self.assertEqual(out["topology"]["tris"], 12)
        code, out = run("inspect", bad, "--topology")
        self.assertEqual(code, 0, out)
        self.assertTrue(out["watertight"])
        self.assertEqual((out["boundary_edges"], out["non_manifold_edges"]), (0, 0))
        self.assertEqual(out["topology"]["winding_mismatch"], 3)  # the flipped triangle's three edges
        code, chk = run("check", bad, "--target", "web-threejs")
        self.assertEqual({r["rule"]: r["status"] for r in chk["results"]}["max_winding_mismatch"], "warn")
        fixed = os.path.join(self.tmp, "fixed.glb")
        code, out = run("convert", bad, fixed, "--fix-winding")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["faces_flipped"], 1)
        code, out = run("inspect", fixed, "--topology")
        self.assertEqual(out["topology"]["winding_mismatch"], 0)
        self.assertFalse(out.get("inside_out"))

    def test_topology_counts_stacked_faces_ngons_and_uv_spread(self):
        quads = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (2, 0, 0), (2, 1, 0)]
        even = [(0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5), (1, 0), (1, 0.5)]
        uneven = [(0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5), (0.55, 0), (0.55, 0.5)]  # second quad gets a tenth of the texels
        faces = [(0, 1, 2, 3), (1, 4, 5, 2)]
        code, out = run("inspect", self.write_obj("even.obj", quads, faces, even), "--topology")
        self.assertEqual(code, 0, out)
        t = out["topology"]
        self.assertEqual((t["quads"], t["ngons"], t["duplicate_faces"]), (2, 0, 0))
        self.assertAlmostEqual(t["uv_spread"], 1.0, places=2)
        code, out = run("inspect", self.write_obj("uneven.obj", quads, faces, uneven), "--topology")
        self.assertGreater(out["topology"]["uv_spread"], 5)
        pent = [(0, 0, 0), (1, 0, 0), (1.5, 0.8, 0), (0.5, 1.4, 0), (-0.5, 0.8, 0)]
        # a double-sided copy: its own vertices on the same spots, wound the other way (the importer drops exact repeats)
        code, out = run("inspect", self.write_obj("ngon.obj", pent + pent, [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5)]), "--topology")
        self.assertEqual((out["topology"]["ngons"], out["topology"]["duplicate_faces"]), (2, 1))

    def test_inspect(self):
        code, out = run("inspect", self.glb)
        self.assertEqual(code, 0, out)
        self.assertEqual(out["tris"], 24)
        self.assertEqual(out["objects"], 2)
        self.assertTrue(out["watertight"])
        self.assertEqual([round(x, 3) for x in out["dims"]], [3, 3, 2])  # back in Blender's Z-up frame

    def test_union_makes_one_solid(self):
        dst = os.path.join(self.tmp, "u.stl")
        code, out = run("union", self.stl, dst)
        self.assertEqual(code, 0, out)
        self.assertTrue(out["watertight"])
        self.assertEqual(out["parts_in"], 2)
        code, info = run("inspect", dst)
        self.assertEqual(info["parts"], 1)

    def test_topology_counts_shared_uv_area(self):
        quads = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (3, 0, 0), (4, 0, 0), (4, 1, 0), (3, 1, 0)]
        faces = [(0, 1, 2, 3), (4, 5, 6, 7)]
        half = [(0, 0), (0.5, 0), (0.5, 0.5), (0, 0.5)]
        shift = lambda du: [(u + du, v) for u, v in half]
        for name, second, want in (("apart", shift(0.5), 0.0), ("stacked", half, 1.0), ("partly", shift(0.25), 0.333)):
            code, out = run("inspect", self.write_obj(name + ".obj", quads, faces, half + second), "--topology")
            t = out["topology"]
            self.assertAlmostEqual(t["uv_overlap"], want, places=2, msg=name)
            self.assertAlmostEqual(t["uv_use"], {"apart": 0.5, "stacked": 0.25, "partly": 0.375}[name], places=2, msg=name)
            self.assertNotIn("uv2_overlap", t)
        code, out = run("inspect", self.write_obj("tiled.obj", quads, faces, half + shift(3)), "--topology")
        self.assertEqual(out["topology"]["uv_outside"], 0.5)
        self.assertNotIn("uv_overlap", out["topology"])  # repeats are meant to lie on each other
        code, out = run("inspect", self.write_obj("none.obj", quads, faces), "--topology")
        self.assertFalse([k for k in out["topology"] if k.startswith("uv")])

    def test_topology_judges_the_second_uv_set_by_itself(self):
        src, make = os.path.join(self.tmp, "two_uv.glb"), os.path.join(self.tmp, "two_uv.py")
        with open(make, "w") as f:
            f.write("import bpy, sys\n"
                    "bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_cube_add(); me = bpy.context.object.data\n"
                    "new = me.uv_layers.new(name='light')\n"
                    "for i, loop in enumerate(new.data): loop.uv = ((0, 0), (1, 0), (1, 1), (0, 1))[i % 4]\n"
                    "me.uv_layers.active_index = 0\n"
                    "bpy.ops.export_scene.gltf(filepath=sys.argv[-1], export_format='GLB')\n")
        code, out = run("bpy", make, "--", src)
        self.assertEqual(code, 0, out)
        code, out = run("inspect", src, "--topology")
        self.assertEqual((out["topology"]["uv_overlap"], out["topology"]["uv2_overlap"]), (0.0, 1.0))

    def test_topology_total_takes_the_worst_overlap_and_the_largest_objects_use(self):
        src, make = os.path.join(self.tmp, "pair.blend"), os.path.join(self.tmp, "pair.py")
        with open(make, "w") as f:
            f.write("import bpy, sys\n"
                    "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
                    "def plane(x, size, span, twice):\n"
                    "    me = bpy.data.meshes.new('p'); n = 2 if twice else 1\n"
                    "    me.from_pydata([(x + a * size, b * size, k * 0.1) for k in range(n) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))], [],\n"
                    "                   [[4 * k + i for i in range(4)] for k in range(n)])\n"
                    "    for i, loop in enumerate(me.uv_layers.new().data): loop.uv = [c * span for c in ((0, 0), (1, 0), (1, 1), (0, 1))[i % 4]]\n"
                    "    bpy.context.scene.collection.objects.link(bpy.data.objects.new('p', me))\n"
                    "plane(0, 1, 1.0, False); plane(3, 0.5, 0.5, True); plane(6, 0.01, 0.9, True)\n"
                    "bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])\n")
        code, out = run("bpy", make, "--", src)
        self.assertEqual(code, 0, out)
        t = run("inspect", src, "--topology")[1]["topology"]
        self.assertEqual(t["uv_overlap"], 1.0)
        self.assertGreater(t["uv_use"], 0.99)

    FBX_SCENE = """import bpy, sys, json
from mathutils import Vector
out, kind = sys.argv[-2:]
bpy.ops.wm.read_factory_settings(use_empty=True)
up = None
for i, name in enumerate(("Body", "Arm", "Tip", "End")):
    me = bpy.data.meshes.new(name); me.from_pydata([(0, 0, 0), (1, 0, 0), (0, .3, 0), (0, 0, 2)], [], [(0, 2, 1), (0, 1, 3), (1, 2, 3), (0, 3, 2)])
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    o.parent, o.location, o.rotation_euler = up, (.5, .2 * i, .8), (.2 * i, 0, .5); up = o
if kind in ("boned", "rig"):
    rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig")); bpy.context.collection.objects.link(rig); rig.location = (1, 2, .3)
    bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode="EDIT")
    b = rig.data.edit_bones.new("Hand"); b.head, b.tail = (0, .2, .5), (.3, .2, 1.5); bpy.ops.object.mode_set(mode="OBJECT")
    o = bpy.data.objects["Arm"]; o.parent, o.parent_type, o.parent_bone = rig, "BONE", "Hand"
    if kind == "rig":
        for f, x in ((5, 0), (25, 1)): rig.pose.bones["Hand"].location.x = x; rig.pose.bones["Hand"].keyframe_insert("location", frame=f)
if kind == "camera":
    cam = bpy.data.objects.new("Eye", bpy.data.cameras.new("Eye")); bpy.context.collection.objects.link(cam); bpy.data.objects["Arm"].parent = cam
if kind not in ("still", "boned", "camera"):
    for name in ("Arm", "End") if kind not in ("one", "twice") else ("Arm",):
        o = bpy.data.objects[name]
        for f, z in ((5, 0), (25 if name == "Arm" else 30, 1)): o.location.z = z; o.keyframe_insert("location", frame=f)
    if kind == "twice":
        o.animation_data.action.copy().use_fake_user = True
    if kind == "spare":
        bpy.data.actions.new("Close").use_fake_user = True
bpy.context.view_layer.update()
bpy.context.scene.frame_set(25); bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=out)
"""
    FBX_READ = """import bpy, sys, json, os
from io_scene_fbx import parse_fbx
fbx, blend = sys.argv[-2:]
def corners(): return {o.name: [list(o.matrix_world @ v.co) for v in o.data.vertices] for o in bpy.data.objects if o.type == "MESH"}
bpy.ops.wm.open_mainfile(filepath=blend); bpy.context.scene.frame_set(5); want = corners()
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=fbx, anim_offset=0); bpy.context.scene.frame_set(1); got = corners()
far = max(sum((a - b) ** 2 for a, b in zip(v, w)) ** .5 for n in want for v, w in zip(want[n], got[n]))
root = parse_fbx.parse(fbx)[0]
objs = [e for e in root.elems if e.id == b"Objects"][0].elems
turned = [p.props[4:7] for m in objs if m.id == b"Model" and m.props[1].startswith(b"Body") for q in m.elems if q.id == b"Properties70" for p in q.elems if p.props[0] == b"Lcl Rotation"]
print("[pw] " + json.dumps({"far": far, "clips": sum(e.id == b"AnimationStack" for e in objs), "root": turned, "bones": sum(m.id == b"Model" and m.props[2] == b"LimbNode" for m in objs)}))
"""

    def fbx_trip(self, kind, *flags):
        here = [os.path.join(self.tmp, "fbx_%s%s" % (kind, e)) for e in ("_make.py", "_read.py", ".blend", ".fbx")]
        for path, text in zip(here, (self.FBX_SCENE, self.FBX_READ)):
            with open(path, "w") as f:
                f.write(text)
        self.assertEqual(run("bpy", here[0], "--", here[2], kind)[0], 0)
        code, out = run("convert", here[2], here[3], *flags)
        self.assertEqual(code, 0, out)
        code, seen = run("bpy", here[1], "--", here[3], here[2])
        self.assertEqual(code, 0, seen)
        line = [x for x in json.dumps(seen).split("[pw] ") if x.startswith('{\\"far')][0]
        return json.loads(line[:line.index("}") + 1].replace('\\"', '"')), " ".join(out["notes"])

    def test_fbx_with_baked_axes_keeps_a_child_of_a_child_in_place(self):
        for kind in ("still", "boned", "moving"):
            got, _ = self.fbx_trip(kind, "--fbx-bake-axes")
            self.assertLess(got["far"], 0.001, kind)
        self.assertTrue(all(abs(abs(a) - 90) > 1 for r in got["root"] for a in r), got["root"])

    def test_fbx_names_parts_below_a_camera(self):
        _, notes = self.fbx_trip("camera", "--fbx-bake-axes")
        self.assertTrue(notes.endswith("beside it: Arm"), notes)

    def test_fbx_of_several_moving_parts_is_one_clip(self):
        for kind, clips, said in (("moving", 1, True), ("one", 1, False), ("spare", None, False), ("rig", None, False)):
            got, notes = self.fbx_trip(kind)
            self.assertEqual("in one clip, frames 5 to 30" in notes, said, kind)
            if clips:
                self.assertEqual(got["clips"], clips, kind)
            else:
                self.assertGreater(got["clips"], 1)
        self.assertEqual(got["bones"], 1)  # no leaf bone

    def test_check_leaves_rigs_and_single_parts_alone(self):
        for kind, skipped in (("rig", "fbx_root_rotation"), ("twice", None)):
            self.fbx_trip(kind)
            got = {r["rule"]: r["status"] for r in run("check", os.path.join(self.tmp, "fbx_%s.fbx" % kind), "--target", "game-unity")[1]["results"]}
            self.assertNotIn(skipped, got)
            if kind == "twice":
                self.assertEqual((got["fbx_clips"], got["fbx_root_rotation"]), ("pass", "warn"))

    def test_check_names_what_unity_will_do_to_an_fbx(self):
        make, src = os.path.join(self.tmp, "raw_fbx.py"), os.path.join(self.tmp, "raw.fbx")
        with open(make, "w") as f:  # as Blender's dialog leaves it: no Apply Transform, All Local, every action a clip
            f.write(self.FBX_SCENE.replace('("Arm", "End") if', '("Body", "End") if').replace(
                "bpy.ops.wm.save_as_mainfile(filepath=out)", "bpy.ops.export_scene.fbx(filepath=out)"))
        self.assertEqual(run("bpy", make, "--", src, "moving")[0], 0)
        rules = {r["rule"]: r["status"] for r in run("check", src, "--target", "game-unity")[1]["results"] if r["rule"].startswith("fbx")}
        self.assertEqual(rules, dict.fromkeys(("fbx_root_rotation", "fbx_clips", "fbx_root_scale", "fbx_moving_top"), "warn"))
        _, notes = self.fbx_trip("moving", "--fbx-bake-axes")
        code, out = run("check", os.path.join(self.tmp, "fbx_moving.fbx"), "--target", "game-unity")
        self.assertEqual({r["status"] for r in out["results"] if r["rule"].startswith("fbx")}, {"pass"}, out)
        self.assertEqual((out.get("fbx") or run("inspect", src)[1]["fbx"])["bones"], 0)

    def test_fbx_facts_of_a_z_up_file_and_of_a_single_key(self):
        make = os.path.join(self.tmp, "zup_fbx.py")
        with open(make, "w") as f:
            f.write("""import bpy, sys
d = sys.argv[-1]
for name, keys, kw in (("zup", (), dict(axis_up="Z", axis_forward="Y")), ("lying", (), dict(axis_up="Z", axis_forward="Y")), ("one", (1,), dict(bake_space_transform=True)), ("plain", (), {}), ("level", (1, 20), dict(bake_space_transform=True)), ("pair", (1, 20), dict(bake_space_transform=True))):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.mesh.primitive_cube_add(); o = bpy.context.object
    if name == "lying": o.rotation_euler.x = 1.5708
    for k in keys: o.keyframe_insert("location", frame=k)
    if name == "pair": bpy.ops.mesh.primitive_cube_add(location=(3, 0, 0))
    bpy.context.scene.frame_end = 20
    bpy.ops.export_scene.fbx(filepath=d + "/" + name + ".fbx", bake_anim_simplify_factor=0, **kw)
""")
        self.assertEqual(run("bpy", make, "--", self.tmp)[0], 0)
        with open(os.path.join(self.tmp, "plain.fbx"), "rb") as f:  # as 3ds Max writes it: the turn is a pre-rotation
            raw, own = f.read(), b"S\x0c\0\0\0Lcl Rotation"
        self.assertEqual(raw.count(own + own), 2)  # the template's and the cube's
        with open(os.path.join(self.tmp, "pre.fbx"), "wb") as f:
            f.write(raw.replace(own + own, b"S\x0b\0\0\0PreRotationS\x0d\0\0\0XLcl Rotation"))
        pre = run("inspect", os.path.join(self.tmp, "pre.fbx"))[1]["fbx"]
        self.assertEqual((pre["turned"], pre["top"][0]["rotation"]), (["Cube"], [0, 0, 0]))
        seen = {n: run("inspect", os.path.join(self.tmp, n + ".fbx"))[1]["fbx"] for n in ("zup", "lying", "one", "level", "pair")}
        self.assertEqual({n: bool(s["turned"]) for n, s in seen.items()}, {"zup": True, "lying": False, "one": False, "level": False, "pair": False})
        self.assertEqual({n: s["top_moves"] for n, s in seen.items()}, {"zup": False, "lying": False, "one": False, "level": True, "pair": False})

    def soup(self, name, n):
        """n triangles that touch nowhere: every one an island of its own."""
        verts, faces = [], []
        for i in range(n):
            x, y, z = (i * 0.618034) % 1 * 9, (i * 0.414214) % 1 * 9, (i * 0.732051) % 1 * 9
            verts += [(x, y, z), (x + 0.06, y + 0.01, z), (x, y + 0.05, z + 0.03)]
            faces.append((3 * i, 3 * i + 1, 3 * i + 2))
        return self.write_obj(name, verts, faces)

    def test_convert_uv_uses_the_map_however_many_islands(self):
        for n, least, word in ((1000, 0.25, "4.0 texels"), (60000, 0.1, "very many small islands")):
            dst = os.path.join(self.tmp, "soup%d.glb" % n)
            code, out = run("convert", self.soup("soup%d.obj" % n, n), dst, "--uv")
            self.assertEqual(code, 0, out)
            self.assertIn(word, json.dumps(out))
            t = run("inspect", dst, "--topology")[1]["topology"]
            self.assertGreater(t["uv_use"], least, n)
            self.assertNotIn("uv_outside", t)
            self.assertLess(t["uv_overlap"], 0.01)

    def test_convert_uv_on_coordinates_in_the_millions_strips_and_lines(self):
        box = lambda s: ([(x * s, y * s, z * s) for x in (0, 1) for y in (0, 1) for z in (0, 1)],
                         [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        strip = ([(0, 0, 0), (9, 0, 0), (9, 0.02, 0), (0, 0.02, 0)], [(0, 1, 2, 3)])
        line = ([(0, 0, 0), (1, 0, 0), (2, 0, 0)], [(0, 1, 2)])
        for name, (verts, faces), least, word in (("far", box(1e6), 0.4, "another gap"), ("strip", strip, 0.001, "4.0 texels"),
                                                  ("line", line, None, "no surface")):
            dst = os.path.join(self.tmp, name + "_uv.glb")
            code, out = run("convert", self.write_obj(name + "_uv.obj", verts, faces), dst, "--uv")
            self.assertEqual(code, 0, out)
            self.assertIn(word, json.dumps(out), name)
            self.assertNotIn("very many", json.dumps(out), name)
            t = run("inspect", dst, "--topology")[1]["topology"]
            self.assertNotIn("uv_outside", t, name)
            if least:
                self.assertGreater(t["uv_use"], least, name)

    def test_convert_scale_uv_and_check(self):
        dst = os.path.join(self.tmp, "c.glb")
        code, out = run("convert", self.glb, dst, "--size-m", "1.5", "--join", "--ground", "--uv")
        self.assertEqual(code, 0, out)
        self.assertAlmostEqual(max(out["dims"]), 1.5, places=3)
        code, chk = run("check", dst, "--target", "game-roblox", "--real-size-m", "1.5")
        self.assertEqual(chk["status"], "warn", chk)  # two materials: Roblox takes one per mesh
        self.assertEqual([r["rule"] for r in chk["results"] if r["status"] != "pass"], ["max_materials"])
        code, info = run("inspect", dst)
        self.assertTrue(info["watertight"], info)  # re-exported glTF splits vertices; topology welds them

    def test_convert_level_stands_a_leaning_model_up(self):
        # a 1 x 1 x 2 block leaning 20 degrees about X (an image-to-3D model in a raised camera's frame)
        box = pw.Mesh("leaning", (0.5, 0.5, 0.5))
        v, box.f = pw.prism([(0, 0), (1, 0), (1, 1), (0, 1)], 0, 2)
        c, s = math.cos(math.radians(20)), math.sin(math.radians(20))
        box.v = [(x, y * c - z * s, y * s + z * c) for x, y, z in v]
        src = os.path.join(self.tmp, "leaning.glb")
        pw.write_glb(src, [box])
        code, out = run("convert", src, os.path.join(self.tmp, "level.glb"), "--level", "--ground")
        self.assertEqual(code, 0, out)
        self.assertAlmostEqual(out["level"]["tilt_deg"], 20, delta=0.1)
        self.assertEqual(sorted(round(d, 3) for d in out["dims"]), [1, 1, 2])
        code, out = run("convert", src, os.path.join(self.tmp, "given.glb"), "--tilt-deg", "-20")
        self.assertEqual(sorted(round(d, 3) for d in out["dims"]), [1, 1, 2], out)

    def test_printable(self):
        dst = os.path.join(self.tmp, "p.stl")
        code, out = run("printable", self.glb, dst, "--size-mm", "40")
        self.assertEqual(code, 0, out)
        self.assertTrue(out["watertight"])
        self.assertAlmostEqual(max(out["dims_mm"]), 40, delta=0.8)
        self.assertFalse(any(s.startswith("hollow shell") for s in out["steps"]), out["steps"])  # solids are not filled

    def test_printable_keeps_the_height_asked_for(self):
        src = os.path.join(self.tmp, "post.stl")
        m = pw.Mesh("post", (0.5, 0.5, 0.5))
        m.v, m.f = pw.prism([(0, 0), (10, 0), (10, 10), (0, 10)], 0, 28)
        pw.write_stl(src, [m])
        code, out = run("printable", src, os.path.join(self.tmp, "post_out.stl"), "--size-mm", "28", "--size-axis", "height", "--base-cut-mm", "2", "--voxel-mm", "0.4")
        self.assertEqual(code, 0, out)
        self.assertAlmostEqual(out["dims_mm"][2], 28, delta=0.25)  # 26 before 1.3.1: the flat base came off the height

    def test_check_measures_wall_thickness(self):
        # a 20 mm block passes the 0.9 mm FDM wall rule; a 0.5 mm fin standing on it is found and located
        block, fin = pw.Mesh("block", (0.5, 0.5, 0.5)), pw.Mesh("fin", (0.5, 0.5, 0.5))
        block.v, block.f = pw.prism([(0, 0), (20, 0), (20, 20), (0, 20)], 0, 20)
        fin.v, fin.f = pw.prism([(30, 0), (50, 0), (50, 0.5), (30, 0.5)], 0, 20)
        solid, both = os.path.join(self.tmp, "block.stl"), os.path.join(self.tmp, "fin.stl")
        pw.write_stl(solid, [block])
        pw.write_stl(both, [block, fin])
        code, chk = run("check", solid, "--target", "print-fdm", "--thickness-samples", "3000")
        rule = next(r for r in chk["results"] if r["rule"] == "min_feature")
        self.assertEqual(rule["status"], "pass", chk)
        self.assertEqual(chk["inspect"]["thickness"]["thin_fraction"], 0)
        code, chk = run("check", both, "--target", "print-fdm", "--thickness-samples", "3000")
        th = chk["inspect"]["thickness"]
        rule = next(r for r in chk["results"] if r["rule"] == "min_feature")
        self.assertEqual(rule["status"], "warn", chk)
        self.assertAlmostEqual(th["thinnest"], 0.5, delta=0.01)
        # the fin's two big faces are 800 of the 3,240 mm2 of fin and block: about 25% of the surface
        self.assertGreater(th["thin_fraction"], 0.2)
        self.assertLess(th["thin_fraction"], 0.36)
        self.assertGreaterEqual(th["thin_spots"][0]["at"][0], 29.9)
        code, chk = run("check", both, "--target", "print-fdm", "--no-thickness")
        rule = next(r for r in chk["results"] if r["rule"] == "min_feature")
        self.assertEqual(rule["status"], "unchecked")

    def test_printable_fills_a_hollow_shell(self):
        # a box of 0.3 mm walls with air inside, open to the outside through a 0.6 mm slot in the lid (how
        # image-to-3D shells arrive: a fully closed cavity was already dropped as a separate part) comes out
        # solid; --hollow keeps the air
        w, slabs = 0.3, []
        for ring, z0, z1 in [([(0, 0), (20, 0), (20, 20), (0, 20)], 0, w),
                             ([(0, 0), (9.7, 0), (9.7, 20), (0, 20)], 20 - w, 20),
                             ([(10.3, 0), (20, 0), (20, 20), (10.3, 20)], 20 - w, 20),
                             ([(0, 0), (w, 0), (w, 20), (0, 20)], 0, 20), ([(20 - w, 0), (20, 0), (20, 20), (20 - w, 20)], 0, 20),
                             ([(0, 0), (20, 0), (20, w), (0, w)], 0, 20), ([(0, 20 - w), (20, 20 - w), (20, 20), (0, 20)], 0, 20)]:
            m = pw.Mesh("slab%d" % len(slabs), (0.5, 0.5, 0.5))
            m.v, m.f = pw.prism(ring, z0, z1)
            slabs.append(m)
        src = os.path.join(self.tmp, "shell.stl")
        pw.write_stl(src, slabs)
        args = ["--size-mm", "20", "--base-cut-mm", "0", "--no-planar", "--voxel-mm", "0.1"]
        code, out = run("printable", src, os.path.join(self.tmp, "solid.stl"), *args)
        self.assertEqual(code, 0, out)
        self.assertTrue(any(s.startswith("hollow shell: filled") for s in out["steps"]), out["steps"])
        self.assertGreater(out["volume_cm3"], 7.5)  # 20 mm cube: 8 cm3
        code, out = run("printable", src, os.path.join(self.tmp, "kept.stl"), *(args + ["--hollow"]))
        self.assertLess(out["volume_cm3"], 2.0)

    def test_printable_flat_open_surface(self):
        # an open flat sheet sits at z=0; the inward wall pushes it below zero, and the base clamp must not crush it
        m = pw.Mesh("sheet", (0.5, 0.5, 0.5))
        m.v = [(0, 0, 0), (4, 0, 0), (4, 4, 0), (0, 4, 0)]
        m.f = [(0, 1, 2), (0, 2, 3)]
        src = os.path.join(self.tmp, "sheet.glb")
        pw.write_glb(src, [m])
        code, out = run("printable", src, os.path.join(self.tmp, "sheet.stl"), "--size-mm", "40", "--wall-mm", "1.5")
        self.assertEqual(code, 0, out)
        self.assertTrue(out["watertight"], out)
        self.assertGreater(out["dims_mm"][2], 0.5)
        self.assertFalse(any(s.startswith("hollow shell") for s in out["steps"]), out["steps"])  # a slab is not a shell

    def test_render_sheet(self):
        d = os.path.join(self.tmp, "r")
        code, out = run("render", self.glb, "--out", d, "--views", "front,top,iso", "--size", "128")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(out["sheet"]["path"]))
        self.assertEqual(len(out["shots"]), 3)

    def test_render_auto_views_beat_the_fixed_six(self):
        code, out = run("render", self.glb, "--out", os.path.join(self.tmp, "ra"), "--views", "auto:3", "--size", "64", "--no-sheet")
        self.assertEqual(code, 0, out)
        self.assertEqual([s["view"] for s in out["shots"]][0], "front")
        self.assertEqual(len(out["shots"]), 3)
        self.assertGreater(out["coverage"]["percent"], out["coverage"]["fixed"]["iso"])

    def test_render_auto_edges(self):
        code, out = run("render", self.glb, "--out", os.path.join(self.tmp, "r0"), "--views", "auto:0", "--size", "32")
        self.assertNotEqual(code, 0)
        self.assertIn("1 to 16", out.get("error", ""))
        plane = pw.Mesh("plane", (1, 1, 1))
        plane.v, plane.f = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], [(0, 2, 1), (0, 3, 2)]  # faces down
        stl = os.path.join(self.tmp, "plane.stl")
        pw.write_stl(stl, [plane])
        code, out = run("render", stl, "--out", os.path.join(self.tmp, "rp"), "--views", "auto:6", "--size", "32", "--no-sheet")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["coverage"]["fixed_each"]["top"], 100.0)  # two-sided, like the render
        self.assertEqual(out["coverage"]["count"], len(out["shots"]))
        self.assertLess(len(out["shots"]), 6)  # stops once nothing new is seen

    def test_crowd_preview_passes_and_pose(self):
        d = os.path.join(self.tmp, "crowd")
        code, out = run("crowd", "--out", d, "--size", "320x192", "--frames", "17", "--ranks", "2", "--cols", "4",
                        "--action", "clash", "--preview", "--pose-min-px", "10")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["figures"], {"a": 8, "b": 8})
        self.assertEqual(out["frames_rendered"], 3)
        for name in ("depth", "mask", "clay"):
            self.assertEqual(len(os.listdir(os.path.join(d, name))), 3, name)
        self.assertLess(out["near_m"], out["far_m"])
        try:
            from PIL import Image
        except ImportError:
            Image = None
        if Image:  # Workbench AA is off for masks: only the two side colours and the black ground
            im = Image.open(os.path.join(d, "mask", sorted(os.listdir(os.path.join(d, "mask")))[1])).convert("RGB")
            stray = sum(n for n, c in im.getcolors(1 << 16) if c not in ((255, 0, 0), (0, 0, 255), (0, 0, 0)))
            self.assertEqual(stray, 0)
        if "skipped" not in out["pose"]:
            self.assertGreater(out["pose"]["skeletons"], 0)
        with open(os.path.join(d, "camera.json")) as f:
            self.assertEqual(len(json.load(f)["matrix_world_rows"]), 17)

    def test_crowd_feet_stay_where_they_are_put_down(self):
        script = os.path.join(self.tmp, "gait.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write("""
import json, sys
sys.path.insert(0, sys.argv[sys.argv.index("--") + 1])
import pw_bpy
def walk(action, secs=4.0, hz=240, **kw):
    fig = dict(side="a", action=action, kit=set(), stop=None, pos=(0, 0, 0), yaw=0.0, phase=1.0, speed=1.0, scale=1.0, delay=0.0)
    fig.update(kw)
    j = [pw_bpy.crowd_pose(fig, i / hz)[1] for i in range(int(secs * hz))]
    rest, slide, pop = 0.06 * fig["scale"], 0.0, 0.0
    for a, b in zip(j, j[1:]):
        slide += sum((a[k].xy - b[k].xy).length for k in (10, 13) if max(a[k].z, b[k].z) < rest + 0.005)
        pop = max(pop, max((a[k] - b[k]).length * hz for k in range(18)))
    return dict(travel=(j[-1][8] - j[0][8]).length, slide=slide, pop=pop, low=min(min(q[10].z, q[13].z) for q in j) - rest)
print("GAIT", json.dumps({"march": walk("march"), "advance": walk("advance"), "charge": walk("charge", speed=1.1), "small": walk("march", scale=0.65),
                          "tall": walk("charge", scale=1.06), "halt": walk("clash", stop=4.0, kit={"spear"}), "wait": walk("charge", secs=0.35, delay=0.4), "hold": walk("hold")}))
far = max((x * x + (hip - z) ** 2) ** 0.5 for n in range(100) for c in range(50) for hip, feet in [pw_bpy.crowd_gait(n * 0.05, c / 50)] for x, z in feet.values())
struck = [pw_bpy.crowd_pose(dict(side="a", action="charge", kit=set(), stop=None, pos=(0, 0, 0), yaw=0.0, phase=q / 5, speed=1.0, scale=1.0, delay=0.0, hit=1.0), 1.22)[1] for q in range(32)]
print("REACH", far, max(min(j[10].z, j[13].z) for j in struck))
""")
        r = pw.run_blender_script(script, [os.path.dirname(pw.BPY_SCRIPT)])
        line = next((x for x in (r.get("stdout") or "").splitlines() if x.startswith("GAIT")), None)
        self.assertTrue(line, r)
        got = json.loads(line[5:])
        far, struck = map(float, next(x for x in r["stdout"].splitlines() if x.startswith("REACH")).split()[1:])
        self.assertLess(far, 0.9191)  # no stride asks for more than two legs of 0.46 m
        self.assertLess(struck, 0.062)  # struck in mid-air: down on a foot before the fall begins
        for name in ("march", "advance", "charge", "small", "tall"):  # sine legs slid as far as the figure travelled
            self.assertGreater(got[name]["travel"], 5, name)
            self.assertLess(got[name]["slide"], 0.05 * got[name]["travel"], name)
        self.assertLess(got["halt"]["pop"], 20)  # coming to a stand is a movement, not a jump
        for name, g in got.items():
            self.assertGreater(g["low"], -0.002, name)  # nobody walks through the ground
        for name in ("wait", "hold"):
            self.assertLess(got[name]["slide"], 1e-6, name)
            self.assertLess(got[name]["low"], 0.002, name)  # and who waits stands on it

    def test_crowd_side_b_loose_bare_and_shorter(self):
        # a horde (side B) with no kit, no ranks and smaller bodies against a kitted line (side A)
        args = ["--size", "320x192", "--frames", "17", "--ranks", "2", "--cols", "4", "--action", "clash",
                "--action-b", "charge", "--passes", "mask", "--preview", "--seed", "3"]
        code, base = run("crowd", "--out", os.path.join(self.tmp, "b_plain"), *args)
        self.assertEqual(code, 0, base)
        d = os.path.join(self.tmp, "b_loose")
        code, out = run("crowd", "--out", d, *args, "--jitter-b", "1.6", "--scale-b", "0.7", "--stagger-b", "0.9",
                        "--kit-b", "")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["figures"], {"a": 8, "b": 8})

        def blue_rows(folder):  # how many image rows side B's mask covers on the first frame
            with open(os.path.join(folder, "mask", "0001.png"), "rb") as f:
                w, h, ch, px = pw.png_decode(f.read())[:4]
            rows = set()
            for y in range(h):
                for x in range(w):
                    i = (y * w + x) * ch
                    if px[i + 2] > 128 and px[i] < 64:
                        rows.add(y)
                        break
            return rows

        plain, loose = blue_rows(os.path.join(self.tmp, "b_plain")), blue_rows(d)
        self.assertTrue(plain and loose)
        self.assertLess(min(plain), min(loose))  # shorter bodies and no spear tips: side B's top sits lower

    def test_crowd_stab_keeps_the_start_and_changes_the_end(self):
        args = ["--size", "320x192", "--frames", "73", "--fps", "24", "--ranks", "2", "--cols", "4", "--action", "clash",
                "--action-b", "charge", "--gap", "6", "--passes", "mask", "--preview", "--seed", "3"]
        plain, stab = os.path.join(self.tmp, "s_plain"), os.path.join(self.tmp, "s_stab")
        self.assertEqual(run("crowd", "--out", plain, *args)[0], 0)
        self.assertEqual(run("crowd", "--out", stab, *args, "--stab", "2.4")[0], 0)

        def frame(folder, name):
            with open(os.path.join(folder, "mask", name), "rb") as f:
                return pw.png_decode(f.read())[3]  # pixels only: the file embeds its render time
        names = sorted(os.listdir(os.path.join(plain, "mask")))
        self.assertEqual(frame(plain, names[0]), frame(stab, names[0]))  # same layout on frame 1
        self.assertNotEqual(frame(plain, names[-1]), frame(stab, names[-1]))  # figures fell and spears moved

    def test_crowd_spears_down_levels_spears_from_frame_one(self):
        args = ["--size", "320x192", "--frames", "9", "--ranks", "2", "--cols", "4", "--action", "clash",
                "--kit", "spear", "--gap", "20", "--passes", "mask", "--preview", "--seed", "3"]
        up, down = os.path.join(self.tmp, "sd_up"), os.path.join(self.tmp, "sd_down")
        self.assertEqual(run("crowd", "--out", up, *args)[0], 0)
        self.assertEqual(run("crowd", "--out", down, *args, "--spears-down")[0], 0)

        def frame(folder):
            name = sorted(os.listdir(os.path.join(folder, "mask")))[0]
            with open(os.path.join(folder, "mask", name), "rb") as f:
                return pw.png_decode(f.read())[3]
        self.assertNotEqual(frame(up), frame(down))  # raised spears on frame 1 without it, levelled with it

    def test_crowd_spear_radius_thickens_spears(self):
        args = ["--size", "320x192", "--frames", "9", "--ranks", "2", "--cols", "4", "--action", "clash",
                "--kit", "spear", "--gap", "20", "--passes", "mask", "--preview", "--seed", "3", "--spears-down"]
        thin, thick = os.path.join(self.tmp, "sr_thin"), os.path.join(self.tmp, "sr_thick")
        self.assertEqual(run("crowd", "--out", thin, *args)[0], 0)
        self.assertEqual(run("crowd", "--out", thick, *args, "--spear-radius", "0.06")[0], 0)

        def lit(folder):
            name = sorted(os.listdir(os.path.join(folder, "mask")))[0]
            with open(os.path.join(folder, "mask", name), "rb") as f:
                return sum(1 for v in pw.png_decode(f.read())[3] if v)
        self.assertGreater(lit(thick), lit(thin))  # thicker shafts cover more pixels

    def test_crowd_mist_pass_beside_unchanged_depth(self):
        args = ["--size", "320x192", "--frames", "17", "--ranks", "2", "--cols", "4", "--preview"]
        code, plain = run("crowd", "--out", os.path.join(self.tmp, "nomist"), "--passes", "depth", *args)
        self.assertEqual(code, 0, plain)
        d = os.path.join(self.tmp, "mist")
        code, out = run("crowd", "--out", d, "--passes", "depth,mist", *args)
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(os.listdir(os.path.join(d, "mist"))), ["0001.png", "0009.png", "0017.png"])
        for n in ("0001.png", "0017.png"):  # the depth frames do not change when mist rides along
            with open(os.path.join(d, "depth", n), "rb") as f, open(os.path.join(self.tmp, "nomist", "depth", n), "rb") as g:
                self.assertEqual(pw.png_decode(f.read())[3], pw.png_decode(g.read())[3], n)
        with open(os.path.join(d, "mist", "0001.png"), "rb") as f:
            png = f.read()
        self.assertEqual(png[24], 16)  # IHDR bit depth
        self.assertEqual(png[25], 0)  # grey
        try:
            from PIL import Image
            im = Image.open(os.path.join(d, "mist", "0001.png"))
            w, h = im.size
            row = lambda y: sum(im.getpixel((x, y)) for x in range(w)) / w
            self.assertGreater(row(h - 1), row(0) + 20000)  # near ground white, far sky black
        except ImportError:
            pass
        code, only = run("crowd", "--out", os.path.join(self.tmp, "mistonly"), "--passes", "mist", *args)
        self.assertEqual(code, 0, only)
        self.assertFalse(os.path.isdir(os.path.join(self.tmp, "mistonly", "depth")))
        # the hint names only the passes this run wrote (0.4.0 always said depth.mp4 and pose.mp4)
        self.assertIn("mist.mp4", only["next"])
        self.assertNotIn("depth.mp4", only["next"])
        self.assertNotIn("pose.mp4", plain["next"])
        self.assertIn("depth.mp4 or mist.mp4", out["next"])
        self.assertEqual(len(os.listdir(os.path.join(self.tmp, "mistonly", "mist"))), 3)

    def test_crowd_from_behind_hides_faces(self):
        d = os.path.join(self.tmp, "behind")
        code, out = run("crowd", "--out", d, "--size", "320x192", "--frames", "17", "--ranks", "2", "--cols", "4",
                        "--action", "march", "--sides", "1", "--view", "behind", "--preview", "--pose-min-px", "10",
                        "--passes", "pose")
        self.assertEqual(code, 0, out)
        with open(os.path.join(d, "joints.json")) as f:
            people = [p for fr in json.load(f)["frames"] for _, p in fr["people"]]
        self.assertTrue(people)
        self.assertTrue(all(p[0] == [-1, -1] for p in people), "a nose drawn on a figure marching away")

    def test_crowd_scatter_adds_reserves_behind_the_far_side(self):
        def blue(d):
            with open(os.path.join(d, "mask", "0001.png"), "rb") as f:
                w, h, ch, px = pw.png_decode(f.read())
            return sum(1 for i in range(0, len(px), ch) if px[i + 2] > 200 and px[i] < 50)
        args = ["--size", "320x192", "--frames", "17", "--ranks", "2", "--cols", "6", "--view", "behind",
                "--preview", "--passes", "mask"]
        code, plain = run("crowd", "--out", os.path.join(self.tmp, "plain"), *args)
        self.assertEqual(code, 0, plain)
        d = os.path.join(self.tmp, "scatter")
        code, out = run("crowd", "--out", d, "--scatter", "60", *args)
        self.assertEqual(code, 0, out)
        self.assertNotIn("a", out["scatter"])  # the camera stands in side A's rear
        self.assertIn("a", out["scatter_skipped"])
        self.assertTrue(10 <= out["scatter"]["b"] <= 60, out["scatter"])
        self.assertGreater(blue(d), blue(os.path.join(self.tmp, "plain")) * 1.2)

    def test_videos_through_blender_when_ffmpeg_is_missing(self):
        out = os.path.join(self.tmp, "enc")
        os.makedirs(os.path.join(out, "depth"))
        for i in range(5):
            with open(os.path.join(out, "depth", "%04d.png" % (i + 1)), "wb") as f:
                f.write(make_png(64, 48, [[40 * i, 40 * i, 40 * i] * 64] * 48))
        real = shutil.which
        pw.shutil.which = lambda n, *a, **k: None if n == "ffmpeg" else real(n, *a, **k)
        try:
            vids = pw.encode_passes(out, ["depth", "mask"], 16)
        finally:
            pw.shutil.which = real
        self.assertIn("blender", vids.get("encoder", ""), vids)
        self.assertTrue(os.path.getsize(os.path.join(out, "depth.mp4")) > 1000, vids)
        self.assertNotIn("mask", vids)  # no frames, no video
        self.assertFalse([n for n in os.listdir(out) if n.startswith("_pw_encode_")])

    def test_duel_example_preview_writes_every_pass(self):
        d = os.path.join(self.tmp, "duel")
        code, out = run("duel", EXAMPLE_DUEL, "--preview", "--out", d)
        self.assertEqual(code, 0, out)
        for name in ("clay", "canny", "depth", "depth_thick"):
            self.assertEqual(len(os.listdir(os.path.join(d, name))), 6, name)
        self.assertEqual(out["in_frame"]["B"], {"first": 1.0, "last": 1.0})
        with open(os.path.join(d, "joints.json")) as f:
            frames = json.load(f)["frames"]
        near = [fr["people"][-1][1] for fr in frames]  # the nearest skeleton draws last: A, back to the camera
        far = [fr["people"][0][1] for fr in frames]
        self.assertTrue(all(p[0] == [-1, -1] for p in near), "a nose drawn on a back")
        self.assertTrue(all(p[0] != [-1, -1] for p in far), "B faces the lens")
        if out.get("sheet"):
            self.assertTrue(os.path.isfile(out["sheet"]))

    def test_duel_camera_from_a_room_script(self):
        room = os.path.join(self.tmp, "room.py")
        with open(room, "w") as f:
            f.write("import bpy\nbpy.ops.mesh.primitive_plane_add(size=10)\n"
                    "cam = bpy.data.objects.new('ShotCam', bpy.data.cameras.new('ShotCam'))\n"
                    "bpy.context.scene.collection.objects.link(cam)\n"
                    "cam.location = (DUEL['origin'][0] - 4, DUEL['origin'][1], 1.5)\n"
                    "cam.rotation_euler = (1.5708, 0, -1.5708)\n")
        spec = duel_spec(origin=[5, 0], room={"script": "room.py"}, camera={"object": "ShotCam", "lens": 35},
                         size=[320, 192], frames=17, fps=16)
        path = os.path.join(self.tmp, "cam.json")
        with open(path, "w") as f:
            json.dump(spec, f)
        code, out = run("duel", path, "--preview")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["out"], os.path.join(self.tmp, "cam"))
        self.assertGreater(out["in_frame"]["A"]["first"], 0.5)
        with open(os.path.join(self.tmp, "cam", "camera.json")) as f:
            self.assertEqual(json.load(f)["lens_mm"], 35)

    def figure(self, name, colour=(0.2, 0.5, 0.5)):
        """A box 'figure': a 0.3 x 0.2 x 1.0 body with a 0.2 head block on top, face flat toward -Y."""
        body, head = pw.Mesh("body", colour), pw.Mesh("head", colour)
        body.v, body.f = pw.prism([(-0.15, -0.1), (0.15, -0.1), (0.15, 0.1), (-0.15, 0.1)], 0, 0.8)
        head.v, head.f = pw.prism([(-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1)], 0.8, 1.0)
        path = os.path.join(self.tmp, name + ".glb")
        pw.write_glb(path, [body, head])
        return path

    def test_turnaround_views_and_sheet(self):
        d = os.path.join(self.tmp, "turn")
        code, out = run("turnaround", self.figure("t"), "--out", d, "--views", "front,3q,back", "--size", "96x144",
                        "--samples", "2", "--height-m", "0.13")
        self.assertEqual(code, 0, out)
        self.assertEqual([s["view"] for s in out["shots"]], ["front", "3q", "back"])
        self.assertAlmostEqual(out["dims_m"][2], 0.13, places=3)
        self.assertTrue(os.path.isfile(out["sheet"]["path"]))
        code, out = run("turnaround", self.figure("t2"), "--out", d, "--views", "top")
        self.assertEqual(code, 1)
        self.assertIn("unknown view", out["error"])

    def test_mark_puts_the_marking_on_the_head_front(self):
        o = os.path.join(self.tmp, "marked.glb")
        code, out = run("mark", self.figure("m"), "--out", o, "--text", "2", "--colour", "0.8,0.1,0.2",
                        "--height-m", "0.13", "--recolour", "0.5,0.5,0.5")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(o))
        self.assertIn("skipped", out["texture"])  # no base colour texture on a plain box
        fw, fh = out["mark"]["face_m"]
        self.assertAlmostEqual(fw, 0.13 * 0.2, delta=0.004)  # the head block's front, not the body's
        self.assertLess(out["mark"]["letter_h_m"], fh)
        code, out = run("inspect", o)
        self.assertGreaterEqual(out["objects"], 2)  # the figure and the marking

    def test_lineup_keeps_teams_on_their_sides(self):
        lay = {"size": [192, 112], "lens": 35, "cam": [0, -0.6, 0.07], "aim": [0, 0, 0.065], "backdrop_m": 0.6,
               "figures": [{"name": "b1", "file": self.figure("b1", (0, 0, 0)), "at": [0.12, 0], "face": "-60", "team": "b"},
                           {"name": "a1", "file": self.figure("a1"), "at": [-0.12, 0], "face": "60", "team": "a"}]}
        lp = os.path.join(self.tmp, "layout.json")
        with open(lp, "w") as f:
            json.dump(lay, f)
        d = os.path.join(self.tmp, "lineup")
        code, out = run("lineup", "--layout", lp, "--out", d, "--preview")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["left_to_right"], ["a1", "b1"])
        self.assertTrue(os.path.isfile(os.path.join(d, "depth.png")))
        self.assertLess(out["near_m"], out["far_m"])

    def test_drop_interior_keeps_the_outer_shell_uvs_and_weights(self):
        src, dst = os.path.join(self.tmp, "nested.blend"), os.path.join(self.tmp, "solid.blend")
        make, look = os.path.join(self.tmp, "nested.py"), os.path.join(self.tmp, "look.py")
        with open(make, "w") as f:
            f.write("import bpy, bmesh, sys\n"
                    "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
                    "bm = bmesh.new()\n"
                    "bmesh.ops.create_cube(bm, size=2.0)\n"
                    "bmesh.ops.create_cube(bm, size=1.0)\n"
                    "me = bpy.data.meshes.new('m'); bm.to_mesh(me); me.uv_layers.new(name='UVMap')\n"
                    "o = bpy.data.objects.new('m', me); bpy.context.scene.collection.objects.link(o)\n"
                    "o.vertex_groups.new(name='spine').add(list(range(16)), 0.5, 'REPLACE')\n"
                    "bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])\n")
        with open(look, "w") as f:
            f.write("import bpy, sys\nbpy.ops.wm.open_mainfile(filepath=sys.argv[-1])\no = bpy.data.objects['m']\n"
                    "print('[pw] faces=%d uv=%d groups=%s w=%d' % (len(o.data.polygons), len(o.data.uv_layers), "
                    "[g.name for g in o.vertex_groups], sum(1 for v in o.data.vertices if v.groups)))\n")
        code, out = run("bpy", make, "--", src)
        self.assertEqual(code, 0, out)
        code, out = run("inspect", src, "--interior")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["interior_faces"], 6)
        code, out = run("convert", src, dst, "--drop-interior")
        self.assertEqual(code, 0, out)
        self.assertEqual(out["interior_removed"], 6)
        code, out = run("bpy", look, "--", dst)
        self.assertEqual(code, 0, out)
        self.assertIn("faces=6 uv=1 groups=['spine'] w=8", "\n".join(out["output"]))

    def seamed_sphere(self):
        """A UV-mapped sphere saved as glTF (the exporter splits vertices at UV seams, as generators' GLBs do)
        plus 20 loose single-triangle shards: the case where plain collapse tears the seams open."""
        src = os.path.join(self.tmp, "seamed.glb")
        if os.path.isfile(src):
            return src
        make = os.path.join(self.tmp, "seamed.py")
        with open(make, "w") as f:
            f.write("import bpy, bmesh, math, sys\n"
                    "bpy.ops.wm.read_factory_settings(use_empty=True)\n"
                    "bm = bmesh.new()\n"
                    "bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)\n"
                    "for i in range(20):\n"
                    "    a = i * 0.31; c = (1.6 * math.cos(a), 1.6 * math.sin(a), 0.05 * i - 0.5)\n"
                    "    vs = [bm.verts.new((c[0] + dx, c[1] + dy, c[2])) for dx, dy in ((0, 0), (0.01, 0), (0, 0.01))]\n"
                    "    bm.faces.new(vs)\n"
                    "me = bpy.data.meshes.new('s'); bm.to_mesh(me)\n"
                    "o = bpy.data.objects.new('s', me); bpy.context.scene.collection.objects.link(o)\n"
                    "bpy.context.view_layer.objects.active = o; o.select_set(True)\n"
                    "bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')\n"
                    "bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.02); bpy.ops.object.mode_set(mode='OBJECT')\n"
                    "bpy.ops.export_scene.gltf(filepath=sys.argv[-1], export_format='GLB')\n")
        code, out = run("bpy", make, "--", src)
        self.assertEqual(code, 0, out)
        return src

    def test_convert_clean_first_verify_keeps_seams_closed(self):
        src = self.seamed_sphere()
        code, plain = run("convert", src, os.path.join(self.tmp, "plain.glb"), "--max-tris", "400")
        self.assertEqual(code, 0, plain)
        before, after = plain["topology"]["before"], plain["topology"]["after"]
        self.assertEqual(before["components"], 21)
        self.assertGreater(after["boundary_edges"], before["boundary_edges"])  # collapse pulled the seams apart
        self.assertIn("--clean-first --verify", plain["warnings"][0])
        code, out = run("convert", src, os.path.join(self.tmp, "clean.glb"), "--max-tris", "400", "--clean-first", "--verify")
        self.assertEqual(code, 0, out)
        c = out["clean"]
        best = c["tries"][c["chosen"]]
        self.assertTrue(c["ok"], c)
        self.assertEqual(best["fails"], [])
        self.assertEqual(best["dust_faces_removed"], 20)
        self.assertEqual(best["boundary_edges"], 0)
        self.assertEqual(best["components"], 1)
        self.assertLessEqual(abs(out["tris"] - 400), 80)
        self.assertNotIn("warnings", out)

    def test_verify_failure_exits_1_and_lods_take_the_flags(self):
        src = self.seamed_sphere()
        dst = os.path.join(self.tmp, "strict.glb")
        code, out = run("convert", src, dst, "--max-tris", "400", "--verify", "--max-chamfer", "1e-9")
        self.assertEqual(code, 1, out)
        self.assertIn("verify failed", out["error"])
        self.assertEqual(len(out["clean"]["tries"]), 5)  # the whole weld ladder was tried
        self.assertTrue(os.path.isfile(dst))  # the best try is still written
        code, out = run("lods", src, "--out", os.path.join(self.tmp, "lods"), "--ratios", "1,0.2", "--clean-first", "--verify")
        self.assertEqual(code, 0, out)
        self.assertTrue(out["lods"][1]["clean"]["ok"], out["lods"][1])

    def test_bpy_runner_reports_tracebacks(self):
        s = os.path.join(self.tmp, "bad.py")
        with open(s, "w") as f:
            f.write("import bpy\nbpy.ops.import_scene.obj(filepath='x.obj')\n")  # removed in Blender 4
        code, out = run("bpy", s)
        self.assertEqual(code, 1)
        self.assertIn("traceback", out)


def diamond(yaw_deg, elev_deg, s, tiles=2, front=(48.0, 90.0), jitter=0.0, seed=1):
    """A ground diamond (front, left, right) projected from a known orthographic sprite camera."""
    import random
    rnd = random.Random(seed)
    y, e = math.radians(yaw_deg), math.radians(elev_deg)
    L = (-math.cos(y) * s * tiles, -math.sin(e) * math.sin(y) * s * tiles)
    R = (math.sin(y) * s * tiles, -math.sin(e) * math.cos(y) * s * tiles)
    j = lambda: rnd.uniform(-jitter, jitter)
    return {"front": {"x": front[0], "y": front[1]},
            "left": {"x": front[0] + L[0] + j(), "y": front[1] + L[1] + j()},
            "right": {"x": front[0] + R[0] + j(), "y": front[1] + R[1] + j()}}


class SpriteCamera(unittest.TestCase):
    def test_fit_recovers_a_known_camera(self):
        r = pw.fit_diamond(diamond(41.0, 31.0, 29.0), 2)
        self.assertAlmostEqual(r["yaw_deg"], 41.0, delta=0.05)
        self.assertAlmostEqual(r["elevation_deg"], 31.0, delta=0.05)
        self.assertAlmostEqual(r["px_per_tile"], 29.0, delta=0.05)
        self.assertLess(r["rms_px"], 0.05)

    def test_spritecam_takes_the_median_of_a_registry_and_drops_misfits(self):
        tmp = tempfile.mkdtemp(prefix="pwtest_sc_")
        try:
            blds = [{"buildingId": "b%d" % i, "size": {"x": 2, "y": 2},
                     "groundBase": diamond(42.0 + (i % 3 - 1), 33.0 + (i % 5 - 2) * 0.5, 30.0, jitter=1.0, seed=i)}
                    for i in range(9)]
            blds.append({"buildingId": "big", "size": {"x": 3, "y": 3}, "groundBase": diamond(10, 70, 50)})
            blds.append({"buildingId": "skewed", "size": {"x": 2, "y": 2},
                         "groundBase": {"front": {"x": 50, "y": 90}, "left": {"x": 0, "y": 89},
                                        "right": {"x": 60, "y": 20}}})
            reg = os.path.join(tmp, "reg.json")
            with open(reg, "w") as f:
                json.dump({"buildings": blds}, f)
            out = os.path.join(tmp, "camera.json")
            code, res = run("spritecam", reg, "--out", out, "--like", "b0")
            self.assertEqual(code, 0, res)
            self.assertIn("9 of 10", res["source"])
            self.assertAlmostEqual(res["yaw_deg"], 42.0, delta=1.0)
            self.assertAlmostEqual(res["elevation_deg"], 33.0, delta=1.0)
            self.assertAlmostEqual(res["px_per_tile"], 30.0, delta=1.0)
            cam = json.load(open(out))
            self.assertEqual(cam["projection"], "orthographic")
            self.assertEqual(cam["canvas_px"], [96, 96])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


SPRITE_SCENE = """
import bpy, bmesh, json, math, sys
from mathutils import Matrix
out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def box(name, lo, hi, parent=None, m=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=[b - a for a, b in zip(lo, hi)], verts=bm.verts)
    bmesh.ops.translate(bm, vec=[(a + b) / 2 for a, b in zip(lo, hi)], verts=bm.verts)
    if m is not None:
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    if parent: ob.parent = parent
    return ob
box("bldg_box", (2, 4, 0), (8, 9, 4))
piv = bpy.data.objects.new("pivot_wheel", None); piv.location = (5, 2, 1.6); sc.collection.objects.link(piv)
for k in range(6):
    box("wheel_arm_%d" % k, (0, -0.3, -0.1), (1.5, 0.3, 0.1), piv, Matrix.Rotation(2 * math.pi * k / 6, 4, "Y"))
sc["sprite_parts"] = json.dumps({"wheel": "wheel_", "building": "bldg_"})
sc["footprint_m"] = json.dumps([10, 10])
sc["rings"] = json.dumps({"wheel": {"centre": [5, 2, 1.6], "radius": 1.5, "axis": "Y", "arms": 6, "faces": [1.7, 2.3]}})
sc["loop"] = json.dumps([{"object": "pivot_wheel", "rotate_axis": "Y", "degrees": 60}])
bpy.ops.wm.save_as_mainfile(filepath=out)
"""


@unittest.skipUnless(pw.backend(), "Blender not found")
class SpriteWithBlender(unittest.TestCase):
    def test_sprite_renders_passes_frames_and_a_ground_base_the_camera_fit_recovers(self):
        tmp = tempfile.mkdtemp(prefix="pwtest_sp_")
        try:
            script = os.path.join(tmp, "scene.py")
            with open(script, "w") as f:
                f.write(SPRITE_SCENE)
            blend = os.path.join(tmp, "m.blend")
            r = pw.run_blender_script(script, [blend])
            self.assertTrue(os.path.isfile(blend), r.get("stderr", "")[-800:])
            cam = {"projection": "orthographic", "yaw_deg": 40.0, "elevation_deg": 32.0, "px_per_tile": 30.0,
                   "canvas_px": [96, 96], "render_scale": 2, "tile_m": 5.0, "footprint_tiles": [2, 2],
                   "footprint_centre_px": [48, 66], "sun_dir": [-0.75, -0.35, 0.85]}
            cpath = os.path.join(tmp, "camera.json")
            with open(cpath, "w") as f:
                json.dump(cam, f)
            out = os.path.join(tmp, "r")
            code, res = run("sprite", blend, "--camera", cpath, "--out", out, "--samples", "2",
                            "--passes", "beauty,id,depth,normal,pos", "--frames", "2", "--frame-passes", "id,pos")
            self.assertEqual(code, 0, res)
            self.assertEqual(res["passes"], {"beauty": 1, "id": 3, "depth": 1, "normal": 1, "pos": 3})
            for n in ("beauty.png", "id.png", "pos.tif", "frames/id_001.png", "frames/pos_001.tif", "sprite.json"):
                self.assertTrue(os.path.isfile(os.path.join(out, n)), n)
            with open(os.path.join(out, "pos.tif"), "rb") as f:
                self.assertIn(f.read(2), (b"II", b"MM"))
            meta = json.load(open(os.path.join(out, "sprite.json")))
            back = pw.fit_diamond(meta["groundBase"], 2)
            self.assertAlmostEqual(back["yaw_deg"], 40.0, delta=0.3)
            self.assertAlmostEqual(back["elevation_deg"], 32.0, delta=0.3)
            self.assertAlmostEqual(back["px_per_tile"], 30.0, delta=0.3)
            gb = meta["groundBase"]
            self.assertAlmostEqual((gb["left"]["x"] + gb["right"]["x"]) / 2, 48, delta=0.6)
            self.assertAlmostEqual((gb["left"]["y"] + gb["right"]["y"]) / 2, 66, delta=0.6)
            rim = meta["rings"]["wheel"]["rim_px"]
            self.assertEqual(len(rim), 72)
            xs = [p[0] for p in rim]
            self.assertGreater(max(xs) - min(xs), 10)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


DIRECTIONS_SCENE = """
import bpy, json, sys
out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
def box(name, at, size, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at)
    o = bpy.context.object; o.name = name; o.scale = size
    if parent: o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted()
box("body_box", (3, 5, .5), (1, 2, 1))
box("nose_box", (3, 3.75, .5), (.4, .5, .4))
piv = bpy.data.objects.new("lid", None); piv.location = (3, 5, 1); bpy.context.scene.collection.objects.link(piv)
bpy.context.view_layer.update()
box("flag_box", (3, 5.4, 1.2), (.2, .8, .4), piv)
sc = bpy.context.scene
sc["sprite_parts"] = json.dumps({"body": "body_", "nose": "nose_", "flag": "flag_"})
sc["loop"] = json.dumps([{"object": "lid", "rotate_axis": "Z", "degrees": 360}])
bpy.ops.wm.save_as_mainfile(filepath=out)
"""


@unittest.skipUnless(pw.backend(), "Blender not found")
class DirectionsWithBlender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="pwtest_di_")
        script = os.path.join(cls.tmp, "scene.py")
        with open(script, "w") as f:
            f.write(DIRECTIONS_SCENE)
        cls.blend = os.path.join(cls.tmp, "m.blend")
        r = pw.run_blender_script(script, [cls.blend])
        if not os.path.isfile(cls.blend):
            raise RuntimeError(r.get("stderr", "")[-800:])

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def image(self, out, name):
        try:
            import numpy as np
            from PIL import Image
        except ImportError:
            self.skipTest("needs numpy and Pillow to read the pixels")
        return np.asarray(Image.open(os.path.join(out, name)).convert("RGBA")).astype(int)

    def test_the_nose_points_where_the_facing_says_and_light_and_shadow_stay(self):
        out = os.path.join(self.tmp, "a")
        code, res = run("directions", self.blend, "--out", out, "--directions", "4", "--canvas", "32", "--scale", "4",
                        "--samples", "2", "--elevation", "50", "--passes", "id,shadow,normal,beauty")
        self.assertEqual(code, 0, res)
        self.assertEqual((res["directions"], res["files"], res["clipped"]), (["N", "E", "S", "W"], 16, {}))
        meta = json.load(open(os.path.join(out, "directions.json")))
        px, py = meta["pivot_px"]
        self.assertEqual(px, 16)
        for name, sign in (("N", (0, -1)), ("E", (1, 0)), ("S", (0, 1)), ("W", (-1, 0))):
            im = self.image(out, "id_%s_000.png" % name)
            ys, xs = (abs(im[..., :3] - meta["parts"]["nose"]).max(-1) < 4).nonzero()
            self.assertGreater(len(xs), 0, name)
            dx, dy = xs.mean() / 4 - px, ys.mean() / 4 - py
            self.assertGreater(dx * sign[0] + dy * sign[1], 3, (name, dx, dy))
        sx, sy = meta["shadow"]["pivot_px"]
        for name in "NESW":  # the sun is upper left in every facing, so the shadow reaches right
            al = self.image(out, "shadow_%s_000.png" % name)[..., 3]
            self.assertEqual(al.shape, (meta["shadow"]["canvas_px"][1] * 4, meta["shadow"]["canvas_px"][0] * 4))
            self.assertFalse(al[0].any() or al[-1].any() or al[:, 0].any() or al[:, -1].any(), name)
            xs = (al > 128).nonzero()[1] / 4 - sx
            self.assertGreater(xs.max(), -xs.min() + 1, name)
        im = self.image(out, "normal_S_000.png")  # a floor seen at 50 degrees: (0, cos 50, sin 50), written linearly
        flat = im[(abs(im[..., 0] - 128) <= 2) & (im[..., 3] == 255) & (im[..., 1] > 128)]
        self.assertGreater(len(flat), 0)
        for got, want in zip(sorted(map(tuple, flat))[len(flat) // 2], (127.5, 209.5, 225.2)):
            self.assertAlmostEqual(got, want, delta=3)

    def test_frames_a_fixed_scale_and_a_canvas_too_small(self):
        out = os.path.join(self.tmp, "b")
        code, res = run("directions", self.blend, "--out", out, "--directions", "2", "--offset-deg", "45", "--canvas", "40x32",
                        "--scale", "2", "--passes", "id", "--frames", "2", "--px-per-m", "8")
        self.assertEqual((code, res["directions"], res["files"], res["px_per_m"]), (0, ["NE", "SW"], 4, 8.0), res)
        a, b = self.image(out, "id_NE_000.png"), self.image(out, "id_NE_001.png")
        self.assertTrue((a != b).any(), "the flag turned")
        code, res = run("directions", self.blend, "--out", out, "--directions", "2", "--canvas", "16", "--scale", "2",
                        "--passes", "id", "--px-per-m", "20")
        self.assertEqual((code, res["ok"]), (1, False))
        self.assertTrue(res["clipped"])

    def test_a_file_with_several_clips_needs_one_named_and_plays_that_one(self):
        script, glb = os.path.join(self.tmp, "clips.py"), os.path.join(self.tmp, "clips.glb")
        with open(script, "w") as f:
            f.write("""
import bpy, sys
src, out = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.open_mainfile(filepath=src)
for name, axis in (("flag_box", 2), ("nose_box", 2)):
    o = bpy.data.objects[name]; at = o.location[axis]
    for fr, d in ((1, 0), (11, 1.0), (21, 0)):
        o.location[axis] = at + d; o.keyframe_insert("location", frame=fr)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
""")
        r = pw.run_blender_script(script, [self.blend, glb])
        self.assertTrue(os.path.isfile(glb), r.get("stderr", "")[-800:])
        base = ["directions", glb, "--directions", "1", "--canvas", "32", "--scale", "2", "--passes", "id", "--frames", "2",
                "--parts", "flag=flag_,nose=nose_", "--out"]
        code, res = run(*base, os.path.join(self.tmp, "k"))
        self.assertEqual(code, 1)
        clips = [c.strip() for c in res["error"].rsplit(": ", 1)[1].split(",")]
        self.assertEqual(len(clips), 2, res)
        self.assertEqual(run(*base, os.path.join(self.tmp, "k"), "--clip", "swim")[0], 1)
        for clip in clips + ["all"]:
            out = os.path.join(self.tmp, "k_" + clip)
            code, res = run(*base, out, "--clip", clip)
            self.assertEqual(code, 0, res)
            with open(os.path.join(out, "directions.json")) as f:
                parts = json.load(f)["parts"]
            a, b = self.image(out, "id_N_000.png"), self.image(out, "id_N_001.png")
            top = lambda im, c: (abs(im[..., :3] - c).max(-1) < 4).nonzero()[0].min()
            for part in ("flag", "nose"):
                moved = top(a, parts[part]) != top(b, parts[part]) if (abs(a[..., :3] - parts[part]).max(-1) < 4).any() \
                    else (abs(b[..., :3] - parts[part]).max(-1) < 4).any()
                self.assertEqual(bool(moved), clip == "all" or clip.startswith(part), (clip, part))

    def test_a_rigged_glb_leaves_the_importers_bone_sphere_out(self):
        script, glb = os.path.join(self.tmp, "rig.py"), os.path.join(self.tmp, "rig.glb")
        with open(script, "w") as f:
            f.write("""
import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.object.armature_add(); arm = bpy.context.object
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, .9)); o = bpy.context.object; o.name = "body_box"; o.scale = (.4, .3, 1.8)
bpy.ops.object.transform_apply(location=True, scale=True)
o.vertex_groups.new(name="Bone").add(range(8), 1, "REPLACE"); o.parent = arm; o.modifiers.new("a", "ARMATURE").object = arm
bpy.ops.export_scene.gltf(filepath=sys.argv[-1], export_format="GLB")
""")
        r = pw.run_blender_script(script, [glb])
        self.assertTrue(os.path.isfile(glb), r.get("stderr", "")[-800:])
        out = os.path.join(self.tmp, "g")
        code, res = run("directions", glb, "--out", out, "--directions", "1", "--canvas", "32x48", "--scale", "2",
                        "--passes", "id", "--elevation", "30")
        self.assertEqual(code, 0, res)
        ys = self.image(out, "id_N_000.png")[..., 3].any(1).nonzero()[0] / 2
        self.assertGreater(ys.max() - ys.min(), 40, "the body fills the canvas, not a sphere nobody sees")
        self.assertAlmostEqual(ys.max(), res["pivot_px"][1], delta=2.5, msg="the feet stand on the pivot")
        stl = os.path.join(self.tmp, "rig.stl")
        self.assertEqual(run("convert", glb, stl)[0], 0)
        self.assertEqual((os.path.getsize(stl) - 84) // 50, 12, "a box and nothing else")

    def test_a_fitted_camera_gives_elevation_scale_and_sun(self):
        cam = os.path.join(self.tmp, "cam.json")
        with open(cam, "w") as f:
            json.dump({"yaw_deg": 90.0, "elevation_deg": 35.0, "px_per_tile": 30.0, "tile_m": 5.0, "sun_dir": [-0.6, -0.3, 0.8]}, f)
        out = os.path.join(self.tmp, "c")
        code, res = run("directions", self.blend, "--out", out, "--directions", "1", "--canvas", "48", "--scale", "1",
                        "--passes", "id", "--camera", cam)
        self.assertEqual((code, res["px_per_m"]), (0, 6.0), res)
        meta = json.load(open(os.path.join(out, "directions.json")))
        self.assertEqual(meta["elevation_deg"], 35.0)
        self.assertLess(meta["sun_dir"][0], 0)  # yaw 90 looks north already: the sun keeps its place
        self.assertLess(meta["sun_dir"][1], 0)


    def test_a_one_shot_ends_on_its_last_pose_and_a_loop_does_not(self):
        glb = os.path.join(self.tmp, "once.blend")
        script = os.path.join(self.tmp, "once.py")
        with open(script, "w") as f:
            f.write("""
import bpy, sys
src, out = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.open_mainfile(filepath=src)
del bpy.context.scene["loop"]
o = bpy.data.objects["nose_box"]; at = o.location.z
for fr, d in ((0, 0), (10, 4.0)):
    o.location.z = at + d; o.keyframe_insert("location", frame=fr)
bpy.ops.wm.save_as_mainfile(filepath=out)
""")
        r = pw.run_blender_script(script, [self.blend, glb])
        self.assertTrue(os.path.isfile(glb), r.get("stderr", "")[-800:])
        base = ["directions", glb, "--directions", "1", "--offset-deg", "180", "--elevation", "10", "--canvas", "32x64", "--scale", "2",
                "--px-per-m", "8", "--pivot-px", "15,60", "--passes", "id", "--frames", "3", "--frame-range", "0,10"]
        tops = {}
        for name, extra in (("loop", []), ("once", ["--once"])):
            out = os.path.join(self.tmp, "o_" + name)
            code, res = run(*base, "--out", out, *extra)
            self.assertEqual((code, res["pivot_px"]), (0, [15, 60]), res)
            with open(os.path.join(out, "directions.json")) as f:
                nose = json.load(f)["parts"]["nose"]
            tops[name] = [int((abs(self.image(out, "id_S_%03d.png" % i)[..., :3] - nose).max(-1) < 4).nonzero()[0].min()) for i in range(3)]
        rise = lambda t: tops[t][0] - tops[t][2]
        self.assertAlmostEqual(rise("once"), 4 * 8 * 2 * 0.985, delta=2)       # the whole way up
        self.assertLess(rise("loop"), rise("once") - 10)                       # stops one step short of the seam

    def test_a_painting_lands_back_on_the_model_and_follows_its_parts(self):
        out = os.path.join(self.tmp, "p")
        cam = ["--directions", "1", "--offset-deg", "180", "--elevation", "20", "--canvas", "48", "--scale", "4", "--px-per-m", "8",
               "--pivot-px", "24,40", "--samples", "2"]
        self.assertEqual(run("directions", self.blend, "--out", out, "--passes", "id", *cam)[0], 0)
        ref = self.image(out, "id_S_000.png")
        from PIL import Image
        paint = os.path.join(self.tmp, "paint.png")   # a painting: the part colours over flat magenta, one corner marked
        flat = ref.copy()
        flat[ref[..., 3] < 128] = (255, 0, 255, 255)
        ys, xs = (ref[..., 3] > 128).nonzero()
        flat[ys.min():ys.max(), xs.min():xs.min() + 20][ref[ys.min():ys.max(), xs.min():xs.min() + 20, 3] > 128] = (20, 200, 220, 255)
        Image.fromarray(flat.astype("uint8")).save(paint)
        blend = os.path.join(self.tmp, "painted.blend")
        code, res = run("project", self.blend, "--renders", out, "--layer", "0:" + paint, "--out", blend)
        self.assertEqual((code, res["painted"]), (0, {"0": 3}), res)
        back = os.path.join(self.tmp, "p2")
        self.assertEqual(run("directions", blend, "--out", back, "--passes", "beauty", *cam)[0], 0)
        got = self.image(back, "beauty_S_000.png")
        inside = ref[..., 3] > 128
        import numpy as np
        step = lambda ax: abs(flat - np.roll(flat, 1, ax)).max(-1) > 0
        inside &= ~(step(0) | step(1))
        for _ in range(3):  # 3 px in from the outline and from every border between two colours, where the render blends
            inside[1:-1, 1:-1] &= inside[:-2, 1:-1] & inside[2:, 1:-1] & inside[1:-1, :-2] & inside[1:-1, 2:]
        off = abs(got[..., :3] - flat[..., :3]).max(-1)[inside]
        self.assertGreater(float((off < 12).mean()), 0.99, "the paint is where it was painted, in its own colours")
        solid = got[..., 3] > 200
        pink = solid & (got[..., 0] > 200) & (got[..., 2] > 200) & (got[..., 1] < 60)
        self.assertEqual(int(pink.sum()), 0, "no background at the edges")


class ProjectRefusals(unittest.TestCase):
    def test_a_layer_without_a_keyframe_and_a_missing_picture_are_refused(self):
        for layer in ("paint.png", "3:none.png"):
            code, res = run("project", "m.blend", "--renders", "r", "--layer", layer, "--out", "o.blend")
            self.assertEqual((code, res["ok"]), (1, False), layer)


class DirectionsRefusals(unittest.TestCase):
    def test_bad_sizes_and_angles_are_refused_before_blender_starts(self):
        for extra in (["--canvas", "4"], ["--directions", "0"], ["--elevation", "0"]):
            code, res = run("directions", "none.glb", "--out", "x", *extra)
            self.assertEqual((code, res["ok"]), (1, False), extra)


def frame_problem(**over):
    """A hero two metres tall to be framed right of centre, a far landmark kept in frame, the UI's text bands
    (centred, top and bottom 15 percent) kept clear of the hero's top and foot."""
    prob = {"size": [1920, 1080],
            "points": {"hero": [0, 0, 2], "hero_top": [0, 0, 4], "hero_bottom": [0, 0, 0], "far": [30, 20, 0]},
            "boxes": {"hero": {"x": [0.6, 0.75], "y": [0.4, 0.6]}},
            "keep_in_frame": ["far", "hero_top", "hero_bottom"],
            "bands": [{"x": [0.25, 0.75], "y": [0, 0.15]}, {"x": [0.25, 0.75], "y": [0.85, 1]}],
            "keep_out_of_bands": ["hero_top", "hero_bottom"],
            "size_measure": ["hero_top", "hero_bottom"],
            "search": {"pos": [[-8, 8, 2], [-30, -10, 2], [1, 5, 1]], "target": [[-4, 4, 1], 0, 2], "lens_mm": [20, 60, 5]}}
    prob.update(over)
    return prob


class FrameCam(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pwtest_fc_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def solve(self, prob, *extra):
        path = os.path.join(self.tmp, "prob.json")
        with open(path, "w") as f:
            json.dump(prob, f)
        return run("framecam", path, *extra)

    def test_pinhole_puts_the_aim_at_the_centre_and_scales_with_the_lens(self):
        proj = pw.pinhole((0, -10, 2), (0, 0, 2), 36.0, (1920, 1080))
        x, y, z = proj((0, 0, 2))
        self.assertAlmostEqual(x, 0.5)
        self.assertAlmostEqual(y, 0.5)
        self.assertAlmostEqual(z, 10.0)
        x, y, _ = proj((1, 0, 3))  # 1 m right and up at 10 m: f_px x 0.1 = 192 px
        self.assertAlmostEqual(x * 1920, 960 + 192, places=6)
        self.assertAlmostEqual(y * 1080, 540 - 192, places=6)
        self.assertIsNone(proj((0, -20, 2))[0])
        self.assertIsNone(pw.pinhole((0, 0, 10), (0, 0, 0), 35, (64, 64)))

    def test_framecam_finds_cameras_that_meet_every_rule(self):
        prob = frame_problem()
        out = os.path.join(self.tmp, "cameras.json")
        with open(out, "w") as f:
            json.dump({"sun": {"azimuth_deg": 200}, "cameras": {"old": {"pos": [0, 0, 1], "target": [0, 1, 1]}}}, f)
        code, res = self.solve(prob, "--out", out, "--top", "3")
        self.assertEqual(code, 0, res)
        self.assertEqual(sorted(res["cameras"]), ["framecam_1", "framecam_2", "framecam_3"])
        sizes = [res["cameras"]["framecam_%d" % i]["size_px"] for i in (1, 2, 3)]
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        for c in res["cameras"].values():  # check each rule with the projection alone
            proj = pw.pinhole(c["pos"], c["target"], c["lens_mm"], (1920, 1080))
            at = {n: proj(v) for n, v in prob["points"].items()}
            self.assertTrue(0.6 <= at["hero"][0] <= 0.75 and 0.4 <= at["hero"][1] <= 0.6, at["hero"])
            for n in ("far", "hero_top", "hero_bottom"):
                self.assertTrue(0 <= at[n][0] <= 1 and 0 <= at[n][1] <= 1, (n, at[n]))
            for n in ("hero_top", "hero_bottom"):
                x, y, _ = at[n]
                self.assertFalse(0.25 <= x <= 0.75 and (y <= 0.15 or y >= 0.85), (n, x, y))
            top, bot = at["hero_top"], at["hero_bottom"]
            self.assertAlmostEqual(math.hypot((top[0] - bot[0]) * 1920, (top[1] - bot[1]) * 1080), c["size_px"], delta=0.2)
        with open(out) as f:
            saved = json.load(f)
        self.assertIn("old", saved["cameras"])  # merged, not replaced
        self.assertIn("framecam_1", saved["cameras"])
        self.assertEqual(saved["sun"], {"azimuth_deg": 200})

    def test_framecam_names_the_rule_no_camera_can_meet(self):
        prob = frame_problem()
        prob["search"]["target"] = [0, 0, 2]  # aimed at the hero, it is always at the centre, never right of it
        code, res = self.solve(prob)
        self.assertEqual(code, 1, res)
        self.assertFalse(res["ok"])
        self.assertIn("never met: box:hero", res["error"])

    def test_framecam_refuses_unknown_points_and_oversized_searches(self):
        code, res = self.solve(frame_problem(keep_in_frame=["weir"]))
        self.assertEqual(code, 1)
        self.assertIn("unknown point names ['weir']", res["error"])
        code, res = self.solve(frame_problem(), "--max-evals", "1000")
        self.assertEqual(code, 1)
        self.assertIn("over the 1000 limit", res["error"])


class ScenePlumbing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pwtest_scn_")
        self.cams = os.path.join(self.tmp, "cameras.json")
        with open(self.cams, "w") as f:
            json.dump({"sun": {"azimuth_deg": 120, "elevation_deg": 20, "energy": 3, "colour": [1, 1, 1]},
                       "sky": {"strength": 0.5},
                       "cameras": {"wide": {"pos": [10, -24, 5], "target": [2, -2, 1.5], "lens_mm": 32,
                                            "depth_near_m": 8}}}, f)
        self.calls = []
        self.saved = pw.bpy_action

        def fake(action, params, timeout=1800, script=pw.BPY_SCRIPT):
            self.calls.append((action, params, script))
            return {"ok": True, "action": action}
        pw.bpy_action = fake

    def tearDown(self):
        pw.bpy_action = self.saved
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_scene_passes_the_preset_sun_size_and_options_to_the_scene_script(self):
        code, res = run("scene", "s.blend", "--cameras", self.cams, "--camera", "wide", "--out", self.tmp,
                        "--size", "1920x1080", "--passes", "clay, depth,id", "--samples", "8", "--hide", "wheel_,race_",
                        "--no-line")
        self.assertEqual(code, 0, res)
        action, params, script = self.calls[0]
        self.assertEqual((action, os.path.basename(script)), ("scene", "pw_scene.py"))
        self.assertEqual(params["camera"]["lens_mm"], 32)
        self.assertEqual(params["camera_name"], "wide")
        self.assertEqual(params["sun"]["azimuth_deg"], 120)
        self.assertEqual(params["world"], {"strength": 0.5})
        self.assertEqual(params["size"], [1920, 1080])
        self.assertEqual(params["passes"], ["clay", "depth", "id"])
        self.assertEqual(params["hide"], ["wheel_", "race_"])
        self.assertEqual(params["samples"], 8)
        self.assertTrue(os.path.isabs(params["file"]))
        self.assertNotIn("line", res)

    def test_scene_refuses_unknown_cameras_passes_and_sizes_before_blender(self):
        code, res = run("scene", "s.blend", "--cameras", self.cams, "--camera", "close", "--out", self.tmp)
        self.assertEqual(code, 2)
        self.assertEqual(res["known"], ["wide"])
        code, res = run("scene", "s.blend", "--cameras", self.cams, "--camera", "wide", "--out", self.tmp,
                        "--passes", "beauty,mist", "--size", "1280")
        self.assertEqual(code, 2)
        self.assertIn("unknown pass mist", res["error"])
        self.assertIn("--size must be WxH", res["error"])
        code, res = run("scene", "s.blend", "--cameras", os.path.join(self.tmp, "none.json"), "--camera", "wide",
                        "--out", self.tmp)
        self.assertEqual(code, 2)
        self.assertEqual(self.calls, [])


SCENE_BUILD = """
import bpy, bmesh, json, sys
from mathutils import Matrix
blend, scripts = sys.argv[sys.argv.index("--") + 1:][:2]
sys.path.insert(0, scripts)
from pw_scene import sweep, ribbon
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def mesh(name, build):
    bm = bmesh.new(); build(bm)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    return ob
mesh("ground_plane", lambda bm: bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60))
def house(bm):
    bmesh.ops.create_cube(bm, size=4.0)
    bmesh.ops.translate(bm, vec=(-3, 6, 2), verts=bm.verts)
mesh("house_body", house)
def wheel(bm):
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=1.5, radius2=1.5, depth=0.4)
    bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(1.5708, 3, "X"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(3, 4, 1.8), verts=bm.verts)
mesh("wheel_disc", wheel)
sweep("bank_south", [(-20, -2), (0, -3), (20, -2)], [(-1.5, 0), (0, 0.8), (1.5, 0)])
ribbon("road_track", [(-20, 12), (20, 12)], 1.5, lambda t, p: 0.02)
sc["scene_parts"] = json.dumps({"house": "house_", "wheel": "wheel_", "ground": ["ground_", "bank_", "road_"]})
sc["rings"] = json.dumps({"wheel": {"centre": [3, 4, 1.8], "radius": 1.5, "axis": "Y", "faces": [3.8, 4.2], "arms": 0, "hub_r": 0.3}})
sc["scene_points"] = json.dumps({"door": [-3, 4, 1], "road": [[-10, 12, 0], [10, 12, 0]]})
bpy.ops.wm.save_as_mainfile(filepath=blend)
"""


@unittest.skipUnless(pw.backend(), "Blender not found")
class SceneWithBlender(unittest.TestCase):
    def test_scene_renders_passes_and_projects_rings_and_points_as_framecam_does(self):
        tmp = tempfile.mkdtemp(prefix="pwtest_sc3_")
        try:
            script = os.path.join(tmp, "build.py")
            with open(script, "w") as f:
                f.write(SCENE_BUILD)
            blend = os.path.join(tmp, "scene.blend")
            r = pw.run_blender_script(script, [blend, os.path.dirname(pw.BPY_SCRIPT)])
            self.assertTrue(os.path.isfile(blend), r.get("stderr", "")[-800:] + r.get("stdout", "")[-800:])
            preset = {"pos": [6, -14, 3], "target": [0, 4, 2], "lens_mm": 30}
            cams = os.path.join(tmp, "cameras.json")
            with open(cams, "w") as f:
                json.dump({"cameras": {"low": preset}}, f)
            out = os.path.join(tmp, "r")
            code, res = run("scene", blend, "--cameras", cams, "--camera", "low", "--out", out, "--size", "192x108",
                            "--samples", "2", "--no-line")
            self.assertEqual(code, 0, res)
            for n in ("clay", "beauty", "depth", "normal", "id"):
                self.assertTrue(os.path.isfile(os.path.join(out, n + ".png")), n)
            with open(os.path.join(out, "scene.json")) as f:
                meta = json.load(f)
            self.assertTrue(meta["depth_range_from"].startswith("measured"))
            near, far = meta["depth_range_m"]
            self.assertGreater(near, 2.0)  # nothing is nearer than the ground at the frame's foot
            self.assertGreater(far, near)
            proj = pw.pinhole(preset["pos"], preset["target"], 30, (192, 108))
            x, y, _ = proj((-3, 4, 1))
            got = meta["points"]["door"]
            self.assertAlmostEqual(got["px"][0], x * 192, delta=0.3)
            self.assertAlmostEqual(got["px"][1], y * 108, delta=0.3)
            self.assertTrue(got["in_frame"])
            self.assertEqual(len(meta["points"]["road"]), 2)
            wheel = meta["rings"]["wheel"]
            self.assertEqual((len(wheel["rim_px"]), len(wheel["hub_px"])), (72, 72))
            cx, cy, _ = proj((3, 3.8, 1.8))  # the face nearer the camera
            self.assertAlmostEqual(wheel["centre_px"][0], cx * 192, delta=0.3)
            self.assertAlmostEqual(wheel["centre_px"][1], cy * 108, delta=0.3)
            with open(os.path.join(out, "id.png"), "rb") as f:
                w, h, ch, px = pw.png_decode(f.read())
            self.assertEqual((w, h, ch), (192, 108, 4))
            self.assertEqual(px[3], 0)  # top-left corner is sky: transparent
            hx, hy, _ = proj((-3, 4, 2))  # the house's front face centre
            i = (int(hy * 108) * 192 + int(hx * 192)) * 4
            self.assertEqual(list(px[i:i + 3]), meta["id_colours_srgb"]["house"])
            self.assertEqual(px[i + 3], 255)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

class OverlapTests(unittest.TestCase):
    def test_filler_crossing_a_door_and_a_clash(self):
        boxes = [
            {"name": "Door", "min": [0, 0, 0], "max": [2, 4, 0.2]},
            {"name": "Pilaster", "center": [1, 3, 0.1], "size": [0.4, 6, 0.2], "filler": True},
            {"name": "Crate", "min": [1.5, 0, 0], "max": [3, 1.5, 1.5]},
            {"name": "DoorJamb", "min": [-0.2, 0, 0], "max": [0.1, 4, 0.2], "group": "door"},
            {"name": "DoorHeader", "min": [-0.2, 3.9, 0], "max": [2.2, 4.2, 0.2], "group": "door"},
            {"name": "Poster", "min": [5, 2, 0], "max": [6, 3, 0.1]},
        ]
        clashes, filler = pw.box_overlaps(boxes)
        self.assertEqual(sorted(h["crosses"] for h in filler), ["Door", "DoorHeader"])
        self.assertIn({"a": "Door", "b": "Crate"}, clashes)
        self.assertNotIn({"a": "DoorJamb", "b": "DoorHeader"}, clashes)
        self.assertFalse(any("Poster" in c.values() for c in clashes))

    def test_touching_is_not_a_clash(self):
        boxes = [{"name": "A", "min": [0, 0, 0], "max": [1, 1, 1]}, {"name": "B", "min": [1, 0, 0], "max": [2, 1, 1]}]
        self.assertEqual(pw.box_overlaps(boxes), ([], []))


class Manifold4(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("numpy"), "needs numpy")
    def test_a_mesh_it_refuses_is_no_solid(self):
        """manifold3d 4 raises ManifoldError where 3 gave back an empty solid."""
        def refuse(*a):
            raise RuntimeError("Not manifold")
        mesh = types.SimpleNamespace(is_watertight=True, vertices=[(0.0, 0.0, 0.0)] * 3, faces=[(0, 1, 2)])
        with mock.patch.dict(sys.modules, manifold3d=types.SimpleNamespace(Manifold=refuse, Mesh=lambda **k: k)):
            self.assertIsNone(pw.to_manifold(mesh))


class ContactCompareTests(unittest.TestCase):
    """pw.py contacts and compare (trimesh + manifold3d; skipped without them)."""

    def setUp(self):
        try:
            import trimesh  # noqa: F401
            import manifold3d  # noqa: F401
        except ImportError:
            self.skipTest("trimesh and manifold3d not installed")
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_contacts_labels_each_pair(self):
        import trimesh
        tr = trimesh.transformations.translation_matrix
        sc = trimesh.Scene()
        sc.add_geometry(trimesh.creation.box(extents=[40, 40, 4], transform=tr([0, 0, 2])), node_name="base")
        sc.add_geometry(trimesh.creation.box(extents=[10, 10, 20], transform=tr([0, 0, 14])), node_name="post")
        sc.add_geometry(trimesh.creation.box(extents=[20, 20, 3], transform=tr([0, 0, 25.8])), node_name="lid")
        sc.add_geometry(trimesh.creation.box(extents=[4, 4, 10], transform=tr([10, 10, 5])), node_name="peg")
        sc.add_geometry(trimesh.creation.box(extents=[5, 5, 1], transform=tr([60, 0, 0.5])), node_name="badge")
        path = os.path.join(self.tmp, "asm.glb")
        sc.export(path)
        code, r = run("contacts", path, "--near", "1")
        self.assertEqual(code, 0, r)
        cls = {frozenset((p["a"], p["b"])): p for p in r["pairs"]}
        self.assertEqual(cls[frozenset(("peg", "base"))]["cls"], "intersecting")
        self.assertAlmostEqual(cls[frozenset(("peg", "base"))]["overlap_volume"], 64.0, places=3)
        self.assertEqual(cls[frozenset(("post", "base"))]["cls"], "contact")
        self.assertEqual(cls[frozenset(("lid", "post"))]["cls"], "near-gap")
        self.assertAlmostEqual(cls[frozenset(("lid", "post"))]["min_dist"], 0.3, places=4)
        self.assertEqual(cls[frozenset(("badge", "base"))]["cls"], "disjoint")
        self.assertEqual(sorted(r["floating"]), ["badge", "lid"])

    def test_contacts_needs_two_parts(self):
        import trimesh
        path = os.path.join(self.tmp, "one.stl")
        trimesh.creation.box(extents=[1, 1, 1]).export(path)
        code, r = run("contacts", path)
        self.assertEqual(code, 1)
        self.assertFalse(r["ok"])

    def test_compare_identity_shift_and_gate(self):
        import trimesh
        ref = os.path.join(self.tmp, "ref.stl")
        mod = os.path.join(self.tmp, "mod.stl")
        trimesh.creation.box(extents=[4, 2, 1]).export(ref)
        m = trimesh.creation.box(extents=[4, 2, 1])
        m.apply_translation([0.1, 0, 0])
        m.export(mod)
        code, r = run("compare", ref, ref, "--samples", "4000")
        self.assertEqual((code, r["chamfer"], r["iou"]), (0, 0.0, 1.0))
        code, r = run("compare", mod, ref, "--samples", "4000")
        self.assertAlmostEqual(r["iou"], 3.9 / 4.1, places=4)
        self.assertLessEqual(r["hausdorff99"], 0.1 + 1e-6)
        self.assertGreater(r["hausdorff99"], 0.05)
        self.assertTrue(r["watertight"]["model"] and r["watertight"]["ref"])
        code, r = run("compare", mod, ref, "--min-iou", "0.99")
        self.assertEqual(code, 1)
        self.assertFalse(r["ok"])
        code, r = run("compare", mod, ref, "--align", "center", "--min-iou", "0.99")
        self.assertEqual(code, 0, r)



def figure_png(path, boxes, colour=(60, 60, 60), size=96, bg=200):
    """A flat-grey picture with filled boxes (x0, y0, x1, y1), standing in for a reference or a render."""
    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            inside = any(x0 <= x < x1 and y0 <= y < y1 for x0, y0, x1, y1 in boxes)
            row += list(colour) if inside else [bg, bg, bg]
        rows.append(row)
    with open(path, "wb") as f:
        f.write(make_png(size, size, rows))
    return path


TOWER = [(10, 50, 86, 90), (30, 12, 66, 50)]  # a wide base and a narrower head on top
BASE = [(10, 50, 86, 90)]


class Critique(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pwtest_crit_")
        self.ref = figure_png(os.path.join(self.tmp, "ref_front.png"), TOWER)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def renders(self, name, boxes, colour=(60, 60, 60)):
        d = os.path.join(self.tmp, name)
        os.makedirs(d)
        figure_png(os.path.join(d, "view_front.png"), boxes, colour)
        return d

    def test_identical_views_pass_and_stop(self):
        code, res = run("critique", "--ref", "front=" + self.ref, "--renders", self.renders("same", TOWER), "--out", os.path.join(self.tmp, "o"))
        self.assertEqual(code, 0, res)
        self.assertEqual(res["total"], 0)
        self.assertTrue(res["stop"])
        self.assertIn("never accepts the look", res["next"])
        self.assertEqual(res["regions_over_pass"], 0)

    def test_missing_head_ranks_the_upper_regions_first(self):
        out = os.path.join(self.tmp, "o")
        code, res = run("critique", "--ref", "front=" + self.ref, "--renders", self.renders("base", BASE), "--out", out, "--align", "width")
        self.assertEqual(code, 0, res)
        self.assertFalse(res["stop"])
        top = res["worst"][0]
        self.assertTrue(top["where"].startswith("upper"), top)
        self.assertEqual(top["hint"], "missing or too small in the model")
        self.assertTrue(all(c["cover_ref"] >= c["cover_model"] for c in res["worst"]))
        with open(res["views"]["front"]["diff"], "rb") as f:
            w, h, _ch, _px = pw.png_decode(f.read())
        self.assertEqual((w, h), (48, 48))  # 4 regions x 12 samples per side
        self.assertEqual(len(res["worst"][0]["ref_box"]), 4)

    def test_bbox_alignment_reports_the_proportion_change(self):
        code, res = run("critique", "--ref", "front=" + self.ref, "--renders", self.renders("base", BASE), "--out", os.path.join(self.tmp, "o"))
        self.assertEqual(code, 0, res)
        self.assertTrue(res["views"]["front"]["proportion_off"])
        self.assertIn("--align width", res["note"])

    def test_colour_counts_for_coloured_renders(self):
        code, res = run("critique", "--ref", "front=" + self.ref, "--renders", self.renders("red", TOWER, (160, 30, 30)),
                        "--out", os.path.join(self.tmp, "o"))
        self.assertEqual(code, 0, res)
        self.assertEqual(res["colour_weight"], 0.5)
        self.assertEqual(res["worst"][0]["shape"], 0)
        self.assertEqual(res["worst"][0]["hint"], "colour or tone differs")

    def test_rounds_are_capped_and_the_best_is_delivered(self):
        out = os.path.join(self.tmp, "o")
        bad, better = self.renders("base", BASE), self.renders("narrow", [(10, 50, 86, 90), (36, 12, 60, 50)])
        args = ["--ref", "front=" + self.ref, "--out", out, "--align", "width", "--max-rounds", "2"]
        code, r1 = run("critique", "v1.blend", "--renders", bad, *args)
        self.assertEqual((code, r1["round"], r1["rounds_left"], r1["stop"]), (0, 1, 1, False), r1)
        code, r2 = run("critique", "v2.blend", "--renders", better, *args)
        self.assertEqual(code, 0, r2)
        self.assertTrue(r2["improved"])
        self.assertTrue(r2["stop"])
        self.assertIn("cap", r2["stop_reason"])
        self.assertTrue(r2["deliver"].endswith("v2.blend"))
        code, r3 = run("critique", "v3.blend", "--renders", bad, *args)
        self.assertEqual(code, 0, r3)
        self.assertFalse(r3["recorded"])
        self.assertEqual(r3["best_round"], 2)
        with open(os.path.join(out, "critique.json"), encoding="utf-8") as f:
            self.assertEqual(len(json.load(f)["rounds"]), 2)

    def test_rounds_of_another_model_are_not_counted_on(self):
        out, other = os.path.join(self.tmp, "o"), os.path.join(self.tmp, "other.png")
        with open(self.ref, "rb") as f, open(other, "wb") as g:
            g.write(f.read() + b"0")  # the same picture for a reader, another file
        book, same = os.path.join(out, "critique.json"), ["--renders", self.renders("same", TOWER), "--out", out]
        self.assertEqual(run("critique", "tower.blend", "--ref", "front=" + self.ref, *same)[0], 0)
        code, res = run("critique", "chair.blend", "--ref", "front=" + other, *same)
        self.assertEqual(code, 1, res)
        self.assertIn("tower.blend", res["error"])
        with open(book, encoding="utf-8") as f:
            ledger = json.load(f)
        self.assertEqual((len(ledger["rounds"]), list(ledger["refs"])), (1, ["front"]))
        del ledger["refs"]  # a ledger of 1.3.1 or older
        with open(book, "w", encoding="utf-8") as f:
            json.dump(ledger, f)
        code, res = run("critique", "tower.blend", "--ref", "front=" + self.ref, *same)
        self.assertEqual((code, res["round"]), (0, 2), res)

    def test_world_mode_scores_iou_and_bands_without_stretching(self):
        out = os.path.join(self.tmp, "w")
        code, res = run("critique", "--ref", "front=" + self.ref, "--renders", self.renders("base", BASE), "--out", out,
                        "--align", "world", "--m-per-px", "0.01", "--axis-col", "48", "--ground-row", "90")
        self.assertEqual(code, 0, res)
        w = res["views"]["front"]["world"]
        head, base = 36 * 38, 76 * 40
        self.assertAlmostEqual(w["iou"], base / (base + head), places=3)
        self.assertAlmostEqual(w["ref_only_pct"], 100 * head / (base + head), places=1)
        self.assertLess(w["bands"][0], -0.3)  # the head is missing at the top
        self.assertEqual(w["bands"][-1], 0)
        self.assertFalse(res["world_gate"]["pass"])
        self.assertFalse(res["stop"])
        self.assertTrue(os.path.isfile(w["diff"]))

    def test_world_mode_needs_the_scale(self):
        code, res = run("critique", "--ref", "front=" + self.ref, "--renders", self.renders("same", TOWER),
                        "--out", os.path.join(self.tmp, "o"), "--align", "world")
        self.assertEqual(code, 1)
        self.assertIn("--m-per-px", res["error"])

    def test_bad_reference_view_fails_soft(self):
        code, res = run("critique", "--ref", "sideways=" + self.ref, "--renders", self.tmp, "--out", os.path.join(self.tmp, "o"))
        self.assertEqual(code, 1)
        self.assertIn("VIEW=IMAGE", res["error"])


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util as _ilu  # noqa: E402


@unittest.skipUnless(_ilu.find_spec("numpy") and _ilu.find_spec("PIL"), "uvpad needs numpy and Pillow")
class UvPad(unittest.TestCase):
    """uvpad: gutter check and dilation (harvest ts-mesh-export)."""

    def test_dilate_fills_ring_and_lowers_bleed(self):
        import numpy as np
        h = w = 64
        cov = np.zeros((h, w), bool)
        cov[11:27, 11:27] = True
        img = np.zeros((h, w, 3), np.float32)
        img[cov] = (200, 50, 50)
        before = pw._mip_bleed(img, cov, 3)
        out, grown = pw._uv_dilate(img, cov, 4)
        self.assertTrue(grown[7:31, 7:31].all())
        self.assertFalse(grown[0, 0])
        self.assertTrue(np.allclose(out[8, 8], (200, 50, 50)))
        self.assertLess(pw._mip_bleed(out, cov, 3), before)

    def test_coverage_of_half_square(self):
        import numpy as np
        uv = np.array([[0, 0], [1, 0], [0, 1]], float)
        cov = pw._uv_coverage(uv, np.array([[0, 1, 2]]), 32, 32)
        self.assertAlmostEqual(cov.mean(), 0.5, delta=0.06)
        self.assertTrue(cov[31, 0])  # v=0 is the bottom row in glTF


from test_camplan import CamplanCli, CamplanMaths, CamplanWithBlender  # noqa: E402,F401  camplan tests run here too (CI runs this file)
from test_vdb_from_numpy import VdbFromNumpy  # noqa: E402,F401  vdb_from_numpy tests run here too
from test_toon_light import ToonLight  # noqa: E402,F401  toon_light tests run here too (skip below Blender 5.3)
from test_render_lots import Folder, Lots, Plan  # noqa: E402,F401  render_lots tests run here too
from test_temporal_clean import TemporalClean  # noqa: E402,F401  temporal_clean tests run here too
from test_soft_modes import SoftModes  # noqa: E402,F401  soft_modes and soft_sim tests run here too
from test_scanprep import TestPick, TestCircle, TestTurn, TestTurntable, TestVideo  # noqa: E402,F401  scanprep tests run here too



def _skin_glb(path, w0, w1=None):
    """A tiny skinned GLB: len(w0) verts, float WEIGHTS_0 (and WEIGHTS_1), one two-joint skin."""
    n = len(w0)
    blobs = [b"".join(struct.pack("<3f", i, 0, 0) for i in range(n))]
    accs = [{"bufferView": 0, "componentType": 5126, "count": n, "type": "VEC3", "min": [0, 0, 0], "max": [n - 1, 0, 0]}]
    attrs = {"POSITION": 0}
    for k, ws in enumerate([w0] + ([w1] if w1 else [])):
        blobs.append(b"".join(struct.pack("<4f", *r) for r in ws))
        accs.append({"bufferView": len(blobs) - 1, "componentType": 5126, "count": n, "type": "VEC4"})
        attrs["WEIGHTS_%d" % k] = len(accs) - 1
    views, off = [], 0
    for b in blobs:
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(b)})
        off += len(b)
    binc = b"".join(blobs)
    js = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(binc)}], "bufferViews": views, "accessors": accs,
          "meshes": [{"primitives": [{"attributes": attrs}]}],
          "nodes": [{"mesh": 0, "skin": 0}, {"name": "root", "translation": [0, 0, 0], "children": [2]}, {"name": "b1"}],
          "skins": [{"joints": [1, 2], "skeleton": 1}], "scenes": [{"nodes": [0, 1]}]}
    jb = json.dumps(js).encode()
    jb += b" " * (-len(jb) % 4)
    binc += bytes(-len(binc) % 4)
    data = struct.pack("<II", len(jb), 0x4E4F534A) + jb + struct.pack("<II", len(binc), 0x004E4942) + binc
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, 12 + len(data)) + data)


class SkinTest(unittest.TestCase):
    """inspect --skin (harvest vast-skintokens): faults an auto-rig leaves in its weights."""

    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_faults_found(self):
        f = os.path.join(self.d, "bad.glb")
        _skin_glb(f, [(1, 0, 0, 0), (0, 0, 0, 0), (.2, .2, .2, .2), (.5, 0, 0, 0)],
                  [(0, 0, 0, 0), (0, 0, 0, 0), (.2, 0, 0, 0), (0, 0, 0, 0)])
        r = pw.skin_report(f)
        self.assertFalse(r["ok"])
        self.assertEqual((r["verts"], r["over_limit"], r["unweighted"], r["bad_sum"], r["max_influences_seen"]),
                         (4, 1, 1, 1, 5))

    def test_clean_rig_passes(self):
        f = os.path.join(self.d, "ok.glb")
        _skin_glb(f, [(1, 0, 0, 0), (.5, .5, 0, 0), (.25, .25, .25, .25)])
        r = pw.skin_report(f)
        self.assertTrue(r["ok"], r["problems"])
        self.assertEqual(r["joints"], 2)

    def test_limit_flag(self):
        f = os.path.join(self.d, "four.glb")
        _skin_glb(f, [(.25, .25, .25, .25)])
        self.assertFalse(pw.skin_report(f, max_influences=2)["ok"])


def _chain_glb(path, rows, wtype=5126):
    """A skinned GLB on a chain root > arm > arm_twist > hand: rows of (joints, weights), 8 slots each,
    JOINTS_0/1 as unsigned bytes, WEIGHTS_0/1 as floats (or normalized unsigned bytes with wtype 5121)."""
    n = len(rows)
    wfmt, wscale = ("<4f", 1.0) if wtype == 5126 else ("<4B", 255.0)
    blobs = [b"".join(struct.pack("<3f", i, 0, 0) for i in range(n))]
    accs = [{"bufferView": 0, "componentType": 5126, "count": n, "type": "VEC3", "min": [0, 0, 0], "max": [n - 1, 0, 0]}]
    attrs = {"POSITION": 0}
    for k in range(2):
        blobs.append(b"".join(struct.pack("<4B", *(list(j) + [0] * 8)[4 * k:4 * k + 4]) for j, _ in rows))
        accs.append({"bufferView": len(blobs) - 1, "componentType": 5121, "count": n, "type": "VEC4"})
        attrs["JOINTS_%d" % k] = len(accs) - 1
        packed = [[x if wtype == 5126 else int(round(x * wscale)) for x in (list(w) + [0] * 8)[4 * k:4 * k + 4]]
                  for _, w in rows]
        blobs.append(b"".join(struct.pack(wfmt, *r) for r in packed))
        accs.append({"bufferView": len(blobs) - 1, "componentType": wtype, "count": n, "type": "VEC4",
                     "normalized": wtype != 5126})
        attrs["WEIGHTS_%d" % k] = len(accs) - 1
    ibm = [[1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -x, 0, 0, 1] for x in (0, 0, 1, 2)]
    blobs.append(b"".join(struct.pack("<16f", *m) for m in ibm))
    accs.append({"bufferView": len(blobs) - 1, "componentType": 5126, "count": 4, "type": "MAT4"})
    views, off = [], 0
    for b in blobs:
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(b)})
        off += len(b) + (-len(b) % 4)
    binc = b"".join(b + bytes(-len(b) % 4) for b in blobs)
    js = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(binc)}], "bufferViews": views, "accessors": accs,
          "meshes": [{"primitives": [{"attributes": attrs}]}],
          "nodes": [{"mesh": 0, "skin": 0}, {"name": "root", "children": [2]},
                    {"name": "arm", "children": [3]}, {"name": "arm_twist", "translation": [1, 0, 0], "children": [4]},
                    {"name": "hand", "translation": [1, 0, 0]}],
          "skins": [{"joints": [1, 2, 3, 4], "inverseBindMatrices": len(accs) - 1, "skeleton": 1}],
          "scenes": [{"nodes": [0, 1]}]}
    jb = json.dumps(js).encode()
    jb += b" " * (-len(jb) % 4)
    data = struct.pack("<II", len(jb), 0x4E4F534A) + jb + struct.pack("<II", len(binc), 0x004E4942) + binc
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, 12 + len(data)) + data)


def _skin_rows(path):
    js, b = pw._glb_read(path)
    at = js["meshes"][0]["primitives"][0]["attributes"]
    sets = sorted(k[8:] for k in at if k.startswith("WEIGHTS_"))
    jc = [pw._glb_accessor(js, b, at["JOINTS_" + s]) for s in sets]
    wc = [pw._glb_accessor(js, b, at["WEIGHTS_" + s]) for s in sets]
    rows = []
    for jr, wr in zip(zip(*jc), zip(*wc)):
        rows.append({j: w for j, w in zip([x for p in jr for x in p], [x for p in wr for x in p]) if w > 1e-6})
    return js, b, rows


LEGS = [("hips", None, (0, .5, 0)), ("thigh.L", 0, (.1, .5, 0)), ("shin.L", 1, (.1, .3, 0)), ("foot.L", 2, (.1, .1, 0)),
        ("thigh.R", 0, (-.1, .5, 0)), ("shin.R", 4, (-.1, .3, 0)), ("foot.R", 5, (-.1, .1, 0))]


def _legs_glb(path, rows, bones=LEGS, joints=None):
    """A skinned GLB in its rest pose: bones are (name, parent, place), rows are (place, {bone: weight}), every three
    rows one face, `joints` the nodes in the skin (default all)."""
    joints = list(range(len(bones))) if joints is None else joints
    slot = {j: k for k, j in enumerate(joints)}
    cells = [(list(w.items()) + [(joints[0], 0)] * 4)[:4] for _, w in rows]
    blobs = [b"".join(struct.pack("<3f", *p) for p, _ in rows),
             b"".join(struct.pack("<4B", *(slot[j] for j, _ in c)) for c in cells),
             b"".join(struct.pack("<4f", *(w for _, w in c)) for c in cells),
             b"".join(struct.pack("<16f", 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *(-x for x in bones[j][2]), 1) for j in joints)]
    kinds = [(5126, "VEC3"), (5121, "VEC4"), (5126, "VEC4"), (5126, "MAT4")]
    accs = [{"bufferView": i, "componentType": c, "count": len(joints) if i == 3 else len(rows), "type": t}
            for i, (c, t) in enumerate(kinds)]
    views, off = [], 0
    for b in blobs:
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(b)})
        off += len(b)
    nodes = [{"name": n, "translation": [a - b for a, b in zip(at, bones[up][2] if up is not None else (0, 0, 0))],
              "children": [i for i, x in enumerate(bones) if x[1] == k]} for k, (n, up, at) in enumerate(bones)]
    nodes.append({"mesh": 0, "skin": 0})
    js = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": off}], "bufferViews": views, "accessors": accs,
          "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "JOINTS_0": 1, "WEIGHTS_0": 2}}]}], "nodes": nodes,
          "skins": [{"joints": joints, "inverseBindMatrices": 3}],
          "scenes": [{"nodes": [k for k, b in enumerate(bones) if b[1] is None] + [len(bones)]}]}
    pw._glb_write(path, js, b"".join(blobs))


class SkinPullsTest(unittest.TestCase):
    """inspect --skin: what a far-away bone drags along, and faces grown together (skin_pulls), and the cut in skin-fix."""

    BODY = [((x, y, z), {j: 1}) for j, x, y in ((0, 0, 1), (3, .1, 0), (6, -.1, 0)) for z in (0, .05, .1)]

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.f = os.path.join(self.d, "legs.glb")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def pulls(self, rows, body=BODY, **more):
        _legs_glb(self.f, body + rows, **more)
        r = pw.skin_report(self.f)
        self.assertTrue(r["ok"], r["problems"])  # a hint, never a failure
        return r["pulls"], r.get("look", "")

    def test_a_foot_that_follows_the_other_leg(self):
        foot = [((-.09, 0, z), {6: .9, 2: .1}) for z in (0, .01, .02)]
        got, look = self.pulls(foot)
        # shin.L is .3 above and .19 beside the foot: a turn of 60 degrees moves the point by .1 of that distance
        self.assertEqual([(p["bone"], p["drags"], p["verts"]) for p in got["pairs"]], [("thigh.L", "foot.R", 3)])
        self.assertAlmostEqual(got["pairs"][0]["moves"], .1 * math.dist((-.09, 0, .02), (.1, .5, 0)), places=4)
        self.assertAlmostEqual(got["size"], 1.0, places=4)
        self.assertEqual((got["read"], got["fused_faces"]), (12, 0))
        self.assertIn("thigh.L by 60 degrees moves part of foot.R by 5.3%", look)

    def test_blends_beside_the_joint_are_no_drag(self):
        crotch = [((0, .45, z), {4: .5, 1: .3, 0: .2}) for z in (0, .01, .02)]
        knee = [((-.1, .3, z), {5: .5, 4: .5}) for z in (0, .01, .02)]
        got, look = self.pulls(crotch + knee)
        self.assertEqual((got["pairs"], got["fused_faces"], look), ([], 0, ""))

    def test_a_trace_of_weight_is_left_alone(self):
        self.assertEqual(self.pulls([((-.09, 0, z), {6: .995, 2: .005}) for z in (0, .01, .02)])[0]["pairs"], [])

    def test_a_small_part_is_measured_by_its_own_size(self):
        hand = [("hand", None, (0, .5, 0)), ("a1", 0, (0, .505, 0)), ("a2", 1, (0, .52, 0)), ("b1", 0, (.02, .505, 0)), ("b2", 3, (.02, .52, 0))]
        rows = [((0, .54, z), {2: 1}) for z in (0, .001, .002)] + [((.02, .53, z), {4: .85, 2: .15}) for z in (0, .001, .002)]
        got, _ = self.pulls(rows + [((0, y, 0), {0: 1}) for y in (-.5, 0, .5)], body=[], bones=hand)
        self.assertEqual([(p["bone"], p["drags"], p["verts"]) for p in got["pairs"]], [("a2", "b2", 3)])
        self.assertLess(got["pairs"][0]["of_size"], .005)

    def test_strands_of_cloth_side_by_side(self):
        bones = [("hips", None, (0, .5, 0))] + [("skirt_%d_%d" % (s, k), 0 if k == 0 else 3 * s + k, (.1 * s, .5 - .2 * k, 0))
                                                for s in range(2) for k in range(3)]
        rows = [((.05, 0, z), {3: .5, 6: .5}) for z in (0, .01, .02)]
        got, _ = self.pulls(rows, bones=bones)
        self.assertEqual((got["pairs"], got["cloth_strands_left_out"]), ([], 3))
        across = [((.1 * (z > 0), .1, z), {6 if z else 3: 1}) for z in (0, .01, .02)]  # one face from strand to strand
        self.assertEqual(self.pulls(across, bones=bones)[0]["fused_faces"], 0)

    def test_helper_bones_are_no_step(self):
        arm = [("chest", None, (0, .5, 0)), ("upper", 0, (0, .5, 0)), ("upper_twist", 1, (0, .4, 0)), ("upper_twist_0", 2, (0, .4, 0)),
               ("fore", 1, (0, .2, 0)), ("fore_twist", 4, (0, .1, 0)), ("fore_twist_0", 5, (0, .1, 0))]
        rows = [((0, .2, z), {3: .5, 6: .5}) for z in (0, .01, .02)]
        self.assertEqual(self.pulls(rows, bones=arm)[0]["pairs"], [])
        neck = [("arm", None, (0, .5, 0)), ("neck_twist1", 0, (0, .6, 0)), ("neck_twist2", 1, (0, .7, 0)), ("neck_twist3", 2, (0, .8, 0)),
                ("head", 3, (0, .9, 0)), ("x", 0, (0, 0, 0)), ("y", 0, (.1, 0, 0))]
        got, _ = self.pulls([((0, .5, z), {0: .8, 4: .2}) for z in (0, .01, .02)], bones=neck)
        self.assertEqual([(p["bone"], p["drags"]) for p in got["pairs"]], [("head", "arm")])  # they carry the head, so they count

    def test_a_node_outside_the_skin_is_no_step(self):
        chain = [("a", None, (0, .5, 0)), ("x", 0, (0, .5, 0)), ("b", 1, (0, .4, 0)), ("y", 2, (0, .4, 0)), ("c", 3, (0, .3, 0)),
                 ("d", 0, (.1, 0, 0)), ("e", 0, (-.1, 0, 0))]
        rows = [((0, 0, z), {0: .8, 4: .2}) for z in (0, .01, .02)]
        body = [((0, 1, z), {0: 1}) for z in (0, .05, .1)]
        for joints, want in ((None, []), ([0, 2, 4, 5, 6], [])):
            _legs_glb(self.f, body + rows, bones=chain, joints=joints)
            self.assertEqual(pw.skin_report(self.f)["pulls"]["pairs"], want)
        chain[3] = ("y", 2, (0, .35, 0))
        chain[1] = ("x", 0, (0, .45, 0))
        _legs_glb(self.f, body + rows, bones=chain)
        self.assertEqual(len(pw.skin_report(self.f)["pulls"]["pairs"]), 1)

    def test_the_worst_comes_first_and_a_mesh_counts_once(self):
        rows = [((.09, .3, z), {2: .95, 6: .05}) for z in (0, .01, .02)] + [((-.09, 0, z), {6: 1.6, 2: .4}) for z in (0, .01, .02)]
        _legs_glb(self.f, self.BODY + rows)
        got = pw.skin_report(self.f)["pulls"]
        self.assertEqual([p["drags"] for p in got["pairs"]], ["foot.R", "shin.L"])
        self.assertEqual((got["pairs"][0]["weight"], got["pairs"][0]["at"], got["size"]), (.2, [-.09, 0, .02], 1.0))  # weights that add up to 2 are shares all the same
        js, b = pw._glb_read(self.f)
        js["nodes"].append(dict(js["nodes"][-1]))
        js["scenes"][0]["nodes"].append(len(js["nodes"]) - 1)
        self.assertEqual(pw.skin_pulls(js, b)["read"], got["read"])

    def test_a_tenth_of_a_percent_of_the_body_is_nothing(self):
        toes = [("foot", None, (0, 0, 0)), ("a1", 0, (0, .001, 0)), ("a2", 1, (0, .002, 0)), ("b1", 0, (.001, .001, 0)), ("b2", 3, (.001, .002, 0))]
        rows = [((0, .003, z), {2: 1}) for z in (0, .0001, .0002)] + [((.001, .002, z), {4: .6, 2: .4}) for z in (0, .0001, .0002)]
        self.assertEqual(self.pulls(rows, body=[((0, y, 0), {0: 1}) for y in (0, .5, 1)], bones=toes)[0]["pairs"], [])

    def test_faces_that_join_two_feet(self):
        got, look = self.pulls([((-.1, 0, 0), {6: 1}), ((.1, 0, 0), {3: 1}), ((0, 0, .1), {3: 1})])
        self.assertEqual((got["fused_faces"], got["fused"]), (1, [{"bones": ["foot.L", "foot.R"], "faces": 1}]))
        self.assertIn("1 faces join bones far apart", look)

    def test_nothing_to_read(self):
        _legs_glb(self.f, self.BODY)
        js, b = pw._glb_read(self.f)
        for k in range(3):
            js["accessors"][k].pop("bufferView")
        got = pw.skin_pulls(js, b)
        self.assertEqual((got["read"], got["prims_not_read"], got["size"], got["pairs"]), (0, 1, 0.0, []))
        pw._glb_write(self.f, js, b)
        self.assertIn("1 of 1 meshes are compressed", pw.skin_report(self.f)["look"])
        _legs_glb(self.f, self.BODY)
        js, b = pw._glb_read(self.f)
        js["scenes"][0]["nodes"] = [0]  # the mesh stands in no scene
        pw._glb_write(self.f, js, b)
        self.assertIn("in no scene", pw.skin_report(self.f)["look"])

    def test_a_damaged_file_keeps_its_verdict(self):
        def scene(js): js["scene"] = 7
        def joint(js): js["skins"][0]["joints"][3] = 9999
        def cut(js): js["accessors"][0]["count"] = 10 ** 6
        for harm in (scene, joint, cut):
            _legs_glb(self.f, self.BODY)
            js, b = pw._glb_read(self.f)
            harm(js)
            pw._glb_write(self.f, js, b)
            r = pw.skin_report(self.f)
            self.assertEqual((r["ok"], r["verts"], r["pulls"]), (True, 9, None), harm.__name__)
            self.assertIn("damaged", r["look"])

    def test_a_model_without_size(self):
        got, look = self.pulls([((0, 0, 0), {6: .5, 2: .5})] * 3, body=[])
        self.assertEqual((got["pairs"], got["size"], look), ([], 0.0, ""))

    def test_the_cut(self):
        _legs_glb(self.f, self.BODY + [((-.09, 0, z), {6: .9, 2: .1}) for z in (0, .01, .02)])
        out = os.path.join(self.d, "out.glb")
        r = pw.skin_fix(self.f, out, drop_far=".")
        self.assertEqual((r["ok"], r["verts_cut_loose"], r["verts_changed"], r["check"].get("look")), (True, 3, 3, None))
        rows = _skin_rows(out)[2]
        self.assertEqual(rows[9:], [{6: 1.0}] * 3)
        self.assertEqual(rows[:9], [w for _, w in self.BODY])
        self.assertEqual(pw.skin_fix(self.f, out, drop_far=r"\.R$")["verts_cut_loose"], 0)  # only what the named bones drag
        self.assertIn("names none of the bones that drag a far part (thigh.L)", pw.skin_fix(self.f, out, drop_far="Spine")["look"])
        self.assertEqual(pw.skin_fix(self.f, out)["verts_cut_loose"], 0)
        p = subprocess.run([sys.executable, pw.__file__, "skin-fix", self.f, "--out", out, "--drop-far", "thigh"], capture_output=True, text=True)
        self.assertEqual(json.loads(p.stdout)["verts_cut_loose"], 3)


class SkinFixTest(unittest.TestCase):
    """skin-fix (harvest nvlabs-soma-x): limit bones per vertex, drop helper joints into their kept ancestor."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.src = os.path.join(self.d, "in.glb")
        self.out = os.path.join(self.d, "out.glb")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_limit_keeps_strongest_and_renormalizes(self):
        _chain_glb(self.src, [((0, 1, 2, 3, 1, 2), (.05, .4, .3, .15, .06, .04)), ((1, 2), (.5, .5))])
        self.assertFalse(pw.skin_report(self.src)["ok"])
        r = pw.skin_fix(self.src, self.out)
        self.assertTrue(r["ok"], r)
        self.assertEqual((r["verts"], r["verts_over_limit_before"], r["check"]["over_limit"]), (2, 0, 0))
        js, _, rows = _skin_rows(self.out)
        self.assertEqual(sorted(k for k in js["meshes"][0]["primitives"][0]["attributes"] if "_" in k),
                         ["JOINTS_0", "WEIGHTS_0"])
        self.assertEqual(sorted(rows[0]), [0, 1, 2, 3])  # repeated joints summed: arm .46, twist .34
        self.assertAlmostEqual(sum(rows[0].values()), 1.0, places=5)
        self.assertAlmostEqual(rows[0][1], .46 / 1.0, places=5)
        self.assertEqual(rows[1], {1: .5, 2: .5})

    def test_over_limit_cut(self):
        _chain_glb(self.src, [((0, 1, 2, 3), (.1, .2, .3, .4))])
        r = pw.skin_fix(self.src, self.out, max_influences=2)
        self.assertTrue(r["ok"], r)
        _, _, rows = _skin_rows(self.out)
        self.assertEqual(set(rows[0]), {2, 3})
        self.assertAlmostEqual(rows[0][3], .4 / .7, places=5)

    def test_drop_hands_weight_to_kept_ancestor(self):
        _chain_glb(self.src, [((2,), (1.0,)), ((1, 2, 3), (.2, .5, .3))])
        r = pw.skin_fix(self.src, self.out, drop="twist")
        self.assertTrue(r["ok"], r)
        self.assertEqual((r["joints_before"], r["joints_after"], r["dropped"]), (4, 3, ["arm_twist"]))
        js, b, rows = _skin_rows(self.out)
        self.assertEqual(js["skins"][0]["joints"], [1, 2, 4])
        self.assertEqual(rows[0], {1: 1.0})  # all-twist vertex goes to arm, never left unweighted
        self.assertAlmostEqual(rows[1][1], .7, places=5)
        self.assertAlmostEqual(rows[1][2], .3, places=5)  # hand is new index 2
        ibm = pw._glb_accessor(js, b, js["skins"][0]["inverseBindMatrices"])
        self.assertEqual([m[12] for m in ibm], [0, 0, -2])

    def test_normalized_byte_weights_sum_exactly(self):
        _chain_glb(self.src, [((1, 2, 3, 0, 1), (.3, .3, .2, .1, .1))], wtype=5121)
        r = pw.skin_fix(self.src, self.out, max_influences=3)
        self.assertTrue(r["ok"], r)
        js, b, _ = _skin_rows(self.out)
        raw = js["accessors"][js["meshes"][0]["primitives"][0]["attributes"]["WEIGHTS_0"]]
        self.assertEqual(raw["componentType"], 5121)
        w = pw._glb_accessor(js, b, js["meshes"][0]["primitives"][0]["attributes"]["WEIGHTS_0"])[0]
        self.assertAlmostEqual(sum(w), 1.0, places=6)

    def test_refusals(self):
        _chain_glb(self.src, [((1,), (1.0,))])
        self.assertFalse(pw.skin_fix(self.src, self.out, drop=".")["ok"])
        self.assertFalse(pw.skin_fix(self.src, self.out, max_influences=0)["ok"])
        _skin_glb(self.src, [(1, 0, 0, 0)])
        js, b = pw._glb_read(self.src)
        js.pop("skins")
        pw._glb_write(self.src, js, b)
        self.assertFalse(pw.skin_fix(self.src, self.out)["ok"])

    def test_cli(self):
        _chain_glb(self.src, [((0, 1, 2, 3, 1), (.2, .2, .2, .2, .2))])
        code, r = run("skin-fix", self.src, "--out", self.out, "--drop", "twist$", "--max-influences", "4")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["joints_after"], 3)
        self.assertEqual(run("inspect", self.out, "--skin")[0], 0)


def _rig_glb(path, y0=0.0, clips=(("Walk", 0.0),), root_scale=None):
    """A unit box (x/z -0.25..0.25, y y0..y0+1) skinned to a root joint, one clip per (name, root x travel)."""
    blobs = [b"".join(struct.pack("<3f", x, y, z) for x in (-.25, .25) for y in (y0, y0 + 1) for z in (-.25, .25)),
             b"".join(struct.pack("<16f", *[1 if i % 5 == 0 else 0 for i in range(16)]) for _ in range(1)),
             struct.pack("<2f", 0, 1)]
    accs = [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3", "min": [-.25, y0, -.25], "max": [.25, y0 + 1, .25]},
            {"bufferView": 1, "componentType": 5126, "count": 1, "type": "MAT4"},
            {"bufferView": 2, "componentType": 5126, "count": 2, "type": "SCALAR", "min": [0], "max": [1]}]
    anims = []
    for name, dx in clips:
        blobs.append(struct.pack("<6f", 0, 0, 0, dx, 0, 0))
        accs.append({"bufferView": len(blobs) - 1, "componentType": 5126, "count": 2, "type": "VEC3"})
        anims.append({"name": name, "samplers": [{"input": 2, "output": len(accs) - 1}],
                      "channels": [{"sampler": 0, "target": {"node": 1, "path": "translation"}}]})
    views, off = [], 0
    for b in blobs:
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(b)})
        off += len(b)
    binc = b"".join(blobs)
    root = {"name": "Root", "children": [0, 1]}
    if root_scale:
        root["scale"] = root_scale
    js = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(binc)}], "bufferViews": views, "accessors": accs,
          "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
          "nodes": [{"name": "Body", "mesh": 0, "skin": 0}, {"name": "Hips"}, root],
          "skins": [{"joints": [1], "inverseBindMatrices": 1}], "animations": anims, "scenes": [{"nodes": [2]}]}
    pw._glb_write(path, js, binc)


def _walk_glb(path, speed, root=0.0, names=("LeftFoot", "RightFoot"), clip="Walk", mode="LINEAR", lift=0.4, even=True):
    """A box 2 high on a hip with two feet: each stands 0.6 of a 1 s step cycle, running back at `speed` along z, then swings
    forward in an arc. `root` moves the hip along +z at that speed."""
    def foot(t):
        t %= 1.0
        if not even:  # never at one speed for long
            return 0.0, speed * (t - 0.5) ** 2
        if t < 0.6:
            return 0.0, speed * (0.3 - t)
        k = (t - 0.6) / 0.4
        return lift * math.sin(math.pi * k), speed * (-0.3 + 0.6 * k * k * (3 - 2 * k))
    keys = [i / 40.0 for i in range(41)]
    rows = [[(s, y - 1, z) for t in keys for y, z in [foot(t + o)]] for s, o in ((-0.1, 0.0), (0.1, 0.5))]
    rows.append([(0, 1, root * t) for t in keys])
    if mode == "CUBICSPLINE":  # in-tangent, value, out-tangent; the tangents are nonsense on purpose
        rows = [[v for k in row for v in ((9, 9, 9), k, (9, 9, 9))] for row in rows]
    box = [(x, y, z) for x in (-.25, .25) for y in (0, 2) for z in (-.25, .25)]
    blobs = [b"".join(struct.pack("<3f", *v) for v in box), struct.pack("<41f", *keys)] + [b"".join(struct.pack("<3f", *v) for v in r) for r in rows]
    accs = [{"componentType": 5126, "count": 8, "type": "VEC3", "min": [-.25, 0, -.25], "max": [.25, 2, .25]},
            {"componentType": 5126, "count": 41, "type": "SCALAR", "min": [0], "max": [1]}] + [
            {"componentType": 5126, "count": len(r), "type": "VEC3"} for r in rows]
    views, off = [], 0
    for i, b in enumerate(blobs):
        accs[i]["bufferView"] = i
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(b)})
        off += len(b)
    js = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": off}], "bufferViews": views, "accessors": accs,
          "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}], "scenes": [{"nodes": [0, 1]}],
          "nodes": [{"name": "Body", "mesh": 0, "skin": 0}, {"name": "Hips", "children": [2, 3, 4]}] + [{"name": n} for n in names] + [
              {"name": "Head", "translation": [0, 0.8, 0]}],
          "skins": [{"joints": [1, 2, 3, 4]}],
          "animations": [{"name": clip, "samplers": [{"input": 1, "output": 2 + i, "interpolation": mode} for i in range(3)],
                          "channels": [{"sampler": i, "target": {"node": n, "path": "translation"}} for i, n in enumerate((2, 3, 1))]}]}
    pw._glb_write(path, js, b"".join(blobs))


class RigCheckTest(unittest.TestCase):
    """check --rig and normalize (harvest tripo-game-asset, tripo-blender-bridge)."""

    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def rules(self, f):
        code, r = run("check", f, "--rig")
        return {x["rule"]: x["status"] for x in r["results"]}, r

    def test_offset_root_motion_fixture_warns(self):
        s, r = self.rules(os.path.join(FIX, "rig-offset-walk.glb"))
        self.assertEqual(s, {"pivot_grounded": "warn", "clip_roles": "warn", "clip_root_travel": "warn"})
        self.assertEqual(r["rig"]["missing_roles"], ["idle", "run"])
        self.assertAlmostEqual(r["rig"]["root_travel"]["Walk"], 1.0)

    def test_grounded_in_place_fixture_passes(self):
        s, r = self.rules(os.path.join(FIX, "rig-grounded.glb"))
        self.assertEqual(set(s.values()), {"pass"}, r["results"])
        self.assertEqual(r["rig"]["roles"], {"idle": ["Breathing Idle"], "walk": ["walk_cycle"], "run": ["Sprint"]})

    def test_ground_speed_is_the_speed_of_the_planted_foot(self):
        f = os.path.join(self.d, "w.glb")
        for kw, speed, heading in (({"speed": 1.5}, 1.5, 0), ({"speed": -1.2}, 1.2, 180), ({"speed": 1.5, "mode": "CUBICSPLINE"}, 1.5, 0),
                                   ({"speed": 1.5, "names": ("bone_7", "bone_9")}, 1.5, 0), ({"speed": 1.5, "root": 1.5}, 0.0, None),
                                   ({"speed": 1.5, "root": 1.0}, 0.5, 0), ({"speed": 1.5, "lift": 0.01}, 1.5, 0)):
            _walk_glb(f, **kw)
            s, r = self.rules(f)
            got = r["rig"]["ground_speed"]["Walk"]
            self.assertAlmostEqual(got["speed"], speed, delta=0.03, msg=kw)
            if heading is not None:
                self.assertEqual(got["heading"], heading, kw)
            self.assertGreater(got["steady"], 0.5 if "lift" in kw else 0.7, kw)  # a low swing counts with the low moments
            self.assertEqual(s["clip_ground_speed"], "pass")

    def test_ground_speed_only_for_walks_and_runs_with_feet(self):
        f = os.path.join(self.d, "w.glb")
        _walk_glb(f, 1.5, clip="Wave")
        s, r = self.rules(f)
        self.assertNotIn("clip_ground_speed", s)
        self.assertEqual(r["rig"]["ground_speed"], {})
        _walk_glb(f, 1.5)
        js, b = pw._glb_read(f)
        js["skins"][0]["joints"] = [1, 4]  # a hip and a head: nothing to stand on
        pw._glb_write(f, js, b)
        self.assertEqual(self.rules(f)[1]["rig"]["ground_speed"], {})

    def test_ground_speed_names_unsteady_feet_and_survives_damage(self):
        f = os.path.join(self.d, "w.glb")
        _walk_glb(f, 3.0, even=False)
        s, r = self.rules(f)
        self.assertLess(r["rig"]["ground_speed"]["Walk"]["steady"], 0.25)
        self.assertIn("not steady, look at it: Walk", next(x["detail"] for x in r["results"] if x["rule"] == "clip_ground_speed"))
        _walk_glb(f, 1.5)
        js, b = pw._glb_read(f)
        for n in js["nodes"][2:4]:  # a matrix beside the keys: the keys win
            n["matrix"] = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 5, 5, 5, 1]
        pw._glb_write(f, js, b)
        self.assertAlmostEqual(self.rules(f)[1]["rig"]["ground_speed"]["Walk"]["speed"], 1.5, delta=0.03)
        js["accessors"][2]["count"] = 10 ** 6  # keys that are not in the file
        pw._glb_write(f, js, b)
        code, r = run("check", f, "--rig")
        self.assertEqual((code, r["rig"]["ground_speed"]), (0, {}))

    def test_helper_joints_are_no_feet(self):
        named = lambda n: bool(pw.FOOT.search(n) and not pw.NOT_FOOT.search(n))
        for n in ("LeftFoot", "toes.l", "b_LeftFoot01_017", "Troll_L_Foot", "ball_r", "Mikey_Foot", "LeftToeBase"):
            self.assertTrue(named(n), n)
        for n in ("foot_ik.L", "IK_Foot_L", "FootRoll.L", "foot_ctrl", "LeftToe_End", "foot_roll", "Balloon", "KneePoleTarget"):
            self.assertFalse(named(n), n)

    def test_keys_of_a_turn_go_the_short_way(self):
        a, b = (0.0, 0.0, 0.0, 1.0), (0.0, -math.sin(0.1), 0.0, -math.cos(0.1))
        q = pw._key_at([0, 1], [a, b], 0.5, "LINEAR", True)
        self.assertAlmostEqual(abs(q[3]), math.cos(0.05), places=4)
        self.assertEqual(pw._key_at([0, 1], [a, b], 0.9, "STEP", True), a)
        self.assertEqual(pw._key_at([0.5, 1], [a, b], 0.0, "LINEAR", True), a)
        self.assertEqual(pw._key_at([0.5, 1], [a, b], 7.0, "LINEAR", True), b)

    def test_role_synonyms(self):
        roles, other = pw.clip_roles(["Armature|Slash01", "Swim", "Taunt"])
        self.assertEqual((roles, other), ({"attack": ["Armature|Slash01"], "walk": ["Swim"]}, ["Taunt"]))

    def test_normalize_grounds_and_scales_once(self):
        f, o = os.path.join(self.d, "in.glb"), os.path.join(self.d, "out.glb")
        _rig_glb(f, y0=3.0, root_scale=[2, 2, 2])
        code, r = run("normalize", f, "--out", o, "--height", "1.8", "--origin", "bottom")
        self.assertEqual(code, 0, r)
        self.assertEqual(r["before"]["dims"][1], 2.0)
        self.assertAlmostEqual(r["after"]["dims"][1], 1.8, 5)
        self.assertAlmostEqual(r["after"]["min"][1], 0, 6)
        code, r2 = run("normalize", o, "--out", o, "--height", "1.8", "--origin", "bottom")
        js, _ = pw._glb_read(o)
        self.assertEqual(sum(n.get("name") == "pw_normalize" for n in js["nodes"]), 1)
        self.assertAlmostEqual(r2["scale"], 1.0, 6)
        self.assertEqual(self.rules(o)[0]["pivot_grounded"], "pass")

    def test_ground_only_keeps_xz(self):
        f, o = os.path.join(self.d, "in.glb"), os.path.join(self.d, "out.glb")
        _rig_glb(f, y0=-0.5)
        code, r = run("normalize", f, "--out", o, "--ground")
        self.assertEqual((r["after"]["min"], r["scale"]), ([-0.25, 0.0, -0.25], 1.0))


def _wheel_glb(path, segs=32, oval=1.0, tilt=0.0, off=(0.0, 0.0), lugs=0, scale=None, extra=()):
    """A rim (two rings of vertices, radius 0.4, axle along X) on a node named Wheel. oval stretches it along the
    direction `tilt` degrees from +Y toward +Z, off moves it off the pivot in (y, z), lugs raise every other vertex."""
    t = math.radians(tilt)
    pts = []
    for k in range(segs):
        a = 2 * math.pi * k / segs
        r = 0.4 * (1.05 if lugs and k % (segs // lugs) == 0 else 1.0)
        u = (r * math.cos(a) * math.cos(t) + r * math.sin(a) * math.sin(t)) * oval
        w = -r * math.cos(a) * math.sin(t) + r * math.sin(a) * math.cos(t)
        y, z = u * math.cos(t) - w * math.sin(t) + off[0], u * math.sin(t) + w * math.cos(t) + off[1]
        pts += [(-0.1, y, z), (0.1, y, z)]
    meshes = [("Wheel", pts, {"scale": scale} if scale else {})] + list(extra)
    blobs, accs, nodes = [], [], []
    for name, vs, more in meshes:
        blobs.append(b"".join(struct.pack("<3f", *v) for v in vs))
        accs.append({"bufferView": len(accs), "componentType": 5126, "count": len(vs), "type": "VEC3",
                     "min": [min(v[i] for v in vs) for i in range(3)], "max": [max(v[i] for v in vs) for i in range(3)]})
        nodes.append(dict({"name": name, "mesh": len(nodes)}, **more))
    views, o = [], 0
    for b in blobs:
        views.append({"buffer": 0, "byteOffset": o, "byteLength": len(b)})
        o += len(b)
    js = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": o}], "bufferViews": views, "accessors": accs,
          "meshes": [{"primitives": [{"attributes": {"POSITION": i}}]} for i in range(len(nodes))], "nodes": nodes,
          "scenes": [{"nodes": list(range(len(nodes)))}]}
    pw._glb_write(path, js, b"".join(blobs))


class SpinCheckTest(unittest.TestCase):
    """check --spin: pivot on the rim centre and rim not oval (harvest 1ydut24)."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.f = os.path.join(self.d, "wheel.glb")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def spin(self, *more, **wheel):
        _wheel_glb(self.f, **wheel)
        code, r = run("check", self.f, "--spin", *more)
        return {x["rule"]: x["status"] for x in r["results"]}, r, code

    def test_round_wheels_pass_whatever_the_facet_count(self):
        for segs in (12, 32, 5):  # a regular polygon has no second harmonic: facets are not ovality
            s, r, code = self.spin(segs=segs)
            self.assertEqual((s, code), ({"spin_centred": "pass", "spin_round": "pass"}, 0), r)
            self.assertEqual((r["spin"]["nodes"][0]["axis"], r["spin"]["nodes"][0]["ovality"]), ("x", 0.0))
            self.assertIsNone(r["spin"]["nodes"][0]["long_axis"])

    def test_oval_turned_45_degrees_warns_though_its_box_is_square(self):
        s, r, code = self.spin(segs=180, oval=1.03, tilt=45)
        n = r["spin"]["nodes"][0]
        self.assertEqual((s, code), ({"spin_centred": "pass", "spin_round": "warn"}, 0), r)
        self.assertAlmostEqual(n["ovality"], 2 * 0.03 / 2.03, delta=0.0005)  # (long - short) / mean diameter
        self.assertEqual(n["long_axis"], "45 deg from +y toward +z")
        lo, hi = pw.gltf_bounds(*pw._glb_read(self.f))
        self.assertAlmostEqual(hi[1] - lo[1], hi[2] - lo[2], 4)  # the bounding box cannot see this oval
        self.assertEqual(self.spin("--spin-tol", "0.05", segs=180, oval=1.03, tilt=45)[0]["spin_round"], "pass")

    def test_pivot_off_the_rim_centre_warns(self):
        s, r, _ = self.spin(off=(0.0, 0.008))
        n = r["spin"]["nodes"][0]
        self.assertEqual(s, {"spin_centred": "warn", "spin_round": "pass"}, r)
        self.assertAlmostEqual(n["offset_ratio"], 0.02, delta=0.0005)
        self.assertEqual(n["centre"], {"y": 0.0, "z": 0.008})

    def test_lugs_do_not_count_and_node_scale_does(self):
        self.assertEqual(self.spin(segs=64, lugs=8)[0], {"spin_centred": "pass", "spin_round": "pass"})
        s, r, _ = self.spin(scale=[1, 1, 1.03])
        self.assertEqual(s["spin_round"], "warn", r)
        self.assertEqual(r["spin"]["nodes"][0]["long_axis"], "90 deg from +y toward +z")

    def test_node_filter_axis_and_unreadable_input(self):
        body = ("Body", [(x, y, z) for x in (-1, 1) for y in (0, 0.2) for z in (-0.5, 0.5)], {})
        s, r, _ = self.spin(extra=[body])
        self.assertEqual((len(r["spin"]["nodes"]), s["spin_round"]), (2, "warn"))  # a 2 by 1 body is no wheel
        s, r, _ = self.spin("--spin-node", "wheel", extra=[body])
        self.assertEqual(([n["node"] for n in r["spin"]["nodes"]], s["spin_round"]), (["Wheel"], "pass"))
        self.assertEqual(self.spin("--spin", "y")[1]["spin"]["nodes"][0]["axis"], "y")
        s, r, _ = self.spin("--spin-node", "nothing")
        self.assertEqual(s, {"spin_centred": "unchecked", "spin_round": "unchecked"})
        obj = os.path.join(self.d, "wheel.obj")
        with open(obj, "w") as fh:
            fh.write("v 0 0 0")
        code, r = run("check", obj, "--spin")
        self.assertEqual((code, r["ok"]), (1, False))
        self.assertIn("--spin reads .glb", r["error"])


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not found")
class ExposureTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)

    def frame(self, name, src, vf):
        out = os.path.join(self.d, name)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src + ":s=64x36", "-vf", vf,
                        "-frames:v", "1", out], check=True)
        return out

    def test_pass_fail_and_low_key(self):
        grad = "format=rgb24,geq=r='200*X/W*Y/H':g='180*Y/H':b='160*(W-X)/W*Y/H'"
        ok = self.frame("ok.png", "color=c=black", grad)
        hot = self.frame("hot.png", "color=c=black", grad + ",eq=brightness=0.4")
        dark = self.frame("dark.png", "color=c=0x0a0c10", "format=rgb24")
        code, r = run("exposure", ok)
        self.assertEqual(code, 0, r)
        code, r = run("exposure", hot, "--json", os.path.join(self.d, "o.json"))
        self.assertEqual(code, 2, r)
        why = " ".join(r["results"][0]["reasons"])
        self.assertIn("clipped", why)
        self.assertIn("lifted", why)
        self.assertTrue(os.path.isfile(os.path.join(self.d, "o.json")))
        code, r = run("exposure", dark)
        self.assertEqual(code, 0, r)
        self.assertTrue(r["results"][0]["low_key"])
        black = self.frame("black.png", "color=c=black", "format=rgb24")
        code, r = run("exposure", black)
        self.assertEqual(code, 2, r)
        self.assertIn("dead", r["results"][0]["reasons"][0])
        code, r = run("exposure", dark, "--key", "normal")
        self.assertEqual(code, 2, r)


class SpecsTest(unittest.TestCase):
    """harvestwright: viz-verified-spec https://github.com/Aaryan1524/Visualize tier A 2026-12-05"""

    BRIEF = ("# Hatchback\n\n## Verified specs\n- length: 4.34 m | maker spec sheet\n- width: 1.84 m +-3% | maker spec sheet\n"
             "- height: 149 cm | maker spec sheet\n- parts: 1 | one shell\n\n## Must have\n- wheels: 4\n")

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.saved, pw._BACKEND = pw._BACKEND, False  # trimesh or stdlib: fast, no Blender
        self.addCleanup(setattr, pw, "_BACKEND", self.saved)
        self.brief = os.path.join(self.d, "brief.md")
        open(self.brief, "w", encoding="utf-8").write(self.BRIEF)

    def box(self, x, y, z):
        v = [(a, b, c) for a in (0, x) for b in (0, y) for c in (0, z)]
        f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
        p = os.path.join(self.d, "m%d.stl" % len(os.listdir(self.d)))
        with open(p, "wb") as fh:
            fh.write(b"\0" * 80 + struct.pack("<I", len(f)))
            for t in f:
                fh.write(struct.pack("<3f", 0, 0, 0) + b"".join(struct.pack("<3f", *v[i]) for i in t) + b"\0\0")
        return p

    def test_parse_stops_at_next_heading(self):
        rows = pw.parse_specs(self.brief)
        self.assertEqual([r["name"] for r in rows], ["length", "width", "height", "parts"])
        self.assertAlmostEqual(rows[1]["tol"], 0.03)
        self.assertEqual(rows[2]["unit"], "cm")

    def test_pass_and_fail(self):
        code, out = run("specs", self.box(4.34, 1.84, 1.49), "--specs", self.brief)
        self.assertEqual(code, 0, out)
        code, out = run("specs", self.box(4.34, 1.92, 1.49), "--specs", self.brief)  # 4.3% wide, line allows 3%
        self.assertEqual(code, 1)
        self.assertEqual([r["rule"] for r in out["results"] if r["status"] == "fail"], ["width"])

    def test_axis_swap_and_units(self):
        self.assertEqual(run("specs", self.box(4.34, 1.49, 1.84), "--specs", self.brief)[0], 1)  # on its side
        self.assertEqual(run("specs", self.box(4340, 1840, 1490), "--specs", self.brief)[0], 1)
        self.assertEqual(run("specs", self.box(4340, 1840, 1490), "--specs", self.brief, "--unit-scale", "1000")[0], 0)
        self.assertEqual(run("specs", self.box(4.34, 1.84, 1.49), "--specs", self.brief, "--up", "y")[0], 1)

    def test_proportions_and_sources(self):
        code, out = run("specs", self.box(43.4, 18.4, 14.9), "--specs", self.brief, "--proportions")
        self.assertEqual(code, 0, out)
        self.assertAlmostEqual(out["fitted_scale"], 10, places=3)
        self.assertEqual(run("specs", self.box(43.4, 18.4, 25), "--specs", self.brief, "--proportions")[0], 1)
        open(self.brief, "w", encoding="utf-8").write("- height: 1.49 m\n- length: 4.34 m | x\n")
        code, out = run("specs", self.box(4.34, 1.84, 1.49), "--specs", self.brief)
        self.assertEqual(code, 1)
        self.assertEqual({r["rule"]: r["status"] for r in out["results"]}, {"spec_count": "warn", "height": "fail", "length": "pass"})

    def test_no_specs(self):
        open(self.brief, "w", encoding="utf-8").write("# nothing\n")
        self.assertEqual(run("specs", self.box(1, 1, 1), "--specs", self.brief)[0], 2)

    def test_unread_and_unknown_lines_fail(self):
        open(self.brief, "w", encoding="utf-8").write("- length: 4.34 m +/-10% | x\n- lenght: 4.34 m | x\n- height: 1,49 m | x\n")
        code, out = run("specs", self.box(4.0, 1.84, 1.49), "--specs", self.brief)
        self.assertEqual(code, 1)
        self.assertEqual(sum(r["status"] == "fail" for r in out["results"]), 3)


class GenTest(unittest.TestCase):
    """`gen` against a stand-in ComfyUI; the waiting itself is tested in test_comfy_queue.py."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.image = os.path.join(self.d, "cup.png")
        self.out = os.path.join(self.d, "made", "cup.glb")
        with open(self.image, "wb") as f:
            f.write(b"pixels")

    def serve(self, **settings):
        s = Server(**settings)
        self.addCleanup(s.close)
        return s

    def test_gen_saves_the_model(self):
        s = self.serve(pages={"models/checkpoints": pw.HY_SINGLE}, entry=done("gen_1.glb", kind="3d"), files={"gen_1.glb": b"glTF"})
        code, r = run("gen", "--image", self.image, "--no-prep", "--seed", "4", "--host", s.url, "--out", self.out)
        self.assertEqual(code, 0, r)
        with open(self.out, "rb") as f:
            self.assertEqual(f.read(), b"glTF")
        sent = [n["inputs"]["image"] for n in s.graphs[0].values() if n["class_type"] == "LoadImage"]
        self.assertEqual([s.files[name] for name in sent], [b"pixels"])
        self.assertEqual((r["seed"], r["checkpoint"]), (4, pw.HY_SINGLE[0]))

    def test_gen_passes_on_why_a_job_failed(self):
        s = self.serve(pages={"models/checkpoints": pw.HY_SINGLE}, entry=failed(node_type="VAEDecodeHunyuan3D", exception_message="Allocation on device"))
        code, r = run("gen", "--image", self.image, "--no-prep", "--host", s.url, "--out", self.out)
        self.assertEqual((code, r["ok"]), (1, False))
        self.assertIn("VAEDecodeHunyuan3D: Allocation on device", r["error"])

    def test_the_built_in_graph_writes_a_glb_only(self):
        s = self.serve(pages={"models/checkpoints": pw.HY_SINGLE}, entry=done("gen_1.glb", kind="3d"), files={"gen_1.glb": b"glTF"})
        args = ("gen", "--image", self.image, "--no-prep", "--host", s.url, "--out")
        code, r = run(*args, os.path.join(self.d, "cup.obj"))
        self.assertEqual((code, s.graphs), (2, []), r)  # said before the run
        code, r = run(*args, os.path.join(self.d, "cup"))
        self.assertEqual((code, os.path.basename(r["out"])), (0, "cup.glb"), r)

    def test_checkpoints_under_the_names_of_comfyuis_templates(self):
        names = [c.replace(".safetensors", "_fp16.safetensors") for c in (pw.HY_SINGLE[0], pw.HY_MV[0], pw.HY_MV[1])]
        s = self.serve(pages={"models/checkpoints": names}, entry=done("gen_1.glb", kind="3d"), files={"gen_1.glb": b"glTF"})
        for extra, name in (((), names[0]), (("--left", self.image), names[1]), (("--left", self.image, "--turbo"), names[2])):
            code, r = run("gen", "--image", self.image, "--no-prep", "--host", s.url, "--out", self.out, *extra)
            self.assertEqual((code, r.get("checkpoint")), (0, name), r)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "needs Pillow")
    def test_the_cut_out_names_its_model_and_leaves_no_files(self):
        """rembg's own default model is for non-commercial use, so gen never takes the default."""
        from PIL import Image
        Image.new("RGB", (40, 30), (200, 30, 30)).save(self.image)
        used = []

        def new_session(name):
            if name == pw.CUTOUT_MODELS[0]:
                raise ValueError("No session class found")  # an older rembg
            return "session of " + name
        fake = types.SimpleNamespace(new_session=new_session, remove=lambda im, session=None: used.append(session) or im)
        s = self.serve(pages={"models/checkpoints": pw.HY_MV}, entry=failed(node_type="KSampler", exception_message="out of memory"))
        with mock.patch.dict(sys.modules, rembg=fake), mock.patch.object(tempfile, "tempdir", self.d):
            code, r = run("gen", "--image", self.image, "--left", self.image, "--host", s.url, "--out", self.out)
        self.assertEqual((code, used), (1, ["session of u2net"] * 2), r)  # one session for both views
        self.assertEqual(glob.glob(os.path.join(self.d, "pw_gen_*")), [])

    def workflow(self, graph, name="wf.json"):
        with open(os.path.join(self.d, name), "w", encoding="utf-8") as f:
            json.dump(graph, f)
        return f.name

    def test_a_workflow_no_host_can_run_is_not_sent(self):
        nodes = [{"id": 1, "type": "LoadImage", "widgets_values": ["a.png", "image"], "outputs": [{"type": "IMAGE"}]},
                 {"id": 2, "type": "NewSampler", "inputs": [{"name": "image", "type": "IMAGE", "link": 5}], "outputs": [{"type": "MESH"}]},
                 {"id": 3, "type": "SaveGLB", "inputs": [{"name": "mesh", "type": "MESH", "link": 6}]}]
        links = [[5, 1, 0, 2, 0, "IMAGE"], [6, 2, 0, 3, 0, "MESH"]]
        info = {"LoadImage": UiToApi.INFO["LoadImage"], "SaveGLB": {"input": {"required": {"mesh": ["MESH", {}]}}}}
        s = self.serve(pages={"object_info": info}, entry=done("a.glb", kind="3d"), files={"a.glb": b"one"})
        args = ("gen", "--image", self.image, "--host", s.url, "--out", self.out, "--workflow")
        code, r = run(*args, self.workflow({"nodes": nodes, "links": links}))
        self.assertEqual((code, r["tried"][0].get("missing_nodes")), (1, ["NewSampler"]), r)
        code, r = run(*args, self.workflow({"nodes": nodes, "links": links, "definitions": {"subgraphs": [{"id": "NewSampler", "name": "Sample it"}]}}))
        self.assertEqual(code, 1)
        self.assertIn("subgraphs, which pw.py does not convert: Sample it", r["error"])
        self.assertEqual(s.graphs, [])

    INFO = {"LoadImage": UiToApi.INFO["LoadImage"], "SaveGLB": {"input": {"required": {"mesh": ["MESH", {}]}}, "output_node": True},
            "Cut": {"input": {"required": {"image": ["IMAGE", {}]}}}, "RandomNoise": {"input": {"required": {"noise_seed": ["INT", {}]}}},
            "Refine": {"input": {"required": {"noise": ["NOISE", {}], "front": ["IMAGE", {}], "steps": ["INT", {}], "model": [["big.safetensors"], {}],
                                              "size": ["COMBO", {"options": ["512", "1024"]}], "mode": ["COMFY_DYNAMICCOMBO_V3", {"options": [{"key": "udf"}]}]},
                                 "optional": {"top": ["IMAGE", {}]}}}}
    GRAPH = {"1": {"class_type": "LoadImage", "inputs": {"image": "x"}}, "2": {"class_type": "LoadImage", "inputs": {"image": "y"}},
             "3": {"class_type": "Cut", "inputs": {"image": ["2", 0]}}, "4": {"class_type": "RandomNoise", "inputs": {"noise_seed": 1}},
             "5": {"class_type": "Refine", "inputs": {"noise": ["4", 0], "front": ["1", 0], "top": ["3", 0], "steps": 15, "model": "big.safetensors",
                                                      "size": "512", "mode": "udf", "mode.qef": False}},
             "9": {"class_type": "SaveGLB", "inputs": {"mesh": ["5", 0]}}}

    def refine(self, *extra, **settings):
        s = self.serve(pages={"object_info": self.INFO}, **{"entry": done("a.glb", kind="3d"), "files": {"a.glb": b"one"}, **settings})
        with contextlib.redirect_stderr(io.StringIO()) as said:
            code, r = run("gen", "--image", self.image, "--workflow", self.workflow(self.GRAPH), "--host", s.url, "--out", self.out, *extra)
        return code, r, s.graphs[-1] if s.graphs else None, said.getvalue()

    def test_a_workflow_run_is_recorded(self):
        code, r, sent, _ = self.refine("--seed", "7", "--set", "5.steps=20")
        self.assertEqual((code, sent["4"]["inputs"]["noise_seed"]), (0, 7), r)
        with open(os.path.join(self.d, "made", "cup.gen.json"), encoding="utf-8") as f:
            rec = json.load(f)
        self.assertEqual([rec[k] for k in ("models", "seeds", "steps", "sets")],
                         [["big.safetensors"], {"4.noise_seed": 7}, {"5.steps": 20}, ["5.steps=20"]])

    def test_set_and_unset_a_workflows_inputs(self):
        code, r, sent, _ = self.refine("--set", "5.size=1024", "--set", "5.mode.qef=true", "--unset", "5.top")
        self.assertEqual(code, 0, r)
        self.assertEqual({k: sent["5"]["inputs"].get(k) for k in ("size", "mode.qef", "top")}, {"size": "1024", "mode.qef": True, "top": None})
        self.assertEqual((sorted(sent), r["warnings"]), (["1", "4", "5", "9"], []))  # the top view's nodes went with it
        for bad, why in ((("--set", "5.stesp=20"), "node 5 (Refine) has no input stesp"), (("--unset", "8.top"), "no node 8"),
                         (("--steps", "20", "--left", self.image), "--left, --steps: only for the built-in graph")):
            code, r, sent, _ = self.refine(*bad)
            self.assertEqual((bool(code), sent), (True, None), r)
            self.assertIn(why, r["error"])

    def test_one_picture_in_two_places_is_said_before_the_run(self):
        code, r, _, said = self.refine()
        self.assertEqual((code, len(r["warnings"])), (0, 1), r)
        self.assertIn("--image went into nodes 1, 2", said)
        top = os.path.join(self.d, "top.png")
        shutil.copy(self.image, top)
        self.assertEqual(self.refine("--set", "2.image=@" + top)[1]["warnings"], [])

    def test_a_file_of_another_kind_does_not_get_the_name(self):
        both = dict(done(), outputs={"9": {"3d": [{"filename": "s.ply"}, {"filename": "a.glb"}]}})
        code, r, _, _ = self.refine(entry=both, files={"s.ply": b"splat", "a.glb": b"one"})
        self.assertEqual((code, [os.path.basename(p) for p in r["all_outputs"]]), (0, ["cup.glb", "cup_1.ply"]), r)
        os.remove(self.out)
        code, r, _, _ = self.refine(entry=done("s.ply", kind="3d"), files={"s.ply": b"splat"})
        self.assertEqual((code, os.path.basename(r["out"]), os.path.isfile(self.out)), (1, "cup.ply", False), r)
        self.assertIn("made no .glb", r["error"])

    def test_a_host_may_be_given_without_http(self):
        want = ["http://127.0.0.1:8199", "https://box.example"]
        self.assertEqual(pw.comfy_hosts("127.0.0.1:8199/, https://box.example"), want)
        with mock.patch.dict(os.environ, {"POLYWRIGHT_COMFYUI": "127.0.0.1:8199,https://box.example/"}):
            self.assertEqual(pw.comfy_hosts(), want)

    def test_doctor_reads_both_model_folders(self):
        s = self.serve(pages={"system_stats": {"system": {"comfyui_version": "0.48.2"}}, "models/checkpoints": ["sdxl.safetensors", "hunyuan_3d_v2.1.safetensors"],
                              "models/diffusion_models": ["trellis_2_int8_convrot.safetensors", "flux.safetensors"]})
        with mock.patch.object(pw, "backend", lambda: None), mock.patch.object(pw, "blender_candidates", lambda: []):
            r = run("doctor", "--host", s.url)[1]
        self.assertEqual((r["comfyui"][0]["3d_checkpoints"], r["comfyui"][0]["3d_diffusion_models"], r["can"]["gen_image_to_3d"]),
                         (["hunyuan_3d_v2.1.safetensors"], ["trellis_2_int8_convrot.safetensors"], True))

    def test_a_workflow_keeps_every_model_file(self):
        graph = self.workflow({"1": {"class_type": "LoadImage", "inputs": {"image": "x"}}, "9": {"class_type": "SaveGLB", "inputs": {"mesh": ["1", 0]}}})
        entry = dict(done(), outputs={"9": {"3d": [{"filename": "a.glb"}, {"filename": "b.ply"}], "images": [{"filename": "a.png"}]}})
        s = self.serve(pages={"object_info": {"LoadImage": {}, "SaveGLB": {}}}, entry=entry, files={"a.glb": b"one", "b.ply": b"two"})
        code, r = run("gen", "--image", self.image, "--workflow", graph, "--host", s.url, "--out", self.out)
        self.assertEqual(code, 0, r)
        self.assertEqual([os.path.basename(p) for p in r["all_outputs"]], ["cup.glb", "cup_1.ply"])
        s.node_errors = {"9": {"class_type": "SaveGLB", "errors": [{"message": "Required input is missing", "details": "mesh"}]}}
        code, r = run("gen", "--image", self.image, "--workflow", graph, "--host", s.url, "--out", self.out)
        self.assertEqual(code, 1)
        self.assertIn("node 9 (SaveGLB): Required input is missing mesh", r["error"])


class PartDiff(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="pwtest_pd_")
        self.addCleanup(shutil.rmtree, self.d, True)
        self.old = self.glb("old.glb")

    def glb(self, name, move=(), drop=(), extra=(), colour=(1, 0, 0), rename=None, edit=None):
        meshes = []
        for n, x in (("seat", 0), ("leg_a", 3), ("leg_b", 6)) + tuple(extra):
            if n in drop:
                continue
            m = pw.Mesh((rename or {}).get(n, n), colour if n == "seat" else (0, 1, 0))
            m.v, m.f = pw.prism([(x, 0), (x + 1, 0), (x + 1, 1), (x, 1)], 0, 1)
            m.v = [(a, b, c + dict(move).get(n, 0)) for a, b, c in m.v]
            if edit and n in edit:
                edit[n](m)
            meshes.append(m)
        path = os.path.join(self.d, name)
        pw.write_glb(path, meshes)
        return path

    def diff(self, new, *args):
        code, r = run("partdiff", self.old, new, *args)
        return code, [(e["part"], e["code"]) for e in r.get("errors", [])], r

    def test_edit_inside_and_outside_its_scope(self):
        new = self.glb("n.glb", move={"leg_a": .01})
        code, errors, r = self.diff(new, "--allow-change", "leg_*")
        self.assertEqual((code, errors, r["unchanged"]), (0, [], 2))
        self.assertEqual([(c["part"], c["what"]) for c in r["changed"]], [("leg_a", ["geometry"])])
        code, errors, r = self.diff(new, "--allow-change", "seat")
        self.assertEqual((code, errors), (1, [("leg_a", "outside_scope")]))
        self.assertEqual(r["warnings"], [{"part": "seat", "code": "allowed_but_unchanged"}])
        self.assertEqual(self.diff(new)[0], 0)

    def test_removed_added_renamed(self):
        gone = self.glb("n.glb", drop=("leg_b",))
        self.assertEqual(self.diff(gone)[:2], (1, [("leg_b", "removed")]))
        self.assertEqual(self.diff(gone, "--allow-remove", "leg_b")[0], 0)
        more = self.glb("n.glb", extra=(("lamp", 9),))
        self.assertEqual(self.diff(more)[0], 0)
        self.assertEqual(self.diff(more, "--allow-change", "seat")[1], [("lamp", "added")])
        self.assertEqual(self.diff(more, "--allow-change", "lamp")[0], 0)
        r = self.diff(self.glb("n.glb", rename={"leg_b": "leg_b.001"}))[2]
        self.assertEqual(r["errors"], [{"part": "leg_b", "code": "removed", "same_mesh_as": "leg_b.001"}])

    def test_order_and_rounding_are_no_change_but_winding_is(self):
        def shuffled(m):
            n = len(m.v)
            m.v = [tuple(c + 1e-7 for c in p) for p in m.v[::-1]]
            m.f = [tuple(n - 1 - i for i in f[1:] + f[:1]) for f in m.f[::-1]]

        def flipped(m):
            m.f[0] = m.f[0][::-1]
        self.assertEqual(self.diff(self.glb("n.glb", edit={"seat": shuffled}))[2]["unchanged"], 3)
        self.assertEqual(self.diff(self.glb("n.glb", edit={"seat": flipped}), "--allow-change", "leg_a")[1], [("seat", "outside_scope")])

    def test_material_and_holes(self):
        r = self.diff(self.glb("n.glb", colour=(1, 0, .5)))[2]
        self.assertEqual([(c["part"], c["what"]) for c in r["changed"]], [("seat", ["material"])])
        code, _, r = self.diff(self.glb("n.glb", edit={"seat": lambda m: m.f.__delitem__(slice(0, 6))}))
        self.assertEqual((code, {w["code"] for w in r["warnings"]} >= {"triangle_loss", "open_edges_up"}), (0, True), r)

    def test_node_transform_and_baked_transform_are_the_same_part(self):
        js, bin_ = pw._glb_read(self.old)
        js["nodes"][1]["translation"] = [0, 5, 0]
        node, baked = os.path.join(self.d, "node.glb"), self.glb("baked.glb", move={"leg_a": 5})
        pw._glb_write(node, js, bin_)
        code, r = run("partdiff", node, baked)
        self.assertEqual((code, r["unchanged"]), (0, 3), r)

    def test_bad_input(self):
        nan = self.glb("n.glb", move={"seat": float("nan")})
        for args in ((nan,), (os.path.join(self.d, "none.glb"),), (self.old, "--tol", "0"), (self.old, "--tol", "nan")):
            code, _, r = self.diff(*args)
            self.assertTrue(code and r["error"], args)
        with open(os.path.join(self.d, "cut.glb"), "wb") as f:
            f.write(open(self.old, "rb").read()[:200])
        self.assertEqual(self.diff(f.name)[0], 1)
        self.assertEqual(self.diff(self.old, "--allow-change", "sead")[2]["warnings"], [{"pattern": "sead", "code": "matches_no_part"}])

    @unittest.skipUnless(pw.backend(), "Blender not found")
    def test_blender_round_trip_is_unchanged(self):
        again = os.path.join(self.d, "again.blend")
        self.assertEqual(run("convert", self.old, again)[0], 0)
        code, _, r = self.diff(again, "--allow-change", "none")
        self.assertEqual((code, r["read_with"], r["unchanged"]), (0, "blender", 3), r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
