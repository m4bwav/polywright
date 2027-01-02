#!/usr/bin/env python3
"""polywright CLI: 3D model work for AI agents, one JSON object per command.
harvestwright: mm-world-registered-silhouette-gate https://github.com/majidmanzarpour tier - 2026-11-28
harvestwright: mm-export-roundtrip-verify https://github.com/majidmanzarpour tier - 2026-11-28
harvestwright: vast-skintokens https://github.com/VAST-AI-Research/SkinTokens tier - 2026-11-28 (inspect --skin, written fresh)
harvestwright: vast-unirig https://github.com/VAST-AI-Research/UniRig tier - 2026-11-28
harvestwright: louis-e-arnis https://github.com/louis-e/arnis tier A 2026-11-29
harvestwright: tripo-blender-bridge https://github.com/Tripo-Developer/tripo-3d-for-blender tier - 2026-12-01 (normalize)
harvestwright: tripo-game-asset https://github.com/Tripo-Developer/tripo-hermes-plugin tier - 2026-12-01 (check --rig)
harvestwright: nvlabs-soma-x https://github.com/NVlabs/SOMA-X tier - 2026-12-14 (skin-fix, written fresh)
harvestwright: forma-contact-graph https://github.com/wrong-nebula/forma tier - 2026-12-04 (contacts, written fresh)
harvestwright: forma-ref-verify https://github.com/wrong-nebula/forma/tree/main/bench tier - 2026-12-04 (compare, written fresh)

Standard library only (Python 3.9+), Windows, macOS and Linux. Blender does the heavy work through pw_bpy.py;
commands that need it say so in the JSON when Blender is missing instead of crashing.

Commands (python pw.py CMD --help; options and outputs: references/cli.md):
  doctor, inspect, render, light, snap, spritecam, sprite, framecam, scene, match, convert, lods, printable,
  union, 3mf, check, normalize, skin-fix, new, manifest, turnaround, mark, lineup, bpy, gen, place, crowd, duel,
  camplan, overlaps, contacts, compare, partdiff, critique, texture, uvpad, exposure

Environment: POLYWRIGHT_BLENDER (path to blender), POLYWRIGHT_BPY_PYTHON (a Python with the bpy module),
POLYWRIGHT_COMFYUI (comma-separated ComfyUI URLs, default http://127.0.0.1:8188).
"""
# harvestwright: escapement https://github.com/Leonxlnx/escapement tier A 2026-12-03 (exposure)
# harvestwright: hsl-cover https://github.com/humansensinglab/CoVeR tier - 2026-12-01 (render --views auto:N)
# harvestwright: ts-mesh-export https://github.com/threestudio-project/threestudio/blob/main/threestudio/models/exporters/mesh_exporter.py tier - 2026-11-28 (uvpad)
# harvestwright: viz-verified-spec https://github.com/Aaryan1524/Visualize tier A 2026-12-05 (specs)
# harvestwright: 1ydut24 https://old.reddit.com/r/TopologyAI/comments/1ydut24/the_barrier_to_making_games_is_insanely_low_now_i/ tier - 2026-12-08 (check --spin, written fresh)
# harvestwright: geomeshy https://github.com/LucasLuchetta/GeoMeshy tier - 2026-12-22 (partdiff, written fresh)
import argparse
import bisect
import collections
import contextlib
import fnmatch
import glob
import hashlib
import itertools
import json
import math
import os
import platform
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import uuid
import zlib

VERSION = "1.16.0"
HERE = os.path.dirname(os.path.abspath(__file__))
BPY_SCRIPT = os.path.join(HERE, "pw_bpy.py")
SCENE_SCRIPT = os.path.join(HERE, "pw_scene.py")
REFS = os.path.join(os.path.dirname(HERE), "references")
UA = "polywright/%s (+https://github.com/m4bwav/polywright)" % VERSION


def emit(obj, code=0):
    """Print the answer. One with `ok: false` never ends with exit code 0."""
    print(json.dumps(obj, indent=1, default=str))
    return code or int(obj.get("ok") is False)


class Parser(argparse.ArgumentParser):
    """Python before 3.14 refuses a value such as -33.9,151.1 or -1e-05 ("expected one argument"). Subparsers inherit this."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._negative_number_matcher = re.compile(r"-\.?\d")


# -- finding tools

def _version_key(path):
    m = re.findall(r"(\d+)\.(\d+)(?:\.(\d+))?", path)
    if not m:
        return (0, 0, 0)
    a, b, c = m[-1]
    return (int(a), int(b), int(c or 0))


def blender_candidates():
    cands = []
    for env in ("POLYWRIGHT_BLENDER", "BLENDER"):
        if os.environ.get(env):
            cands.append((os.environ[env], "env " + env))
    w = shutil.which("blender")
    if w:
        cands.append((w, "PATH"))
    system = platform.system()
    pats = []
    if system == "Windows":
        roots = set()
        for v in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
            if os.environ.get(v):
                roots.add(os.environ[v])
        for letter in "CDEFGH":
            for pf in ("Program Files", "Program Files (x86)"):
                p = "%s:\\%s" % (letter, pf)
                if os.path.isdir(p):
                    roots.add(p)
        for r in roots:
            pats.append(os.path.join(r, "Blender Foundation", "Blender*", "blender.exe"))
            pats.append(os.path.join(r, "Steam", "steamapps", "common", "Blender", "blender.exe"))
    elif system == "Darwin":
        pats += ["/Applications/Blender*.app/Contents/MacOS/Blender",
                 os.path.expanduser("~/Applications/Blender*.app/Contents/MacOS/Blender")]
    else:
        pats += ["/snap/bin/blender", "/usr/bin/blender", "/usr/local/bin/blender", "/opt/blender*/blender",
                 os.path.expanduser("~/blender*/blender"), os.path.expanduser("~/.local/bin/blender")]
    found = []
    for pat in pats:
        found += glob.glob(pat)
    for p in sorted(set(found), key=_version_key, reverse=True):
        cands.append((p, "install folder"))
    seen, out = set(), []
    for p, src in cands:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen and os.path.isfile(p):
            seen.add(k)
            out.append((p, src))
    return out


def run(cmd, **kw):
    """Start a program and catch its output. It gets no standard input: ffmpeg takes what it finds there for key presses, so in
    `while read f; do python pw.py ...` it ate the list, and a q in it cut a video short with exit code 0."""
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, **kw)


_BACKEND = None


def backend():
    """('blender', path, version) or ('bpy', python, version) or None."""
    global _BACKEND
    if _BACKEND is not None:
        return _BACKEND or None
    py = os.environ.get("POLYWRIGHT_BPY_PYTHON")
    if py:
        try:
            v = run([py, "-c", "import bpy;print(bpy.app.version_string)"], text=True, timeout=120)
            if v.returncode == 0:
                _BACKEND = ("bpy", py, v.stdout.strip().splitlines()[-1])
                return _BACKEND
        except (OSError, subprocess.TimeoutExpired):
            pass
    for path, _src in blender_candidates():
        try:
            v = run([path, "--version"], text=True, timeout=60)
            m = re.search(r"Blender (\d+\.\d+(?:\.\d+)?)", v.stdout or "")
            if m:
                _BACKEND = ("blender", path, m.group(1))
                return _BACKEND
        except (OSError, subprocess.TimeoutExpired):
            continue
    _BACKEND = False
    return None


NOISE = re.compile(r"^(?:\d\d:\d\d\.\d+\s+\w+\s+\|\s+)?(Blender \d|Read prefs|Read blend|Fra:|Saved:|Time:|Info:|Warning: .*unable to open|Blender quit|"
                   r"Color management:|found bundled python|\s*$|register_class|Import finished|Export finished|"
                   r"Writing:|Data are loaded)")


def condense(text, limit=40):
    lines = [ln for ln in (text or "").splitlines() if not NOISE.match(ln)]
    if len(lines) > limit:
        lines = lines[:8] + ["... (%d lines cut) ..." % (len(lines) - limit + 8)] + lines[-(limit - 8):]
    return lines


def run_blender_script(script, script_args, blend=None, timeout=1800):
    be = backend()
    if not be:
        return {"ok": False, "error": "Blender not found. Install Blender (blender.org) or set POLYWRIGHT_BLENDER; `pw.py doctor` shows where it looked."}
    kind, exe, ver = be
    if kind == "blender":
        cmd = [exe, "--background"]
        if blend:
            cmd.append(blend)
        else:
            cmd.append("--factory-startup")
        cmd += ["--python-exit-code", "3", "--python", script, "--"] + script_args
    else:
        cmd = [exe, script, "--"] + script_args
    t0 = time.time()
    try:
        p = run(cmd, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Blender timed out after %ds" % timeout}
    return {"ok": p.returncode == 0, "exit_code": p.returncode, "seconds": round(time.time() - t0, 1),
            "backend": kind, "blender": ver, "stdout": p.stdout, "stderr": p.stderr}


def bpy_action(action, params, timeout=1800, script=BPY_SCRIPT):
    tmp = tempfile.mkdtemp(prefix="pw_")
    pp, rp = os.path.join(tmp, "params.json"), os.path.join(tmp, "result.json")
    with open(pp, "w", encoding="utf-8") as f:
        json.dump(params, f)
    r = run_blender_script(script, [action, pp, rp], timeout=timeout)
    if os.path.isfile(rp):
        with open(rp, encoding="utf-8") as f:
            res = json.load(f)
    else:
        res = {"ok": False, "action": action, "error": r.get("error") or "Blender exited %s without a result" % r.get("exit_code"),
               "log": condense((r.get("stdout") or "") + "\n" + (r.get("stderr") or ""))}
    shutil.rmtree(tmp, ignore_errors=True)
    return res


# -- sprite camera and passes

def _diamond_residual(base, tiles, s, yaw, elev):
    # front->left edge projects to s*tiles*(-cos yaw, -sin(elev) sin yaw); front->right to s*tiles*(sin yaw, -sin(elev) cos yaw)
    f = base["front"]
    se = math.sin(elev)
    pl = (base["left"]["x"] - f["x"], base["left"]["y"] - f["y"])
    pr = (base["right"]["x"] - f["x"], base["right"]["y"] - f["y"])
    el = (-math.cos(yaw), -se * math.sin(yaw))
    er = (math.sin(yaw), -se * math.cos(yaw))
    return pl, pr, el, er


def fit_diamond(base, tiles):
    """Orthographic sprite camera from one ground diamond (front, left, right corners in image pixels, y down) of a
    square footprint of `tiles` tiles: scale (px per tile), yaw and elevation. Coarse-to-fine search over the two
    angles with the scale solved in closed form; stdlib only."""
    best = None

    def score(yaw, elev):
        pl, pr, el, er = _diamond_residual(base, tiles, 0, yaw, elev)
        num = (pl[0] * el[0] + pl[1] * el[1] + pr[0] * er[0] + pr[1] * er[1]) * tiles
        den = (el[0] ** 2 + el[1] ** 2 + er[0] ** 2 + er[1] ** 2) * tiles * tiles
        s = num / den if den else 0.0
        r2 = sum((pl[i] - s * tiles * el[i]) ** 2 + (pr[i] - s * tiles * er[i]) ** 2 for i in range(2))
        return r2, s

    for step, span, centre in ((1.0, None, None), (0.1, 1.5, None), (0.01, 0.15, None)):
        if best is None:
            yaws = [math.radians(d * step) for d in range(0, int(90 / step) + 1)]
            elevs = [math.radians(5 + d * step) for d in range(0, int(84 / step) + 1)]
        else:
            y0, e0 = math.degrees(best[2]), math.degrees(best[3])
            n = int(span / step)
            yaws = [math.radians(y0 + d * step) for d in range(-n, n + 1)]
            elevs = [math.radians(e0 + d * step) for d in range(-n, n + 1)]
        for yaw in yaws:
            for elev in elevs:
                r2, s = score(yaw, elev)
                if best is None or r2 < best[0]:
                    best = (r2, s, yaw, elev)
    r2, s, yaw, elev = best
    return {"px_per_tile": s, "yaw_deg": math.degrees(yaw), "elevation_deg": math.degrees(elev),
            "rms_px": math.sqrt(r2 / 4.0)}


def _collect_bases(node, path, out, tiles_default):
    if isinstance(node, dict):
        size = node.get("size")
        gb = node.get("groundBase")
        name = node.get("buildingId") or node.get("id") or node.get("name") or path
        if isinstance(gb, dict) and all(k in gb for k in ("front", "left", "right")):
            out.append((name, gb, size))
        elif all(k in node for k in ("front", "left", "right")) and isinstance(node.get("front"), dict):
            out.append((path, node, None))
        for k, v in node.items():
            if k == "levelUpgrades" and isinstance(v, list):
                for i, lv in enumerate(v):
                    if isinstance(lv, dict) and isinstance(lv.get("groundBase"), dict):
                        out.append(("%s@L%d" % (name, i + 2), lv["groundBase"], size))
            elif k != "groundBase":
                _collect_bases(v, "%s.%s" % (path, k), out, tiles_default)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _collect_bases(v, "%s[%d]" % (path, i), out, tiles_default)


def cmd_spritecam(a):
    with open(a.bases, encoding="utf-8") as f:
        data = json.load(f)
    found = []
    _collect_bases(data, "", found, a.tiles)
    rows = []
    for name, gb, size in found:
        if size and isinstance(size, dict) and (size.get("x") != a.tiles or size.get("y") != a.tiles):
            continue
        r = fit_diamond(gb, a.tiles)
        r["name"] = name
        rows.append(r)
    good = [r for r in rows if r["rms_px"] <= a.max_rms]
    if not good:
        return emit({"ok": False, "error": "no %dx%d ground diamonds fit within %.1f px (found %d)" %
                     (a.tiles, a.tiles, a.max_rms, len(rows))}, 1)

    def med(k):
        v = sorted(r[k] for r in good)
        return v[len(v) // 2] if len(v) % 2 else (v[len(v) // 2 - 1] + v[len(v) // 2]) / 2
    cam = {"source": "pw.py spritecam over %d of %d %dx%d ground diamonds in %s (rms <= %.1f px)" %
                     (len(good), len(rows), a.tiles, a.tiles, os.path.basename(a.bases), a.max_rms),
           "projection": "orthographic", "yaw_deg": round(med("yaw_deg"), 2),
           "elevation_deg": round(med("elevation_deg"), 2), "px_per_tile": round(med("px_per_tile"), 2),
           "yaw_meaning": "angle of the front-left ground edge from screen-left; front corner at world origin, "
                          "footprint along +X (to the right corner) and +Y (to the left corner)",
           "canvas_px": [a.tiles * a.tile_px, a.tiles * a.tile_px], "render_scale": 8, "tile_m": a.tile_m,
           "footprint_tiles": [a.tiles, a.tiles],
           "footprint_centre_px": [a.tiles * a.tile_px / 2, a.tiles * a.tile_px * 0.68],
           "sun_dir": [-0.75, -0.35, 0.85],
           "spread": {k: [round(min(r[k] for r in good), 2), round(max(r[k] for r in good), 2)]
                      for k in ("yaw_deg", "elevation_deg", "px_per_tile")},
           "per_sprite": {r["name"]: {k: round(r[k], 2) for k in ("px_per_tile", "yaw_deg", "elevation_deg", "rms_px")}
                          for r in rows}}
    if a.like:
        hit = [r for r in rows if r["name"] == a.like]
        if hit:
            gb = next(g for n, g, s in found if n == a.like)
            cam["footprint_centre_px"] = [round((gb["left"]["x"] + gb["right"]["x"]) / 2, 1),
                                          round((gb["left"]["y"] + gb["right"]["y"]) / 2, 1)]
            cam["px_per_tile_like"] = round(hit[0]["px_per_tile"], 2)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(cam, f, indent=2)
    res = {k: v for k, v in cam.items() if k != "per_sprite"}
    res.update(ok=True, action="spritecam", out=a.out,
               next="pw.py sprite <model.blend> --camera %s --out <dir>: renders through this camera" % (a.out or "camera.json"))
    return emit(res)


def line_pass(out_dir):
    """Line art from a sprite render's id, normal and depth passes: an edge where the part, the surface direction
    or the distance jumps. Needs numpy and Pillow; returns None without them."""
    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        return None
    ld = lambda n: np.asarray(Image.open(os.path.join(out_dir, n + ".png")).convert("RGBA")).astype(float) / 255.0
    if not all(os.path.isfile(os.path.join(out_dir, n + ".png")) for n in ("id", "normal", "depth")):
        return None
    idp, nrm, dep = ld("id"), ld("normal"), ld("depth")
    alpha = dep[..., 3] > 0.5

    def jump(arr, thr):
        dx = np.abs(np.diff(arr, axis=1, prepend=arr[:, :1]))
        dy = np.abs(np.diff(arr, axis=0, prepend=arr[:1]))
        m = np.maximum(dx, dy)
        return (m.max(axis=-1) if m.ndim == 3 else m) > thr
    edge = jump(idp[..., :3], 0.2) | jump(nrm[..., :3], 0.25) | jump(dep[..., 0], 0.02)
    inner = np.zeros_like(alpha)
    inner[1:-1, 1:-1] = alpha[1:-1, 1:-1] & alpha[:-2, 1:-1] & alpha[2:, 1:-1] & alpha[1:-1, :-2] & alpha[1:-1, 2:]
    edge = (edge & alpha) | (alpha & ~inner)
    img = np.zeros(dep.shape[:2] + (4,), np.uint8)
    img[..., :3] = 40
    img[..., 3] = edge * 255
    path = os.path.join(out_dir, "line.png")
    Image.fromarray(img).save(path)
    return path


def cmd_sprite(a):
    with open(a.camera, encoding="utf-8") as f:
        cam = json.load(f)
    split = lambda t: [v.strip() for v in (t or "").split(",") if v.strip()]
    params = {"file": os.path.abspath(a.file), "out": os.path.abspath(a.out), "camera": cam,
              "passes": split(a.passes), "frames": a.frames, "frame_passes": split(a.frame_passes),
              "samples": a.samples, "scale": a.scale, "hide": split(a.hide), "gpu": a.gpu, "pos_extent": a.pos_extent}
    if a.footprint_m:
        params["footprint_m"] = floats(a.footprint_m, 2)
    res = bpy_action("sprite", params, timeout=a.timeout)
    if res.get("ok") and "line" in split(a.passes) + ["line"] and not a.no_line:
        res["line"] = line_pass(params["out"]) or "skipped (needs numpy, Pillow and the id, normal, depth passes)"
    if res.get("ok"):
        res["next"] = ("Read the passes at 1x and the beauty at canvas size beside the game's real sprites; paint "
                       "over beauty with Canny of clay as control (an image model with a ControlNet); sprite.json "
                       "carries groundBase, ring rims and ID colours for a geometry check of the painting")
    return emit(res, 0 if res.get("ok") else 1)


def cmd_directions(a):
    split = lambda t: [v.strip() for v in (t or "").split(",") if v.strip()]
    size = [int(v) for v in a.canvas.lower().split("x")]
    size = size * 2 if len(size) == 1 else size
    if len(size) != 2 or min(size) < 8 or a.directions < 1 or a.scale < 1:
        return emit({"ok": False, "error": "--canvas is N or WxH from 8 px up; --directions and --scale start at 1"}, 1)
    params = {"file": os.path.abspath(a.file), "out": os.path.abspath(a.out), "canvas_px": size, "scale": a.scale,
              "directions": a.directions, "offset_deg": a.offset_deg, "front": a.front, "frames": a.frames,
              "passes": split(a.passes), "samples": a.samples, "pad": a.pad, "hide": split(a.hide), "gpu": a.gpu,
              "elevation_deg": 45.0, "sun_dir": [-0.75, -0.35, 0.85], "px_per_m": a.px_per_m, "ground": a.ground,
              "clip": a.clip, "pivot": a.pivot if a.pivot in ("centre", "origin") else floats(a.pivot, 2),
              "once": a.once, "sun_energy": a.sun_energy, "ambient": a.ambient,
              "pivot_px": floats(a.pivot_px, 2) if a.pivot_px else None}
    if a.camera:
        with open(a.camera, encoding="utf-8") as f:
            cam = json.load(f)
        yaw, s = math.radians(cam["yaw_deg"]), cam.get("sun_dir", params["sun_dir"])
        # the fitted camera looks along its yaw; here the camera looks north, so the sun turns with it
        params["sun_dir"] = [s[0] * math.sin(yaw) - s[1] * math.cos(yaw), s[0] * math.cos(yaw) + s[1] * math.sin(yaw), s[2]]
        params["elevation_deg"] = cam["elevation_deg"]
        params["px_per_m"] = a.px_per_m or cam["px_per_tile"] / cam["tile_m"]
    if a.elevation is not None:
        params["elevation_deg"] = a.elevation
    if not 0 < params["elevation_deg"] <= 90:
        return emit({"ok": False, "error": "the camera's elevation is above 0 and at most 90 degrees"}, 1)
    if a.sun_dir:
        params["sun_dir"] = floats(a.sun_dir, 3)
    if a.frame_range:
        params["frame_range"] = floats(a.frame_range, 2)
    if a.parts:
        params["parts"] = dict(v.split("=", 1) if "=" in v else (v.rstrip("_"), v) for v in split(a.parts))
    res = bpy_action("directions", params, timeout=a.timeout)
    if res.get("ok") and res["clipped"]:
        res.update(ok=False, error="the model leaves the canvas (px over each edge in `clipped`): a larger --canvas or "
                                   "a smaller --px-per-m")
    if res.get("ok"):
        res["next"] = ("pixelwright turns the folder into one pixel art sheet: pxw.py rendersheet %s <outdir>. Without "
                       "it, downscale every image by render_scale with one shared palette and keep pivot_px" % a.out)
    return emit(res, 0 if res.get("ok") else 1)


def cmd_project(a):
    def pose(v):
        """POSE:picture[:prefix,prefix], minding a Windows drive letter in the path."""
        m = re.match(r"(\d+):(.+?\.(?:png|webp|jpe?g|tiff?))(?::(.*))?$", v, re.I)
        if not m:
            raise ValueError("%s is not KEYFRAME:picture.png[:prefix,...]" % v)
        return {"frame": int(m[1]), "image": os.path.abspath(m[2]), "prefixes": [q for q in (m[3] or "").split(",") if q]}
    try:
        layers, glows = [pose(v) for v in a.layer], []
        for v in a.glow:
            prefix, _, rest = v.partition("=")
            glows.append({**pose(rest), "prefix": prefix})
    except ValueError as e:
        return emit({"ok": False, "error": str(e)}, 1)
    for p in [v["image"] for v in layers + glows] + [a.file, os.path.join(a.renders, "directions.json")]:
        if not os.path.isfile(p):
            return emit({"ok": False, "error": "no such file: %s" % p}, 1)
    if not a.out.lower().endswith(".blend"):
        return emit({"ok": False, "error": "--out is a .blend"}, 1)
    res = bpy_action("project", {"file": os.path.abspath(a.file), "renders": os.path.abspath(a.renders), "layers": layers,
                                 "glows": glows, "out": os.path.abspath(a.out)}, timeout=a.timeout)
    if res.get("ok"):
        res["next"] = ("render the poses with the same camera: pw.py directions %s --pivot-px X,Y --px-per-m ... --once; "
                       "the paint holds its own light, so sun and ambient change nothing" % a.out)
    return emit(res, 0 if res.get("ok") else 1)


# -- scene illustrations

def pinhole(pos, target, lens_mm, size, sensor_mm=36.0):
    """A perspective camera as Blender builds one from a position, an aim point and a lens (+Z up, sensor fit AUTO:
    the sensor spans the longer image side). Returns project(point) -> (x, y, depth): x and y as fractions of the
    image from its top-left corner, depth along the view axis in metres; x and y are None behind the camera.
    Returns None when the aim is straight up or down."""
    d = [target[i] - pos[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    rn = math.hypot(d[0], d[1])
    if n == 0 or rn < 1e-9 * n:
        return None
    f = [v / n for v in d]
    r = [d[1] / rn, -d[0] / rn, 0.0]  # forward x world up
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    w, h = size
    k = lens_mm / sensor_mm * max(w, h)

    def project(p):
        q = [p[i] - pos[i] for i in range(3)]
        z = sum(q[i] * f[i] for i in range(3))
        if z <= 1e-6:
            return None, None, z
        x = sum(q[i] * r[i] for i in range(3)) / z
        y = sum(q[i] * u[i] for i in range(3)) / z
        return 0.5 + k * x / w, 0.5 - k * y / h, z
    return project


def _axis(spec, what):
    """A search axis: a number (fixed) or [low, high, step]."""
    if isinstance(spec, (int, float)):
        return [float(spec)]
    lo, hi, step = (float(v) for v in spec)
    if step <= 0 or hi < lo:
        raise ValueError("%s: [low, high, step] needs low <= high and step > 0, got %s" % (what, spec))
    return [lo + i * step for i in range(int(round((hi - lo) / step)) + 1)]


def framecam(prob, top=3, max_evals=3_000_000):
    """Grid-search perspective cameras for a scene illustration: every named point in `boxes` must land in its
    screen box (x and y fraction ranges, y down), every `keep_in_frame` point inside the frame (less `margin`),
    every `keep_out_of_bands` point outside every band (the UI's text areas), all in front of the camera. Among the
    cameras that pass, the biggest `size_measure` wins (two points' screen distance in pixels). Returns
    (cameras, stats) or raises ValueError with what blocked the search."""
    pts = {k: [float(c) for c in v] for k, v in prob["points"].items()}
    w, h = prob.get("size", [1920, 1080])
    sensor = float(prob.get("sensor_mm", 36.0))
    boxes = prob.get("boxes", {})
    keep_in = prob.get("keep_in_frame", [])
    bands = prob.get("bands", [])
    keep_out = prob.get("keep_out_of_bands", [])
    measure = prob.get("size_measure")
    margin = float(prob.get("margin", 0.0))
    names = set(boxes) | set(keep_in) | set(keep_out) | set(measure or [])
    unknown = sorted(names - set(pts))
    if unknown:
        raise ValueError("unknown point names %s (points has %s)" % (unknown, sorted(pts)))
    if not measure or len(measure) != 2:
        raise ValueError("size_measure must name two points (their screen distance is maximised)")
    s = prob["search"]
    grid = {"pos": [_axis(v, "search.pos[%d]" % i) for i, v in enumerate(s["pos"])],
            "target": [_axis(v, "search.target[%d]" % i) for i, v in enumerate(s["target"])],
            "lens": _axis(s.get("lens_mm", 35), "search.lens_mm")}
    count = 1
    for ax in grid["pos"] + grid["target"] + [grid["lens"]]:
        count *= len(ax)
    if count > max_evals:
        raise ValueError("search has %d cameras, over the %d limit: use coarser steps, then search again around "
                         "the best" % (count, max_evals))
    rules = (["front"] + ["box:" + n for n in boxes] + ["in_frame:" + n for n in keep_in]
             + ["out_of_bands:" + n for n in keep_out])
    alone = dict.fromkeys(rules, 0)
    hits = []
    for px in grid["pos"][0]:
        for py in grid["pos"][1]:
            for pz in grid["pos"][2]:
                for tx in grid["target"][0]:
                    for ty in grid["target"][1]:
                        for tz in grid["target"][2]:
                            pos, tgt = (px, py, pz), (tx, ty, tz)
                            # the projection scales about the centre with the lens: project once at 36 mm
                            proj = pinhole(pos, tgt, sensor, (w, h), sensor)
                            if proj is None:
                                continue
                            base = {n: proj(pts[n]) for n in names}
                            for lens in grid["lens"]:
                                ok = _framecam_rules(base, lens / sensor, boxes, keep_in, bands, keep_out, margin, alone)
                                if ok:
                                    a, b = (base[m] for m in measure)
                                    size = lens / sensor * math.hypot((a[0] - b[0]) * w, (a[1] - b[1]) * h)
                                    hits.append((size, pos, tgt, lens))
    stats = {"searched": count, "passed": len(hits), "passed_alone": alone}
    if not hits:
        never = [r for r in rules if alone[r] == 0]
        rare = min(rules, key=lambda r: alone[r])
        raise ValueError("no camera in the search meets every rule; %s (%d of %d cameras pass it alone); widen the "
                         "search or relax the rule" % (("never met: " + ", ".join(never)) if never else
                                                       "rarest: " + rare, alone[rare], count))
    hits.sort(key=lambda t: -t[0])
    steps = [ax[1] - ax[0] for ax in grid["pos"] if len(ax) > 1]
    spread = 1.5 * max(steps) if steps else 0.0
    chosen = []
    for size, pos, tgt, lens in hits:
        if spread == 0 or all(math.dist(pos, c[1]) > spread for c in chosen):
            chosen.append((size, pos, tgt, lens))
        if len(chosen) == top:
            break
    best = chosen[0]
    values = list(best[1]) + list(best[2]) + [best[3]]
    labels = ["pos.x", "pos.y", "pos.z", "target.x", "target.y", "target.z", "lens_mm"]
    stats["best_at_search_edge"] = [lab for lab, ax, v in zip(labels, grid["pos"] + grid["target"] + [grid["lens"]], values)
                                    if len(ax) > 1 and v in (ax[0], ax[-1])]
    cams = []
    for size, pos, tgt, lens in chosen:
        proj = pinhole(pos, tgt, lens, (w, h), sensor)
        cams.append({"pos": [round(v, 3) for v in pos], "target": [round(v, 3) for v in tgt], "lens_mm": round(lens, 2),
                     "size_px": round(size, 1),
                     "points_frac": {n: [round(v, 4) for v in proj(pts[n])[:2]] if proj(pts[n])[0] is not None else None
                                     for n in sorted(names)}})
    return cams, stats


def _framecam_rules(base, zoom, boxes, keep_in, bands, keep_out, margin, alone):
    """Check one camera; count each rule it passes in `alone` (to say which rule blocks a search)."""
    def at(n):
        x, y, z = base[n]
        if x is None:
            return None
        return 0.5 + (x - 0.5) * zoom, 0.5 + (y - 0.5) * zoom
    ok = all(base[n][0] is not None for n in base)
    alone["front"] += ok
    for n, b in boxes.items():
        p = at(n)
        good = p is not None and b["x"][0] <= p[0] <= b["x"][1] and b["y"][0] <= p[1] <= b["y"][1]
        alone["box:" + n] += good
        ok = ok and good
    for n in keep_in:
        p = at(n)
        good = p is not None and margin <= p[0] <= 1 - margin and margin <= p[1] <= 1 - margin
        alone["in_frame:" + n] += good
        ok = ok and good
    for n in keep_out:
        p = at(n)
        good = p is not None and not any(b["x"][0] <= p[0] <= b["x"][1] and b["y"][0] <= p[1] <= b["y"][1] for b in bands)
        alone["out_of_bands:" + n] += good
        ok = ok and good
    return ok


def cmd_framecam(a):
    try:
        with open(a.problem, encoding="utf-8") as f:
            prob = json.load(f)
        cams, stats = framecam(prob, top=a.top, max_evals=a.max_evals)
    except (OSError, KeyError, ValueError, TypeError) as e:
        return emit({"ok": False, "action": "framecam", "error": "%s%s" % ("missing key " if isinstance(e, KeyError) else "", e)}, 1)
    presets = {"%s_%d" % (a.name, i + 1): c for i, c in enumerate(cams)}
    if a.out:
        doc = {}
        if os.path.isfile(a.out):
            with open(a.out, encoding="utf-8") as f:
                doc = json.load(f)
        doc.setdefault("cameras", {}).update(presets)
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1)
    return emit({"ok": True, "action": "framecam", "out": a.out, "cameras": presets, **stats,
                 "hint": ("the best camera sits on the edge of the search in %s: widen it there"
                          % ", ".join(stats["best_at_search_edge"])) if stats["best_at_search_edge"] else None,
                 "next": "pw.py scene <scene.blend> --cameras %s --camera %s_1 --out <dir> --passes clay: read the clay "
                         "of each before the full passes" % (a.out or "cameras.json", a.name)})


SCENE_PASSES = ("clay", "beauty", "depth", "normal", "id")


def sky_pass(out_dir, top, horizon):
    """Repaint the sky of a scene's beauty with a vertical gradient (top colour overhead to horizon colour at the
    lowest sky row) through the id pass's alpha, 1 px feather. Writes beauty_sky.png; needs numpy and Pillow."""
    try:
        import numpy as np
        from PIL import Image, ImageFilter
    except ImportError:
        return None
    paths = [os.path.join(out_dir, n + ".png") for n in ("beauty", "id")]
    if not all(os.path.isfile(p) for p in paths):
        return None
    beauty = np.asarray(Image.open(paths[0]).convert("RGB")).astype(float)
    ida = Image.open(paths[1]).convert("RGBA").split()[3]
    sky = 1.0 - np.asarray(ida.filter(ImageFilter.GaussianBlur(1.0))).astype(float)[..., None] / 255.0
    h = beauty.shape[0]
    rows = np.flatnonzero((np.asarray(ida) == 0).mean(axis=1) > 0.02)
    low = rows.max() + 1 if rows.size else h // 2
    t = np.clip(np.arange(h) / max(1, low), 0, 1)[:, None, None] ** 1.6
    grad = np.array(top, float) * (1 - t) + np.array(horizon, float) * t
    out = beauty * (1 - sky) + np.broadcast_to(grad, beauty.shape) * sky
    path = os.path.join(out_dir, "beauty_sky.png")
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(path)
    return path


def cmd_scene(a):
    split = lambda t: [v.strip() for v in (t or "").split(",") if v.strip()]
    try:
        with open(a.cameras, encoding="utf-8") as f:
            cams = json.load(f)
    except (OSError, ValueError) as e:
        return emit({"ok": False, "action": "scene", "error": "cannot read %s: %s" % (a.cameras, e)}, 2)
    presets = cams.get("cameras") or {}
    if a.camera not in presets:
        return emit({"ok": False, "action": "scene", "error": "no camera %r in %s" % (a.camera, a.cameras),
                     "known": sorted(presets)}, 2)
    preset = presets[a.camera]
    problems = ["camera %s has no %s" % (a.camera, k) for k in ("pos", "target") if len(preset.get(k) or []) != 3]
    try:
        size = [int(v) for v in a.size.lower().split("x")]
        if len(size) != 2 or min(size) < 8:
            raise ValueError
    except ValueError:
        problems.append("--size must be WxH, such as 1280x720")
        size = None
    passes = split(a.passes)
    bad = [p for p in passes if p not in SCENE_PASSES]
    if bad or not passes:
        problems.append("unknown pass %s (%s)" % (",".join(bad) or "none given", ", ".join(SCENE_PASSES)))
    sky = None
    if a.sky:
        try:
            sky = [floats(v, 3) for v in a.sky.split(":")]
            if len(sky) != 2:
                raise ValueError
        except ValueError:
            problems.append("--sky must be TOP:HORIZON as R,G,B:R,G,B (0-255)")
    if problems:
        return emit({"ok": False, "action": "scene", "error": "; ".join(problems)}, 2)
    params = {"file": os.path.abspath(a.file), "out": os.path.abspath(a.out), "camera_name": a.camera, "camera": preset,
              "sun": cams.get("sun"), "world": cams.get("sky"), "size": size, "passes": passes, "samples": a.samples,
              "hide": split(a.hide), "gpu": a.gpu, "keep_lights": a.keep_lights}
    res = bpy_action("scene", params, timeout=a.timeout, script=SCENE_SCRIPT)
    if res.get("ok") and not a.no_line:
        res["line"] = line_pass(params["out"]) or "skipped (needs numpy, Pillow and the id, normal, depth passes)"
    if res.get("ok") and sky:
        res["sky"] = sky_pass(params["out"], *sky) or "skipped (needs numpy, Pillow and the beauty and id passes)"
    if res.get("ok"):
        res["next"] = ("Read clay and depth first: is the hero where framecam put it, does the depth pass have contrast "
                       "near the hero? Then paint beauty (or clay) with depth or line as control at this size, and "
                       "gate the painting against scene.json (ring rims, points, id colours)")
    return emit(res, 0 if res.get("ok") else 1)


# -- doctor

PY_MODULES = ["numpy", "PIL", "trimesh", "manifold3d", "pymeshlab", "open3d", "scipy", "shapely", "xatlas",
              "pygltflib", "build123d", "cadquery", "rembg"]
CLIS = ["gltf-transform", "gltfpack", "npx", "colmap", "openscad", "meshlab", "ffmpeg", "glomap",
        "bambu-studio", "prusa-slicer", "orca-slicer", "freecadcmd", "usdzconvert", "assimp"]
MODELS_3D = re.compile(r"hunyuan_?3d|trellis|pixal3d|direct3d|triposplat|triposg|idol|ultratex|ultrashape|sf3d|spar3d|step1x", re.I)


def comfy_hosts(explicit=None):
    given = explicit or os.environ.get("POLYWRIGHT_COMFYUI") or "http://127.0.0.1:8188"
    hosts = [h.strip().rstrip("/") for h in given.split(",") if h.strip()]
    return [h if "://" in h else "http://" + h for h in hosts]  # a bare 127.0.0.1:8199 read as a server that is down


def http_json(url, data=None, timeout=10, headers=None):
    h = {"User-Agent": UA}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def cmd_doctor(a):
    import importlib.util
    res = {"polywright": VERSION, "os": platform.platform(), "python": sys.version.split()[0]}
    be = backend()
    res["blender"] = {"backend": be[0], "path": be[1], "version": be[2]} if be else None
    res["blender_candidates"] = [p for p, _ in blender_candidates()]
    res["python_modules"] = {m: bool(importlib.util.find_spec(m)) for m in PY_MODULES}
    clis = {c: shutil.which(c) for c in CLIS}
    if platform.system() == "Windows":
        for c, rel in (("bambu-studio", r"Bambu Studio\bambu-studio.exe"), ("prusa-slicer", r"Prusa3D\PrusaSlicer\prusa-slicer-console.exe"),
                       ("orca-slicer", r"OrcaSlicer\orca-slicer.exe")):
            if not clis[c]:
                for root in ("C:\\Program Files", "D:\\Program Files"):
                    if os.path.isfile(os.path.join(root, rel)):
                        clis[c] = os.path.join(root, rel)
    res["clis"] = {k: v for k, v in clis.items() if v}
    res["clis_missing"] = [k for k, v in clis.items() if not v]
    hosts = []
    for h in comfy_hosts(a.host):
        info = {"url": h, "up": False}
        try:
            st = http_json(h + "/system_stats", timeout=4)
            info["up"] = True
            info["comfyui"] = st.get("system", {}).get("comfyui_version")
            for key, folder in (("3d_checkpoints", "checkpoints"), ("3d_diffusion_models", "diffusion_models")):
                info[key] = [c for c in http_json(h + "/models/" + folder, timeout=6) if MODELS_3D.search(c)]
        except Exception as e:  # down, refused or not ComfyUI
            info["error"] = str(e)[:120]
        hosts.append(info)
    res["comfyui"] = hosts
    can = {"inspect_render_convert_printable": bool(be),
           "inspect_fallback": res["python_modules"]["trimesh"],
           "gen_image_to_3d": any(h.get("3d_checkpoints") or h.get("3d_diffusion_models") for h in hosts),
           "texture_maps": res["python_modules"]["numpy"] and res["python_modules"]["PIL"],
           "place": True}
    res["can"] = can
    res["next"] = []
    if not be:
        res["next"].append("Install Blender 4.5 LTS or newer (5.2 LTS preferred) or set POLYWRIGHT_BLENDER to blender(.exe)")
    if not can["gen_image_to_3d"]:
        res["next"].append("For local image-to-3D: ComfyUI with the Hunyuan3D-2 checkpoints, or a hosted generator (see polywright-generate)")
    return emit(res)


# -- inspect (with stdlib fallback)

def glb_quick(path):
    """Counts and bounds from a .glb without any library (accessor min/max)."""
    with open(path, "rb") as f:
        magic, _ver, _len = struct.unpack("<4sII", f.read(12))
        if magic != b"glTF":
            raise ValueError("not a GLB")
        clen, ctype = struct.unpack("<I4s", f.read(8))
        g = json.loads(f.read(clen).decode("utf-8"))
    acc = g.get("accessors", [])
    tris, lo, hi = 0, [math.inf] * 3, [-math.inf] * 3
    for m in g.get("meshes", []):
        for pr in m.get("primitives", []):
            pos = acc[pr["attributes"]["POSITION"]]
            if pr.get("indices") is not None:
                tris += acc[pr["indices"]]["count"] // 3
            else:
                tris += pos["count"] // 3
            if "min" in pos:
                lo = [min(lo[i], pos["min"][i]) for i in range(3)]
                hi = [max(hi[i], pos["max"][i]) for i in range(3)]
    return {"tris": tris, "meshes": len(g.get("meshes", [])), "nodes": len(g.get("nodes", [])),
            "materials": [m.get("name", "") for m in g.get("materials", [])],
            "images": len(g.get("images", [])), "dims_mesh_space": [round(hi[i] - lo[i], 5) for i in range(3)] if lo[0] != math.inf else None,
            "note": "stdlib read: node transforms ignored, no topology checks; install Blender or trimesh for more"}


def stl_quick(path):
    with open(path, "rb") as f:
        head = f.read(84)
        n = struct.unpack("<I", head[80:84])[0]
        size = os.path.getsize(path)
        if 84 + n * 50 != size:
            raise ValueError("ASCII STL; install trimesh or Blender to inspect it")
        lo, hi = [math.inf] * 3, [-math.inf] * 3
        for _ in range(n):
            rec = f.read(50)
            v = struct.unpack("<12f", rec[:48])
            for k in range(3):
                for i in range(3):
                    c = v[3 + k * 3 + i]
                    if c < lo[i]:
                        lo[i] = c
                    if c > hi[i]:
                        hi[i] = c
    return {"tris": n, "dims": [round(hi[i] - lo[i], 5) for i in range(3)], "note": "stdlib read; no topology checks"}


def trimesh_inspect(path):
    import trimesh
    sc = trimesh.load(path, force="scene")
    geoms = list(sc.dump()) if hasattr(sc, "dump") else [sc]
    tris = sum(len(g.faces) for g in geoms if hasattr(g, "faces"))
    lo, hi = sc.bounds if sc.bounds is not None else ([0, 0, 0], [0, 0, 0])
    wt = all(getattr(g, "is_watertight", False) for g in geoms) and bool(geoms)
    res = {"backend": "trimesh", "objects": len(geoms), "tris": int(tris), "dims": [round(float(hi[i] - lo[i]), 5) for i in range(3)],
           "watertight": wt}
    if wt:
        res["volume"] = round(float(sum(g.volume for g in geoms)), 6)
        res["parts"] = int(sum(len(g.split(only_watertight=False)) for g in geoms))
    return res


def inspect_file(path, fast=False, thickness_min=None, thickness_samples=20000, topology=False, interior=False, interior_grid=256):
    if not os.path.isfile(path):
        return {"ok": False, "error": "file not found: %s" % path}
    ext = os.path.splitext(path)[1].lower()
    if backend() and ext != ".3mf":
        params = {"file": os.path.abspath(path), "deep": not fast, "topology": topology, "interior": interior,
                  "interior_grid": interior_grid}
        if thickness_min:
            params.update(thickness_min=thickness_min, thickness_samples=thickness_samples)
        res = bpy_action("inspect", params)
        res.setdefault("backend", "blender")
    else:
        try:
            import trimesh  # noqa: F401
            res = trimesh_inspect(path)
            res["ok"] = True
        except ImportError:
            try:
                res = glb_quick(path) if ext == ".glb" else stl_quick(path) if ext == ".stl" else None
                if res is None:
                    return {"ok": False, "error": "no Blender and no trimesh: cannot read %s" % ext}
                res["ok"] = True
                res["backend"] = "stdlib"
            except (ValueError, struct.error, OSError) as e:
                return {"ok": False, "error": str(e)}
        except Exception as e:
            return {"ok": False, "error": "trimesh failed: %s" % e}
        if topology:
            res["topology"] = None
            res["topology_note"] = "the topology report needs Blender (pw.py doctor)"
        if interior:
            res["interior_faces"] = None
            res["interior_note"] = "the interior-face count needs Blender (pw.py doctor)"
    res["file_bytes"] = os.path.getsize(path)
    return res


SKIN_COMP = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
SKIN_NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def _glb_read(path):
    """Return (gltf json, binary chunk) of a .glb, or of a .gltf with an external or data-URI buffer 0."""
    import base64
    raw = open(path, "rb").read()
    if raw[:4] == b"glTF":
        off, js, bin_ = 12, None, b""
        while off + 8 <= len(raw):
            ln, kind = struct.unpack_from("<II", raw, off)
            chunk = raw[off + 8:off + 8 + ln]
            if kind == 0x4E4F534A:
                js = json.loads(chunk.decode("utf-8"))
            elif kind == 0x004E4942:
                bin_ = chunk
            off += 8 + ln
        return js, bin_
    js = json.loads(raw.decode("utf-8"))
    uri = (js.get("buffers") or [{}])[0].get("uri", "")
    if uri.startswith("data:"):
        return js, base64.b64decode(uri.split(",", 1)[1])
    return js, open(os.path.join(os.path.dirname(path), uri), "rb").read() if uri else b""


def _glb_accessor(js, bin_, idx):
    acc = js["accessors"][idx]
    if "bufferView" not in acc:
        return []
    bv = js["bufferViews"][acc["bufferView"]]
    fmt, size = SKIN_COMP[acc["componentType"]]
    n = SKIN_NCOMP[acc["type"]]
    stride = bv.get("byteStride") or size * n
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    norm = acc.get("normalized") and fmt != "f"
    scale = {"B": 255.0, "H": 65535.0, "b": 127.0, "h": 32767.0}.get(fmt, 1.0)
    out = []
    for i in range(acc["count"]):
        v = struct.unpack_from("<%d%s" % (n, fmt), bin_, base + i * stride)
        out.append(tuple(x / scale for x in v) if norm else v)
    return out


def skin_report(path, max_influences=4, tol=0.01):
    """Check auto-rig output (UniRig, SkinTokens, Mixamo, AccuRIG) in a glTF: per-vertex influences above
    max_influences, vertices with no weight, weight sums off 1 by more than tol, root bone offset, and vertices that
    follow a far-away bone (`pulls`, a hint to look at, never a failure)."""
    try:
        js, bin_ = _glb_read(path)
    except (OSError, ValueError, KeyError) as e:
        return {"ok": False, "error": "cannot read glTF: %s" % e}
    skins = js.get("skins") or []
    res = {"ok": True, "file": path, "skins": len(skins), "joints": sum(len(s.get("joints", [])) for s in skins),
           "skinned_prims": 0, "verts": 0, "max_influences_seen": 0, "over_limit": 0, "unweighted": 0,
           "bad_sum": 0, "limit": max_influences, "problems": []}
    if not skins:
        res["ok"] = False
        res["problems"].append("no skin: the file carries no armature weights")
        return res
    for mesh in js.get("meshes", []):
        for prim in mesh.get("primitives", []):
            at = prim.get("attributes", {})
            sets = sorted(k for k in at if k.startswith("WEIGHTS_"))
            if not sets:
                continue
            res["skinned_prims"] += 1
            cols = [_glb_accessor(js, bin_, at[k]) for k in sets]
            for row in zip(*cols):
                w = [x for part in row for x in part]
                res["verts"] += 1
                used = sum(1 for x in w if x > 1e-4)
                total = sum(w)
                res["max_influences_seen"] = max(res["max_influences_seen"], used)
                if used > max_influences:
                    res["over_limit"] += 1
                if total <= 1e-6:
                    res["unweighted"] += 1
                elif abs(total - 1.0) > tol:
                    res["bad_sum"] += 1
    nodes = js.get("nodes", [])
    root = skins[0].get("skeleton", (skins[0].get("joints") or [None])[0])
    if root is not None and root < len(nodes):
        t = nodes[root].get("translation", [0, 0, 0])
        res["root_offset"] = round(math.sqrt(sum(c * c for c in t)), 4)
    if res["over_limit"]:
        res["problems"].append("%d verts use more than %d bones (Roblox and most mobile targets drop the extra)"
                               % (res["over_limit"], max_influences))
    if res["unweighted"]:
        res["problems"].append("%d verts have no weight: they stay behind when the rig moves" % res["unweighted"])
    if res["bad_sum"]:
        res["problems"].append("%d verts have weights not summing to 1: normalize in Blender" % res["bad_sum"])
    if res["problems"]:
        res["ok"] = False
    try:
        res["pulls"] = got = skin_pulls(js, bin_)
    except (struct.error, LookupError, ValueError, OverflowError) as e:  # a damaged file still gets the counts above
        res["pulls"], res["look"] = None, "far-away weights not looked for, the file is damaged: %s" % e
        return res
    if got["pairs"]:
        p = got["pairs"][0]
        res["look"] = ("%d verts follow a bone far from their own: turning %s by 60 degrees moves part of %s by %.1f%% of the "
                       "model's size. Render that pose and look: a leg that drags the other one is a fault of the auto-rig "
                       "(reroll, or pw.py skin-fix --drop-far BONES), a cape, robe or long hair may be meant, and so is a foot "
                       "that hangs on the root for IK." % (got["verts"], p["bone"], p["drags"], 100 * p["of_size"]))
    if got["fused_faces"]:
        p = got["fused"][0]
        res["look"] = (res.get("look", "") + " %d faces join bones far apart (%s and %s first). Where that is a hand grown "
                       "onto a hip or leg onto leg it stretches with any weights: cut those faces, or make the model with a "
                       "gap (A-pose)."
                       % (got["fused_faces"], *p["bones"])).strip()
    if got["prims_not_read"] or res["verts"] > res["unweighted"] and not got["read"]:
        res["look"] = (res.get("look", "") + " %d of %d meshes are compressed, sparse or in no scene, so far-away weights were "
                       "not looked for: pw.py convert first." % (got["prims_not_read"] or res["skinned_prims"],
                                                                 res["skinned_prims"])).strip()
    res["next"] = ("pw.py render posed views, or load in the engine and play a walk cycle; reroll the rigger "
                   "(--seed) or weight-paint the listed faults")
    return res


HELPER_BONES = re.compile(r"twist|roll(?!er)|share_?bone", re.I)
CLOTH_BONES = re.compile(r"skirt|cape|cloak|coat|cloth|robe|dress|sleeve|scarf|hair|braid|ribbon|tassel|_sec_", re.I)


def skin_pulls(js, bin_, hops=4, share=0.005, reach_share=0.1, cuts=None):
    """Vertices that a far-away bone drags along (rig books: Kelly ch. 5, Villar ch. 11). Turning a joint by 60 degrees
    moves a vertex by (its weight on that joint's branch) x (its distance to the joint). Next to a joint that is a blend;
    `hops` or more bones away from the vertex's strongest bone it is the other leg, or the hip that follows the hand.
    `cuts`, a dict, is filled with {(JOINTS_0 accessor, vertex): (dragging bone, {skin joints to cut})}."""
    nodes = js.get("nodes", [])
    world, _ = _world_matrices(js)
    up = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    bones = {j for s in js.get("skins") or [] for j in s.get("joints") or []}
    carries = set()  # bones with a real bone further out: NeckTwist01 with the head on it is no helper
    for j in bones:
        if not HELPER_BONES.search(nodes[j].get("name") or ""):
            while j in up and up[j] not in carries:
                j = up[j]
                carries.add(j)
    # no step of their own: twist helpers, and a second bone in the place of its parent (Sketchfab writes those)
    bones -= {j for j in bones if HELPER_BONES.search(nodes[j].get("name") or "") and j not in carries
              or j in up and j in world and up[j] in world and up[j] in bones and math.dist(
                  [r[3] for r in world[j][:3]], [r[3] for r in world[up[j]][:3]]) < 1e-6}
    line, far = {}, {}

    def anc(j):
        if j not in line:
            out, seen = [j], {j}
            while out[-1] in up and up[out[-1]] not in seen:
                out.append(up[out[-1]])
                seen.add(out[-1])
            line[j] = out
        return line[j]

    def steps(a, b):
        if (a, b) not in far:
            pa, pb = anc(a), anc(b)
            meet = next((x for x in pa if x in pb), None)  # a helper node between two bones is no step
            path = pa + pb if meet is None else pa[:pa.index(meet)] + pb[:pb.index(meet)] + [meet]
            far[a, b] = sum(1 for x in path if x in bones or x == meet) - (meet is not None)
        return far[a, b]

    name = lambda j: nodes[j].get("name") or "joint%d" % j
    cloth_pair = lambda a, b: CLOTH_BONES.search(name(a)) and CLOTH_BONES.search(name(b))
    lo, hi, reach, hits, verts, unread = [math.inf] * 3, [-math.inf] * 3, {}, [], 0, 0
    fused = {}
    done = set()
    for i in world:
        n = nodes[i]
        if "mesh" not in n or "skin" not in n or (n["mesh"], n["skin"]) in done:
            continue
        done.add((n["mesh"], n["skin"]))
        sk = js["skins"][n["skin"]]
        joints = sk.get("joints") or []
        inv = _glb_accessor(js, bin_, sk["inverseBindMatrices"]) if "inverseBindMatrices" in sk else []
        eye = _node_matrix({})
        mats = []
        for k, j in enumerate(joints):
            m = world.get(j, eye)
            mats.append(_m_mul(m, [[inv[k][c * 4 + r] for c in range(4)] for r in range(4)]) if k < len(inv) else m)
        for prim in js["meshes"][n["mesh"]].get("primitives", []):
            at = prim.get("attributes", {})
            sets = sorted(k[8:] for k in at if k.startswith("WEIGHTS_") and "JOINTS_" + k[8:] in at)
            if not sets or "POSITION" not in at:
                continue
            pos = _glb_accessor(js, bin_, at["POSITION"])
            cols = [(_glb_accessor(js, bin_, at["JOINTS_" + s]), _glb_accessor(js, bin_, at["WEIGHTS_" + s])) for s in sets]
            if not pos or min(len(c) for pair in cols for c in pair) < len(pos):  # compressed: no plain data to read
                unread += 1
                continue
            tops = {}
            for v, p in enumerate(pos):
                w = {}
                for jc, wc in cols:
                    for j, x in zip(jc[v], wc[v]):
                        if x > 1e-4 and j < len(joints):
                            w[j] = w.get(j, 0.0) + x
                total = sum(w.values())
                if not total:
                    continue
                verts += 1
                q = [0.0, 0.0, 0.0]
                for j, x in w.items():
                    r = _m_apply(mats[j], p)
                    q = [a + b * x / total for a, b in zip(q, r)]
                lo, hi = [min(a, b) for a, b in zip(lo, q)], [max(a, b) for a, b in zip(hi, q)]
                top = tops[v] = joints[max(w, key=w.get)]
                own = anc(top)
                for j in own:
                    m = world.get(j)
                    if m:
                        reach[j] = max(reach.get(j, 0.0), math.dist(q, (m[0][3], m[1][3], m[2][3])))
                if len(w) == 1:
                    continue
                part = {}
                for j, x in w.items():
                    for a in anc(joints[j]):
                        if a in own:
                            break
                        part[a] = part.get(a, 0.0) + x / total
                best = None  # (moved, bone, strongest bone, weight, where, how to find the vertex again)
                for a, x in part.items():
                    m = world.get(a)
                    if m and steps(top, a) >= hops:
                        moved = x * math.dist(q, (m[0][3], m[1][3], m[2][3]))
                        if not best or moved > best[0]:
                            best = (moved, a, top, x, q, (at["JOINTS_0"], v), [j for j in w if a in anc(joints[j])])
                if best:
                    hits.append(best)
            if prim.get("mode", 4) == 4:
                idx = [r[0] for r in _glb_accessor(js, bin_, prim["indices"])] if "indices" in prim else range(len(pos))
                for k in range(0, len(idx) - 2, 3):
                    ends = {tops[v] for v in idx[k:k + 3] if v in tops}
                    if len(ends) > 1:
                        a, b = max(((a, b) for a in ends for b in ends if a < b), key=lambda e: steps(*e))
                        if steps(a, b) >= hops and not cloth_pair(a, b):
                            fused[a, b] = fused.get((a, b), 0) + 1
    size = max((b - a for a, b in zip(lo, hi)), default=0.0) if verts else 0.0
    pairs, cloth = {}, 0
    for moved, a, top, x, q, vertex, branch in hits:
        if size < 1e-6 or moved < share * size and not (moved >= 0.001 * size and moved >= reach_share * reach.get(a, math.inf)):
            continue
        if cloth_pair(a, top):
            cloth += 1  # strands side by side share weight on purpose
            continue
        pairs.setdefault((a, top), []).append((moved, x, q))
        if cuts is not None:
            cuts[vertex] = (name(a), set(branch))
    rows = [{"bone": name(a), "drags": name(top), "verts": len(v), "moves": round(max(v)[0], 5),
             "of_size": round(max(v)[0] / size, 4), "weight": round(max(v)[1], 3), "at": [round(c, 4) for c in max(v)[2]]}
            for (a, top), v in pairs.items()]
    rows.sort(key=lambda r: -r["of_size"])
    joined = [{"bones": [name(a), name(b)], "faces": n} for (a, b), n in sorted(fused.items(), key=lambda e: -e[1])]
    return {"fused_faces": sum(fused.values()), "fused": joined[:4], "verts": sum(r["verts"] for r in rows), "size": round(size, 5), "pairs": rows[:8], "pairs_total": len(rows),
            "cloth_strands_left_out": cloth, "read": verts, "prims_not_read": unread}


def cmd_inspect(a):
    if getattr(a, "skin", False):
        res = skin_report(a.file, a.max_influences)
        return emit(res, 0 if res.get("ok") else 1)
    res = inspect_file(a.file, a.fast, topology=a.topology, interior=a.interior, interior_grid=a.interior_grid)
    return emit(res, 0 if res.get("ok") else 1)


def _glb_put(js, bin_, idx, rows):
    """Write rows back into accessor idx in place (same count or fewer, same component type)."""
    acc = js["accessors"][idx]
    bv = js["bufferViews"][acc["bufferView"]]
    fmt, size = SKIN_COMP[acc["componentType"]]
    n = SKIN_NCOMP[acc["type"]]
    stride = bv.get("byteStride") or size * n
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    for i, v in enumerate(rows):
        struct.pack_into("<%d%s" % (n, fmt), bin_, base + i * stride, *v)


def _skin_quantize(w, fmt):
    """Weights to a normalized integer type, the largest absorbing rounding so the sum is exact."""
    scale = {"B": 255, "H": 65535}.get(fmt)
    if not scale:
        return list(w)
    q = [int(round(x * scale)) for x in w]
    if any(q):
        q[q.index(max(q))] += scale - sum(q)
    return q


def skin_fix(path, out, max_influences=4, drop=None, drop_far=None):
    """Limit bones per vertex and renormalize a .glb skin with no Blender (harvest nvlabs-soma-x).

    drop: a regex of joint names (twist helpers, non-deform bones) removed from every skin; each one's weight goes
    to its nearest kept ancestor, the way SOMA-X derives its public rig from its twist-joint template (zeroing
    them instead left 574 of 4,505 SOMA body verts with no weight). Over the limit the weakest influences are cut,
    then the weights are renormalized to sum to 1.
    drop_far: a regex of bone names; what these bones drag along far away (skin_pulls) loses its weight on them."""
    try:
        js, data = _glb_read(path)
    except (OSError, ValueError, KeyError) as e:
        return {"ok": False, "error": "cannot read glTF: %s" % e}
    if len(js.get("buffers") or []) > 1:
        return {"ok": False, "error": "more than one buffer; repack with pw.py convert first"}
    if max_influences < 1:
        return {"ok": False, "error": "--max-influences must be at least 1"}
    if any("sparse" in acc for acc in js.get("accessors", [])):
        return {"ok": False, "error": "sparse accessors are not supported; repack with pw.py convert first"}
    skins, nodes = js.get("skins") or [], js.get("nodes", [])
    if not skins:
        return {"ok": False, "error": "no skin: the file carries no armature weights"}
    bin_ = bytearray(data)
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    pat = re.compile(drop) if drop else None
    far = {}
    if drop_far is not None:
        skin_pulls(js, data, cuts=far)
        pullers = sorted({bone for bone, _ in far.values()})
        far = {v: branch for v, (bone, branch) in far.items() if re.search(drop_far, bone)}
    plans, dropped = [], []
    for s in skins:
        joints = s.get("joints", [])
        gone = {j for j in joints if pat and pat.search(nodes[j].get("name", ""))}
        kept = [j for j in joints if j not in gone]
        if not kept:
            return {"ok": False, "error": "--drop matches every joint of a skin"}
        new = {j: k for k, j in enumerate(kept)}
        remap = []
        for j in joints:
            a = j
            while a is not None and a not in new:
                a = parent.get(a)
            if a is None:
                return {"ok": False, "error": "joint %r has no kept ancestor to take its weight"
                        % nodes[j].get("name", j)}
            remap.append(new[a])
        plans.append((remap, kept, {k for k, j in enumerate(joints) if j in gone}))
        dropped += [nodes[j].get("name", str(j)) for j in joints if j in gone]
    mesh_skin = {}
    for n in nodes:
        if "mesh" in n and "skin" in n:
            if mesh_skin.setdefault(n["mesh"], n["skin"]) != n["skin"]:
                return {"ok": False, "error": "mesh %d is bound to two skins" % n["mesh"]}
    sets_needed = -(-max_influences // 4)
    done, stats = set(), {"verts": 0, "changed": 0, "over_before": 0, "moved_max": 0.0}
    for mi, mesh in enumerate(js.get("meshes", [])):
        if mi not in mesh_skin:
            continue
        remap, _, lost = plans[mesh_skin[mi]]
        for prim in mesh.get("primitives", []):
            at = prim.get("attributes", {})
            k = 0
            while "JOINTS_%d" % k in at and "WEIGHTS_%d" % k in at:
                k += 1
            if not k:
                continue
            keys = tuple(at["%s_%d" % (p, i)] for i in range(k) for p in ("JOINTS", "WEIGHTS"))
            keep_sets = min(k, sets_needed)
            if keys not in done:
                done.add(keys)
                limit = min(max_influences, 4 * keep_sets)
                jcols = [_glb_accessor(js, bin_, at["JOINTS_%d" % i]) for i in range(k)]
                wcols = [_glb_accessor(js, bin_, at["WEIGHTS_%d" % i]) for i in range(k)]
                wfmt = SKIN_COMP[js["accessors"][at["WEIGHTS_0"]]["componentType"]][0]
                jout = [[] for _ in range(keep_sets)]
                wout = [[] for _ in range(keep_sets)]
                for v, (jrow, wrow) in enumerate(zip(zip(*jcols), zip(*wcols))):
                    js_ = [int(x) for part in jrow for x in part]
                    ws_ = [x for part in wrow for x in part]
                    off = far.get((at["JOINTS_0"], v))
                    if off:
                        ws_ = [0.0 if j in off else w for j, w in zip(js_, ws_)]
                    acc_w, merged = {}, False
                    for j, w in zip(js_, ws_):
                        if w > 1e-6:
                            merged |= j in lost
                            acc_w[remap[j]] = acc_w.get(remap[j], 0.0) + w
                    base = dict(acc_w)
                    order = sorted(acc_w, key=lambda j: -acc_w[j])
                    stats["over_before"] += len(order) > max_influences
                    keep, cut = order[:limit], order[limit:]
                    total = sum(acc_w[j] for j in keep)
                    ws = [acc_w[j] / total for j in keep] if total > 0 else [0.0] * len(keep)
                    jj = keep + [0] * (4 * keep_sets - len(keep))
                    ww = _skin_quantize(ws + [0.0] * (4 * keep_sets - len(ws)), wfmt)
                    new_w = dict(zip(keep, ws))
                    stats["verts"] += 1
                    if cut or merged or abs(sum(ws_) - 1.0) > 1e-4:
                        stats["changed"] += 1
                    if base:
                        stats["moved_max"] = max(stats["moved_max"],
                                                 max(abs(new_w.get(j, 0.0) - w) for j, w in base.items()))
                    for i in range(keep_sets):
                        jout[i].append(jj[4 * i:4 * i + 4])
                        wout[i].append(ww[4 * i:4 * i + 4])
                for i in range(keep_sets):
                    _glb_put(js, bin_, at["JOINTS_%d" % i], jout[i])
                    _glb_put(js, bin_, at["WEIGHTS_%d" % i], wout[i])
            for i in range(keep_sets, k):
                at.pop("JOINTS_%d" % i, None)
                at.pop("WEIGHTS_%d" % i, None)
    for s, (_, kept, _) in zip(skins, plans):
        if len(kept) == len(s.get("joints", [])):
            continue
        ib = s.get("inverseBindMatrices")
        if ib is not None:
            if sum(1 for t in skins if t.get("inverseBindMatrices") == ib) > 1:
                return {"ok": False, "error": "two skins share inverse bind matrices; cannot drop joints"}
            mats = _glb_accessor(js, bin_, ib)
            keep_rows = [mats[k] for k, j in enumerate(s["joints"]) if j in set(kept)]
            _glb_put(js, bin_, ib, keep_rows)
            acc = js["accessors"][ib]
            acc["count"] = len(keep_rows)
            acc.pop("min", None)
            acc.pop("max", None)
        s["joints"] = kept
    _glb_write(out, js, bytes(bin_))
    check = skin_report(out, max_influences)
    res = {"ok": check.get("ok", False), "file": path, "out": out, "max_influences": max_influences,
           "joints_before": sum(len(p[0]) for p in plans), "joints_after": sum(len(p[1]) for p in plans),
           "dropped": dropped[:40], "verts": stats["verts"], "verts_changed": stats["changed"],
           "verts_cut_loose": len(far), "verts_over_limit_before": stats["over_before"], "weight_moved_max": round(stats["moved_max"], 4),
           "check": {k: check.get(k) for k in ("over_limit", "unweighted", "bad_sum", "max_influences_seen",
                                               "problems", "look") if k in check}}
    res["next"] = "pw.py render posed views or play a clip in the engine beside the source" + (
        "; unweighted verts need weight paint" if check.get("unweighted") else "")
    if drop_far is not None and not far:
        res["look"] = "nothing cut loose: --drop-far %r names none of the bones that drag a far part (%s)" % (
            drop_far, ", ".join(pullers[:12]) or "there are none")
    return res


def cmd_skin_fix(a):
    res = skin_fix(a.file, a.out, a.max_influences, a.drop, a.drop_far)
    return emit(res, 0 if res.get("ok") else 1)


def cmd_light(a):
    params = {"file": os.path.abspath(a.file), "out": os.path.abspath(a.out), "tris": a.tris, "size": a.size,
              "voxel": a.voxel, "voxel_div": a.voxel_div, "samples": a.samples, "no_ao": a.no_ao}
    res = bpy_action("light", params, timeout=7200)
    if res.get("ok"):
        res["next"] = "pw.py render light.glb --color texture beside the source; pw.py check against the target budget"
    return emit(res, 0 if res.get("ok") else 1)


def cmd_snap(a):
    try:
        pts = json.load(open(a.points, encoding="utf-8"))
    except (OSError, ValueError) as e:
        return emit({"ok": False, "error": "cannot read points: %s" % e}, 1)
    if not isinstance(pts, list) or not all(isinstance(q, dict) and len(q.get("at", [])) == 3 for q in pts):
        return emit({"ok": False, "error": "points must be a list of {name, at: [x, y, z], dir?}"}, 1)
    res = bpy_action("snap", {"file": os.path.abspath(a.file), "points": pts})
    return emit(res, 0 if res.get("ok") else 1)


def cmd_render(a):
    params = {"file": os.path.abspath(a.file), "out": os.path.abspath(a.out), "size": a.size, "color": a.color,
              "engine": a.engine, "views": a.views.split(","), "sheet": not a.no_sheet, "cols": a.cols,
              "cull": a.cull, "mannequin": a.mannequin}
    res = bpy_action("render", params)
    if res.get("ok"):
        res["next"] = "Read sheet.png (one image) and judge silhouette, proportions, scale, missing parts, shading artifacts"
    return emit(res, 0 if res.get("ok") else 1)


def cmd_match(a):
    pt = lambda t: [float(v) for v in t.split(",")]
    W, H = (int(v) for v in a.size.lower().split("x"))
    if a.still:
        try:
            from PIL import Image
            W, H = Image.open(a.still).size
        except ImportError:
            return emit({"ok": False, "error": "--still needs Pillow (pip install pillow)"}, 1)
    params = {"file": os.path.abspath(a.file), "out": os.path.abspath(a.out), "size": [W, H],
              "anchor_px": pt(a.anchor_px), "anchor_local": pt(a.anchor_local), "aim_px": pt(a.aim_px),
              "aim_local": pt(a.aim_local), "depth": a.depth, "lens": a.lens, "horizon": a.horizon, "roll": a.roll,
              "samples": a.samples, "engine": a.engine, "gpu": a.gpu, "sun_dir": pt(a.sun_dir), "keep_lights": a.keep_lights}
    res = bpy_action("match", params)
    if res.get("ok") and a.still:
        res.update(paste_and_mask(a.still, res["out"], [pt(b) for b in a.hide], a.grow, [pt(b) for b in a.mask_add]))
    if res.get("ok"):
        res["next"] = ("Read the paste crop at full size: shape, size in frame, aim; then blend inside the mask with a "
                       "low-denoise image edit (polywright hub, 'Compose a model into a picture')")
    return emit(res, 0 if res.get("ok") else 1)


def floats(t, n=None):
    v = [float(x) for x in str(t).split(",")]
    if n and len(v) != n:
        raise ValueError("%r: expected %d comma-separated numbers" % (t, n))
    return v


def cmd_turnaround(a):
    W, H = (int(v) for v in a.size.lower().split("x"))
    params = {"file": os.path.abspath(a.file), "out": os.path.abspath(a.out), "yaw": a.yaw, "height_m": a.height_m,
              "views": [v.strip() for v in a.views.split(",") if v.strip()], "size": [W, H], "lens": a.lens,
              "samples": a.samples, "grey": a.grey, "elev": a.elev, "gpu": a.gpu, "sheet": not a.no_sheet}
    res = bpy_action("turnaround", params, timeout=a.timeout)
    if res.get("ok"):
        res["next"] = ("Read sheet.png next to the source photo: markings, colour, nothing invented. The views are a "
                       "video model's reference pictures (one figure per picture; H3 --ref)")
    return emit(res, 0 if res.get("ok") else 1)


def cmd_mark(a):
    try:
        params = {"file": os.path.abspath(a.file), "out": os.path.abspath(a.out), "yaw": a.yaw,
                  "height_m": a.height_m, "longest_m": a.longest_m, "erase": a.erase, "head_frac": a.head_frac,
                  "front_dot": a.front_dot, "text": a.text, "colour": floats(a.colour, 3), "font": a.font,
                  "text_frac": a.text_frac, "width_frac": a.width_frac, "text_dx": a.text_dx, "text_dz": a.text_dz}
        if a.recolour:
            h, s, v = floats(a.recolour, 3)
            params["recolour"] = {"hue": h, "sat": s, "val": v, "from_hue": floats(a.from_hue, 2),
                                  "min_sat": a.min_sat, "min_val": a.min_val}
    except ValueError as e:
        return emit({"ok": False, "error": str(e)}, 2)
    if not (a.height_m or a.longest_m):
        params["height_m"] = None
    res = bpy_action("mark", params, timeout=a.timeout)
    if res.get("ok"):
        res["next"] = "turnaround the output and compare it with the photo: the marking's size and place, the colour"
    return emit(res, 0 if res.get("ok") else 1)


def emit_videos(res):
    """emit() for a run with videos: one the encoder did not write fails the command, whatever else is there.
    `skipped` (no encoder on this computer) does not: the PNG passes are the result then."""
    vids = res.get("videos") or {}
    bad = [str(vids["error"])] if "error" in vids else ["%s: %s" % (n, v["error"]) for n, v in vids.items() if isinstance(v, dict) and "error" in v]
    if bad:
        res.update(ok=False, error="video not written: " + "; ".join(bad))
    return emit(res)


def loop_still(png, dst, frames, fps):
    ff = shutil.which("ffmpeg")
    if not ff:
        return {"skipped": "ffmpeg not found"}
    r = run([ff, "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(fps), "-i", png,
             "-frames:v", str(frames), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", dst], text=True)
    return dst if r.returncode == 0 and os.path.isfile(dst) else {"error": (r.stderr or "")[-300:]}


def cmd_lineup(a):
    try:
        layout = json.load(open(a.layout, encoding="utf-8"))
    except (OSError, ValueError) as e:
        return emit({"ok": False, "error": "layout: %s" % e}, 2)
    base = os.path.dirname(os.path.abspath(a.layout))
    for f in layout.get("figures", []):
        f["file"] = os.path.abspath(os.path.join(base, f.get("file") or f.get("glb", "")))
        if not os.path.isfile(f["file"]):
            return emit({"ok": False, "error": "figure file not found: %s" % f["file"]}, 1)
    if not layout.get("figures") or "cam" not in layout or "aim" not in layout:
        return emit({"ok": False, "error": "layout needs figures, cam and aim (see cli.md)"}, 2)
    out = os.path.abspath(a.out)
    res = bpy_action("lineup", {"layout": layout, "out": out, "samples": a.samples, "preview": a.preview}, timeout=a.timeout)
    if not res.get("ok"):
        return emit(res, 1)
    vids = {}
    for n in [int(x) for x in a.frames.split(",") if x.strip()] if a.frames and not a.preview else []:
        for name in ("depth", "clay", "mask"):
            png = res["passes"].get(name)
            if png:
                vids["%s_%d" % (name, n)] = loop_still(png, os.path.join(out, "control_%s_%s_%df.mp4" % (a.card, name, n)), n, a.fps)
    if vids:
        res["videos"] = vids
    order = sorted(res["boxes_px"].items(), key=lambda kv: (kv[1][0] + kv[1][2]) / 2)
    res["left_to_right"] = [k for k, _ in order]
    res["next"] = ("Read colour.png: who stands where, every marking readable, nothing cut by the frame. colour.png is a "
                   "guide frame at 0 (H3 guides). Do not run the looped depth video as a control over moving action: the figures freeze on their spots and double")
    return emit_videos(res)


def paste_and_mask(still, render, hide, grow, mask_add):
    """Alpha-composite the render over the still (minus `hide` boxes: whatever stands in front of the model,
    such as the fist holding it) and write a blend mask: the render's alpha grown by `grow` px, plus ellipses."""
    from PIL import Image, ImageDraw, ImageFilter
    st = Image.open(still).convert("RGBA")
    r = Image.open(render).convert("RGBA")
    alpha = r.getchannel("A")
    d = ImageDraw.Draw(alpha)
    for b in hide:
        d.rectangle([int(v) for v in b], fill=0)
    r.putalpha(alpha)
    st.alpha_composite(r)
    stem = os.path.splitext(render)[0]
    paste, mask = stem + "_paste.png", stem + "_mask.png"
    st.convert("RGB").save(paste)
    m = alpha.point(lambda v: 255 if v > 8 else 0)
    if grow:
        m = m.filter(ImageFilter.MaxFilter(2 * int(grow) + 1))
    d = ImageDraw.Draw(m)
    for b in mask_add:
        d.ellipse([int(v) for v in b], fill=255)
    m.save(mask)
    return {"paste": paste, "mask": mask, "mask_bbox": m.getbbox()}


def cmd_convert(a):
    params = {"file": os.path.abspath(a.input), "out": os.path.abspath(a.output), "scale": a.scale, "size_m": a.size_m,
              "ground": a.ground, "center": a.center, "join": a.join, "max_tris": a.max_tris, "ratio": a.ratio,
              "apply": a.apply, "uv": a.uv, "draco": a.draco, "export_scale": a.export_scale, "fbx_bake_axes": a.fbx_bake_axes,
              "level": a.level, "tilt_deg": a.tilt_deg, "max_tilt_deg": a.max_tilt_deg, "fix_winding": a.fix_winding,
              "drop_interior": a.drop_interior, "interior_grid": a.interior_grid}
    params.update(clean_params(a))
    return emit(*verified(bpy_action("convert", params)))


def clean_params(a):
    return {"clean_first": a.clean_first, "verify": a.verify, "weld": a.weld, "dust": a.dust, "max_chamfer": a.max_chamfer}


def verified(res):
    """A --verify run that kept a failing best try still writes the file, but the command fails."""
    clean = res.get("clean") or {}
    if res.get("ok") and clean.get("ok") is False:
        res["ok"] = False
        res["error"] = "verify failed on every weld distance; best try kept: " + "; ".join(clean["tries"][clean["chosen"]]["fails"])
    return res, 0 if res.get("ok") else 1


def add_clean_args(p):
    p.add_argument("--clean-first", action="store_true", help="weld seam duplicates and delete dust parts before decimating (arXiv:2611.20533); stops collapse tearing UV seams open")
    p.add_argument("--verify", action="store_true", help="measure open and non-manifold edges, parts, face count (+-20%% of target) and Chamfer against the input; retry a ladder of weld distances, keep the best, exit 1 if none passes (implies --clean-first)")
    p.add_argument("--weld", type=float, default=0.001, help="first weld distance as a fraction of the bounding diagonal")
    p.add_argument("--dust", type=float, default=0.001, help="delete parts with fewer faces than this fraction of the total (0 keeps all)")
    p.add_argument("--max-chamfer", type=float, default=0.005, help="--verify: largest Chamfer distance over the bounding diagonal")


def cmd_lods(a):
    os.makedirs(a.out, exist_ok=True)
    stem = os.path.splitext(os.path.basename(a.input))[0]
    out = []
    for i, r in enumerate(float(x) for x in a.ratios.split(",")):
        path = os.path.join(os.path.abspath(a.out), "%s_LOD%d.%s" % (stem, i, a.format))
        params = {"file": os.path.abspath(a.input), "out": path, "ratio": r if r < 1 else None, "apply": True}
        params.update(clean_params(a))
        res, _ = verified(bpy_action("convert", params))
        row = {"lod": i, "ratio": r, "path": path, "ok": res.get("ok"), "tris": res.get("tris"), "error": res.get("error")}
        for k in ("clean", "warnings"):
            if k in res:
                row[k] = res[k]
        out.append(row)
    return emit({"ok": all(o["ok"] for o in out), "lods": out,
                 "note": "Unity: name LOD children <name>_LOD0.. for automatic LOD groups; Unreal: import with Auto Generate LODs off and add these; three.js: THREE.LOD"})


def cmd_printable(a):
    params = {"file": os.path.abspath(a.input), "out": os.path.abspath(a.output), "size_mm": a.size_mm, "size_axis": a.size_axis,
              "wall_mm": a.wall_mm, "voxel_mm": a.voxel_mm, "base_cut_mm": a.base_cut_mm, "max_tris": a.max_tris,
              "drop": [d for d in (a.drop or "").split(",") if d], "up": a.up, "remesh": not a.no_remesh,
              "planar": not a.no_planar, "hollow": a.hollow, "seal_mm": a.seal_mm,
              "blend": os.path.abspath(a.blend) if a.blend else None}
    res = bpy_action("printable", params, timeout=a.timeout)
    if res.get("ok"):
        res["next"] = "render it (pw.py render) and compare with the source; then check --target print-fdm; slicer last"
    return emit(res, 0 if res.get("ok") and res.get("watertight") else 1)


def cmd_union(a):
    res = bpy_action("union", {"file": os.path.abspath(a.input), "out": os.path.abspath(a.output), "scale": a.scale,
                               "voxel_fallback_mm": a.voxel_fallback, "solver": a.solver}, timeout=a.timeout)
    return emit(res, 0 if res.get("ok") and res.get("watertight") else 1)


def cmd_3mf(a):
    """One 3MF from one or more meshes, each its own object (one filament each on a multi-colour printer)."""
    try:
        import trimesh
    except ImportError:
        return emit({"ok": False, "error": "3mf needs trimesh (pip install trimesh); or let the slicer CLI make it"}, 1)
    sc = trimesh.Scene()
    objs = []
    for path in a.inputs:
        m = trimesh.load(path, force="mesh")
        if a.scale != 1.0:
            m.apply_scale(a.scale)
        name = os.path.splitext(os.path.basename(path))[0]
        sc.add_geometry(m, node_name=name, geom_name=name)
        objs.append({"name": name, "tris": int(len(m.faces)), "watertight": bool(m.is_watertight),
                     "dims_mm": [round(float(x), 3) for x in m.extents]})
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    sc.export(a.out)
    import zipfile
    with zipfile.ZipFile(a.out) as z:
        bad = z.testzip()
    return emit({"ok": bad is None, "out": os.path.abspath(a.out), "objects": objs, "units": "millimetre",
                 "note": "geometry only: the slicer applies its defaults; set printer, filament and process there"},
                0 if bad is None else 1)


# -- check against a target

def load_targets():
    with open(os.path.join(REFS, "targets.json"), encoding="utf-8") as f:
        return json.load(f)


TOPOLOGY_RULES = ("max_winding_mismatch", "max_duplicate_faces", "max_ngons", "max_pole_valence", "max_uv_spread")


def topology_rule(name, limit, t):
    """(passed, detail) for one topology rule of a target. All are warnings: the fix is a modelling call."""
    if name == "max_winding_mismatch":
        n = t.get("winding_mismatch", 0)
        return n <= limit, ("%d edges where two faces wind against each other (flipped faces: a renderer that culls back "
                            "faces shows holes there); pw.py convert --fix-winding flips them back" % n)
    if name == "max_duplicate_faces":
        n = t.get("duplicate_faces", 0)
        return n <= limit, "%d faces share all corners with another face (double-sided copies or stacked faces: they z-fight and cost twice)" % n
    if name == "max_ngons":
        n = t.get("ngons", 0)
        return n <= limit, "%d faces with more than four sides (importers triangulate them their own way)" % n
    if name == "max_pole_valence":
        if t.get("quad_share", 0) < 0.5:
            return "pass", "not judged: %.0f%% quads; poles matter on quad meshes that bend" % (100 * t.get("quad_share", 0))
        v = t.get("max_pole_valence", 0)
        return v <= limit, "largest pole %d edges (limit %d near joints of a mesh that bends); poles %s" % (v, limit, t.get("poles"))
    if name == "max_uv_spread":
        s = t.get("uv_spread")
        if s is None:
            return "pass", "no UVs to judge"
        return s <= limit, ("texel density p95/p5 = %.2f (limit %s, uncalibrated: 3 of 10 real UV-mapped meshes went over 2.5); "
                            "uneven density blurs some parts and wastes texture on others" % (s, limit))
    return "unchecked", "unknown rule"


# -- glTF normalize and rig checks

def _m_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _m_apply(m, p):
    return [m[i][0] * p[0] + m[i][1] * p[1] + m[i][2] * p[2] + m[i][3] for i in range(3)]


def _node_matrix(n):
    if "matrix" in n:
        c = n["matrix"]  # glTF stores column-major
        return [[c[j * 4 + i] for j in range(4)] for i in range(4)]
    x, y, z, w = n.get("rotation", [0, 0, 0, 1])
    sx, sy, sz = n.get("scale", [1, 1, 1])
    tx, ty, tz = n.get("translation", [0, 0, 0])
    r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[r[0][0] * sx, r[0][1] * sy, r[0][2] * sz, tx], [r[1][0] * sx, r[1][1] * sy, r[1][2] * sz, ty],
            [r[2][0] * sx, r[2][1] * sy, r[2][2] * sz, tz], [0, 0, 0, 1]]


def _world_matrices(js):
    """World matrix of every node reachable from the default scene, and each node's parent world matrix."""
    nodes = js.get("nodes", [])
    eye = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
    world, parent = {}, {}
    scenes = js.get("scenes") or [{"nodes": list(range(len(nodes)))}]
    stack = [(r, eye) for r in scenes[js.get("scene", 0)].get("nodes", [])]
    while stack:
        i, pm = stack.pop()
        if i in world:
            continue
        parent[i], world[i] = pm, _m_mul(pm, _node_matrix(nodes[i]))
        stack.extend((c, world[i]) for c in nodes[i].get("children", []))
    return world, parent


def gltf_bounds(js, bin_):
    """World-space bounds of every mesh in the default scene, from POSITION min/max corners. A skinned mesh
    ignores its node transform (glTF spec) and sits at joint world x inverse bind, read from its first joint."""
    nodes = js.get("nodes", [])
    world, _ = _world_matrices(js)
    lo, hi = [float("inf")] * 3, [float("-inf")] * 3
    for i, m in world.items():
        n = nodes[i]
        if "mesh" not in n:
            continue
        if "skin" in n:
            sk = js["skins"][n["skin"]]
            j0 = (sk.get("joints") or [None])[0]
            if j0 in world:
                ibm = _glb_accessor(js, bin_, sk["inverseBindMatrices"])[0] if "inverseBindMatrices" in sk else None
                m = _m_mul(world[j0], [[ibm[j * 4 + r] for j in range(4)] for r in range(4)]) if ibm else world[j0]
        for prim in js["meshes"][n["mesh"]].get("primitives", []):
            pos = prim.get("attributes", {}).get("POSITION")
            acc = js["accessors"][pos] if pos is not None else None
            if not acc or "min" not in acc:
                continue
            a, b = acc["min"], acc["max"]
            for c in ((x, y, z) for x in (a[0], b[0]) for y in (a[1], b[1]) for z in (a[2], b[2])):
                w = _m_apply(m, c)
                lo, hi = [min(p, q) for p, q in zip(lo, w)], [max(p, q) for p, q in zip(hi, w)]
    return (lo, hi) if lo[0] != float("inf") else None


def _glb_write(path, js, bin_):
    js = dict(js)
    bufs = list(js.get("buffers") or [{}])
    bufs[0] = {"byteLength": len(bin_)}
    js["buffers"] = bufs
    jb = json.dumps(js, separators=(",", ":")).encode("utf-8")
    jb += b" " * (-len(jb) % 4)
    bb = bin_ + bytes(-len(bin_) % 4)
    body = struct.pack("<II", len(jb), 0x4E4F534A) + jb + (struct.pack("<II", len(bb), 0x004E4942) + bb if bb else b"")
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)


def _box_info(b):
    lo, hi = b
    return {"min": [round(v, 5) for v in lo], "max": [round(v, 5) for v in hi],
            "dims": [round(h - l, 5) for l, h in zip(lo, hi)]}


def cmd_normalize(a):
    """Scale to a height and move the pivot to the feet (or centre) with one new root node; meshes are untouched."""
    js, bin_ = _glb_read(a.file)
    if len(js.get("buffers") or []) > 1:
        return emit({"ok": False, "error": "more than one buffer; repack with pw.py convert first"}, 1)
    b = gltf_bounds(js, bin_)
    if not b:
        return emit({"ok": False, "error": "no mesh with POSITION bounds in " + a.file}, 1)
    lo, hi = b
    height = hi[1] - lo[1]
    if a.height and height <= 0:
        return emit({"ok": False, "error": "model has no height to scale"}, 1)
    s = a.height / height if a.height else 1.0  # world extents already include every node scale: apply once
    c = [(l + h) / 2 for l, h in zip(lo, hi)]
    t = [0.0, 0.0, 0.0]
    if a.origin == "bottom":
        t = [-c[0] * s, -lo[1] * s, -c[2] * s]
    elif a.origin == "center":
        t = [-v * s for v in c]
    if a.ground:
        t[1] = -lo[1] * s
    nodes = js.setdefault("nodes", [])
    scene = js["scenes"][js.get("scene", 0)] if js.get("scenes") else None
    roots = scene["nodes"] if scene else list(range(len(nodes)))
    top = nodes[roots[0]] if len(roots) == 1 else {}
    if top.get("name") == "pw_normalize" and "matrix" not in top:
        s0, t0 = top.get("scale", [1, 1, 1])[0], top.get("translation", [0, 0, 0])  # rerun: compose, never stack
        top["scale"], top["translation"] = [s0 * s] * 3, [v * s + d for v, d in zip(t0, t)]
    else:
        nodes.append({"name": "pw_normalize", "translation": t, "scale": [s, s, s], "children": list(roots)})
        if scene is None:
            js["scenes"], js["scene"] = [{"nodes": [len(nodes) - 1]}], 0
        else:
            scene["nodes"] = [len(nodes) - 1]
    _glb_write(a.out, js, bin_)
    after = gltf_bounds(*_glb_read(a.out))
    res = {"ok": True, "file": a.file, "out": a.out, "scale": round(s, 6), "translate": [round(v, 6) for v in t],
           "before": _box_info(b), "after": _box_info(after), "origin": a.origin,
           "grounded": bool(a.ground or a.origin == "bottom")}
    if a.height and abs((after[1][1] - after[0][1]) - a.height) > 1e-4 * max(1.0, a.height):
        res.update(ok=False, error="height check failed after write")
    return emit(res, 0 if res["ok"] else 1)


CLIP_ROLES = {  # role: name fragments; the first role that matches wins
    "idle": ("idle", "breath", "stand", "wait", "rest"),
    "walk": ("walk", "march", "crawl", "sneak", "stroll", "swim"),
    "run": ("run", "sprint", "jog", "dash", "gallop"),
    "jump": ("jump", "leap", "hop", "fall", "land"),
    "attack": ("attack", "slash", "punch", "kick", "shoot", "bite", "strike", "swing", "cast", "fire"),
    "hurt": ("hurt", "hit", "damage", "flinch", "react"),
    "death": ("death", "die", "dead", "dying"),
}
CORE_ROLES = ("idle", "walk", "run")


def clip_roles(names):
    roles, unmatched = {}, []
    for n in names:
        low = n.lower()
        role = next((r for r, keys in CLIP_ROLES.items() if any(k in low for k in keys)), None)
        if role:
            roles.setdefault(role, []).append(n)
        else:
            unmatched.append(n)
    return roles, unmatched


FOOT = re.compile(r"foot|ankle|toe|ball(?![a-z])|hoof|paw", re.I)
NOT_FOOT = re.compile(r"IK|(?<![A-Za-z])ik(?![a-z])|[Cc]trl|[Cc]ontrol|[Pp]ole|[Tt]arget|Roll|(?<![A-Za-z])roll|[Ee]nd$|_end|Tip|(?<![A-Za-z])tip")


def _key_at(times, vals, t, mode, turn):
    """Value of one glTF animation track at time t; quaternions the short way round."""
    i = bisect.bisect_right(times, t) - 1
    if i < 0 or i >= len(times) - 1 or mode == "STEP":
        return vals[max(0, min(i, len(vals) - 1))]
    f = (t - times[i]) / ((times[i + 1] - times[i]) or 1.0)
    a, b = vals[i], vals[i + 1]
    if turn and sum(p * q for p, q in zip(a, b)) < 0:
        b = [-v for v in b]
    c = [p + (q - p) * f for p, q in zip(a, b)]
    if turn:
        n = math.sqrt(sum(v * v for v in c)) or 1.0
        c = [v / n for v in c]
    return c


def joint_paths(js, bin_, an, ids, times):
    """World positions of the nodes `ids` at `times` while one clip plays."""
    nodes = js["nodes"]
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    tracks = {}
    for ch in an.get("channels", []):
        tg, s = ch.get("target", {}), an["samplers"][ch["sampler"]]
        if "node" in tg and tg.get("path") in ("translation", "rotation", "scale"):
            keys = [k[0] for k in _glb_accessor(js, bin_, s["input"])]
            vals = _glb_accessor(js, bin_, s["output"])
            mode = s.get("interpolation", "LINEAR")
            if keys and vals:
                tracks.setdefault(tg["node"], []).append((tg["path"], keys, vals[1::3] if mode == "CUBICSPLINE" else vals, mode))
    chains = []
    for i in ids:
        up = [i]
        while up[-1] in parent and len(up) <= len(nodes):
            up.append(parent[up[-1]])
        chains.append(up[::-1])
    out = {i: [] for i in ids}
    for t in times:
        world = {}
        for chain in chains:
            m = None
            for i in chain:
                if i not in world:
                    n = dict(nodes[i])
                    for path, keys, vals, mode in tracks.get(i, []):
                        n.pop("matrix", None)
                        n[path] = _key_at(keys, vals, t, mode, path == "rotation")
                    own = _node_matrix(n)
                    world[i] = _m_mul(m, own) if m else own
                m = world[i]
            out[chain[-1]].append((m[0][3], m[1][3], m[2][3]))
    return out


def ground_speed(js, bin_, an, height, longest=20.0):
    """Speed at which a walk or run clip has to be moved over the ground so that the planted foot holds still. A foot on
    the ground moves at one speed against the body, so among the speeds of all low foot joints that one turns up most.
    `heading` is where to move, in degrees from +Z (where a glTF model looks) towards +X; `steady` is the share of the
    low moments that agree. With root motion in the clip the speed is what the feet still slide. None: no feet found."""
    nodes = js.get("nodes", [])
    joints = sorted({j for s in js.get("skins") or [] for j in s.get("joints") or []})
    ends = [js["accessors"][s["input"]].get("max", [0])[0] for s in an.get("samplers", [])]
    length = min(max(ends or [0]), longest)
    if not joints or length <= 0 or height <= 0:
        return None
    n = max(24, int(round(length * 30)))
    times, dt = [length * k / n for k in range(n + 1)], length / n
    feet = [j for j in joints if FOOT.search(nodes[j].get("name", "")) and not NOT_FOOT.search(nodes[j].get("name", ""))]
    paths = joint_paths(js, bin_, an, feet or joints, times)
    low = {j: min(p[1] for p in q) for j, q in paths.items()}
    if not feet:  # names say nothing: the joints that come down to the ground
        floor = min(low.values())
        paths = {j: q for j, q in paths.items() if low[j] <= floor + 0.05 * height}
        if len(paths) < 2:
            return None
    v = [((b[0] - a[0]) / dt, (b[2] - a[2]) / dt) for j, q in paths.items() for a, b in zip(q, q[1:])
         if max(a[1], b[1]) <= low[j] + 0.02 * height]
    if len(v) < 4:
        return None
    best = []
    for x, z in v[::max(1, len(v) // 400)]:
        r = max(0.1 * math.hypot(x, z), 0.03 * height)
        near = [p for p in v if math.hypot(p[0] - x, p[1] - z) <= r]
        if len(near) > len(best):
            best = near
    x, z = (-sum(p[i] for p in best) / len(best) for i in (0, 1))
    return {"speed": round(math.hypot(x, z), 3), "heading": round(math.degrees(math.atan2(x, z))) % 360,
            "steady": round(len(best) / float(len(v)), 2)}


def rig_report(path, travel_ratio=0.1, ground_tol=0.01, centre_tol=0.05):
    """check --rig rules for a game character glTF: pivot at the feet, clip roles, root travel per clip."""
    js, bin_ = _glb_read(path)
    nodes = js.get("nodes", [])
    out = []
    b = gltf_bounds(js, bin_)
    h = (b[1][1] - b[0][1]) if b else 0.0
    if not b or h <= 0:
        out.append(("pivot_grounded", "unchecked", "no mesh bounds to measure", "info"))
    else:
        lo, hi = b
        cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2
        ok = abs(lo[1]) <= ground_tol * h and max(abs(cx), abs(cz)) <= centre_tol * h
        out.append(("pivot_grounded", ok, "lowest point y=%.4g, centre x=%.4g z=%.4g, height %.4g (want y within %g%% and "
                    "x/z within %g%% of height); fix: pw.py normalize --origin bottom"
                    % (lo[1], cx, cz, h, ground_tol * 100, centre_tol * 100), "warn"))
    anims = js.get("animations", [])
    names = [an.get("name") or "clip%d" % i for i, an in enumerate(anims)]
    roles, unmatched = clip_roles(names)
    missing = [r for r in CORE_ROLES if r not in roles]
    if not anims:
        out.append(("clip_roles", "warn", "no animation clips", "warn"))
    else:
        out.append(("clip_roles", not missing, "roles %s; missing %s; unmatched %s (fallbacks: idle = walk's first "
                    "frame, run = faster walk)" % (json.dumps(roles), missing or "none", unmatched or "none"), "warn"))
    root_ids = set()
    for sk in js.get("skins") or []:
        r = sk.get("skeleton", (sk.get("joints") or [None])[0])
        if r is not None:
            root_ids.add(r)
    root_ids.update(i for i, n in enumerate(nodes) if re.search(r"hips|pelvis|root", n.get("name", ""), re.I))
    _, parent = _world_matrices(js)
    travel = {}
    for name, an in zip(names, anims):
        worst = 0.0
        for ch in an.get("channels", []):
            tg = ch.get("target", {})
            if tg.get("path") != "translation" or tg.get("node") not in root_ids:
                continue
            keys = _glb_accessor(js, bin_, an["samplers"][ch["sampler"]]["output"])
            pm = parent.get(tg["node"])
            pts = [_m_apply(pm, k[:3]) if pm else list(k[:3]) for k in keys]
            if len(pts) > 1:
                worst = max(worst, max(math.hypot(p[0] - pts[0][0], p[2] - pts[0][2]) for p in pts))
        travel[name] = round(worst, 4)
    if anims and h > 0:
        moving = sorted(k for k, v in travel.items() if v > travel_ratio * h)
        out.append(("clip_root_travel", not moving, "root/hips horizontal travel per clip %s (limit %g x height = %.4g)%s"
                    % (json.dumps(travel), travel_ratio, travel_ratio * h, "; root motion in %s: strip the root "
                       "translation or let game code own movement" % moving if moving else ""), "warn"))
    pace = {}
    for name, an in zip(names, anims):
        if name in roles.get("walk", []) + roles.get("run", []):
            try:
                got = ground_speed(js, bin_, an, h)
            except (KeyError, IndexError, TypeError, ValueError, struct.error):
                got = None
            if got:
                pace[name] = got
    if pace:
        unsure = sorted(k for k, g in pace.items() if g["steady"] < 0.25)
        out.append(("clip_ground_speed", "pass", "move the character this fast, in units a second, or scale the clip's speed by "
                    "yours over it, and the feet hold: %s (with root motion: what the feet still slide)%s" % (
                        ", ".join("%s %.3g" % (k, g["speed"]) for k, g in pace.items()),
                        "; feet not steady, look at it: %s" % ", ".join(unsure) if unsure else ""), "info"))
    return out, {"height": round(h, 5), "bounds": _box_info(b) if b else None, "clips": names, "roles": roles, "ground_speed": pace,
                 "missing_roles": missing, "unmatched_clips": unmatched, "root_travel": travel}


# -- spinning parts (harvestwright: 1ydut24, header above)

def _hull2(pts):
    """Convex hull of 2D points (monotone chain), counter-clockwise."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts

    def half(seq):
        out = []
        for p in seq:
            while len(out) > 1 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                    - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(reversed(pts))


def spin_measure(uv, dirs=180):
    """Runout of a part seen along its spin axis, about its pivot (the origin of uv). The outline's support
    function h(t) = max of p . (cos t, sin t) is read in `dirs` directions: its mean is the rim radius, its
    first harmonic the rim centre, its second the ovality. Facets, treads and lugs repeat three or more times
    a turn, so they fall in higher harmonics and do not count."""
    hull = _hull2([(float(u), float(v)) for u, v in uv])
    if len(hull) < 3:
        return None
    c0 = cu = cv = a2 = b2 = 0.0
    for k in range(dirs):
        t = 2 * math.pi * k / dirs
        ct, st = math.cos(t), math.sin(t)
        h = max(u * ct + v * st for u, v in hull)
        c0, cu, cv = c0 + h, cu + h * ct, cv + h * st
        a2, b2 = a2 + h * math.cos(2 * t), b2 + h * math.sin(2 * t)
    r, cu, cv, a2, b2 = c0 / dirs, 2 * cu / dirs, 2 * cv / dirs, 2 * a2 / dirs, 2 * b2 / dirs
    if r <= 0:
        return None
    return {"radius": r, "centre": (cu, cv), "offset": math.hypot(cu, cv), "offset_ratio": math.hypot(cu, cv) / r,
            "ovality": 2 * math.hypot(a2, b2) / r, "long_axis_deg": round(math.degrees(math.atan2(b2, a2)) / 2) % 180}


def spin_report(path, axis="auto", name=None, tol=0.01):
    """check --spin rules for wheels, gears and other round parts that turn, from the glTF alone: the node's
    origin (its pivot) on the rim centre, and the rim round. Each mesh node is measured in its own space with
    its own scale applied, which is the shape the engine turns."""
    try:
        js, bin_ = _glb_read(path)
    except (OSError, ValueError, KeyError) as e:
        raise ValueError("--spin reads .glb or .gltf (pw.py convert makes one): %s" % e)
    rows, skipped = [], []
    for n in js.get("nodes", []):
        label = n.get("name") or "mesh%s" % n.get("mesh")
        if "mesh" not in n or (name and name.lower() not in label.lower()):
            continue
        if "skin" in n:
            skipped.append("%s (skinned: it moves with its bones)" % label)
            continue
        m = _node_matrix(n)
        sc = [math.sqrt(sum(m[i][j] ** 2 for i in range(3))) for j in range(3)]
        pts = []
        for prim in js["meshes"][n["mesh"]].get("primitives", []):
            pos = prim.get("attributes", {}).get("POSITION")
            if pos is not None:
                pts += [(p[0] * sc[0], p[1] * sc[1], p[2] * sc[2]) for p in _glb_accessor(js, bin_, pos)]
        if len(pts) < 3:
            skipped.append("%s (no readable positions; decompress with pw.py convert)" % label)
            continue
        dims = [max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3)]
        ax = "xyz".index(axis) if axis in ("x", "y", "z") else dims.index(min(dims))
        i, j = [(1, 2), (2, 0), (0, 1)][ax]
        got = spin_measure([(p[i], p[j]) for p in pts])
        if not got:
            skipped.append("%s (flat along %s)" % (label, "xyz"[ax]))
            continue
        rows.append({"node": label, "axis": "xyz"[ax], "radius": round(got["radius"], 5),
                     "centre": {"xyz"[i]: round(got["centre"][0], 5) + 0.0, "xyz"[j]: round(got["centre"][1], 5) + 0.0},
                     "offset_ratio": round(got["offset_ratio"], 4), "ovality": round(got["ovality"], 4),
                     "long_axis": "%d deg from +%s toward +%s" % (got["long_axis_deg"], "xyz"[i], "xyz"[j])
                     if got["ovality"] >= 0.001 else None, "verts": len(pts)})
    out = []
    if not rows:
        why = "no mesh node to measure" + ("; skipped " + ", ".join(skipped) if skipped else "")
        out += [("spin_centred", "unchecked", why, "info"), ("spin_round", "unchecked", why, "info")]
    else:
        w = max(rows, key=lambda r: r["offset_ratio"])
        ok = w["offset_ratio"] <= tol
        out.append(("spin_centred", ok, "worst %s: pivot %.2f%% of the rim radius off the rim centre (centre %s in node "
                    "units, radius %.4g, limit %g%%)%s" % (w["node"], 100 * w["offset_ratio"], json.dumps(w["centre"]),
                                                          w["radius"], 100 * tol, "" if ok else "; it hops once a "
                                                          "turn: move the origin to the centre"), "warn"))
        w = max(rows, key=lambda r: r["ovality"])
        ok = w["ovality"] <= tol
        out.append(("spin_round", ok, "worst %s: longest diameter %.2f%% over the shortest (limit %g%%)%s"
                    % (w["node"], 100 * w["ovality"], 100 * tol, "" if ok else "; long axis %s; it wobbles twice a "
                       "turn: rebuild the rim from a profile (lathe) and bake the detail" % w["long_axis"]), "warn"))
    return out, {"axis": axis, "tolerance": tol, "nodes": rows, "skipped": skipped}


def emit_rig(a, results, extra):
    """Finish a check that asked for --rig or --spin rows: add them, set the status, emit."""
    reports = {}
    if a.rig:
        reports["rig"] = rig_report(a.file)
    if a.spin:
        reports["spin"] = spin_report(a.file, a.spin, a.spin_node, a.spin_tol)
    for rules, _ in reports.values():
        for name, passed, detail, sev in rules:
            results.append({"rule": name, "status": "pass" if passed is True else (passed or sev), "detail": detail})
    status = "fail" if any(r["status"] == "fail" for r in results) else "warn" if any(r["status"] == "warn" for r in results) else "pass"
    return emit(dict(extra, ok=status != "fail", status=status, results=results, **{k: v[1] for k, v in reports.items()}),
                0 if status != "fail" else 1)


def cmd_check(a):
    if (a.rig or a.spin) and a.file and not a.target and not a.list:
        return emit_rig(a, [], {})
    targets = load_targets()
    if a.list or not a.target:
        return emit({"targets": {k: v.get("about", "") for k, v in targets["targets"].items()}, "checked": targets.get("checked")})
    if a.target not in targets["targets"]:
        return emit({"ok": False, "error": "unknown target %s" % a.target, "known": list(targets["targets"])}, 2)
    t = targets["targets"][a.target]
    rules = t.get("rules", {})
    topo_rules = [k for k in TOPOLOGY_RULES if k in rules]
    info = inspect_file(a.file, thickness_min=rules.get("min_feature") if not a.no_thickness else None,
                        thickness_samples=a.thickness_samples, topology=bool(topo_rules))
    if not info.get("ok"):
        return emit(info, 1)
    unit = t.get("units", "m")
    dims = info.get("dims") or info.get("dims_mesh_space") or [0, 0, 0]
    results = []

    def rule(name, passed, detail, sev="fail"):
        results.append({"rule": name, "status": "pass" if passed is True else (passed or sev), "detail": detail})

    if "max_tris" in rules:
        rule("max_tris", info.get("tris", 0) <= rules["max_tris"], "%s tris (limit %s)" % (info.get("tris"), rules["max_tris"]), rules.get("max_tris_severity", "fail"))
    if "max_tris_per_object" in rules and info.get("object_rows"):
        worst = max(info["object_rows"], key=lambda r: r["tris"])
        rule("max_tris_per_object", worst["tris"] <= rules["max_tris_per_object"], "%s has %d tris (limit %d)" % (worst["name"], worst["tris"], rules["max_tris_per_object"]))
    if "max_objects" in rules and "objects" in info:
        rule("max_objects", info["objects"] <= rules["max_objects"], "%d objects (limit %d)" % (info["objects"], rules["max_objects"]), "warn")
    if "max_materials" in rules and "materials" in info:
        rule("max_materials", len(info["materials"]) <= rules["max_materials"], "%d materials (limit %d)" % (len(info["materials"]), rules["max_materials"]), "warn")
    if "max_image_px" in rules and "max_image_px" in info:
        rule("max_image_px", info["max_image_px"] <= rules["max_image_px"], "largest texture %d px (limit %d)" % (info["max_image_px"], rules["max_image_px"]), "warn")
    if rules.get("require_uvs") and "uv_missing" in info:
        rule("require_uvs", not info["uv_missing"], "objects without UVs: %s" % (", ".join(info["uv_missing"]) or "none"))
    if rules.get("require_watertight"):
        rule("require_watertight", bool(info.get("watertight")), "boundary edges %s, non-manifold edges %s" % (info.get("boundary_edges"), info.get("non_manifold_edges")))
    if rules.get("single_part"):
        rule("single_part", info.get("parts", 1) <= 1, "%s separate parts (loose pieces print as separate islands or fall off)" % info.get("parts"), "warn")
    if rules.get("forbid_unapplied_scale") and info.get("unapplied_scale"):
        rule("forbid_unapplied_scale", False, "unapplied scale on: %s" % ", ".join(info["unapplied_scale"]), "warn")
    fbx = info.get("fbx") if rules.get("fbx_import") else None
    if fbx and not fbx["bones"]:
        turned = fbx["turned"]
        rule("fbx_root_rotation", not turned, "top objects that arrive turned by -90 on X: %s%s" % (
            ", ".join(turned[:10]) or "none", "; export with Apply Transform (convert --fbx-bake-axes)" if turned else ""), "warn")
        split = fbx["moves_one_each"] and fbx["moving"] > 1
        rule("fbx_clips", not split, "%d clip(s), %d moving object(s)%s" % (fbx["clips"], fbx["moving"],
             ": every clip moves one part alone; untick NLA Strips and All Actions for one clip with all of them" if split else ""), "warn")
    if fbx:
        big = [o["name"] for o in fbx["top"] if any(abs(v - 1) > 0.001 for v in o["scale"])]
        rule("fbx_root_scale", not big, "top objects with a scale of their own: %s%s" % (
            ", ".join("%s" % n for n in big) or "none", "; root motion is multiplied by it: Apply Scalings, FBX Units Scale" if big else ""), "warn")
        rule("fbx_moving_top", not fbx["top_moves"], "the only top object moves: the engine makes it the root, and its clip takes place, turn "
             "and scale of every placed copy; tick Preserve Hierarchy in Unity or parent it to an empty" if fbx["top_moves"] else
             "no clip moves the root", "warn")
    if "max_dims" in rules:
        md = sorted(rules["max_dims"], reverse=True)
        ok = all(x <= y + 1e-9 for x, y in zip(sorted(dims, reverse=True), md))
        rule("max_dims", ok, "size %s %s (largest allowed %s %s; rotation is allowed)" % ([round(d, 3) for d in dims], unit, md, unit))
    if "min_feature" in rules:
        th = info.get("thickness") or {}
        if th.get("thin_fraction") is None:
            why = "skipped (--no-thickness)" if a.no_thickness else "not measured (needs Blender)"
            rule("min_feature", "unchecked", "%s: render it and look for parts thinner than %s %s" % (why, rules["min_feature"], unit), "info")
        else:
            spots = "; ".join("%s %s at %s" % (s["thickness"], unit, s["at"]) for s in th.get("thin_spots", [])[:3])
            rule("min_feature", True if th["thin_fraction"] < 0.005 else "warn",
                 "%.1f%% of the surface is thinner than %s %s (thinnest %s, 5th percentile %s; %d sample points)%s" % (
                     100 * th["thin_fraction"], rules["min_feature"], unit, th.get("thinnest"), th.get("p05"), th["samples"],
                     ": " + spots if spots else ""), "warn")
    topo = info.get("topology")
    if topo_rules and not topo:
        rule("topology", "unchecked", info.get("topology_note") or "no faces to check", "info")
    elif topo_rules:
        for k in topo_rules:
            passed, detail = topology_rule(k, rules[k], topo)
            rule(k, passed, detail, "warn")
    if "max_file_mb" in rules:
        mb = info.get("file_bytes", 0) / 1048576.0
        rule("max_file_mb", mb <= rules["max_file_mb"], "%.2f MB (limit %s MB)" % (mb, rules["max_file_mb"]), "warn")
    if a.real_size_m:
        longest = max(dims)
        want = a.real_size_m * (1000.0 if unit == "mm" else 1.0)
        ratio = longest / want if want else 0
        rule("real_scale", 0.9 <= ratio <= 1.1, "longest side %.4g %s vs expected %.4g %s (x%.3g)" % (longest, unit, want, unit, ratio))
    if a.rig or a.spin:
        return emit_rig(a, results, {"target": a.target, "advice": t.get("advice", [])})
    status = "fail" if any(r["status"] == "fail" for r in results) else "warn" if any(r["status"] == "warn" for r in results) else "pass"
    return emit({"ok": status != "fail", "target": a.target, "status": status, "results": results, "advice": t.get("advice", []),
                 "inspect": {k: info.get(k) for k in ("tris", "objects", "dims", "watertight", "parts", "materials", "max_image_px", "backend", "blender", "thickness", "topology") if k in info}},
                0 if status != "fail" else 1)


# -- verified specs (harvestwright: viz-verified-spec https://github.com/Aaryan1524/Visualize tier A 2026-12-05)

SPEC_UNITS = {"m": 1.0, "cm": 0.01, "mm": 0.001}
SPEC_DIMS = ("length", "width", "height")


def parse_specs(path):
    """Lines `- <name>: <number> [m|cm|mm] [+-N%] | <source>` under a `## Verified specs` heading (or the whole
    file when it has none). length/width/height are sizes; any other name is a count (parts, objects)."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"^##\s*Verified specs\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S | re.I)
    rows = []
    for ln in (m.group(1) if m else text).splitlines():
        g = re.match(r"\s*[-*]\s*([A-Za-z_ ]+?)\s*:\s*([\d.]+)\s*(m|cm|mm)?\s*(?:(?:\+-|±)\s*([\d.]+)\s*%)?\s*(?:\|\s*(.*))?$", ln)
        if g:
            rows.append({"name": g.group(1).strip().lower(), "value": float(g.group(2)), "unit": g.group(3) or "m",
                         "tol": float(g.group(4)) / 100 if g.group(4) else None, "source": (g.group(5) or "").strip()})
        elif re.match(r"\s*[-*]\s*[^:]+:\s*\S*\d", ln):  # looks like a spec but did not parse: never drop it silently
            rows.append({"name": ln.strip(), "unread": True, "tol": None, "source": ""})
    return rows


def cmd_specs(a):
    specs = parse_specs(a.specs)
    if not specs:
        return emit({"ok": False, "error": "no spec lines in %s (want '- height: 2.59 m | <source>')" % a.specs}, 2)
    info = inspect_file(a.file, fast=True)
    dims = info.get("dims") or info.get("dims_mesh_space")
    if not info.get("ok", True) or not dims:
        return emit({"ok": False, "error": info.get("error", "no size read from %s" % a.file)}, 1)
    up = a.up or ("y" if a.file.lower().endswith((".glb", ".gltf", ".obj")) and info.get("backend") != "blender" else "z")
    ui = "xyz".index(up)
    flat = sorted((dims[i] for i in range(3) if i != ui), reverse=True)
    got = {"length": flat[0], "width": flat[1], "height": dims[ui]}
    sized = [s for s in specs if s["name"] in SPEC_DIMS and s.get("source")]
    scale = a.unit_scale
    if a.proportions and sized:  # scale-free: fit one scale to the sized specs, then compare shape
        scale = sum(got[s["name"]] for s in sized) / sum(s["value"] * SPEC_UNITS[s["unit"]] for s in sized)
    results = []
    if not 3 <= len(specs) <= 5:
        results.append({"rule": "spec_count", "status": "warn", "detail": "%d specs; check 3 to 5 real numbers before modelling" % len(specs)})
    for s in specs:
        tol = s["tol"] if s["tol"] is not None else a.tol
        if s.get("unread"):
            results.append({"rule": s["name"], "status": "fail", "detail": "unread spec line; write '- name: 1.5 m +-5% | source'"})
            continue
        if s["name"] not in SPEC_DIMS + ("parts", "objects"):
            results.append({"rule": s["name"], "status": "fail", "detail": "unknown spec name; use length, width, height, parts or objects"})
            continue
        if not s["source"]:
            results.append({"rule": s["name"], "status": "fail", "detail": "no source: every spec names where it was checked"})
            continue
        if s["name"] in SPEC_DIMS:
            want, have = s["value"] * SPEC_UNITS[s["unit"]] * scale, got[s["name"]]
        else:
            want, have = s["value"], info.get(s["name"])
            if have is None:
                results.append({"rule": s["name"], "status": "unchecked", "detail": "not measured here; count it in the renders | " + s["source"]})
                continue
        off = have / want - 1 if want else float("inf")
        results.append({"rule": s["name"], "status": "pass" if abs(off) <= tol + 1e-9 else "fail",
                        "detail": "%.4g vs %.4g expected (%+.1f%%, tolerance %.1f%%) | %s" % (have, want, off * 100, tol * 100, s["source"])})
    bad = any(r["status"] == "fail" for r in results)
    out = {"ok": not bad, "file": a.file, "up": up, "dims": dims, "results": results}
    if a.proportions:
        out["fitted_scale"] = round(scale, 6)
    return emit(out, 1 if bad else 0)


# -- asset folder and manifest

MANIFEST = "manifest.json"
KINDS = ("real", "imagined", "hybrid")
ROUTES = ("found", "capture", "place", "generate", "procedural", "cad", "hand", "mixed")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cmd_new(a):
    d = os.path.abspath(a.dir)
    for sub in ("refs", "work", "out", "renders"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    mp = os.path.join(d, MANIFEST)
    if os.path.exists(mp) and not a.force:
        return emit({"ok": False, "error": "%s exists (use --force to overwrite)" % mp}, 1)
    man = {"polywright": "1", "name": a.name, "kind": a.kind, "route": a.route, "created": time.strftime("%Y-%m-%d"),
           "brief": a.brief or "", "targets": [t for t in (a.targets or "").split(",") if t], "units": "m",
           "real_size_m": a.real_size_m, "up": "+Z in .blend, +Y in glTF", "sources": [], "tools": [], "outputs": [],
           "reviews": [], "status": "brief"}
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(man, f, indent=2)
    bp = os.path.join(d, "brief.md")
    if not os.path.exists(bp):
        with open(bp, "w", encoding="utf-8") as f:
            f.write("# %s\n\nWhat: %s\nKind: %s\nTargets: %s\nReal size: %s m\n\n## Verified specs\n\n## Must have\n\n## Can skip\n\n## References\n\n"
                    % (a.name, a.brief or "", a.kind, a.targets or "", a.real_size_m or "unknown"))
    return emit({"ok": True, "dir": d, "manifest": mp, "layout": {"refs/": "reference images, blueprints, textures (each listed in sources)",
                 "work/": ".blend and intermediates", "out/": "deliverables, one per target", "renders/": "review sheets"}})


def cmd_manifest(a):
    d = os.path.abspath(a.dir)
    mp = os.path.join(d, MANIFEST)
    if not os.path.isfile(mp):
        return emit({"ok": False, "error": "no manifest.json in %s (pw.py new first)" % d}, 1)
    for needed, options in (("add_source", "what author"), ("add_output", "target inspect"), ("add_tool", "tool_version"), ("review", "verdict by"),
                            ("add_source or add_tool", "licence")):
        idle = [o for o in options.split() if getattr(a, o) and not any(getattr(a, n) for n in needed.split(" or "))]
        if idle:  # else the record would lack it, and nobody would know
            return emit({"ok": False, "error": ("--%s records nothing without --%s" % (idle[0], needed.replace(" or ", " or --"))).replace("_", "-")}, 2)
    man = json.load(open(mp, encoding="utf-8"))
    changed = False
    if a.add_source:
        man["sources"].append({"what": a.what or "", "url": a.add_source, "author": a.author or "", "licence": a.licence or "unknown",
                               "retrieved": time.strftime("%Y-%m-%d")})
        changed = True
    if a.add_output:
        p = os.path.abspath(a.add_output)
        if not os.path.isfile(p) and not os.path.isabs(a.add_output) and os.path.isfile(os.path.join(d, a.add_output)):
            p = os.path.join(d, a.add_output)  # out/x.glb written relative to the asset folder
        info = inspect_file(p, fast=False) if a.inspect else {}
        entry = {"path": os.path.relpath(p, d).replace(os.sep, "/"), "target": a.target or "", "sha256": sha256(p),
                 "bytes": os.path.getsize(p), "added": time.strftime("%Y-%m-%d")}
        for k in ("tris", "dims", "watertight", "parts", "materials", "bones", "clips", "fps"):
            if k in info:
                entry[k] = info[k]
        if "images" in info:
            entry["images"] = sorted(i["name"] for i in info["images"])
        man["outputs"] = [o for o in man["outputs"] if o["path"] != entry["path"]] + [entry]
        changed = True
    if a.add_tool:
        tool = {"name": a.add_tool, "version": a.tool_version or ""}
        man["tools"] = [t for t in man["tools"] if (t["name"], t.get("version", "")) != (tool["name"], tool["version"])] + [tool]
        if a.licence and not a.add_source:
            tool["licence"] = a.licence
        changed = True
    if a.review:
        rp = a.review if os.path.isabs(a.review) else os.path.join(d, a.review)  # relative: inside the asset folder
        rel = os.path.relpath(os.path.abspath(rp), d).replace(os.sep, "/")
        man.setdefault("reviews", [])
        man["reviews"] = [r for r in man["reviews"] if r.get("render") != rel] + [
            {"render": rel, "verdict": a.verdict or "", "by": a.by or "agent", "date": time.strftime("%Y-%m-%d")}]
        changed = True
    if a.status:
        man["status"] = a.status
        changed = True
    if changed:
        with open(mp, "w", encoding="utf-8") as f:
            json.dump(man, f, indent=2)
    problems = []
    for k in ("name", "kind", "route", "targets", "sources", "outputs"):
        if k not in man:
            problems.append("missing %s" % k)
    if man.get("kind") not in KINDS:
        problems.append("kind must be one of %s" % ", ".join(KINDS))
    if man.get("route") not in ROUTES:
        problems.append("route must be one of %s" % ", ".join(ROUTES))
    for s in man.get("sources", []):
        if s.get("licence", "unknown") == "unknown":
            problems.append("source without a licence: %s" % s.get("url"))
    for o in man.get("outputs", []):
        fp = os.path.join(d, o["path"])
        if not os.path.isfile(fp):
            problems.append("output missing on disk: %s" % o["path"])
        elif a.validate and sha256(fp) != o.get("sha256"):
            problems.append("output changed since it was recorded: %s" % o["path"])
    res = {"ok": not problems, "manifest": mp, "status": man.get("status"), "outputs": len(man.get("outputs", [])),
           "sources": len(man.get("sources", [])), "problems": problems}
    if a.verify:
        height = a.height if a.height is not None else man.get("real_size_m")
        rows = verify_outputs(d, man.get("outputs", []), height, a.height_tol)
        res["verify"] = rows
        res["height_expected_m"] = height
        fails = [r for r in rows if r["status"] == "fail"]
        problems.extend("%s: %s %s" % (r["path"], r["rule"], r["detail"]) for r in fails)
        res["ok"] = not problems
    return emit(res, 0 if not problems else 1)


def verify_outputs(d, outputs, height=None, height_tol=0.01):
    """Re-import every recorded output in a blank Blender and diff it against what the manifest recorded:
    tris, bone names, clip lengths (one frame of slack), images that failed to load, and the height against an
    expected one. Trust the exported file, not the scene it came from. One row per output and rule."""
    rows = []
    for o in outputs:
        fp = os.path.join(d, o["path"])
        row = lambda rule, ok, detail, info=False: rows.append(
            {"path": o["path"], "rule": rule, "status": "info" if info else ("pass" if ok else "fail"), "detail": detail})
        if not os.path.isfile(fp):
            row("exists", False, "missing on disk")
            continue
        if o.get("sha256") and sha256(fp) != o["sha256"]:
            row("sha256", True, "changed since it was recorded", info=True)
        info = inspect_file(fp, fast=True)
        if not info.get("ok"):
            row("import", False, info.get("error", "could not import"))
            continue
        if "tris" in o:
            row("tris", info.get("tris") == o["tris"], "%s now, %s recorded" % (info.get("tris"), o["tris"]))
        if "bones" in o and "bones" in info:
            gone, new = sorted(set(o["bones"]) - set(info["bones"])), sorted(set(info["bones"]) - set(o["bones"]))
            row("bones", not gone and not new, "missing %s, extra %s" % (gone, new) if gone or new else "%d match" % len(o["bones"]))
        if "clips" in o and "clips" in info:
            slack = 1.0 / (info.get("fps") or o.get("fps") or 24)
            bad = {k: [v, info["clips"].get(k)] for k, v in o["clips"].items()
                   if info["clips"].get(k) is None or abs(info["clips"][k] - v) > slack + 1e-6}
            row("clips", not bad, "seconds [recorded, now]: %s" % bad if bad else "%d match" % len(o["clips"]))
        unloaded = [i["name"] for i in info.get("images", []) if i.get("loaded") is False]
        if info.get("images") is not None:
            row("images", not unloaded, "failed to load: %s" % unloaded if unloaded else "%d loaded" % len(info["images"]))
        dims = info.get("dims")
        if height and dims:
            yup = info.get("backend") != "blender" and fp.lower().endswith((".glb", ".gltf"))
            h = dims[1] if yup else dims[2]  # Blender is Z-up; trimesh and stdlib read glTF as Y-up
            off = h / height - 1
            row("height", abs(off) <= height_tol, "%.4g m vs %.4g m expected (%+.1f%%, tolerance %.1f%%)"
                % (h, height, off * 100, height_tol * 100))
    return rows


# -- run a bpy script

def split_bpy_args(a):
    """`pw.py bpy build.py --blend x.blend -- --out y`: argparse's REMAINDER swallows options written after the
    script name, so pull pw.py's own options out of the part before the first `--`; the rest goes to the script."""
    rest = list(a.args)
    cut = rest.index("--") if "--" in rest else len(rest)
    head, tail = rest[:cut], rest[cut + 1:]
    keep, i = [], 0
    while i < len(head):
        opt = head[i]
        name = opt.split("=", 1)[0]
        if name in ("--blend", "--timeout", "--lines"):
            val = opt.split("=", 1)[1] if "=" in opt else (head[i + 1] if i + 1 < len(head) else None)
            i += 1 if "=" in opt else 2
            setattr(a, name[2:], val if name == "--blend" else int(val))
            continue
        keep.append(opt)
        i += 1
    a.args = keep + tail
    return a


def cmd_bpy(a):
    a = split_bpy_args(a)
    r = run_blender_script(os.path.abspath(a.script), a.args, blend=os.path.abspath(a.blend) if a.blend else None, timeout=a.timeout)
    if "stdout" not in r:
        return emit(r, 1)
    out = {"ok": r["ok"], "exit_code": r["exit_code"], "seconds": r["seconds"], "blender": r["blender"],
           "output": condense(r["stdout"], a.lines), "errors": condense(r["stderr"], 20)}
    tb = [ln for ln in (r["stdout"] + "\n" + r["stderr"]).splitlines() if ln.startswith(("Traceback", "  File", "    ")) or re.match(r"^\w+Error", ln)]
    if tb and not r["ok"]:
        out["traceback"] = tb[-14:]
        out["hint"] = "bpy API traps by Blender version: polywright-blender references/bpy-api-traps.md"
    return emit(out, 0 if r["ok"] else 1)


# -- gen: image to 3D through ComfyUI

HY_SINGLE = ["hunyuan3d-dit-v2.safetensors", "hunyuan3d-dit-v2-turbo.safetensors"]
HY_MV = ["hunyuan3d-dit-v2-mv.safetensors", "hunyuan3d-dit-v2-mv-turbo.safetensors"]


def comfy_upload(host, path):
    import comfy_queue as cq
    with open(path, "rb") as f:
        return cq.upload(host, "pw_%s_%s" % (uuid.uuid4().hex[:8], os.path.basename(path)), f.read())


def comfy_fetch(host, file, dest):
    import comfy_queue as cq
    data = cq.fetch(host, file, timeout=300)
    with open(dest, "wb") as f:
        f.write(data)


def hunyuan_graph(ckpt, views, seed, steps, octree, prefix, cfg=5.0):
    g = {"1": {"class_type": "ImageOnlyCheckpointLoader", "inputs": {"ckpt_name": ckpt}},
         "5": {"class_type": "EmptyLatentHunyuan3Dv2", "inputs": {"resolution": 3072, "batch_size": 1}}}
    cond, n = {}, 10
    for view, name in views.items():
        g[str(n)] = {"class_type": "LoadImage", "inputs": {"image": name}}
        g[str(n + 1)] = {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["1", 1], "image": [str(n), 0], "crop": "center"}}
        cond[view] = [str(n + 1), 0]
        n += 2
    if len(views) == 1 and "front" in views and "-mv" not in ckpt:
        g["4"] = {"class_type": "Hunyuan3Dv2Conditioning", "inputs": {"clip_vision_output": cond["front"]}}
    else:
        g["4"] = {"class_type": "Hunyuan3Dv2ConditioningMultiView", "inputs": cond}
    g["6"] = {"class_type": "KSampler", "inputs": {"model": ["1", 0], "seed": seed, "steps": steps, "cfg": cfg, "sampler_name": "euler",
                                                   "scheduler": "normal", "positive": ["4", 0], "negative": ["4", 1],
                                                   "latent_image": ["5", 0], "denoise": 1.0}}
    g["7"] = {"class_type": "VAEDecodeHunyuan3D", "inputs": {"samples": ["6", 0], "vae": ["1", 2], "num_chunks": 8000, "octree_resolution": octree}}
    g["8"] = {"class_type": "VoxelToMesh", "inputs": {"voxel": ["7", 0], "algorithm": "surface net", "threshold": 0.6}}
    g["9"] = {"class_type": "SaveGLB", "inputs": {"mesh": ["8", 0], "filename_prefix": prefix}}
    return g


CUTOUT_MODELS = ("birefnet-general-lite", "u2net")  # MIT, Apache-2.0; rembg's own default, bria-rmbg, is non-commercial


def cutout_session():
    """(a rembg session, its model), or (None, why not). The first use of a model downloads it (about 200 MB)."""
    try:
        with contextlib.redirect_stdout(sys.stderr):  # without onnxruntime rembg prints advice and ends the program
            from rembg import new_session  # optional
    except ImportError:
        return None, "no rembg"
    except (Exception, SystemExit):
        return None, "rembg does not load"
    for name in CUTOUT_MODELS:
        try:
            return new_session(name), name
        except Exception as e:  # an older rembg without this model, or a failed download
            why = "%s: %s" % (name, str(e)[:80])
    return None, why


def prep_image(path, tmpdir, session=None, model="no rembg"):
    """Square, padded, white background, 1024 px. Needs Pillow; without it the image is sent as is. session and model
    come from cutout_session, once for all views."""
    try:
        from PIL import Image
    except ImportError:
        return path, "sent as is (no Pillow)"
    im = Image.open(path).convert("RGBA")
    note = "background kept (%s), padded to a white square" % model
    if session:
        try:
            from rembg import remove
            im = remove(im, session=session)
            note = "background removed (rembg, %s), padded to a white square" % model
        except Exception as e:
            note = "background kept (rembg: %s), padded to a white square" % str(e)[:80]
    bbox = im.getbbox() if im.mode == "RGBA" and im.getextrema()[3][0] < 255 else None
    if bbox:
        im = im.crop(bbox)
    w, h = im.size
    side = int(max(w, h) * 1.15)
    canvas = Image.new("RGBA", (side, side), (255, 255, 255, 255))
    canvas.paste(im, ((side - w) // 2, (side - h) // 2), im)
    out = os.path.join(tmpdir, os.path.splitext(os.path.basename(path))[0] + "_prep.png")
    canvas.convert("RGB").resize((1024, 1024)).save(out)
    return out, note


def comfy_run(host, graph, timeout):
    """The outputs of a finished job, by node. The timeout runs from the job's start, not from its place in the queue."""
    import comfy_queue as cq
    return cq.run(host, graph, timeout, "polywright")["outputs"]


def find_input(graph, key, info):
    """(nodes, input) for NODE.input, where NODE is a node id or a class_type (every node of that type) and the input may
    hold a dot itself (mode.qef). An input the host's definition of the node lacks is an error: ComfyUI ignores it, so
    the run would end well with the old settings."""
    cuts = [i for i, c in enumerate(key) if c == "." and key[:i] and key[i + 1:]]
    if not cuts:
        raise ValueError("expected NODE.input, got %r" % key)
    for i in reversed(cuts):
        node, inp = key[:i], key[i + 1:]
        hits = [k for k, v in graph.items() if k == node or v.get("class_type") == node]
        if hits:
            break
    else:
        raise ValueError("no node %s in the workflow" % key[:cuts[-1]])
    kind = graph[hits[0]]["class_type"]
    spec = info.get(kind, {}).get("input") or {}
    known = {name for group in spec.values() if isinstance(group, dict) for name in group}
    known.update(name for k in hits for name in graph[k].get("inputs", {}))
    if spec and not {inp, inp.split(".")[0]} & known:
        raise ValueError("node %s (%s) has no input %s; it has %s" % (node, kind, inp, ", ".join(sorted(known))))
    return hits, inp


def choices(info, node, inp):
    """The values a list input of this node takes; [] when it is no list."""
    for group in (info.get(node["class_type"], {}).get("input") or {}).values():
        s = group.get(inp) if isinstance(group, dict) else None
        if s:
            opts = s[0] if isinstance(s[0], list) else s[1].get("options", []) if len(s) > 1 and isinstance(s[1], dict) else []
            return [o.get("key") if isinstance(o, dict) else o for o in opts]
    return []


def apply_sets(graph, sets, uploaded, info):
    """--set NODE.input=VALUE. VALUE @path uploads a file first; numbers and true/false are parsed, unless the input is a
    list that holds them as text."""
    for item in sets:
        key, eq, text = item.partition("=")
        if not eq:
            raise ValueError("--set wants NODE.input=VALUE, got %r" % item)
        hits, inp = find_input(graph, key, info)
        val = text
        if text.startswith("@"):
            val = uploaded[text[1:]]
        elif re.fullmatch(r"-?\d+", text):
            val = int(text)
        elif re.fullmatch(r"-?\d*\.\d+", text):
            val = float(text)
        elif text in ("true", "false"):
            val = text == "true"
        for k in hits:
            graph[k].setdefault("inputs", {})[inp] = text if text in choices(info, graph[k], inp) else val


def drop_inputs(graph, keys, info):
    """--unset NODE.input: takes a link or value away, and with it every node that no output needs any more."""
    for key in keys:
        hits, inp = find_input(graph, key, info)
        if not [graph[k]["inputs"].pop(inp) for k in hits if inp in graph[k].get("inputs", {})]:
            raise ValueError("%s is not set in the workflow" % key)
    todo, keep = [k for k, v in graph.items() if info.get(v["class_type"], {}).get("output_node")], set()
    while keys and todo:
        k = todo.pop()
        if k in graph and k not in keep:
            keep.add(k)
            todo += [x[0] for x in graph[k].get("inputs", {}).values() if isinstance(x, list) and len(x) == 2]
    for k in [k for k in graph if keep and k not in keep]:
        del graph[k]


def graph_facts(graph, seed=None):
    """What a graph runs with, for the record: model files, seeds and steps by node. A seed given here first goes into
    every seed input (seed, noise_seed, model_seed, ...) that is no link."""
    models, seeds, steps = set(), {}, {}
    for k, v in graph.items():
        for name, x in v.get("inputs", {}).items():
            if re.search(r"(^|[_.])seed$", name, re.I) and isinstance(x, int):
                v["inputs"][name] = seeds["%s.%s" % (k, name)] = x if seed is None else seed
            elif name == "steps" and isinstance(x, int):
                steps["%s.%s" % (k, name)] = x
            elif isinstance(x, str) and re.search(r"\.(safetensors|sft|ckpt|gguf|pth?|bin|onnx)$", x, re.I):
                models.add(x)
    return {"models": sorted(models), "seeds": seeds, "steps": steps}


WIDGET_TYPES = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO", "COLOR", "COLORS", "CURVE", "RANGE", "LOAD_3D", "VIDEO_EDIT",
                "BOUNDING_BOX", "BOUNDING_BOXES", "COMFY_DYNAMICCOMBO_V3"}
UI_ONLY = {"Note", "MarkdownNote", "Reroute", "PrimitiveNode"}
PREVIEWS = {"PreviewImage", "MaskPreview", "Preview3D", "Preview3DAdvanced", "PreviewAny"}


def widget_values(spec, order, vals):
    """{input: value} from the editor's list of a node's widget values, which follows the node's definition without
    names. Sockets have no value there. A bounding box is followed by its four numbers, a dynamic list by the widgets of
    the chosen option (named list.sub), a seed by what happens to it after a run. A required input the list is too short
    for (a template older than the host) gets its default."""
    out = {}
    for group in ("required", "optional"):
        specs = spec.get(group) or {}
        for name in (order or {}).get(group) or specs:
            s = specs.get(name) or [None]
            opts = s[1] if len(s) > 1 and isinstance(s[1], dict) else {}
            typ = s[0]
            if opts.get("forceInput") or not (isinstance(typ, list) or typ in WIDGET_TYPES or opts.get("widgetType")):
                continue
            if vals:
                out[name] = vals.pop(0)
            elif group == "required" and "default" in opts:
                out[name] = opts["default"]
            else:
                continue
            if typ == "BOUNDING_BOX":
                del vals[:4]
            if typ == "COMFY_DYNAMICCOMBO_V3":
                chosen = next((o for o in opts.get("options", []) if o.get("key") == out[name]), {})
                out.update({"%s.%s" % (name, k): v for k, v in widget_values(chosen.get("inputs") or {}, None, vals).items()})
            if (opts.get("control_after_generate") or opts.get("image_upload") or name in ("seed", "noise_seed")) and vals \
                    and isinstance(vals[0], str) and vals[0] in ("fixed", "increment", "decrement", "randomize", "image"):
                vals.pop(0)
    return out


def ui_to_api(ui, info, drop_previews=True):
    """Convert a workflow saved from ComfyUI's editor (nodes and links) into the API format /prompt takes, using
    the host's own node definitions to map each node's widget values to input names. Muted nodes and notes are
    left out; a bypassed node passes its first input of the matching type through; preview nodes are dropped. A linked
    node the host does not know stays in, without inputs, so that the caller can say it is missing."""
    links = {l[0]: (l[1], l[2]) for l in ui.get("links", [])}  # link id -> (from node, from slot)
    nodes = {n["id"]: n for n in ui.get("nodes", [])}

    def source(link_id, seen=0):
        if link_id is None or link_id not in links or seen > 50:
            return None
        nid, slot = links[link_id]
        n = nodes.get(nid)
        if n is None or n.get("mode") == 2:
            return None
        if n.get("mode") == 4 or n["type"] == "Reroute":  # pass through
            want = (n.get("outputs") or [{}])[slot].get("type") if n.get("outputs") else None
            for i in n.get("inputs", []):
                if i.get("link") is not None and (n["type"] == "Reroute" or i.get("type") == want):
                    return source(i["link"], seen + 1)
            return None
        return [str(nid), slot]

    used = {links[i["link"]][0] for m in nodes.values() for i in m.get("inputs", []) if i.get("link") in links}
    api = {}
    for nid, n in nodes.items():
        t = n["type"]
        if t in UI_ONLY or n.get("mode") in (2, 4):
            continue
        if drop_previews and t in PREVIEWS and nid not in used:  # some previews pass their image on: keep those
            continue
        if t not in info:
            if nid in used or any(i.get("link") in links for i in n.get("inputs", [])):  # else a helper of the editor's
                api[str(nid)] = {"class_type": t, "inputs": {}}
            continue
        spec, order = info[t]["input"], info[t].get("input_order")
        wv, names = n.get("widgets_values") or [], n.get("widgets_values_named") or {}
        if isinstance(wv, dict):
            inputs = {k: v for k, v in wv.items() if not isinstance(v, dict)}
        elif names and len(names) == len(wv):  # newer editors store the names too, in the same order
            known = {k for group in ("required", "optional") for k in spec.get(group) or {}}
            inputs = {k: v for k, v in zip(names, wv) if k.split(".")[0] in known}
        else:
            inputs = widget_values(spec, order, list(wv))
        for k, v in widget_values(spec, order, []).items():  # defaults of what the template lacks
            if "." not in k:
                inputs.setdefault(k, v)
        inputs = {k: {"__value__": v} if isinstance(v, list) else v for k, v in inputs.items()}  # a bare list is a link
        for i in n.get("inputs", []):
            src = source(i.get("link"))
            if src is not None and src[0] in {str(k) for k, v in nodes.items() if v["type"] not in UI_ONLY}:
                inputs[i["name"]] = src
        api[str(nid)] = {"class_type": t, "inputs": inputs}
    # inputs pointing at dropped nodes go away; then drop nodes nothing reaches from an output node
    for v in api.values():
        v["inputs"] = {k: x for k, x in v["inputs"].items() if not (isinstance(x, list) and len(x) == 2 and x[0] not in api)}
    return api


def suffix(name):
    return os.path.splitext(name)[1].lower()


def run_workflow(a):
    """Any ComfyUI workflow: API format (Workflow > Export (API)) or the editor's own format (a template, a saved
    workflow), converted with ui_to_api. The image goes into every LoadImage node unless --set says otherwise."""
    idle = ["--" + n for n in ("left", "back", "right", "ckpt", "turbo", "steps", "octree") if getattr(a, n)]
    if idle:
        return emit({"ok": False, "error": "%s: only for the built-in graph; with --workflow set the node's input: "
                                           "--set NODE.input=VALUE (@file uploads a picture)" % ", ".join(idle)}, 2)
    with open(a.workflow, encoding="utf-8") as f:
        graph = json.load(f)
    ui = graph if ("nodes" in graph and "links" in graph) else None
    if ui:
        subs = {s["id"]: s.get("name") or "unnamed" for s in (ui.get("definitions") or {}).get("subgraphs", [])}
        subs = sorted({subs[n["type"]] for n in ui["nodes"] if n["type"] in subs and n.get("mode") not in (2, 4)})
        if subs:
            return emit({"ok": False, "error": "the workflow keeps nodes in subgraphs, which pw.py does not convert: %s" % ", ".join(subs),
                         "next": "open it in ComfyUI, Workflow > Export (API), and pass that file; or let comfy-cli write it: "
                                 "comfy run --workflow FILE --print-prompt"}, 1)
    host, tried = None, []
    for h in comfy_hosts(a.host):
        try:
            info = http_json(h + "/object_info", timeout=20)
        except Exception as e:
            tried.append({"host": h, "up": False, "error": str(e)[:100]})
            continue
        if ui:
            graph = ui_to_api(ui, info)
        missing = sorted({v.get("class_type") for v in graph.values() if v.get("class_type") not in info})
        tried.append({"host": h, "missing_nodes": missing})
        if not missing:
            host = h
            break
    if not host:
        return emit({"ok": False, "error": "no ComfyUI host has every node in the workflow", "tried": tried,
                     "next": ("missing_nodes: a newer ComfyUI or the node pack that brings them; "
                              if any(t.get("missing_nodes") for t in tried) else "")
                     + "a server on another port: pass --host http://127.0.0.1:PORT or set POLYWRIGHT_COMFYUI "
                       "(the default is only 8188)"}, 1)
    uploaded = {}
    paths = {a.image} | {it.split("=", 1)[1][1:] for it in (a.set or []) if "=@" in it}
    for pth in paths:
        if not os.path.isfile(pth):
            return emit({"ok": False, "error": "image not found: %s" % pth}, 1)
        uploaded[pth] = comfy_upload(host, pth)
    drop_inputs(graph, a.unset or [], info)
    if not any("=@" in it and "LoadImage" in it for it in (a.set or [])):
        for v in graph.values():
            if v.get("class_type") == "LoadImage":
                v["inputs"]["image"] = uploaded[a.image]
    apply_sets(graph, a.set or [], uploaded, info)
    facts, warnings = graph_facts(graph, a.seed), []
    shown = [k for k, v in graph.items() if uploaded[a.image] in [x for x in v.get("inputs", {}).values() if isinstance(x, str)]]
    if len(shown) != 1:
        warnings.append("--image went into nodes %s: give each view its own, --set NODE.image=@file" % ", ".join(shown) if shown
                        else "--image was not used: no LoadImage node was left for it")
    if a.seed is not None and not facts["seeds"]:
        warnings.append("--seed was not used: no node has a seed of its own")
    for w in warnings:  # before the run, which takes minutes
        print("   " + w, file=sys.stderr, flush=True)
    if a.save_api:
        os.makedirs(os.path.dirname(os.path.abspath(a.save_api)), exist_ok=True)
        with open(a.save_api, "w", encoding="utf-8") as f:
            json.dump(graph, f, indent=1)
    t0 = time.time()
    outputs = comfy_run(host, graph, a.timeout)
    files = [f for o in outputs.values() for v in o.values() if isinstance(v, list) for f in v
             if isinstance(f, dict) and re.search(r"\.(glb|gltf|obj|ply|stl|fbx|usdz?|spz|sog)$", str(f.get("filename", "")), re.I)]
    if not files:
        return emit({"ok": False, "error": "no mesh or splat file in the outputs", "outputs": str(outputs)[:400]}, 1)
    stem, want = os.path.splitext(os.path.abspath(a.out))
    os.makedirs(os.path.dirname(stem), exist_ok=True)
    files.sort(key=lambda f: suffix(f["filename"]) != want.lower())  # the kind that was asked for first
    saved = []
    for i, f0 in enumerate(files):
        kind = os.path.splitext(f0["filename"])[1]
        dest = stem + ("_%d" % i if i else "") + (want if kind.lower() == want.lower() else kind)
        comfy_fetch(host, f0, dest)
        saved.append(dest)
    res = {"ok": suffix(saved[0]) == want.lower() or not want, "out": saved[0], "all_outputs": saved, "host": host,
           "workflow": os.path.abspath(a.workflow), "sets": a.set or [], "unset": a.unset or [], **facts, "warnings": warnings,
           "seconds": round(time.time() - t0, 1), "next": "inspect and render; record the model and its licence with pw.py manifest"}
    if not res["ok"]:
        res["error"] = "the workflow made no %s; what it made is saved as %s" % (want, saved[0])
    with open(stem + ".gen.json", "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    return emit(res, 0 if res["ok"] else 1)


def cmd_gen(a):
    if a.workflow:
        return run_workflow(a)
    views = {"front": a.image}
    for v in ("left", "back", "right"):
        if getattr(a, v):
            views[v] = getattr(a, v)
    for v, p in views.items():
        if not os.path.isfile(p):
            return emit({"ok": False, "error": "%s image not found: %s" % (v, p)}, 1)
    out = os.path.abspath(a.out) + ("" if suffix(a.out) else ".glb")
    if suffix(out) != ".glb":  # said before the run, not after it
        return emit({"ok": False, "error": "the built-in graph makes a .glb, not a %s: pw.py convert turns it into one" % suffix(out)}, 2)
    multi = len(views) > 1
    want = [a.ckpt] if a.ckpt else (HY_MV if multi else HY_SINGLE)
    if a.turbo and not a.ckpt:
        want = list(reversed(want))
    host, ckpt, tried = None, None, []
    for h in comfy_hosts(a.host):
        try:
            cks = http_json(h + "/models/checkpoints", timeout=6)
            ckpt = next((c for w in want for c in (w, w.replace(".safetensors", "_fp16.safetensors")) if c in cks), None)
            tried.append({"host": h, "up": True, "has": [c for c in cks if "hunyuan3d" in c.lower()]})
            if ckpt:
                host = h
                break
        except Exception as e:
            tried.append({"host": h, "up": False, "error": str(e)[:100]})
    if not host:
        return emit({"ok": False, "error": "no ComfyUI host with %s" % " or ".join(want), "tried": tried,
                     "next": "start ComfyUI with the Hunyuan3D-2 checkpoints in models/checkpoints, set POLYWRIGHT_COMFYUI, or use a hosted generator (polywright-generate)"}, 1)
    notes, names, cut = {}, {}, () if a.no_prep else cutout_session()
    with tempfile.TemporaryDirectory(prefix="pw_gen_") as tmp:
        for v, p in views.items():
            pp, notes[v] = (p, "sent as is") if a.no_prep else prep_image(p, tmp, *cut)
            names[v] = comfy_upload(host, pp)
    seed = a.seed if a.seed is not None else random.randint(0, 2 ** 31)
    steps, octree = a.steps or (8 if "turbo" in ckpt else 30), a.octree or 256
    t0 = time.time()
    try:
        outputs = comfy_run(host, hunyuan_graph(ckpt, names, seed, steps, octree, "polywright/gen"), a.timeout)
    except Exception as e:
        return emit({"ok": False, "error": str(e), "host": host, "checkpoint": ckpt}, 1)
    files = [f for o in outputs.values() for v in o.values() if isinstance(v, list) for f in v if isinstance(f, dict) and str(f.get("filename", "")).endswith(".glb")]
    if not files:
        return emit({"ok": False, "error": "no .glb in the outputs", "outputs": str(outputs)[:400]}, 1)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    comfy_fetch(host, files[0], out)
    res = {"ok": True, "out": out, "host": host, "checkpoint": ckpt, "mode": "multi-view" if multi else "single-view",
           "views": list(views), "prep": notes, "seed": seed, "steps": steps, "octree": octree, "seconds": round(time.time() - t0, 1),
           "licence_note": "Hunyuan3D-2 community licence: not licensed in the EU, UK or South Korea; check terms before commercial use",
           "next": "untextured and unscaled, Y-up, many open edges: inspect, render, then convert --size-m or printable"}
    with open(os.path.splitext(out)[0] + ".gen.json", "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    return emit(res)


# -- texture maps

def cmd_texture(a):
    try:
        import numpy as np
        from PIL import Image
    except ImportError:
        return emit({"ok": False, "error": "texture needs numpy and Pillow in this Python (pip install numpy pillow)"}, 1)
    os.makedirs(a.out, exist_ok=True)
    stem = os.path.splitext(os.path.basename(a.image))[0]
    img = np.asarray(Image.open(a.image).convert("RGB"), dtype=np.float32) / 255.0
    out = {}
    if a.delight:  # divide out light baked into a photo: albedo is a material map, the scene lights it
        lin = np.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055) ** 2.4)
        y = lin @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
        r = max(1, min(y.shape) // 8)
        blur = y
        for _ in range(3):  # three box passes come close to a Gaussian
            for ax in (0, 1):
                pad = [(0, 0), (0, 0)]
                pad[ax] = (r + 1, r)
                c = np.cumsum(np.pad(blur, pad, mode="reflect"), axis=ax, dtype=np.float64)
                blur = ((np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - 2 * r - 1), axis=ax)) / (2 * r + 1)).astype(np.float32)
        lin = np.clip(lin * (float(np.median(y)) / np.maximum(blur, 1e-4))[..., None], 0, 1)
        img = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055).astype(np.float32)
        p = os.path.join(a.out, stem + "_albedo.png")
        Image.fromarray((img * 255).round().astype("uint8")).save(p)
        out["albedo_delit"] = p
    if a.seamless:
        h, w, _ = img.shape
        sh = np.roll(np.roll(img, h // 2, 0), w // 2, 1)
        yy = np.abs(np.linspace(-1, 1, h))[:, None]
        xx = np.abs(np.linspace(-1, 1, w))[None, :]
        wgt = np.clip(np.maximum(xx, yy) * 1.6 - 0.6, 0, 1)[..., None]  # 1 at the edges: use the shifted copy there
        img = img * (1 - wgt) + sh * wgt
        p = os.path.join(a.out, stem + "_seamless.png")
        Image.fromarray((img * 255).astype("uint8")).save(p)
        out["albedo_seamless"] = p
    def seam_rank(a):  # % of column boundaries whose mean jump is below the wrap edge's; ~100 = visible seam
        j = np.abs(a - np.roll(a, -1, 1)).mean(axis=(0, 2))
        return round(float((j < j[-1]).mean() * 100), 1)
    seam = {"h": seam_rank(img), "v": seam_rank(img.transpose(1, 0, 2))}
    if max(seam.values()) > 90:
        seam["warning"] = "the wrap edge is among the sharpest jumps in the image: it will show a seam when tiled; try --seamless"
    lum = img @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    hgt = (lum - lum.min()) / max(float(lum.max() - lum.min()), 1e-6)
    p = os.path.join(a.out, stem + "_height.png")
    Image.fromarray((hgt * 255).astype("uint8")).save(p)
    out["height"] = p
    gx = (np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)) * a.strength
    gy = (np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)) * a.strength
    n = np.dstack([-gx, gy if a.convention == "opengl" else -gy, np.ones_like(hgt)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    p = os.path.join(a.out, stem + "_normal_%s.png" % a.convention)
    Image.fromarray(((n * 0.5 + 0.5) * 255).astype("uint8")).save(p)
    out["normal"] = p
    rough = np.clip(0.55 + (0.5 - hgt) * 0.5, 0.05, 1.0)
    p = os.path.join(a.out, stem + "_roughness.png")
    Image.fromarray((rough * 255).astype("uint8")).save(p)
    out["roughness"] = p
    return emit({"ok": True, "maps": out, "seam_rank": seam, "convention": a.convention,
                 "note": "luminance-derived approximations (the classic CrazyBump trick), fine for props and terrain, wrong for measured materials; OpenGL = glTF, Blender, Unity; DirectX = Unreal"})


# -- place: real places from open data

OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
            "https://overpass.private.coffee/api/interpreter"]


def fetch(url, data=None, timeout=180):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_osm(s, w, n, e, path, refresh=False):
    if os.path.isfile(path) and not refresh:
        return json.load(open(path, encoding="utf-8")), "cache"
    b = "(%f,%f,%f,%f)" % (s, w, n, e)
    parts = ['nwr["building"]', 'way["highway"]', 'way["waterway"]', 'nwr["natural"]', 'nwr["landuse"]', 'nwr["leisure"]',
             'nwr["amenity"="parking"]', 'nwr["water"]', 'way["area:highway"]', 'node["highway"="street_lamp"]']
    # A box query only returns ways with a node in the box: a park or wood that encloses the whole box comes from
    # is_in at the centre (land-use tags only, so city and state boundaries stay out).
    lat0, lon0 = (s + n) / 2, (w + e) / 2
    around = "".join("%s(pivot.c)[%s];" % (kind, tag) for kind in ("way", "rel") for tag in ("leisure", "landuse", "natural"))
    q = ("[out:json][timeout:180];is_in(%f,%f)->.c;(" % (lat0, lon0) + "".join(x + b + ";" for x in parts) + around
         + ");out body;>;out skel qt;")  # only what place uses
    errs = []
    for i, url in enumerate(OVERPASS * 2):
        try:
            raw = fetch(url, data=urllib.parse.urlencode({"data": q}).encode(), timeout=240)
            if raw[:1] != b"{":  # a busy server can answer 200 with an HTML error page
                raise ValueError("not JSON: %r" % raw[:60])
            open(path, "wb").write(raw)
            return json.loads(raw.decode("utf-8")), url
        except Exception as ex:
            errs.append("%s: %s" % (url, str(ex)[:80]))
            time.sleep(5 + 5 * i)
    raise RuntimeError("Overpass failed: " + " | ".join(errs))


def read_tiff_f32(data):
    """Minimal reader for an uncompressed single-band float32 TIFF (strips or tiles)."""
    bo = "<" if data[:2] == b"II" else ">"
    (ifd,) = struct.unpack(bo + "I", data[4:8])
    (count,) = struct.unpack(bo + "H", data[ifd:ifd + 2])
    tags = {}
    sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 11: 4, 12: 8, 16: 8}
    fmts = {1: "B", 3: "H", 4: "I", 11: "f", 12: "d", 16: "Q"}
    for k in range(count):
        off = ifd + 2 + k * 12
        tag, typ, n = struct.unpack(bo + "HHI", data[off:off + 8])
        sz = sizes.get(typ, 1) * n
        voff = off + 8 if sz <= 4 else struct.unpack(bo + "I", data[off + 8:off + 12])[0]
        if typ in fmts:
            tags[tag] = list(struct.unpack(bo + fmts[typ] * n, data[voff:voff + sizes[typ] * n]))
        else:
            tags[tag] = data[voff:voff + sz]
    w, h = tags[256][0], tags[257][0]
    if tags.get(259, [1])[0] != 1:
        raise ValueError("compressed TIFF not supported")
    if tags.get(258, [32])[0] != 32:
        raise ValueError("expected 32-bit samples")
    vals = [0.0] * (w * h)
    if 324 in tags:  # tiled
        tw, th = tags[322][0], tags[323][0]
        across = (w + tw - 1) // tw
        for i, (o, c) in enumerate(zip(tags[324], tags[325])):
            tile = struct.unpack(bo + "%df" % (c // 4), data[o:o + c])
            ty, tx = divmod(i, across)
            for r in range(th):
                y = ty * th + r
                if y >= h:
                    break
                for cc in range(tw):
                    x = tx * tw + cc
                    if x < w:
                        vals[y * w + x] = tile[r * tw + cc]
    else:
        pos = 0
        for o, c in zip(tags[273], tags[279]):
            strip = struct.unpack(bo + "%df" % (c // 4), data[o:o + c])
            vals[pos:pos + len(strip)] = strip
            pos += len(strip)
    return w, h, vals


def png_decode(data):
    """Minimal PNG decoder: 8-bit RGB or RGBA, not interlaced. Returns (w, h, channels, bytes)."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, w = 8, b"", None
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            w, h, depth, ctype, _c, _f, inter = struct.unpack(">IIBBBBB", chunk)
            if depth != 8 or ctype not in (2, 6) or inter:
                raise ValueError("unsupported PNG (depth %d, colour type %d)" % (depth, ctype))
            ch = 3 if ctype == 2 else 4
        elif typ == b"IDAT":
            idat += chunk
        pos += 12 + ln
    raw = zlib.decompress(idat)
    stride = w * ch
    out = bytearray(h * stride)
    prev = bytearray(stride)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):
            a_ = line[x - ch] if x >= ch else 0
            b_ = prev[x]
            c_ = prev[x - ch] if x >= ch else 0
            if f == 1:
                line[x] = (line[x] + a_) & 255
            elif f == 2:
                line[x] = (line[x] + b_) & 255
            elif f == 3:
                line[x] = (line[x] + ((a_ + b_) >> 1)) & 255
            elif f == 4:
                pa, pb, pc = abs(b_ - c_), abs(a_ - c_), abs(a_ + b_ - 2 * c_)
                pr = a_ if pa <= pb and pa <= pc else (b_ if pb <= pc else c_)
                line[x] = (line[x] + pr) & 255
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, h, ch, bytes(out)


class Grid:
    """Elevation grid over the bbox in lat/lon; row 0 = north."""

    def __init__(self, s, w, n, e, nx, ny, vals):
        self.s, self.w, self.n, self.e, self.nx, self.ny, self.v = s, w, n, e, nx, ny, vals

    def at(self, lat, lon):
        fx = (lon - self.w) / (self.e - self.w) * (self.nx - 1)
        fy = (self.n - lat) / (self.n - self.s) * (self.ny - 1)
        fx = min(max(fx, 0), self.nx - 1.001)
        fy = min(max(fy, 0), self.ny - 1.001)
        x0, y0 = int(fx), int(fy)
        tx, ty = fx - x0, fy - y0
        v = self.v
        i = y0 * self.nx + x0
        return (v[i] * (1 - tx) * (1 - ty) + v[i + 1] * tx * (1 - ty) + v[i + self.nx] * (1 - tx) * ty + v[i + self.nx + 1] * tx * ty)


def fill_nodata(vals):
    good = [v for v in vals if -1000 < v < 9000]
    fill = min(good) if good else 0.0
    return [v if -1000 < v < 9000 else fill for v in vals], len(vals) - len(good)


def dem_usgs(s, w, n, e, nx, ny):
    url = ("https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?"
           + urllib.parse.urlencode({"bbox": "%f,%f,%f,%f" % (w, s, e, n), "bboxSR": 4326, "imageSR": 4326, "size": "%d,%d" % (nx, ny),
                                     "format": "tiff", "compression": "None", "pixelType": "F32",
                                     "interpolation": "RSP_BilinearInterpolation", "f": "image"}))
    tw, th, vals = read_tiff_f32(fetch(url, timeout=180))
    if (tw, th) != (nx, ny):
        raise ValueError("USGS returned %dx%d, asked %dx%d" % (tw, th, nx, ny))
    return vals


def dem_terrarium(s, w, n, e, nx, ny, res_m):
    lat0 = (s + n) / 2
    z = 15
    while z > 8 and 156543.03 * math.cos(math.radians(lat0)) / 2 ** z < res_m / 2:
        z -= 1

    def merc(lat, lon):
        k = 2 ** z * 256
        return (lon + 180) / 360 * k, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * k

    x0, y0 = merc(n, w)
    x1, y1 = merc(s, e)
    tiles = {}
    for tx in range(int(x0 // 256), int(x1 // 256) + 1):
        for ty in range(int(y0 // 256), int(y1 // 256) + 1):
            tw, th, ch, px = png_decode(fetch("https://s3.amazonaws.com/elevation-tiles-prod/terrarium/%d/%d/%d.png" % (z, tx, ty), timeout=60))
            tiles[(tx, ty)] = (ch, px)
    vals = []
    for r in range(ny):
        lat = n - (n - s) * r / max(ny - 1, 1)
        for c in range(nx):
            lon = w + (e - w) * c / max(nx - 1, 1)
            X, Y = merc(lat, lon)
            ch, px = tiles[(int(X // 256), int(Y // 256))]
            i = (int(Y % 256) * 256 + int(X % 256)) * ch
            vals.append(px[i] * 256 + px[i + 1] + px[i + 2] / 256.0 - 32768)
    return vals, z


ROAD_W = {"motorway": 14, "trunk": 12, "primary": 10, "secondary": 9, "tertiary": 8, "residential": 7, "unclassified": 6,
          "living_street": 5, "service": 4, "pedestrian": 4, "track": 3, "cycleway": 2.5, "footway": 2, "path": 1.8,
          "bridleway": 2, "steps": 2}
GROUND = [  # (class, test, colour): the first matching test names an area's class; smaller areas paint over larger
    ("water", lambda t: t.get("natural") == "water" or "water" in t or t.get("waterway") == "riverbank" or t.get("leisure") == "swimming_pool", (0.25, 0.48, 0.70)),
    ("pitch", lambda t: t.get("leisure") in ("pitch", "track"), (0.45, 0.62, 0.35)),
    ("sand", lambda t: t.get("natural") in ("sand", "beach") or t.get("surface") == "sand", (0.84, 0.77, 0.58)),
    ("playground", lambda t: t.get("leisure") == "playground", (0.70, 0.52, 0.38)),
    ("paved", lambda t: t.get("amenity") == "parking" or t.get("area:highway") or (t.get("highway") == "pedestrian" and t.get("area") == "yes"), (0.55, 0.55, 0.55)),
    ("wood", lambda t: t.get("natural") in ("wood", "scrub") or t.get("landuse") == "forest", (0.24, 0.40, 0.22)),
    ("grass", lambda t: t.get("landuse") in ("grass", "meadow", "recreation_ground", "village_green") or t.get("leisure") in ("garden", "dog_park"), (0.44, 0.60, 0.30)),
    ("park", lambda t: t.get("leisure") in ("park", "nature_reserve"), (0.48, 0.62, 0.34)),
]
GROUND_DEFAULT = (0.62, 0.60, 0.52)


class Local:
    """Equirectangular projection around the bbox centre: metres east (x) and north (y). Good to a few km."""

    def __init__(self, lat0, lon0):
        p = math.radians(lat0)
        self.lat0, self.lon0 = lat0, lon0
        self.ky = 111132.92 - 559.82 * math.cos(2 * p) + 1.175 * math.cos(4 * p)
        self.kx = 111412.84 * math.cos(p) - 93.5 * math.cos(3 * p)

    def xy(self, lat, lon):
        return ((lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky)


def poly_area(pts):
    return sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts))) / 2.0


def earclip(pts):
    """Triangulate a simple polygon (no holes). Returns index triples into pts (CCW)."""
    n = len(pts)
    if n < 3:
        return []
    idx = list(range(n))
    if poly_area(pts) < 0:
        idx.reverse()

    def inside(p, a, b, c):
        d1 = (p[0] - b[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (p[1] - b[1])
        d2 = (p[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (p[1] - c[1])
        d3 = (p[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (p[1] - a[1])
        return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))

    tris, guard = [], 0
    while len(idx) > 3 and guard < n * n:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = pts[i0], pts[i1], pts[i2]
            cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cross <= 1e-12:
                continue
            if any(inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        tris.append(tuple(idx))
    elif len(idx) > 3:  # degenerate leftovers: fan them
        for k in range(1, len(idx) - 1):
            tris.append((idx[0], idx[k], idx[k + 1]))
    return tris


def clean_ring(ring, eps=0.05):
    """Drop repeated and collinear points so prisms stay manifold."""
    out = []
    for p in ring:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append(p)
    if len(out) > 1 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    changed = True
    while changed and len(out) > 3:
        changed = False
        for i in range(len(out)):
            a, b, c = out[i - 1], out[i], out[(i + 1) % len(out)]
            if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) < eps * eps:
                out.pop(i)
                changed = True
                break
    return out


def clip_ring(ring, hw, hh):
    """Sutherland-Hodgman clip of a polygon to the rectangle |x|<=hw, |y|<=hh."""
    def clip(pts, inside, inter):
        out = []
        for i in range(len(pts)):
            cur, prev = pts[i], pts[i - 1]
            if inside(cur):
                if not inside(prev):
                    out.append(inter(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(inter(prev, cur))
        return out

    def ix(x0):
        return lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / ((b[0] - a[0]) or 1e-12))

    def iy(y0):
        return lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / ((b[1] - a[1]) or 1e-12), y0)

    pts = ring
    for inside, inter in ((lambda p: p[0] >= -hw, ix(-hw)), (lambda p: p[0] <= hw, ix(hw)),
                          (lambda p: p[1] >= -hh, iy(-hh)), (lambda p: p[1] <= hh, iy(hh))):
        if not pts:
            break
        pts = clip(pts, inside, inter)
    return pts


def clip_line(line, hw, hh):
    """Split a polyline into the pieces inside the rectangle (Liang-Barsky per segment)."""
    pieces, cur = [], []
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        dx, dy = x1 - x0, y1 - y0
        t0, t1, ok = 0.0, 1.0, True
        for pp, q in ((-dx, x0 + hw), (dx, hw - x0), (-dy, y0 + hh), (dy, hh - y0)):
            if pp == 0:
                if q < 0:
                    ok = False
            else:
                r = q / pp
                if pp < 0:
                    t0 = max(t0, r)
                else:
                    t1 = min(t1, r)
        if not ok or t0 > t1:
            if len(cur) > 1:
                pieces.append(cur)
            cur = []
            continue
        a, b = (x0 + dx * t0, y0 + dy * t0), (x0 + dx * t1, y0 + dy * t1)
        if not cur or cur[-1] != a:
            if len(cur) > 1:
                pieces.append(cur)
            cur = [a]
        cur.append(b)
        if t1 < 1.0:
            pieces.append(cur)
            cur = []
    if len(cur) > 1:
        pieces.append(cur)
    return pieces


def stitch_rings(segments):
    """Join open way node lists end to end into closed rings (multipolygon members are often split)."""
    rings, open_ = [], [list(x) for x in segments if len(x) > 1]
    while open_:
        cur = open_.pop(0)
        grown = True
        while cur[0] != cur[-1] and grown:
            grown = False
            for i, seg in enumerate(open_):
                if seg[0] == cur[-1]:
                    cur += seg[1:]
                elif seg[-1] == cur[-1]:
                    cur += seg[::-1][1:]
                elif seg[-1] == cur[0]:
                    cur = seg + cur[1:]
                elif seg[0] == cur[0]:
                    cur = seg[::-1] + cur[1:]
                else:
                    continue
                open_.pop(i)
                grown = True
                break
        if cur[0] == cur[-1] and len(cur) > 3:
            rings.append(cur)
    return rings


def point_in_poly(x, y, pts):
    ins = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            ins = not ins
        j = i
    return ins


# Untagged OSM buildings: storeys by type, or fixed hall heights (m). Values our own (CHANGELOG 0.6.24).
TYPE_STOREYS = dict(bungalow=1, static_caravan=1, kiosk=1, cabin=1.2, house=2, detached=2, villa=2, farm=2,
                    kindergarten=2, semidetached_house=2.3, terrace=2.6, school=2.6, retail=1.4, shop=1.4,
                    supermarket=1.4, parking=3, college=3, university=3, civic=3, public=3, government=3.5,
                    apartments=4.5, residential=4.5, dormitory=4.5, hotel=5, hospital=5)
HALL_M = dict(cathedral=30, church=15, mosque=15, synagogue=15, temple=12, religious=12, chapel=9, industrial=9,
              warehouse=9, hangar=10, barn=8, stable=6, sports_hall=11, sports_centre=11, stadium=20,
              greenhouse=3.5, service=3.5, transportation=4, **dict.fromkeys(
                  "garage garages shed carport roof hut toilets guardhouse".split(), 3))

def parse_height(t, area=None):
    """Height (m) and its source: an OSM height, building:levels, or a typology default from the building type
    and, when given, the footprint `area` in m2."""
    for k in ("height", "est_height"):
        if t.get(k):
            try:
                return float(re.sub(r"[^0-9.]", "", str(t[k]).split(";")[0])), "osm height"
            except ValueError:
                pass
    if t.get("building:levels"):
        try:
            return float(t["building:levels"]) * 3.2 + 1.0, "levels"
        except ValueError:
            pass
    b = str(t.get("building", "yes")).lower()
    if t.get("man_made") == "tower":
        return 15.0, "default"
    if b in HALL_M:
        return float(HALL_M[b]), "default"
    n = TYPE_STOREYS.get(b) or (2.0 if area is None else next((n for lim, n in ((40, 1), (150, 2), (600, 3), (2000, 4)) if area < lim), 5))
    return n * LEVEL_M + 1.0, "default"

LEVEL_M = 3.2           # metres per storey, polywright's own default (the OSM wiki suggests none)
ROOF_PITCH_DEG = 30.0   # roof slope when a roof shape has no roof:height, roof:levels or roof:angle (own default)
ROOF_AS = {"gabled": "gabled", "saltbox": "gabled", "gambrel": "gabled", "mansard": "hipped", "half-hipped": "hipped",
           "hipped": "hipped", "pyramidal": "pyramidal", "skillion": "skillion", "dome": "pyramidal", "onion": "pyramidal",
           "round": "gabled"}


def _num(t, k):
    try:
        return float(re.sub(r"[^0-9.]", "", str(t.get(k, "")).split(";")[0]) or "x")
    except ValueError:
        return None


def min_rect(ring):
    """Minimum-area rectangle around a ring: (centre, long axis unit, short axis unit, long side, short side)."""
    best = None
    n = len(ring)
    for i in range(n):
        (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-9:
            continue
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        us = [x * ux + y * uy for x, y in ring]
        vs = [-x * uy + y * ux for x, y in ring]
        area = (max(us) - min(us)) * (max(vs) - min(vs))
        if best is None or area < best[0]:
            best = (area, ux, uy, min(us), max(us), min(vs), max(vs))
    _, ux, uy, u0, u1, v0, v1 = best
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    centre = (cu * ux - cv * uy, cu * uy + cv * ux)
    a, b = (ux, uy), (-uy, ux)
    if (u1 - u0) >= (v1 - v0):
        return centre, a, b, u1 - u0, v1 - v0
    return centre, b, (-a[0], -a[1]), v1 - v0, u1 - u0


def is_convex(ring):
    sign = 0
    n = len(ring)
    for i in range(n):
        (x0, y0), (x1, y1), (x2, y2) = ring[i], ring[(i + 1) % n], ring[(i + 2) % n]
        c = (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
        if abs(c) > 1e-12:
            if sign and (c > 0) != (sign > 0):
                return False
            sign = c
    return True


def roof_solid(shape, ring, z0, rh, along=True, direction=None):
    """Closed, outward roof solid sitting at z0, rh high, on the ring's minimum-area rectangle (on the ring itself
    for a pyramid over a convex footprint). Ridges run along the long side unless along is False; a skillion's
    low edge faces the compass `direction` (degrees), else the long side's left."""
    if shape == "pyramidal" and is_convex(ring):
        n = len(ring)
        cx = sum(x for x, _ in ring) / n
        cy = sum(y for _, y in ring) / n
        verts = [(x, y, z0) for x, y in ring] + [(cx, cy, z0 + rh)]
        tris = [(c, b, a) for a, b, c in earclip(ring)]
        tris += [(i, (i + 1) % n, n) for i in range(n)]
        return verts, tris
    (cx, cy), u, v, L, W = min_rect(ring)
    if not along and shape in ("gabled", "hipped"):
        u, v, L, W = v, (-u[0], -u[1]), W, L

    def at(a, b, z):
        return (cx + u[0] * a + v[0] * b, cy + u[1] * a + v[1] * b, z)

    hl, hw = L / 2, W / 2
    base = [at(-hl, -hw, z0), at(hl, -hw, z0), at(hl, hw, z0), at(-hl, hw, z0)]  # CCW seen from above
    top = z0 + rh
    if shape == "gabled":
        verts = base + [at(-hl, 0, top), at(hl, 0, top)]
        tris = [(0, 2, 1), (0, 3, 2), (0, 1, 5), (0, 5, 4), (2, 3, 4), (2, 4, 5), (1, 2, 5), (3, 0, 4)]
    elif shape == "hipped" and L > W:
        r = hl - hw
        verts = base + [at(-r, 0, top), at(r, 0, top)]
        tris = [(0, 2, 1), (0, 3, 2), (0, 1, 5), (0, 5, 4), (2, 3, 4), (2, 4, 5), (1, 2, 5), (3, 0, 4)]
    elif shape == "skillion":
        side = 0  # index of the low edge: 0 = -v side, 1 = +u, 2 = +v, 3 = -u
        if direction is not None:
            d = (math.sin(math.radians(direction)), math.cos(math.radians(direction)))
            dots = [-(d[0] * v[0] + d[1] * v[1]), d[0] * u[0] + d[1] * u[1], d[0] * v[0] + d[1] * v[1], -(d[0] * u[0] + d[1] * u[1])]
            side = dots.index(max(dots))
        hi_a, hi_b = (side + 2) % 4, (side + 3) % 4  # the edge opposite the low one rises
        verts = base + [(base[hi_a][0], base[hi_a][1], top), (base[hi_b][0], base[hi_b][1], top)]
        lo_a, lo_b = side, (side + 1) % 4
        tris = [(0, 2, 1), (0, 3, 2), (lo_a, lo_b, 4), (lo_a, 4, 5), (lo_b, hi_a, 4), (hi_b, lo_a, 5), (hi_a, hi_b, 5), (hi_a, 5, 4)]
    else:  # pyramidal on the rectangle, and hipped on a square
        verts = base + [at(0, 0, top)]
        tris = [(0, 2, 1), (0, 3, 2), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return verts, tris


def building_mesh(ring, ground, t, bottom=None):
    """One building or building:part (OSM Simple 3D Buildings): walls from min_height up to the eaves and a
    roof solid on top. `height` includes the roof; storeys count LEVEL_M. Returns (verts, tris, info), ENU metres;
    `bottom` overrides the walls' foot (prints stand everything on the ground)."""
    total, why = parse_height(t, abs(poly_area(ring)))
    has_height = why == "osm height"
    shape = str(t.get("roof:shape", "flat")).lower()
    kind = ROOF_AS.get(shape)
    info = {"why": why, "roof": "flat"}
    lo = _num(t, "min_height")
    if lo is None and _num(t, "building:min_level") is not None:
        lo = _num(t, "building:min_level") * LEVEL_M
    lo = lo or 0.0
    rh = 0.0
    if kind:
        (_, _), _, _, L, W = min_rect(ring)
        span = W / 2 if kind != "skillion" else W
        rh = _num(t, "roof:height")
        if rh is None and _num(t, "roof:levels") is not None:
            rh = _num(t, "roof:levels") * LEVEL_M
        if rh is None:
            ang = _num(t, "roof:angle")
            rh = math.tan(math.radians(ang if ang is not None else ROOF_PITCH_DEG)) * span
        fill = abs(poly_area(ring)) / max(L * W, 1e-9)
        if kind == "pyramidal" and is_convex(ring):
            pass
        elif fill < 0.75:
            info["roof"] = "flat (footprint not rectangular)"
            kind, rh = None, 0.0
    if has_height:  # height includes the roof
        eaves = total - rh if total - rh > lo + 0.5 else max(lo + 0.5, total * 0.6)
        rh = total - eaves if kind else 0.0
    elif why == "levels":  # building:levels counts from the ground, min_level storeys included; the roof sits on top
        eaves = max(total, lo + 0.5)
    else:
        eaves = lo + total
    z0 = ground - 0.3 if bottom is None and lo <= 0 else (ground + lo if bottom is None else bottom)
    verts, tris = prism(ring, z0, ground + eaves)
    if kind and rh > 0.05:
        along = str(t.get("roof:orientation", "along")).lower() != "across"
        rv, rt = roof_solid(kind, ring, ground + eaves, rh, along, _num(t, "roof:direction"))
        o = len(verts)
        verts += rv
        tris += [(a + o, b + o, c + o) for a, b, c in rt]
        info["roof"] = kind if kind == shape else "%s as %s" % (shape, kind)
    info["top"] = round(eaves + (rh if kind else 0.0), 2)
    return verts, tris, info


class Mesh:
    def __init__(self, name, color):
        self.name, self.color, self.v, self.f = name, color, [], []

    def add(self, verts, faces):
        o = len(self.v)
        self.v += verts
        self.f += [tuple(i + o for i in f) for f in faces]


def prism(ring, z0, z1):
    """Closed prism over a CCW ring (x, y). Returns (verts, tris) with ENU coordinates."""
    n = len(ring)
    verts = [(x, y, z0) for x, y in ring] + [(x, y, z1) for x, y in ring]
    tris = [(a + n, b + n, c + n) for a, b, c in earclip(ring)]
    tris += [(c, b, a) for a, b, c in earclip(ring)]
    for i in range(n):
        j = (i + 1) % n
        tris += [(i, j, j + n), (i, j + n, i + n)]
    return verts, tris


def ribbon(line, half, zf, lift, closed_depth=None):
    """A strip of width 2*half along a polyline (x, y), draped by zf(x, y) + lift. Optional closed slab."""
    pts = []
    for i, (x, y) in enumerate(line):
        a = line[max(i - 1, 0)]
        b = line[min(i + 1, len(line) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1.0
        nx_, ny_ = -dy / L * half, dx / L * half
        pts.append(((x + nx_, y + ny_), (x - nx_, y - ny_)))
    verts, tris = [], []
    for (l, r) in pts:
        verts += [(l[0], l[1], zf(*l) + lift), (r[0], r[1], zf(*r) + lift)]
    for i in range(len(pts) - 1):
        a, b, c, d = 2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3
        tris += [(a, b, d), (a, d, c)]
    if closed_depth is not None:
        m = len(verts)
        verts += [(x, y, z - lift - closed_depth) for x, y, z in verts[:m]]
        for i in range(len(pts) - 1):
            a, b, c, d = 2 * i + m, 2 * i + 1 + m, 2 * i + 2 + m, 2 * i + 3 + m
            tris += [(a, d, b), (a, c, d)]
            tris += [(2 * i, 2 * i + 2, c), (2 * i, c, a), (2 * i + 1, b, d), (2 * i + 1, d, 2 * i + 3)]
        last = len(pts) - 1
        tris += [(0, m, m + 1), (0, m + 1, 1), (2 * last, 2 * last + 1, 2 * last + 1 + m), (2 * last, 2 * last + 1 + m, 2 * last + m)]
    return verts, tris


def densify(line, step):
    out = [line[0]]
    for (x0, y0), (x1, y1) in zip(line, line[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        k = max(1, int(L / step))
        for i in range(1, k + 1):
            out.append((x0 + (x1 - x0) * i / k, y0 + (y1 - y0) * i / k))
    return out


def terrain_block(vgrid, nx, ny, k, pz):
    """Closed, outward-facing solid under a height grid (row 0 north): top grid scaled by k with heights pz(z),
    four skirt walls and a flat bottom at z=0."""
    tile = Mesh("tile", GROUND_DEFAULT)
    top = [(x * k, y * k, pz(z)) for x, y, z in vgrid]
    bot = [(x * k, y * k, 0.0) for x, y, z in vgrid]
    tile.v = top + bot
    n = len(top)
    f = []
    for r in range(ny - 1):
        for c in range(nx - 1):
            i = r * nx + c
            f += [(i, i + nx, i + nx + 1), (i, i + nx + 1, i + 1)]
    rim = [0] + [c for c in range(1, nx)] + [r * nx + nx - 1 for r in range(1, ny)]         + [(ny - 1) * nx + c for c in range(nx - 2, -1, -1)] + [r * nx for r in range(ny - 2, 0, -1)]
    for i in range(len(rim)):  # the rim runs clockwise seen from above
        a, b = rim[i], rim[(i + 1) % len(rim)]
        f += [(a, b + n, a + n), (a, b, b + n)]
    for i in range(1, len(rim) - 1):  # bottom: a fan over the rectangle's rim
        f.append((rim[0] + n, rim[i] + n, rim[i + 1] + n))
    tile.f = f
    return tile


def write_glb(path, meshes, enu_to_gltf=True):
    """Meshes in ENU metres -> GLB (Y up, -Z north). One node per mesh, flat-shaded (no normals stored)."""
    bin_, views, accs, gmeshes, nodes, mats = bytearray(), [], [], [], [], []

    def add_view(data, target):
        while len(bin_) % 4:
            bin_.append(0)
        views.append({"buffer": 0, "byteOffset": len(bin_), "byteLength": len(data), "target": target})
        bin_.extend(data)
        return len(views) - 1

    for m in meshes:
        if not m.f:
            continue
        vs = [(x, z, -y) for x, y, z in m.v] if enu_to_gltf else m.v
        flat = [c for v in vs for c in v]
        pv = add_view(struct.pack("<%df" % len(flat), *flat), 34962)
        lo = [min(v[i] for v in vs) for i in range(3)]
        hi = [max(v[i] for v in vs) for i in range(3)]
        accs.append({"bufferView": pv, "componentType": 5126, "count": len(vs), "type": "VEC3", "min": lo, "max": hi})
        pa = len(accs) - 1
        idx = [i for f in m.f for i in f]
        iv = add_view(struct.pack("<%dI" % len(idx), *idx), 34963)
        accs.append({"bufferView": iv, "componentType": 5125, "count": len(idx), "type": "SCALAR"})
        mats.append({"name": m.name, "pbrMetallicRoughness": {"baseColorFactor": list(m.color) + [1.0], "metallicFactor": 0.0, "roughnessFactor": 0.9}})
        gmeshes.append({"name": m.name, "primitives": [{"attributes": {"POSITION": pa}, "indices": len(accs) - 1, "material": len(mats) - 1}]})
        nodes.append({"name": m.name, "mesh": len(gmeshes) - 1})
    while len(bin_) % 4:
        bin_.append(0)
    g = {"asset": {"version": "2.0", "generator": "polywright %s" % VERSION}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
         "nodes": nodes, "meshes": gmeshes, "materials": mats, "accessors": accs, "bufferViews": views,
         "buffers": [{"byteLength": len(bin_)}]}
    js = json.dumps(g, separators=(",", ":")).encode("utf-8")
    js += b" " * ((4 - len(js) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(bin_)))
        f.write(struct.pack("<I4s", len(js), b"JSON") + js)
        f.write(struct.pack("<I4s", len(bin_), b"BIN\x00") + bytes(bin_))


def write_stl(path, meshes, scale=1.0):
    tris = []
    for m in meshes:
        for a, b, c in m.f:
            tris.append((m.v[a], m.v[b], m.v[c]))
    with open(path, "wb") as f:
        f.write(b"polywright".ljust(80, b" ") + struct.pack("<I", len(tris)))
        for a, b, c in tris:
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            nx_, ny_, nz_ = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            L = math.sqrt(nx_ * nx_ + ny_ * ny_ + nz_ * nz_) or 1.0
            f.write(struct.pack("<12fH", nx_ / L, ny_ / L, nz_ / L, *(c_ * scale for c_ in a), *(c_ * scale for c_ in b), *(c_ * scale for c_ in c), 0))
    return len(tris)


def cmd_place(a):
    if a.bbox:
        s, w, n, e = [float(x) for x in a.bbox.split(",")]
    elif a.center:
        lat, lon = [float(x) for x in a.center.split(",")]
        half = a.size_m / 2.0
        loc = Local(lat, lon)
        s, n = lat - half / loc.ky, lat + half / loc.ky
        w, e = lon - half / loc.kx, lon + half / loc.kx
    else:
        return emit({"ok": False, "error": "give --bbox S,W,N,E or --center LAT,LON --size-m M"}, 2)
    if not (s < n and w < e):
        return emit({"ok": False, "error": "bbox must be S,W,N,E with S<N and W<E"}, 2)
    out = os.path.abspath(a.out)
    os.makedirs(os.path.join(out, "data"), exist_ok=True)
    loc = Local((s + n) / 2, (w + e) / 2)
    width_m, height_m = (e - w) * loc.kx, (n - s) * loc.ky
    if width_m * height_m > a.max_km2 * 1e6:
        return emit({"ok": False, "error": "area %.2f km2 is over --max-km2 %.1f (Overpass load and mesh size); split it or raise the limit" % (width_m * height_m / 1e6, a.max_km2)}, 2)
    notes, credits = [], ["Map data (c) OpenStreetMap contributors, ODbL 1.0 (openstreetmap.org/copyright)"]
    osm, src = fetch_osm(s, w, n, e, os.path.join(out, "data", "osm.json"), a.refresh)
    notes.append("OSM from %s" % src)
    # ---- elevation
    res_m = a.res or max(1.0, round(max(width_m, height_m) / 256.0, 1))
    nx, ny = max(2, min(1024, int(width_m / res_m) + 1)), max(2, min(1024, int(height_m / res_m) + 1))
    dem = a.dem
    in_us = -125 <= w <= -66 and 24 <= s <= 50
    vals = None
    demc = os.path.join(out, "data", "dem_%s_%dx%d.json" % (dem, nx, ny))
    if os.path.isfile(demc) and not a.refresh:
        cached = json.load(open(demc))
        vals, dem = cached["v"], cached["source"]
    else:
        if dem in ("auto", "usgs") and (in_us or dem == "usgs"):
            try:
                vals = dem_usgs(s, w, n, e, nx, ny)
                dem = "usgs"
            except Exception as ex:
                notes.append("USGS 3DEP failed (%s); trying terrarium" % str(ex)[:80])
        if vals is None and dem in ("auto", "usgs", "terrarium"):
            try:
                vals, z = dem_terrarium(s, w, n, e, nx, ny, res_m)
                dem = "terrarium z%d" % z
            except Exception as ex:
                notes.append("terrarium failed (%s); flat ground" % str(ex)[:80])
        if vals is None:
            vals, dem = [0.0] * (nx * ny), "flat"
        vals, holes = fill_nodata(vals)
        if holes:
            notes.append("%d no-data elevation cells filled with the minimum" % holes)
        json.dump({"source": dem, "v": vals}, open(demc, "w"))
    if dem.startswith("usgs"):
        credits.append("Elevation: USGS 3D Elevation Program (public domain)")
    elif dem.startswith("terrarium"):
        credits.append("Elevation: Mapzen Terrain Tiles on AWS (sources include SRTM, 3DEP, ETOPO1, EU-DEM; see github.com/tilezen/joerd attribution)")
    grid = Grid(s, w, n, e, nx, ny, vals)
    zmin = min(vals)

    def zf(x, y):
        return grid.at(loc.lat0 + y / loc.ky, loc.lon0 + x / loc.kx) - zmin

    # ---- OSM elements
    nodes = {el["id"]: el for el in osm.get("elements", []) if el["type"] == "node"}
    ways = {el["id"]: el for el in osm.get("elements", []) if el["type"] == "way"}

    def ring_of(wy):
        return [loc.xy(nodes[i]["lat"], nodes[i]["lon"]) for i in wy.get("nodes", []) if i in nodes]

    areas = []  # (tags, ring, osm id)
    holes = {}  # osm id -> inner rings (islands in a lake, clearings in a wood)
    for wy in ways.values():
        t = wy.get("tags", {})
        nd = wy.get("nodes", [])
        if len(nd) > 3 and nd[0] == nd[-1] and t:
            areas.append((t, ring_of(wy)[:-1], wy["id"]))
    for rel in (el for el in osm.get("elements", []) if el["type"] == "relation"):
        t = rel.get("tags", {})
        if t.get("type") == "multipolygon":
            outer = [ways[m["ref"]]["nodes"] for m in rel.get("members", [])
                     if m["type"] == "way" and m.get("role") == "outer" and m["ref"] in ways]
            for ids in stitch_rings(outer):
                r = [loc.xy(nodes[i]["lat"], nodes[i]["lon"]) for i in ids if i in nodes]
                if len(r) > 3:
                    areas.append((t, r[:-1], rel["id"]))
            inner = [ways[m["ref"]]["nodes"] for m in rel.get("members", [])
                     if m["type"] == "way" and m.get("role") == "inner" and m["ref"] in ways]
            holes[rel["id"]] = [[loc.xy(nodes[i]["lat"], nodes[i]["lon"]) for i in ids if i in nodes] for ids in stitch_rings(inner)]
    hw, hh = width_m / 2, height_m / 2
    clipped = []
    for t, ring, oid in areas:
        r = clean_ring(clip_ring(clean_ring(ring), hw, hh))
        if len(r) >= 3 and abs(poly_area(r)) > 0.5:
            clipped.append((t, r, oid))
    areas = clipped
    # ---- terrain classes per cell
    cls_names = [g[0] for g in GROUND]
    xs = [(-width_m / 2) + width_m * c / (nx - 1) for c in range(nx)]
    ys = [(height_m / 2) - height_m * r / (ny - 1) for r in range(ny)]
    cell_cls = [-1] * ((nx - 1) * (ny - 1))
    # Paint large areas first and smaller ones over them: an island (wood) inside a lake (water) or a pitch inside a
    # park wins because it is smaller, whatever its class.
    for t, ring, _id in sorted(areas, key=lambda a: -abs(poly_area(a[1]))):
        if "building" in t or len(ring) < 3:
            continue
        k = next((i for i, g in enumerate(GROUND) if g[1](t)), None)
        if k is None:
            continue
        bx0, bx1 = min(p[0] for p in ring), max(p[0] for p in ring)
        by0, by1 = min(p[1] for p in ring), max(p[1] for p in ring)
        c0 = max(0, int((bx0 + width_m / 2) / width_m * (nx - 1)))
        c1 = min(nx - 2, int((bx1 + width_m / 2) / width_m * (nx - 1)) + 1)
        r0 = max(0, int((height_m / 2 - by1) / height_m * (ny - 1)))
        r1 = min(ny - 2, int((height_m / 2 - by0) / height_m * (ny - 1)) + 1)
        for r in range(r0, r1 + 1):
            cy = (ys[r] + ys[r + 1]) / 2
            for c in range(c0, c1 + 1):
                i = r * (nx - 1) + c
                cx = (xs[c] + xs[c + 1]) / 2
                if point_in_poly(cx, cy, ring) and not any(point_in_poly(cx, cy, h) for h in holes.get(_id, ())):
                    cell_cls[i] = k
    # Hydro-flatten: lidar over water is noise; set each water body's grid points to its lowest one.
    flattened = 0
    for t, ring, _id in areas:
        if not GROUND[0][1](t) or "building" in t:
            continue
        bx0, bx1 = min(p[0] for p in ring), max(p[0] for p in ring)
        by0, by1 = min(p[1] for p in ring), max(p[1] for p in ring)
        inside = [r * nx + c for r in range(ny) if by0 <= ys[r] <= by1 for c in range(nx) if bx0 <= xs[c] <= bx1
                  and point_in_poly(xs[c], ys[r], ring) and not any(point_in_poly(xs[c], ys[r], h) for h in holes.get(_id, ()))]
        if len(inside) > 2:
            level = min(vals[i] for i in inside)
            for i in inside:
                vals[i] = level
            flattened += len(inside)
    zmin = min(vals)
    vgrid = [(xs[c], ys[r], vals[r * nx + c] - zmin) for r in range(ny) for c in range(nx)]
    terrain = {}
    for r in range(ny - 1):
        for c in range(nx - 1):
            k = cell_cls[r * (nx - 1) + c]
            i = r * nx + c
            terrain.setdefault(k, []).extend([(i, i + nx, i + nx + 1), (i, i + nx + 1, i + 1)])
    meshes = []
    for k, faces in sorted(terrain.items()):
        m = Mesh("ground_" + (cls_names[k] if k >= 0 else "default"), GROUND[k][2] if k >= 0 else GROUND_DEFAULT)
        m.v, m.f = vgrid, faces  # shared vertices; each class is its own primitive
        meshes.append(m)
    # ---- buildings
    bld = Mesh("buildings", (0.80, 0.76, 0.70))
    heights, bcount, hsrc, roofs = [], 0, {}, {}
    print_prisms = []
    parts = [ring for t, ring, _ in areas if "building:part" in t and t.get("building:part") != "no" and len(ring) >= 3]
    part_pts = [(sum(x for x, _ in r) / len(r), sum(y for _, y in r) / len(r)) for r in parts]
    for t, ring, oid in areas:
        is_part = "building:part" in t and t.get("building:part") != "no"
        if not (is_part or "building" in t) or len(ring) < 3 or t.get("building") in ("no",):
            continue
        if abs(poly_area(ring)) < a.min_building_m2:
            continue
        if not is_part and any(point_in_poly(x, y, ring) for x, y in part_pts):
            continue  # Simple 3D Buildings: an outline with parts is drawn by its parts
        if poly_area(ring) < 0:
            ring = ring[::-1]
        g0 = min(zf(x, y) for x, y in ring)
        v, f, info = building_mesh(ring, g0, t)
        hsrc[info["why"]] = hsrc.get(info["why"], 0) + 1
        roofs[info["roof"]] = roofs.get(info["roof"], 0) + 1
        bld.add(v, f)
        print_prisms.append((ring, g0, t))
        heights.append(info["top"])
        bcount += 1
    meshes.append(bld)
    # ---- roads, paths, waterways
    roads, paths, water = Mesh("roads", (0.32, 0.32, 0.34)), Mesh("paths", (0.78, 0.72, 0.60)), Mesh("waterways", (0.25, 0.48, 0.70))
    road_lines = []
    for wy in ways.values():
        t = wy.get("tags", {})
        hwy, ww = t.get("highway"), t.get("waterway")
        if not (hwy in ROAD_W or ww in ("stream", "river", "canal", "ditch", "drain")) or t.get("area") == "yes":
            continue
        width = ROAD_W.get(hwy, 2.0)
        try:
            width = float(t.get("width", width))
        except ValueError:
            pass
        for line in clip_line(ring_of(wy), width_m / 2 - 0.01, height_m / 2 - 0.01):
            line = densify(line, max(res_m, 2.0))
            if ww:
                v, f = ribbon(line, {"river": 8, "canal": 6}.get(ww, 1.5), zf, 0.05)
                water.add(v, f)
                continue
            v, f = ribbon(line, width / 2, zf, 0.08 if width >= 4 else 0.12)
            (roads if width >= 4 else paths).add(v, f)
            road_lines.append((line, width))
    meshes += [roads, paths, water]
    # ---- trees
    trees = Mesh("trees", (0.20, 0.42, 0.18))
    trunks = Mesh("tree_trunks", (0.40, 0.30, 0.20))
    tcount = 0
    if not a.no_trees:
        pts = []
        for nd in nodes.values():
            if nd.get("tags", {}).get("natural") == "tree":
                x, y = loc.xy(nd["lat"], nd["lon"])
                if abs(x) <= width_m / 2 and abs(y) <= height_m / 2:
                    try:
                        th = float(re.sub(r"[^0-9.]", "", nd["tags"].get("height", "")) or 0) or 9.0
                    except ValueError:
                        th = 9.0
                    pts.append((x, y, th))
        rnd = random.Random(7)
        for t, ring, _id in areas:
            if (t.get("natural") == "wood" or t.get("landuse") == "forest") and a.wood_density > 0:
                area = abs(poly_area(ring))
                bx0, bx1 = min(p[0] for p in ring), max(p[0] for p in ring)
                by0, by1 = min(p[1] for p in ring), max(p[1] for p in ring)
                for _ in range(int(area / 100.0 * a.wood_density)):
                    x, y = rnd.uniform(bx0, bx1), rnd.uniform(by0, by1)
                    if point_in_poly(x, y, ring) and abs(x) <= width_m / 2 and abs(y) <= height_m / 2:
                        pts.append((x, y, rnd.uniform(7, 14)))
        for x, y, th in pts:
            gz = zf(x, y)
            r = th * 0.32
            crown = [(x + r * math.cos(k * math.pi / 3), y + r * math.sin(k * math.pi / 3), gz + th * 0.55) for k in range(6)]
            vv = crown + [(x, y, gz + th), (x, y, gz + th * 0.3)]
            ff = [(k, (k + 1) % 6, 6) for k in range(6)] + [((k + 1) % 6, k, 7) for k in range(6)]
            trees.add(vv, ff)
            tv, tf = prism([(x - 0.2, y - 0.2), (x + 0.2, y - 0.2), (x + 0.2, y + 0.2), (x - 0.2, y + 0.2)], gz - 0.2, gz + th * 0.35)
            trunks.add(tv, tf)
            tcount += 1
        meshes += [trees, trunks]
    scene_path = os.path.join(out, "scene.glb")
    write_glb(scene_path, meshes)
    relief = max(vals) - zmin
    res = {"ok": True, "out": out, "scene": scene_path, "bbox": [s, w, n, e], "center": [round(loc.lat0, 7), round(loc.lon0, 7)],
           "size_m": [round(width_m, 1), round(height_m, 1)], "grid": [nx, ny], "res_m": res_m, "dem": dem,
           "relief_m": round(relief, 2), "elevation_min_m": round(zmin, 2),
           "counts": {"water_points_flattened": flattened, "buildings": bcount, "building_height_source": hsrc, "roofs": roofs, "road_segments": len(road_lines), "trees": tcount,
                      "ground_cells": {(cls_names[k] if k >= 0 else "default"): len(v) // 2 for k, v in terrain.items()}},
           "frame": "glTF: metres, +Y up, -Z north, +X east, origin at the bbox centre, y=0 at the lowest ground",
           "credits": credits, "notes": notes}
    # ---- print tile
    if a.print_mm:
        longest = max(width_m, height_m)
        k = a.print_mm / longest
        ex = a.exaggerate
        base = a.base_mm

        def pz(z):
            return base + z * k * ex

        tile = terrain_block(vgrid, nx, ny, k, pz)
        parts = [tile]
        b = Mesh("buildings", (0.8, 0.76, 0.7))
        dropped = 0
        for ring, g0, t in print_prisms:
            rr = [(x * k, y * k) for x, y in ring]
            if min(max(p[0] for p in rr) - min(p[0] for p in rr), max(p[1] for p in rr) - min(p[1] for p in rr)) < a.min_feature_mm:
                dropped += 1
                continue
            # parts above the ground (min_height) stand on it in a print: nothing prints in mid-air
            v, ff, _ = building_mesh(ring, g0, t, bottom=g0 - 1.0 / (k * ex))
            lift = max(0.0, a.min_feature_mm / 2 - (max(z for _, _, z in v) - g0) * k * ex)
            v = [(x * k, y * k, max(0.2, pz(g0) + (z - g0) * k * ex + (lift if z > g0 else 0.0))) for x, y, z in v]
            b.add(v, ff)
        parts.append(b)
        if a.print_roads:
            rd = Mesh("roads", (0.3, 0.3, 0.3))
            for line, width in road_lines:
                ln = [(x * k, y * k) for x, y in line]
                hw = max(width * k / 2, a.min_feature_mm / 2)
                v, ff = ribbon(ln, hw, lambda x, y: pz(zf(x / k, y / k)), a.road_mm, closed_depth=a.road_mm + 0.6)
                rd.add(v, ff)
            parts.append(rd)
        parts_stl = os.path.join(out, "print_parts.stl")
        ntri = write_stl(parts_stl, parts)
        pr = {"parts_stl": parts_stl, "tris": ntri, "size_mm": [round(width_m * k, 1), round(height_m * k, 1), round(pz(relief) + max(heights or [0]) * k * ex, 1)],
              "scale": "1:%d" % round(1 / k * 1000), "exaggerate": ex, "base_mm": base, "buildings_dropped_under_min_feature": dropped,
              "note": "overlapping closed shells; slicers union them, but run union for one manifold solid"}
        if backend() and not a.no_union:
            u = bpy_action("union", {"file": parts_stl, "out": os.path.join(out, "print.stl"), "voxel_fallback_mm": 0.2})
            pr["union"] = {k_: u.get(k_) for k_ in ("ok", "solver", "watertight", "tris", "error", "non_manifold_edges", "boundary_edges")}
            if u.get("ok"):
                pr["print_stl"] = os.path.join(out, "print.stl")
        res["print"] = pr
    with open(os.path.join(out, "place.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    res["next"] = "render scene.glb (pw.py render, --color material) and compare with an aerial photo; hand-detail landmarks; credits go in the game's or print's notes"
    return emit(res)


# -- crowd

# OpenPose COCO-18 limbs (joint index pairs) and colours, the convention the pose ControlNets and Wan's pose
# control were trained on: one colour per limb, drawn at 60 percent over black, joints as dots.
POSE_LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13),
              (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
POSE_COLORS = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0),
               (0, 255, 85), (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255),
               (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]


# harvestwright: hsl-cover https://github.com/humansensinglab/CoVeR tier - 2026-12-01
def fib_dirs(n=64):
    g = math.pi * (3 - math.sqrt(5))
    return [(math.cos(g * i) * math.sqrt(1 - z * z), math.sin(g * i) * math.sqrt(1 - z * z), z)
            for i, z in ((i, 1 - (2 * i + 1) / n) for i in range(n))]


def view_name(d):
    """Nearest named view (front is -Y)."""
    ax = dict(front=(0, -1, 0), back=(0, 1, 0), right=(1, 0, 0), left=(-1, 0, 0), top=(0, 0, 1), bottom=(0, 0, -1))
    nm = dict(ax, **{"%s-%s-%s" % (a, b, c): tuple((ax[a][i] + ax[b][i] + ax[c][i]) / 3 ** .5 for i in range(3))
                     for a in ("front", "back") for b in ("right", "left") for c in ("top", "bottom")})
    return max(nm, key=lambda k: sum(x * y for x, y in zip(d, nm[k])))


def cover_pick(sets, n, k=None):
    """Greedy coverage (CoVeR, arXiv 2609.08345): keep sets[0], add the set of the first k adding most unseen."""
    k, got, ch = k or len(sets), set(sets[0]), [0]
    while len(ch) < min(n, k):
        j = max((i for i in range(k) if i not in ch), key=lambda i: len(sets[i] - got))
        if not sets[j] - got:
            break  # full coverage: more views would repeat
        ch.append(j)
        got |= sets[j]
    return ch, cover_cum(sets, ch)


def cover_cum(sets, idx):
    reach, seen, out = len(set().union(*sets)) or 1, set(), []
    for j in idx:
        seen |= sets[j]
        out.append(round(100.0 * len(seen) / reach, 1))
    return out


def hidden_face_points(j, cam):
    """COCO-18 indices a pose detector would not find from a camera at `cam`, given 18 world-space joints: the nose
    and each eye once turned away from the lens (a profile keeps the nose and the near eye), an ear behind the head.
    Pose controls read drawn face points as a face to the camera, so a back drawn with them becomes a face.
    Plain maths on (x, y, z) sequences, so pw_bpy passes mathutils vectors and the tests pass tuples."""
    def unit(a, b):
        v = [a[i] - b[i] for i in range(3)]
        n = math.sqrt(sum(c * c for c in v)) or 1.0
        return [c / n for c in v]
    head = [(j[16][i] + j[17][i]) / 2 for i in range(3)]
    to_cam = unit(cam, head)
    away = lambda i: sum(a * b for a, b in zip(unit(j[i], head), to_cam))  # noqa: E731
    return [i for i in (0, 14, 15) if away(i) < -0.2] + [i for i in (16, 17) if away(i) < -0.35]


def video_size_problems(W, H, frames):
    problems = []
    if W % 16 or H % 16:
        problems.append("size %dx%d: Wan wants both sides divisible by 16 (832x480, 1280x720)" % (W, H))
    if (frames - 1) % 4 and (frames - 5) % 17:
        problems.append("frames %d: Wan wants 4n+1 frames (49, 65, 81), MiniMax H3 17k+5 at 24 fps (56, 73, 209)" % frames)
    return problems


def draw_pose_frames(joints_path, out_dir, max_width=None):
    """OpenPose skeleton PNGs from the 2D joints pw_bpy wrote, far figures first so near ones overdraw them.
    Line width scales with each figure's height in pixels, up to `max_width`. A joint at (-1, -1) is hidden (a
    face turned away): it and its limbs are left out."""
    from PIL import Image, ImageDraw
    with open(joints_path, encoding="utf-8") as f:
        data = json.load(f)
    W, H = data["size"]
    os.makedirs(out_dir, exist_ok=True)
    drawn = 0
    for fr in data["frames"]:
        img = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(img)
        for _, pts in fr["people"]:
            seen = [x >= 0 and y >= 0 for x, y in pts]
            top = pts[0] if seen[0] else pts[1]
            feet = [pts[i][1] for i in (10, 13) if seen[i]] or [H]
            width = max(1, int(round(abs(top[1] - sum(feet) / len(feet)) / 45)))
            width = min(width, max_width or width)
            for i, (a, b) in enumerate(POSE_LIMBS):
                if seen[a] and seen[b]:
                    c = tuple(int(v * 0.6) for v in POSE_COLORS[i])
                    d.line([tuple(pts[a]), tuple(pts[b])], fill=c, width=width * 2)
            r = max(1, width)
            for i, (x, y) in enumerate(pts):
                if seen[i]:
                    d.ellipse([x - r, y - r, x + r, y + r], fill=POSE_COLORS[i])
            drawn += 1
        img.save(os.path.join(out_dir, "%04d.png" % fr["frame"]))
    return {"frames": len(data["frames"]), "skeletons": drawn}


def encode_passes(out, passes, fps, prefix=""):
    """One H.264 video per pass, `<prefix><pass>.mp4` (what ComfyUI's video loaders take): ffmpeg when it is on
    PATH, else Blender's own FFmpeg through the sequencer."""
    ff = shutil.which("ffmpeg")
    if not ff:
        jobs = [{"src": os.path.join(out, n), "dst": os.path.join(out, prefix + n + ".mp4")} for n in passes
                if os.path.isdir(os.path.join(out, n)) and any(f.endswith(".png") for f in os.listdir(os.path.join(out, n)))]
        if not jobs:
            return {}
        if not backend():
            return {"skipped": "no ffmpeg and no Blender; load the PNG folders with an image-sequence loader"}
        res = bpy_action("encode", {"jobs": jobs, "fps": fps})
        if not res.get("ok"):
            return {"error": res.get("error")}
        vids = {"encoder": "blender (no ffmpeg on PATH)"}
        for j in jobs:
            vids[os.path.basename(j["dst"])[len(prefix):-4]] = j["dst"] if j["dst"] in res["videos"] else {"error": "not written"}
        return vids
    vids = {}
    for name in passes:
        src = os.path.join(out, name)
        if not os.path.isdir(src) or not any(n.endswith(".png") for n in os.listdir(src)):
            continue
        dst = os.path.join(out, prefix + name + ".mp4")
        cmd = [ff, "-y", "-loglevel", "error", "-framerate", str(fps), "-start_number", "1",
               "-i", os.path.join(src, "%04d.png"), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", dst]
        r = run(cmd, text=True)
        vids[name] = dst if r.returncode == 0 and os.path.isfile(dst) else {"error": (r.stderr or "")[-300:]}
    return vids


def crowd_sheet(out, passes, frames=None, fps=None):
    """One image for one look: a row per pass, its first, middle and last rendered frame, or the rendered frames
    nearest each of `frames` (1-based); every cell labelled with the pass and the frame or second."""
    from PIL import Image, ImageDraw
    rows = []
    for name in passes:
        d = os.path.join(out, name)
        fs = sorted(n for n in os.listdir(d) if n.endswith(".png")) if os.path.isdir(d) else []
        if fs:
            pick = ([min(fs, key=lambda n: abs(int(n[:4]) - f)) for f in frames] if frames
                    else sorted({fs[0], fs[len(fs) // 2], fs[-1]}))
            rows.append((name, pick))
    if not rows:
        return None
    w, h = Image.open(os.path.join(out, rows[0][0], rows[0][1][0])).size
    tw, th = w // 2, h // 2
    sheet = Image.new("RGB", (tw * max(len(r) for _, r in rows), th * len(rows)), (0, 0, 0))
    draw = ImageDraw.Draw(sheet)
    for r, (name, row) in enumerate(rows):
        for c, n in enumerate(row):
            im = Image.open(os.path.join(out, name, n))
            if im.mode.startswith("I"):  # 16-bit grey (mist): RGB conversion would clip it to white
                im = im.point(lambda v: v / 257).convert("L")
            sheet.paste(im.convert("RGB").resize((tw, th)), (c * tw, r * th))
            k = int(n[:4])
            draw.text((c * tw + 6, r * th + 4), "%s %s" % (name, "%.2fs" % ((k - 1) / fps) if fps else "f%d" % k), fill=(0, 200, 255))
    path = os.path.join(out, "sheet.png")
    sheet.save(path)
    return path


def cmd_crowd(a):
    W, H = (int(v) for v in a.size.lower().split("x"))
    problems = ["--" + p for p in video_size_problems(W, H, a.frames)]
    if problems and not a.any_size:
        return emit({"ok": False, "error": "; ".join(problems), "hint": "--any-size skips this check"}, 2)
    passes = [x.strip() for x in a.passes.split(",") if x.strip()]
    bad = [x for x in passes if x not in ("depth", "mist", "mask", "clay", "pose")]
    if bad:
        return emit({"ok": False, "error": "unknown pass %s (depth, mist, mask, clay, pose)" % ",".join(bad)}, 2)
    if not 0 < a.scale_b < math.inf:
        return emit({"ok": False, "error": "--scale-b is side B's height against side A: a number above 0"}, 2)
    pt = lambda t: [float(v) for v in t.split(",")] if t else None
    out = os.path.abspath(a.out)
    cf, cf_warn = load_camera_file(a.camera_file, a.frames) if a.camera_file else (None, None)
    params = {"out": out, "size": [W, H], "frames": a.frames, "fps": a.fps, "sides": a.sides, "ranks": a.ranks,
              "cols": a.cols, "spacing": a.spacing, "rank_spacing": a.rank_spacing, "gap": a.gap, "jitter": a.jitter, "jitter_b": a.jitter_b, "scale_b": a.scale_b, "stagger_b": a.stagger_b,
              "action": a.action, "action_b": a.action_b, "kit": [k for k in a.kit.split(",") if k], "kit_b": None if a.kit_b is None else [k for k in a.kit_b.split(",") if k],
              "view": a.view, "lens": a.lens, "cam_dist": a.cam_dist, "cam_height": a.cam_height,
              "cam": pt(a.cam), "aim": pt(a.aim), "move": a.move, "seed": a.seed, "passes": passes,
              "pose_min_px": a.pose_min_px, "samples": a.samples, "gpu": a.gpu, "far": a.far,
              "preview": a.preview, "save_blend": a.save_blend, "scatter": a.scatter, "scatter_gap": a.scatter_gap,
              "scatter_depth": a.scatter_depth, "stab": a.stab, "stab_max": a.stab_max, "spears_down": a.spears_down,
              "spear_radius": a.spear_radius, "camera_file": cf}
    res = bpy_action("crowd", params, timeout=a.timeout)
    if not res.get("ok"):
        return emit(res, 1)
    if cf_warn:
        res["camera_file"] = cf_warn
    if "pose" in passes:
        try:
            res["pose"] = draw_pose_frames(os.path.join(out, "joints.json"), os.path.join(out, "pose"))
        except ImportError:
            res["pose"] = {"skipped": "drawing skeletons needs Pillow (pip install pillow); joints.json is written"}
    if not a.preview:
        res["videos"] = encode_passes(out, passes, a.fps)
    try:
        res["sheet"] = crowd_sheet(out, passes)
    except ImportError:
        pass
    feeds = " or ".join(f"{p}.mp4" for p in ("depth", "mist") if p in passes)  # only what this run wrote
    if "pose" in passes:
        feeds = (feeds + " (and pose.mp4 for the front ranks)") if feeds else "pose.mp4"
    res["next"] = ("Read sheet.png: both sides in frame, readable ranks, no figure crossing the camera. Then feed "
                   f"{feeds or 'a control pass'} to the video model's control (Wan VACE, Fun Control, H3) with a start "
                   "frame repainted from clay frame 1 (polywright hub, 'Crowd and battle blockouts')")
    return emit_videos(res)


# -- duel

# A fighter's frame: faces local +X, left +Y, up +Z. `root` and the feet are in it; hands are relative to their
# shoulder; blade directions are in the same frame (null: no blade in that hand for this pose).
DUEL_FIELDS = {"root": 2, "yaw": 0, "pelvis_z": 0, "spine": 3, "chest": 3, "rhand": 3, "lhand": 3,
               "rblade": 3, "lblade": 3, "rfoot": 3, "lfoot": 3}
DUEL_POSES = {
    "stand": {"root": [0, 0], "yaw": 0, "pelvis_z": 0.95, "spine": [0, 0, 1], "chest": [1, 0, 0],
              "rhand": [0.05, -0.05, -0.58], "lhand": [0.05, 0.05, -0.58], "rblade": [0.3, 0, -1], "lblade": [0.3, 0, -1],
              "rfoot": [0, -0.12, 0.08], "lfoot": [0, 0.12, 0.08]},
    "guard": {"base": "stand", "pelvis_z": 0.88, "spine": [0.08, 0, 1], "chest": [0.8, 0.6, 0],
              "rhand": [0.42, -0.05, -0.12], "rblade": [1, 0, 0.15], "lhand": [0.15, 0.15, -0.25], "lblade": [1, 0.2, 0.4],
              "rfoot": [0.35, -0.1, 0.08], "lfoot": [-0.3, 0.15, 0.08]},
    "guard_low": {"base": "guard", "rhand": [0.35, -0.05, -0.3], "rblade": [1, 0, -0.35],
                  "lhand": [0.25, 0.1, -0.35], "lblade": [1, 0.1, -0.2]},
    "kneel": {"base": "stand", "pelvis_z": 0.6, "rfoot": [-0.42, -0.12, 0.08], "lfoot": [-0.42, 0.12, 0.08]},
}
DUEL_PASSES = ["canny", "depth", "depth_thick", "pose", "clay"]
FLY_PARTS = {"rblade": "right", "rguard": "right", "lblade": "left", "lguard": "left", "hood": "cloak", "cloak": "cloak"}


def duel_resolve(name, pool):
    """A named pose with its base chain applied (base first, overrides last)."""
    chain, seen = [], set()
    while name is not None:
        if name in seen:
            raise ValueError("pose %s: its base chain loops" % name)
        if name not in pool:
            raise ValueError("unknown pose %s" % name)
        seen.add(name)
        chain.append(pool[name])
        name = pool[name].get("base")
    out = {}
    for s in reversed(chain):
        out.update({k: v for k, v in s.items() if k != "base"})
    return out


def duel_mix(a, b, u):
    if a is None or b is None:  # a blade appears or goes: switch halfway
        return a if u < 0.5 else b
    if isinstance(a, list):
        return [x + (y - x) * u for x, y in zip(a, b)]
    return a + (b - a) * u


def duel_pose_at(keys, t, pool):
    """The pose at t seconds from [[seconds, name], ...]: held before the first and after the last key,
    smoothstep between keys."""
    if t <= keys[0][0]:
        return duel_resolve(keys[0][1], pool)
    for (t0, n0), (t1, n1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            a, b = duel_resolve(n0, pool), duel_resolve(n1, pool)
            u = (t - t0) / max(t1 - t0, 1e-6)
            u = u * u * (3 - 2 * u)
            return {k: duel_mix(a[k], b.get(k, a[k]), u) for k in a}
    return duel_resolve(keys[-1][1], pool)


def duel_frames(spec, preview=False):
    """(frames to render, frames for the sheet), 0-based: the sheet shows frame 1, each check second and the last."""
    n, fps = spec["frames"], spec["fps"]
    sheet = sorted({0, n - 1} | {min(n - 1, max(0, int(round(t * fps)))) for t in spec.get("check_s", [])})
    return (sheet if preview else list(range(n))), sheet


def bearing(a, b):
    """Compass bearing in degrees from point a to point b (0 faces +Y, 90 faces +X)."""
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360


def duel_load(spec, base_dir=".", any_size=False, camera_file=False):
    """Check a duel file and fill its defaults. Returns (spec, problems); paths become absolute."""
    s, P = dict(spec), []
    num = lambda v, n: isinstance(v, (list, tuple)) and len(v) == n and all(isinstance(x, (int, float)) for x in v)  # noqa: E731
    s.setdefault("name", "duel")
    s["size"] = [int(v) for v in s.get("size", [864, 480])]
    s["frames"], s["fps"] = int(s.get("frames", 73)), int(s.get("fps", 24))
    s.setdefault("check_s", [])
    for k, d in (("near", 1.0), ("far", 30.0), ("thick_blade_m", 0.045)):
        s[k] = float(s.get(k, d))
    s["canny"] = list(s.get("canny", [12, 40]))
    if s["frames"] < 1 or s["fps"] < 1:
        P.append("frames and fps must be positive")
    if not any_size:
        P += video_size_problems(s["size"][0], s["size"][1], s["frames"])
    if not 0 < s["near"] < s["far"]:
        P.append("near must be above 0 and below far")
    room = dict(s.get("room") or {})
    for k in ("blend", "script"):
        if room.get(k):
            room[k] = os.path.abspath(os.path.join(base_dir, room[k]))
            if not os.path.isfile(room[k]):
                P.append("room %s not found: %s" % (k, room[k]))
    s["room"] = room
    cam = s.get("camera") or {}
    if not (camera_file or cam.get("object") or (num(cam.get("pos"), 3) and num(cam.get("aim"), 3))):
        P.append("camera needs pos and aim ([x, y, z]) or the name of a camera object in the room")
    ox, oy = (s.get("origin") or [0, 0])[:2]
    pool = dict(DUEL_POSES, **s.get("poses", {}))
    figs = s.get("fighters") or s.get("figures") or {}
    if not figs:
        P.append("no fighters")
    s["fighters"] = {}
    for name, f in figs.items():
        f = dict(f)
        if not num(f.get("mark"), 2):
            P.append("%s: mark must be [x, y]" % name)
            continue
        f["mark"] = [f["mark"][0] + ox, f["mark"][1] + oy]
        f.setdefault("scale", 1.0)
        f.setdefault("weapons", {})
        if any(h not in ("right", "left") or not v or v <= 0 for h, v in f["weapons"].items()):
            P.append("%s: weapons are {\"right\": metres, \"left\": metres}" % name)
        keys = f.get("keys") or []
        if not keys or any(not isinstance(k, (list, tuple)) or len(k) != 2 for k in keys):
            P.append("%s: keys must be [[seconds, pose name], ...]" % name)
            continue
        if any(b[0] < a[0] for a, b in zip(keys, keys[1:])):
            P.append("%s: keys out of time order" % name)
        for _, pose in keys:
            try:
                q = duel_resolve(pose, pool)
            except ValueError as e:
                P.append("%s: %s" % (name, e))
                continue
            for fld, n in DUEL_FIELDS.items():
                v = q.get(fld, "missing")
                ok = isinstance(v, (int, float)) if n == 0 else (num(v, n) or (v is None and fld.endswith("blade")))
                if not ok:
                    P.append("pose %s: %s must be %s" % (pose, fld, "a number" if n == 0 else "%d numbers" % n))
        s["fighters"][name] = f
    for name, f in s["fighters"].items():
        fc = f.get("facing", 90)
        if isinstance(fc, str):
            if fc not in s["fighters"] or fc == name:
                P.append("%s: facing %r is neither a bearing nor another fighter" % (name, fc))
                fc = 0
            else:
                fc = bearing(f["mark"], s["fighters"][fc]["mark"])
        f["facing"] = float(fc)
    s["fly"] = [dict(x) for x in s.get("fly", [])]
    for i, x in enumerate(s["fly"]):
        x["fighter"] = x.get("fighter") or x.get("figure")
        f = s["fighters"].get(x["fighter"])
        if f is None:
            P.append("fly %d: no fighter %r" % (i, x["fighter"]))
            continue
        bad = [p for p in x.get("parts", []) if FLY_PARTS.get(p) not in list(f["weapons"]) + (["cloak"] if f.get("cloak") else [])]
        if bad or not x.get("parts"):
            P.append("fly %d: %s cannot throw %s" % (i, x["fighter"], ",".join(bad) or "nothing (parts is empty)"))
        if not (num(x.get("to"), 2) and float(x.get("t1", 0)) > float(x.get("t0", 0))):
            P.append("fly %d: needs to [x, y] and t1 after t0" % i)
        else:
            x["to"] = [x["to"][0] + ox, x["to"][1] + oy]
    return s, P


def cmd_duel(a):
    path = os.path.abspath(a.duel)
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        return emit({"ok": False, "error": "cannot read %s: %s" % (a.duel, e)}, 2)
    raw.setdefault("name", os.path.splitext(os.path.basename(path))[0])
    cf, cf_warn = load_camera_file(a.camera_file, raw.get("frames", 73)) if a.camera_file else (None, None)
    spec, problems = duel_load(raw, os.path.dirname(path), a.any_size, bool(cf))
    if problems:
        return emit({"ok": False, "error": "; ".join(problems), "hint": "--any-size skips the size and frame-count check"}, 2)
    render, sheet = duel_frames(spec, a.preview)
    fps, (W, H) = spec["fps"], spec["size"]
    pool = dict(DUEL_POSES, **spec.get("poses", {}))
    poses = {n: [duel_pose_at(f["keys"], k / fps, pool) for k in render] for n, f in spec["fighters"].items()}
    for x in spec["fly"]:
        x["pose_t0"] = duel_pose_at(spec["fighters"][x["fighter"]]["keys"], float(x["t0"]), pool)
    out = os.path.abspath(a.out or os.path.join(os.path.dirname(path), spec["name"]))
    res = {"ok": True, "name": spec["name"], "out": out, "size": [W, H], "frames": spec["frames"], "fps": fps,
           "seconds": round(spec["frames"] / fps, 2), "frames_to_render": len(render), "sheet_frames": [k + 1 for k in sheet],
           "fighters": {n: {"mark": f["mark"], "facing": round(f["facing"], 1), "keys": len(f["keys"])} for n, f in spec["fighters"].items()}}
    if cf_warn:
        res["camera_file"] = cf_warn
    if a.check:
        return emit(dict(res, check="valid; nothing rendered"))
    params = {"out": out, "size": [W, H], "fps": fps, "render": render, "spec": spec, "poses": poses,
              "gpu": a.gpu, "samples": a.samples, "save_blend": a.save_blend, "camera_file": cf}
    r = bpy_action("duel", params, timeout=a.timeout)
    if not r.get("ok"):
        return emit(r, 1)
    res.update({k: r[k] for k in ("in_frame", "near_m", "far_m", "render_seconds") if k in r})
    try:
        res["pose"] = draw_pose_frames(os.path.join(out, "joints.json"), os.path.join(out, "pose"), max_width=3)
    except ImportError:
        res["pose"] = {"skipped": "drawing skeletons needs Pillow (pip install pillow); joints.json is written"}
    if not a.preview:
        res["videos"] = encode_passes(out, DUEL_PASSES, fps, prefix=spec["name"] + "_")
    try:
        res["sheet"] = crowd_sheet(out, DUEL_PASSES, [k + 1 for k in sheet], fps)
    except ImportError:
        pass
    res["warnings"] = ["%s: %d%% of the joints in frame at the %s frame; move the camera or the mark" % (n, v * 100, w)
                       for n, d in res.get("in_frame", {}).items() for w, v in d.items() if v < 0.5]
    res["next"] = ("Read sheet.png: each fighter's facing and the blades at every check time, both ends in frame. Then "
                   "give the video model one control: depth_thick (holds a back to the camera; try 0.8 strength ending "
                   "at 0.6), canny (start and end states), or pose (nose and eyes left out when turned away)")
    return emit_videos(res)


# -- camplan

def load_camera_file(path, frames=None):
    """Per-frame cameras from pw.py camplan's camera.json, or crowd's and duel's (matrix_world_rows): ({sensor_mm,
    frames: [{m: 16 numbers, row by row, lens}]}, a note when the frame counts differ: the last frame holds)."""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("frames"):
        fr = [{"m": x["matrix_world"], "lens": float(x["lens_mm"])} for x in doc["frames"]]
    else:
        rows = doc.get("matrix_world_rows")
        if not rows:
            raise ValueError("%s has neither frames nor matrix_world_rows" % path)
        rows = rows if isinstance(rows[0], list) else [rows]
        fr = [{"m": r, "lens": float(doc.get("lens_mm", 50))} for r in rows]
    if any(len(x["m"]) != 16 for x in fr):
        raise ValueError("%s: every matrix needs 16 numbers" % path)
    note = None
    if frames and len(fr) != int(frames):
        note = "camera file has %d frames, the shot %d: %s" % (len(fr), int(frames), "the last one holds" if len(fr) < int(frames) else "the extra ones are unused")
    return {"sensor_mm": float(doc.get("sensor_mm", 36.0)), "frames": fr}, note


def cmd_camplan(a):
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import pw_camplan as cp
    path = os.path.abspath(a.shot)
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
        presets = None
        if a.presets:
            with open(a.presets, encoding="utf-8") as f:
                presets = json.load(f).get("cameras") or {}
    except (OSError, ValueError) as e:
        return emit({"ok": False, "error": "cannot read %s" % e}, 2)
    s, problems = cp.load(raw, presets)
    if not a.check and not a.out:
        problems.append("give --check (plan and framing only) or --out DIR")
    blend = None if a.blend is None else (os.path.abspath(a.blend) if a.blend else "")
    if blend and not os.path.isfile(blend):
        problems.append("room not found: %s" % blend)
    objs = [n for n, x in s["subjects"].items() if x.get("object") and not x.get("path")]
    if objs and not blend:
        problems.append("subjects %s are Blender objects: give --blend ROOM.blend" % ",".join(objs))
    if problems:
        return emit({"ok": False, "error": "; ".join(problems)}, 2)
    n = int(round(s["duration_sec"] * s["fps"])) + 1
    if objs:
        tr = bpy_action("camtrack", {"blend": blend, "objects": objs, "frames": n, "fps": s["fps"]}, timeout=a.timeout)
        if not tr.get("ok"):
            return emit(tr, 1)
        for name in objs:
            s["subjects"][name]["path"] = tr["paths"][name]
            if "height" not in raw["subjects"][name]:
                s["subjects"][name]["height"] = tr["heights"][name]
    frames, rows, rep = cp.plan(s)
    ops = [{"op_id": o["op_id"], "method": o["method"], "start_sec": o["start_sec"], "end_sec": o["end_sec"]} for o in s["operations"]]
    res = {"ok": True, "action": "camplan", "frames": n, "fps": s["fps"], "size": s["size"], "operations": ops,
           "framing": rep, "verdict": "PASS" if rep.get("pass") else ("FAIL" if "pass" in rep else "no subject to check")}
    if a.out:
        out = os.path.abspath(a.out)
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "camera.json"), "w", encoding="utf-8") as f:
            json.dump({"fps": s["fps"], "size": s["size"], "sensor_mm": s["sensor_mm"], "frames": frames}, f, separators=(",", ":"))
        with open(os.path.join(out, "framing.json"), "w", encoding="utf-8") as f:
            json.dump({"report": rep, "frames": rows}, f, indent=0)
        res["files"] = {"camera": os.path.join(out, "camera.json"), "framing": os.path.join(out, "framing.json")}
        if blend is not None:
            sj = s["subjects"].get(s["framing"]["subject"])
            checks = []
            if sj:
                for fr in frames:
                    cam = cp.camera_at(s, fr["t"])
                    pts = cp.subject_points(sj, fr["t"], cam)
                    checks.append([[q, cp.project(cam, q, s["size"], s["sensor_mm"])[:2]] for q in pts[:2]])
            br = bpy_action("camplan", {"blend": blend, "out": out, "size": s["size"], "fps": s["fps"],
                                        "sensor_mm": s["sensor_mm"], "frames": frames, "checks": checks}, timeout=a.timeout)
            if not br.get("ok"):
                return emit(dict(res, ok=False, error=br.get("error"), log=br.get("log") or br.get("trace")), 1)
            res["blend"] = {k: br[k] for k in ("blend", "camera", "frame_start", "frame_end", "max_uv_diff")}
    res["next"] = ("FAIL: a focus target is behind the camera from frame %s: end the pull earlier or give it another target" %
                   rep["focus"]["first_behind"][0] if (rep.get("focus") or {}).get("first_behind") else
                   "FAIL: change the move (a smaller dolly, a later orbit), the lens or the start camera, or add Frame "
                   "Subject, and run again" if res["verdict"] == "FAIL" else
                   "Feed camera.json to `pw.py crowd` or `pw.py duel` with --camera-file, or render the .blend's camera")
    return emit(res, 0 if res["verdict"] != "FAIL" else 1)


# -- overlaps

def box_overlaps(boxes, shrink=0.02):
    """Pairs of axis-aligned boxes that intersect. Each box: name, min [x,y,z], max [x,y,z] (or center + size),
    optional group (pairs in one group are intended layering) and filler (true: decoration that should yield).
    Returns (clashes, filler_hits): feature-vs-feature pairs, and filler boxes that cross a feature."""
    norm = []
    for b in boxes:
        if "min" in b:
            lo, hi = list(b["min"]), list(b["max"])
        else:
            lo = [c - s / 2 for c, s in zip(b["center"], b["size"])]
            hi = [c + s / 2 for c, s in zip(b["center"], b["size"])]
        norm.append((b, [v + shrink for v in lo], [v - shrink for v in hi]))

    def hit(p, q):
        return all(p[1][k] < q[2][k] and q[1][k] < p[2][k] for k in range(3))

    clashes, filler = [], []
    for i in range(len(norm)):
        for j in range(i + 1, len(norm)):
            a, b = norm[i][0], norm[j][0]
            if a.get("group") is not None and a.get("group") == b.get("group"):
                continue
            if not hit(norm[i], norm[j]):
                continue
            fa, fb = bool(a.get("filler")), bool(b.get("filler"))
            if fa and fb:
                continue
            if fa or fb:
                filler.append({"filler": (a if fa else b)["name"], "crosses": (b if fa else a)["name"]})
            else:
                clashes.append({"a": a["name"], "b": b["name"]})
    return clashes, filler


def cmd_overlaps(a):
    with open(a.boxes, encoding="utf-8") as fh:
        data = json.load(fh)
    boxes = data["boxes"] if isinstance(data, dict) else data
    clashes, filler = box_overlaps(boxes, a.shrink)
    res = {"ok": not clashes and not filler, "boxes": len(boxes), "clashes": clashes, "filler_hits": filler}
    if not res["ok"]:
        res["next"] = ("Remove or move each filler piece that crosses a feature (doors, windows, signs); fix each clash "
                       "by moving one piece, or give intended layers one group")
    return emit(res)


# -- contacts and compare (mesh pairs)
# harvestwright: forma-contact-graph https://github.com/wrong-nebula/forma tier - 2026-12-04
# harvestwright: forma-ref-verify https://github.com/wrong-nebula/forma tier - 2026-12-04 (ideas only)

def scene_parts(path):
    import trimesh
    sc, out = trimesh.load(path, force="scene"), []
    for node in sc.graph.nodes_geometry:
        mat, g = sc.graph[node]
        g = sc.geometry[g]
        if len(getattr(g, "faces", ())):
            m = g.copy().apply_transform(mat)
            m.merge_vertices()
            out.append((str(node), m))
    return out


def to_manifold(m):
    try:
        import numpy as np
        from manifold3d import Manifold, Mesh
    except ImportError:
        return None
    if not m.is_watertight:
        return None
    try:
        r = Manifold(Mesh(vert_properties=np.ascontiguousarray(m.vertices, "f4"), tri_verts=np.ascontiguousarray(m.faces, "u4")))
        return None if r.is_empty() else r
    except Exception:  # manifold3d 4 raises ManifoldError for what 3 gave back as an empty solid
        return None


def surface_gap(a, b, n):
    import numpy as np
    import trimesh
    return min(float(trimesh.proximity.closest_point(q, np.vstack([p.vertices, trimesh.sample.sample_surface(p, n, seed=1)[0]]))[1].min())
               for p, q in ((a, b), (b, a)))


def cmd_contacts(a):
    import numpy as np
    parts = scene_parts(a.file)
    if len(parts) < 2:
        return emit({"ok": False, "error": "need two or more mesh parts, found %d" % len(parts)}, 1)
    mans, pairs, touch = [to_manifold(m) for _, m in parts], [], set()
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            (na, x), (nb, y) = parts[i], parts[j]
            row = {"a": na, "b": nb}
            box = float(np.linalg.norm(np.maximum(0, np.maximum(x.bounds[0] - y.bounds[1], y.bounds[0] - x.bounds[1]))))
            if box > a.near:  # lower bound
                row.update(cls="disjoint", min_dist=round(box, 6), bound=True)
            elif mans[i] and mans[j]:
                row["overlap_volume"] = round((mans[i] ^ mans[j]).volume(), 6)
                d = 0.0 if row["overlap_volume"] > a.contact ** 3 else mans[i].min_gap(mans[j], 2 * a.near + 1e-9)
                row["min_dist"] = round(float(d) if d < 2 * a.near else surface_gap(x, y, a.samples), 6)
            else:
                row["min_dist"] = round(surface_gap(x, y, a.samples), 6)
                row["note"] = "not watertight: overlap unmeasured"
            if "cls" not in row:
                d = row["min_dist"]
                row["cls"] = ("intersecting" if row.get("overlap_volume", 0) > a.contact ** 3 else "contact" if d <= a.contact
                              else "near-gap" if d <= a.near else "disjoint")
            if row["cls"] in ("intersecting", "contact"):
                touch.update((na, nb))
            pairs.append(row)
    counts = {}
    for r in pairs:
        counts[r["cls"]] = counts.get(r["cls"], 0) + 1
    res = {"ok": True, "parts": [n for n, _ in parts], "counts": counts, "pairs": pairs,
           "floating": [n for n, _ in parts if n not in touch]}
    if res["floating"] or "intersecting" in counts or "near-gap" in counts:
        res["next"] = "separate or union clashes; close or widen near-gaps"
    return emit(res)


def cmd_compare(a):
    import numpy as np
    import trimesh
    ms = []
    for path in (a.model, a.ref):
        try:
            m = trimesh.load(path, force="mesh")
        except Exception as e:
            return emit({"ok": False, "error": "%s: cannot read a mesh (%s)" % (path, e)}, 1)
        if not hasattr(m, "faces") or len(m.faces) == 0:
            return emit({"ok": False, "error": "%s: no mesh faces found" % path}, 1)
        m.merge_vertices()
        ms.append(m)
    m, r = ms
    if a.align == "center":
        m.apply_translation(r.bounds.mean(axis=0) - m.bounds.mean(axis=0))
    d1 = trimesh.proximity.closest_point(r, trimesh.sample.sample_surface(m, a.samples, seed=1)[0])[1]
    d2 = trimesh.proximity.closest_point(m, trimesh.sample.sample_surface(r, a.samples, seed=2)[0])[1]
    diag = float(np.linalg.norm(r.extents)) or 1.0
    ch, h99 = 0.5 * (d1.mean() + d2.mean()), float(np.percentile(np.concatenate([d1, d2]), 99))
    res = {"ok": True, "chamfer": round(float(ch), 6), "hausdorff99": round(h99, 6), "hausdorff_max": round(float(max(d1.max(), d2.max())), 6),
           "chamfer_rel": round(float(ch) / diag, 6), "hausdorff99_rel": round(h99 / diag, 6),
           "watertight": {"model": bool(m.is_watertight), "ref": bool(r.is_watertight)}, "iou": None}
    mm, mr = to_manifold(m), to_manifold(r)
    if mm and mr:
        res["iou"] = round((mm ^ mr).volume() / max((mm + mr).volume(), 1e-30), 6)
        res["volume"] = {"model": round(mm.volume(), 6), "ref": round(mr.volume(), 6)}
    fails = []
    if a.max_h99_rel is not None and res["hausdorff99_rel"] > a.max_h99_rel:
        fails.append("hausdorff99_rel over %s" % a.max_h99_rel)
    if a.min_iou is not None and (res["iou"] or 0) < a.min_iou:
        fails.append("iou under %s" % a.min_iou)
    if fails:
        res.update(ok=False, fails=fails)
    return emit(res, 1 if fails else 0)

# -- partdiff (did an edit stay inside the parts it named?)
# harvestwright: geomeshy https://github.com/LucasLuchetta/GeoMeshy tier - 2026-12-22 (ideas only, written fresh)

PART_TOL = {"uv": 1e-4, "vertex colour": 0.004, "normals": 0.02}


class Welder:
    """Ids for points, equal when closer than tol. Neighbour cells are searched, so a value on a rounding edge
    does not split the way it does with rounded coordinates."""
    def __init__(self, tol):
        self.tol, self.cells, self.pts, self.seen = tol, {}, [], {}

    def id(self, p):
        if p is None:
            return -1
        if p in self.seen:
            return self.seen[p]
        cell, tol = 4 * self.tol, self.tol
        c = [math.floor(x / cell) for x in p]
        near = [[k + d for d in (-1, 0, 1) if not d or (x - k * cell <= tol if d < 0 else (k + 1) * cell - x <= tol)] for x, k in zip(p, c)]
        best = None
        for key in itertools.product(*near):
            for i in self.cells.get(key, ()):
                d = math.dist(p, self.pts[i])
                if d <= tol and (best is None or d < best[0]):
                    best = (d, i)
        if best is None:
            best = (0, len(self.pts))
            self.pts.append(p)
            self.cells.setdefault(tuple(c), []).append(best[1])
        self.seen[p] = best[1]
        return best[1]


def part_material(js, bin_, idx):
    """What a glTF material looks like: factors with the spec's defaults filled in and a digest per texture."""
    m = js["materials"][idx] if idx is not None else {}
    pbr, ext = m.get("pbrMetallicRoughness", {}), m.get("extensions", {})
    glow = ext.get("KHR_materials_emissive_strength", {}).get("emissiveStrength", 1.0)
    look = {"base": pbr.get("baseColorFactor", [1, 1, 1, 1]), "metallic": pbr.get("metallicFactor", 1), "roughness": pbr.get("roughnessFactor", 1),
            "emissive": [c * glow for c in m.get("emissiveFactor", [0, 0, 0])]}
    look = {k: [round(float(x), 3) for x in v] if isinstance(v, list) else round(float(v), 3) for k, v in look.items()}
    look["alpha"], look["double_sided"] = m.get("alphaMode", "OPAQUE"), bool(m.get("doubleSided"))
    for slot, ref in (("base_map", pbr.get("baseColorTexture")), ("rough_map", pbr.get("metallicRoughnessTexture")),
                      ("normal_map", m.get("normalTexture")), ("ao_map", m.get("occlusionTexture")), ("glow_map", m.get("emissiveTexture"))):
        if not ref:
            continue
        t = js["textures"][ref["index"]]
        src = t.get("source", next((e["source"] for e in t.get("extensions", {}).values() if "source" in e), None))
        img = js["images"][src] if src is not None else {}
        if "bufferView" in img:
            bv = js["bufferViews"][img["bufferView"]]
            o = bv.get("byteOffset", 0)
            look[slot] = hashlib.sha256(bin_[o:o + bv["byteLength"]]).hexdigest()[:12]
        else:
            look[slot] = hashlib.sha256(str(img.get("uri")).encode()).hexdigest()[:12]
    return look


def gltf_parts(js, bin_):
    """{part name: triangles in world space}. A part is a mesh node of the default scene; nodes that share a name
    are one part. Each triangle is (corners, material index); a corner is (position, uv, colour, normal)."""
    nodes, parts = js.get("nodes", []), {}
    world, _ = _world_matrices(js)
    eye = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
    for i in sorted(world):
        n = nodes[i]
        if "mesh" not in n:
            continue
        mesh, m = js["meshes"][n["mesh"]], eye if "skin" in n else world[i]
        out = parts.setdefault(n.get("name") or mesh.get("name") or "node %d" % i, [])
        a, b, c = [[m[r][k] for r in range(3)] for k in range(3)]
        cof = [[u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]] for u, v in ((b, c), (c, a), (a, b))]
        mirrored = sum(x * y for x, y in zip(a, cof[0])) < 0
        for prim in mesh.get("primitives", []):
            at = prim.get("attributes", {})
            if prim.get("mode", 4) < 4 or "POSITION" not in at:
                continue  # points and lines
            pos = [tuple(_m_apply(m, p)) for p in _glb_accessor(js, bin_, at["POSITION"])]
            cols = [_glb_accessor(js, bin_, at[k]) if k in at else [None] * len(pos) for k in ("TEXCOORD_0", "COLOR_0", "NORMAL")]
            if "NORMAL" in at:
                nn = [[sum(cof[k][r] * v[k] for k in range(3)) * (-1 if mirrored else 1) for r in range(3)] for v in cols[2]]
                cols[2] = [tuple(x / (math.hypot(*v) or 1.0) for x in v) for v in nn]
            cols[1] = [v and tuple(v[:3]) for v in cols[1]]
            corners = list(zip(pos, *cols))
            idx = [r[0] for r in _glb_accessor(js, bin_, prim["indices"])] if prim.get("indices") is not None else range(len(pos))
            for t in range(0, len(idx) - 2, 3):
                tri = [corners[idx[t + k]] for k in range(3)]
                out.append((tri[::-1] if mirrored else tri, prim.get("material")))
    return {k: v for k, v in parts.items() if v}


def part_index(tris, weld):
    """{triangle: [(material, corners)]}, whatever the vertex and face order: a triangle is its three point ids,
    turned so the smallest comes first, which keeps the winding."""
    out = {}
    for tri, look in tris:
        ids = [weld.id(c[0]) for c in tri]
        s = min(range(3), key=lambda k: ids[k:] + ids[:k])
        out.setdefault(tuple(ids[s:] + ids[:s]), []).append((look, tri[s:] + tri[:s]))
    return out


def part_changes(old, new):
    """What differs between two indexed parts. Looks hang on the triangles, so moved triangles hide them."""
    if {k: len(v) for k, v in old.items()} != {k: len(v) for k, v in new.items()}:
        return ["geometry"]

    def differs(x, y):
        return ({"material"} if x[0] != y[0] else set()) | {w for k, (w, tol) in enumerate(PART_TOL.items(), 1) for c, d in zip(x[1], y[1])
                                                if (c[k] is None) != (d[k] is None) or c[k] and math.dist(c[k], d[k]) > tol}
    out = set()
    for ids, rows in old.items():
        if len(set(ids)) < 3:
            continue  # no area, so its look is never seen, and exporters write any normal there
        left = list(new[ids])
        for x in rows:  # more than one row only for doubled faces: take the closest twin
            best = min(range(len(left)), key=lambda i: len(differs(x, left[i])))
            out |= differs(x, left.pop(best))
    return sorted(out)


def part_facts(tris, index):
    edges, up = collections.Counter(), {}

    def find(x):
        while up.setdefault(x, x) != x:
            up[x] = x = up[up[x]]
        return x
    for (a, b, c), rows in index.items():
        for e in ((a, b), (b, c), (c, a)):
            if e[0] != e[1]:
                edges[min(e), max(e)] += len(rows)
        up[find(a)] = find(b)
        up[find(b)] = find(c)
    axes = list(zip(*(c[0] for tri, _ in tris for c in tri)))
    return {"tris": len(tris), "open_edges": sum(1 for n in edges.values() if n == 1), "nonmanifold_edges": sum(1 for n in edges.values() if n > 2),
            "shells": len({find(x) for x in list(up)}), "min": [round(min(v), 4) for v in axes], "max": [round(max(v), 4) for v in axes]}


def load_parts(paths, tmp):
    """Both files as (json, binary). When either is not a plain glTF (.blend, .fbx, .obj, Draco, meshopt, strips),
    Blender re-exports both, so an exporter's own habits never count as a change."""
    out = []
    try:
        for p in paths:
            js, bin_ = _glb_read(p) if os.path.splitext(p)[1].lower() in (".glb", ".gltf") else (None, b"")
            packed = js and {"KHR_draco_mesh_compression", "EXT_meshopt_compression"} & set(js.get("extensionsUsed", []))
            odd = js and (len(js.get("buffers", [])) > 1 or any("sparse" in x for x in js.get("accessors", [])) or
                          any(pr.get("mode", 4) > 4 for m in js.get("meshes", []) for pr in m.get("primitives", [])))
            if not js or packed or odd:
                break
            out.append((js, bin_))
        else:
            return out, "stdlib"
    except (ValueError, KeyError, IndexError, struct.error) as e:
        raise ValueError("cannot read %s: %s" % (p, e))
    if not backend():
        raise ValueError("%s needs Blender to read (pw.py doctor); without it partdiff takes plain .glb and .gltf" % p)
    out = []
    for i, p in enumerate(paths):
        g = os.path.join(tmp, "%d.glb" % i)
        res = bpy_action("convert", {"file": os.path.abspath(p), "out": g})
        if not res.get("ok"):
            raise ValueError("%s: %s" % (p, res.get("error")))
        out.append(_glb_read(g))
    return out, "blender"


def cmd_partdiff(a):
    for p in (a.before, a.after):
        if not os.path.isfile(p):
            return emit({"ok": False, "error": "file not found: %s" % p}, 1)
    if a.tol is not None and not 0 < a.tol < math.inf:
        return emit({"ok": False, "error": "--tol must be a positive number"}, 2)
    tmp = tempfile.mkdtemp(prefix="pw_partdiff_")
    try:
        files, how = load_parts([a.before, a.after], tmp)
        old, new = [gltf_parts(*f) for f in files]
    except (ValueError, KeyError, IndexError, struct.error, OSError) as e:
        return emit({"ok": False, "error": str(e) or type(e).__name__}, 1)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for path, parts in ((a.before, old), (a.after, new)):
        if not parts:
            return emit({"ok": False, "error": "%s: no mesh parts found" % path}, 1)
    for path, parts in ((a.before, old), (a.after, new)):
        bad = [n for n, tris in parts.items() if not all(math.isfinite(x) for tri, _ in tris for c in tri for v in c if v for x in v)]
        if bad:
            return emit({"ok": False, "error": "%s: NaN or infinite vertex values in %s" % (path, ", ".join(bad))}, 1)
    span = max(abs(x) for parts in (old, new) for tris in parts.values() for tri, _ in tris for c in tri for x in c[0])
    tol = a.tol or max(4e-6 * span, 1e-12)
    weld = Welder(tol)
    for (js, bin_), parts in zip(files, (old, new)):
        looks = {i: json.dumps(part_material(js, bin_, i), sort_keys=True) for i in {m for tris in parts.values() for _, m in tris}}
        for tris in parts.values():
            tris[:] = [(tri, looks[m]) for tri, m in tris]
    same = {n for n in old if old[n] == new.get(n)}  # an untouched part is usually equal number for number
    ko, kn = [{n: None if n in same else part_index(tris, weld) for n, tris in parts.items()} for parts in (old, new)]

    def listed(name, patterns):
        return any(name == p or fnmatch.fnmatchcase(name, p) for p in patterns)
    scoped = bool(a.allow_change)
    changed, errors, warnings = [], [], []
    gone, added = sorted(set(ko) - set(kn)), sorted(set(kn) - set(ko))
    for n in gone:
        twin = next((x for x in added if part_changes(ko[n], kn[x]) != ["geometry"]), None)
        if not listed(n, a.allow_remove):
            errors.append(dict({"part": n, "code": "removed"}, **({"same_mesh_as": twin} if twin else {})))
    for n in added:
        if scoped and not listed(n, a.allow_change):
            errors.append({"part": n, "code": "added"})
    for n in sorted(set(ko) & set(kn)):
        what = [] if n in same else part_changes(ko[n], kn[n])
        if not what:
            if scoped and listed(n, a.allow_change):
                warnings.append({"part": n, "code": "allowed_but_unchanged"})
            continue
        row = {"part": n, "what": what}
        if "geometry" in what:
            fo, fn = part_facts(old[n], ko[n]), part_facts(new[n], kn[n])
            row.update({k: [fo[k], fn[k]] for k in fo if fo[k] != fn[k]})
            if fn["tris"] < fo["tris"] * a.min_tris_ratio:
                warnings.append({"part": n, "code": "triangle_loss", "before": fo["tris"], "after": fn["tris"]})
            warnings += [{"part": n, "code": k + "_up", "before": fo[k], "after": fn[k]}
                         for k in ("open_edges", "nonmanifold_edges", "shells") if fn[k] > fo[k]]
        changed.append(row)
        if scoped and not listed(n, a.allow_change):
            errors.append({"part": n, "code": "outside_scope", "what": what})
    warnings += [{"pattern": p, "code": "matches_no_part"} for p in a.allow_change + a.allow_remove
                 if not any(listed(n, [p]) for n in set(ko) | set(kn))]
    res = {"ok": not errors, "read_with": how, "tol": tol, "scope": a.allow_change or "any part may change", "parts": [len(ko), len(kn)],
           "unchanged": len(set(ko) & set(kn)) - len(changed), "changed": changed, "added": added, "removed": gone,
           "errors": errors, "warnings": warnings}
    skipped = sorted({w for js, _ in files for k, w in (("skins", "skin weights and joints"), ("animations", "animation")) if js.get(k)} |
                     {"morph targets" for js, _ in files for m in js.get("meshes", []) for p in m.get("primitives", []) if p.get("targets")})
    if skipped:
        res["not_compared"] = skipped
    if errors:
        res["next"] = "restore the listed parts from the previous version, or name them with --allow-change / --allow-remove if the change was meant"
    return emit(res, 1 if errors else 0)


# -- critique (region diff against references)
# Idea from a technique harvest of a Reddit post on self-reviewing Blender assets (blender-asset-studio, MIT,
# new-experement): pair every region as reference -> model -> difference -> fix, and cap the fix rounds while
# keeping the best checkpoint. Written fresh for polywright; no code was taken from that project.

CRITIQUE_VIEWS = ("front", "back", "right", "left", "top", "bottom", "iso", "iso_back")


def load_rgba(path):
    """(w, h, channels, bytes) through Pillow when present, else the stdlib PNG reader."""
    try:
        from PIL import Image
    except ImportError:
        with open(path, "rb") as f:
            return png_decode(f.read())
    with Image.open(path) as im:
        im = im.convert("RGBA")
        return im.size[0], im.size[1], 4, im.tobytes()


def png_encode(w, h, rgb):
    """8-bit RGB PNG from a flat bytes-like of w*h*3 values."""
    raw = b"".join(b"\x00" + bytes(rgb[y * w * 3:(y + 1) * w * 3]) for y in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


class Silhouette:
    """An image split into subject and background: the background is the corners' colour (or transparency)."""

    def __init__(self, path, thr=30):
        self.path = path
        self.w, self.h, self.ch, self.px = load_rgba(path)
        w, h, ch, px = self.w, self.h, self.ch, self.px
        corners = []
        for cx, cy in ((0, 0), (w - 4, 0), (0, h - 4), (w - 4, h - 4)):
            for y in range(max(cy, 0), min(cy + 4, h)):
                for x in range(max(cx, 0), min(cx + 4, w)):
                    i = (y * w + x) * ch
                    corners.append(px[i:i + ch])
        med = lambda k: sorted(c[k] for c in corners)[len(corners) // 2]
        self.bg = [med(k) for k in range(3)]
        self.alpha_bg = ch == 4 and med(3) < 128
        self.thr = thr
        step = max(1, max(w, h) // 512)
        x0, y0, x1, y1 = w, h, -1, -1
        for y in range(0, h, step):
            for x in range(0, w, step):
                if self.fg(x, y):
                    x0, x1 = min(x0, x), max(x1, x)
                    y0, y1 = min(y0, y), max(y1, y)
        if x1 < 0:
            raise ValueError("%s: no subject found (everything matches the corner colour)" % path)
        self.box = (max(x0 - step + 1, 0), max(y0 - step + 1, 0), min(x1 + step, w), min(y1 + step, h))

    def fg(self, x, y):
        i = (y * self.w + x) * self.ch
        p = self.px
        if self.ch == 4 and p[i + 3] < 128:
            return False
        if self.alpha_bg:
            return True
        b = self.bg
        return max(abs(p[i] - b[0]), abs(p[i + 1] - b[1]), abs(p[i + 2] - b[2])) > self.thr

    def frame(self, align):
        """(left, top, side_x, side_y) in pixels: the square region the comparison grid covers."""
        x0, y0, x1, y1 = self.box
        bw, bh = x1 - x0, y1 - y0
        if align == "frame":
            return 0, 0, self.w, self.h
        if align == "width":  # one scale from the width, bottom on the bottom: a missing top part shows as missing
            return x0, y1 - bw, bw, bw
        if align == "height":  # one scale from the height, centred: a missing side part shows as missing
            return (x0 + x1) / 2 - bh / 2, y0, bh, bh
        return x0, y0, bw, bh  # bbox: each subject stretched to the square, proportions reported apart

    def sample(self, align, n):
        """n x n samples (rgb tuple for subject, None for background) over the aligned square, row 0 at the top."""
        left, top, sx, sy = self.frame(align)
        out = []
        for j in range(n):
            y = int(top + (j + 0.5) * sy / n)
            row = []
            for i in range(n):
                x = int(left + (i + 0.5) * sx / n)
                if 0 <= x < self.w and 0 <= y < self.h and self.fg(x, y):
                    k = (y * self.w + x) * self.ch
                    row.append(tuple(self.px[k:k + 3]))
                else:
                    row.append(None)
            out.append(row)
        return out


def region_name(r, c, grid):
    third = lambda v: 0 if v < 1 / 3 else (1 if v < 2 / 3 else 2)
    vy, vx = third((r + 0.5) / grid), third((c + 0.5) / grid)
    name = ("upper", "middle", "lower")[vy] + " " + ("left", "centre", "right")[vx]
    return "centre" if name == "middle centre" else name


def region_diff(ref, mod, align="bbox", grid=4, per=12, color_weight=0.0):
    """Per-region difference of two Silhouettes: shape = share of samples where exactly one image has subject,
    colour = distance of the regions' mean subject colours (0-1). Returns (cells, diff_rgb, side)."""
    n = grid * per
    A, B = ref.sample(align, n), mod.sample(align, n)
    cells = []
    tot = per * per
    for r in range(grid):
        for c in range(grid):
            xor = 0
            sa, sb = [0, 0, 0, 0], [0, 0, 0, 0]
            for j in range(r * per, (r + 1) * per):
                for i in range(c * per, (c + 1) * per):
                    a, b = A[j][i], B[j][i]
                    if a:
                        sa = [sa[0] + a[0], sa[1] + a[1], sa[2] + a[2], sa[3] + 1]
                    if b:
                        sb = [sb[0] + b[0], sb[1] + b[1], sb[2] + b[2], sb[3] + 1]
                    if (a is None) != (b is None):
                        xor += 1
            colour = 0.0
            if sa[3] >= tot * 0.1 and sb[3] >= tot * 0.1:
                colour = math.sqrt(sum((sa[k] / sa[3] - sb[k] / sb[3]) ** 2 for k in range(3))) / 441.673
            cells.append({"region": "r%dc%d" % (r + 1, c + 1), "where": region_name(r, c, grid),
                          "row": r, "col": c, "shape": round(xor / tot, 4), "cover_ref": round(sa[3] / tot, 4),
                          "cover_model": round(sb[3] / tot, 4), "colour": round(colour, 4),
                          "score": round(xor / tot + color_weight * colour, 4)})
    diff = bytearray(n * n * 3)
    for j in range(n):
        for i in range(n):
            a, b = A[j][i], B[j][i]
            rgb = (205, 205, 205) if a and b else (220, 40, 40) if a else (40, 90, 220) if b else (255, 255, 255)
            if i % per == 0 or j % per == 0:
                rgb = tuple(v * 3 // 4 for v in rgb)
            diff[(j * n + i) * 3:(j * n + i) * 3 + 3] = bytes(rgb)
    return cells, diff, n


def cell_hint(c, pass_at):
    if c["cover_ref"] - c["cover_model"] > 0.15:
        return "missing or too small in the model"
    if c["cover_model"] - c["cover_ref"] > 0.15:
        return "extra or too big in the model"
    if c["shape"] >= pass_at:
        return "shape or position differs"
    if c["score"] >= pass_at:
        return "colour or tone differs"
    return "close"


def pixel_box(sil, align, grid, r, c):
    left, top, sx, sy = sil.frame(align)
    x0, y0 = left + c * sx / grid, top + r * sy / grid
    return [max(int(x0), 0), max(int(y0), 0), min(int(x0 + sx / grid), sil.w), min(int(y0 + sy / grid), sil.h)]


WORLD_STAGES = {"blockout": (0.85, 0.05), "forms": (0.90, 0.03)}  # IoU floor, largest band width difference


def world_compare(ref, mod, bands=10):
    """Pixel-for-pixel comparison of two world-registered silhouettes of the same size: IoU, reference-only and
    model-only area (percent of the reference area), and the width difference in `bands` horizontal bands over the
    reference subject's height, as a fraction of that height (band 0 at the top). Returns (stats, diff_rgb)."""
    if (ref.w, ref.h) != (mod.w, mod.h):
        raise ValueError("world mode needs the render at the reference's size: %dx%d vs %dx%d" % (mod.w, mod.h, ref.w, ref.h))
    w, h = ref.w, ref.h
    both = ronly = monly = 0
    rw, mw = [0] * h, [0] * h
    diff = bytearray(w * h * 3)
    for y in range(h):
        for x in range(w):
            a, b = ref.fg(x, y), mod.fg(x, y)
            if a:
                rw[y] += 1
            if b:
                mw[y] += 1
            if a and b:
                both += 1
                rgb = (205, 205, 205)
            elif a:
                ronly += 1
                rgb = (220, 40, 40)
            elif b:
                monly += 1
                rgb = (40, 90, 220)
            else:
                rgb = (255, 255, 255)
            k = (y * w + x) * 3
            diff[k:k + 3] = bytes(rgb)
    area = both + ronly
    rows = [y for y in range(h) if rw[y]]
    out = {"iou": round(both / max(both + ronly + monly, 1), 4), "ref_only_pct": round(100.0 * ronly / max(area, 1), 2),
           "model_only_pct": round(100.0 * monly / max(area, 1), 2), "bands": []}
    if rows:
        y0, y1 = rows[0], rows[-1] + 1
        sh = y1 - y0
        for i in range(bands):
            a0 = y0 + i * sh // bands
            a1 = max(y0 + (i + 1) * sh // bands, a0 + 1)
            out["bands"].append(round((sum(mw[a0:a1]) - sum(rw[a0:a1])) / (a1 - a0) / sh, 4))
    return out, diff


def world_views(a, views):
    """{view: (m_per_px, axis_col, ground_row)} from --m-per-px/--axis-col/--ground-row and --world-view VIEW=M,C,R."""
    per = {}
    for item in a.world_view or []:
        v, _, nums = item.partition("=")
        try:
            m, c, r = (float(x) for x in nums.split(","))
        except ValueError:
            raise ValueError("--world-view takes VIEW=M,C,R, got %r" % item)
        per[v] = (m, c, r)
    out = {}
    for v in views:
        if v in per:
            out[v] = per[v]
        elif None not in (a.m_per_px, a.axis_col, a.ground_row):
            out[v] = (a.m_per_px, a.axis_col, a.ground_row)
        else:
            raise ValueError("--align world needs --m-per-px, --axis-col and --ground-row (or --world-view %s=M,C,R)" % v)
        if out[v][0] <= 0:
            raise ValueError("metres per pixel must be positive")
    return out


def cmd_critique(a):
    refs = {}
    for item in a.ref:
        view, _, path = item.partition("=")
        if view not in CRITIQUE_VIEWS or not path:
            return emit({"ok": False, "error": "--ref takes VIEW=IMAGE with VIEW one of %s, got %r" % (", ".join(CRITIQUE_VIEWS), item)}, 1)
        if not os.path.isfile(path):
            return emit({"ok": False, "error": "reference not found: %s" % path}, 1)
        refs[view] = os.path.abspath(path)
    if not refs:
        return emit({"ok": False, "error": "give at least one --ref VIEW=IMAGE"}, 1)
    if not 1 <= a.grid <= 12:
        return emit({"ok": False, "error": "--grid must be 1 to 12"}, 1)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    ledger_path = os.path.abspath(a.ledger or os.path.join(out, "critique.json"))
    ledger = {"rounds": []}
    if os.path.isfile(ledger_path):
        with open(ledger_path, encoding="utf-8") as fh:
            ledger = json.load(fh)
    pictures = {}
    for view, path in refs.items():
        with open(path, "rb") as fh:
            pictures[view] = hashlib.sha256(fh.read()).hexdigest()
    seen = ledger.get("refs") or {}
    if ledger.get("rounds") and seen and not any(seen.get(v) == h for v, h in pictures.items()):
        # another model's rounds: counting on would stop this one early, and "deliver the best round" would name the other model
        return emit({"ok": False, "error": "%s holds %d round(s) against other reference pictures (last model: %s); give this model its own --out or --ledger"
                     % (ledger_path, len(ledger["rounds"]), ledger["rounds"][-1].get("model"))}, 1)
    ledger["refs"] = {**seen, **pictures}
    max_rounds = a.max_rounds or ledger.get("max_rounds") or 4
    ledger["max_rounds"] = max_rounds
    rounds = ledger.setdefault("rounds", [])
    best = min(rounds, key=lambda r: r["total"]) if rounds else None
    if len(rounds) >= max_rounds:
        return emit({"ok": True, "recorded": False, "stop": True, "stop_reason": "fix-round cap reached (%d)" % max_rounds,
                     "rounds": len(rounds), "max_rounds": max_rounds, "ledger": ledger_path,
                     "deliver": best["model"] if best else None, "best_round": best["round"] if best else None,
                     "remaining": best.get("remaining", []) if best else [],
                     "next": "Deliver the best round's model and list the remaining regions as known defects; do not start another round"})
    n_round = len(rounds) + 1
    world = a.align == "world"
    if world:
        try:
            wv = world_views(a, refs)
        except ValueError as e:
            return emit({"ok": False, "error": str(e)}, 1)
    if a.renders:
        renders = {v: os.path.join(os.path.abspath(a.renders), "view_%s.png" % v) for v in refs}
        missing = [p for p in renders.values() if not os.path.isfile(p)]
        if missing:
            return emit({"ok": False, "error": "renders missing: %s" % ", ".join(missing)}, 1)
    else:
        if not a.model or not os.path.isfile(a.model):
            return emit({"ok": False, "error": "model not found: %s (or pass --renders DIR with view_<view>.png files)" % a.model}, 1)
        rdir = os.path.join(out, "round_%d" % n_round)
        if world:
            vs = []
            for v, rp in refs.items():
                w, h = load_rgba(rp)[:2]
                vs.append({"view": v, "w": w, "h": h, "m_per_px": wv[v][0], "axis_col": wv[v][1], "ground_row": wv[v][2]})
            res = bpy_action("worldmask", {"file": os.path.abspath(a.model), "out": rdir, "views": vs, "ss": a.supersample})
            if not res.get("ok"):
                return emit(res, 1)
            renders = {m["view"]: m["path"] for m in res["masks"]}
        else:
            res = bpy_action("render", {"file": os.path.abspath(a.model), "out": rdir, "size": a.size, "color": a.color,
                                        "engine": a.engine, "views": list(refs), "sheet": False, "cols": 3})
            if not res.get("ok"):
                return emit(res, 1)
            renders = {s["view"]: s["path"] for s in res["shots"]}
    iou_floor, band_tol = WORLD_STAGES[a.stage]
    al = "frame" if world else a.align
    cw = a.color_weight if a.color_weight is not None else (0.0 if a.color == "clay" and not a.renders else 0.5)
    views, every = {}, []
    for v, rp in refs.items():
        ref = Silhouette(rp, a.threshold)
        try:
            mod = Silhouette(renders[v], a.threshold)
        except ValueError as e:
            return emit({"ok": False, "error": str(e) + (" (is the model inside the reference's world window?)" if world else "")}, 1)
        wstats = None
        if world:
            try:
                wstats, wdiff = world_compare(ref, mod)
            except ValueError as e:
                return emit({"ok": False, "error": str(e)}, 1)
            wpath = os.path.join(out, "round_%d_world_%s.png" % (n_round, v))
            with open(wpath, "wb") as fh:
                fh.write(png_encode(ref.w, ref.h, wdiff))
            wstats["diff"] = wpath
            wstats["pass"] = wstats["iou"] >= iou_floor and all(abs(b) <= band_tol for b in wstats["bands"])
        cells, diff, n = region_diff(ref, mod, al, a.grid, 12, cw)
        dpath = os.path.join(out, "round_%d_diff_%s.png" % (n_round, v))
        with open(dpath, "wb") as fh:
            fh.write(png_encode(n, n, diff))
        asp = lambda s: round((s.box[2] - s.box[0]) / max(s.box[3] - s.box[1], 1), 3)
        info = {"reference": rp, "render": renders[v], "diff": dpath,
                "score": round(sum(c["score"] for c in cells) / len(cells), 4), "aspect_ref": asp(ref), "aspect_model": asp(mod)}
        info["proportion_off"] = abs(info["aspect_model"] / info["aspect_ref"] - 1) > 0.1
        if wstats:
            info["world"] = wstats
        views[v] = info
        for c in cells:
            c.update(view=v, ref_box=pixel_box(ref, al, a.grid, c["row"], c["col"]),
                     model_box=pixel_box(mod, al, a.grid, c["row"], c["col"]), hint=cell_hint(c, a.pass_at))
            del c["row"], c["col"]
            every.append(c)
    every.sort(key=lambda c: -c["score"])
    worst = [c for c in every if c["score"] > 0][:a.top]
    over = [c for c in every if c["score"] >= a.pass_at]
    total = round(sum(v["score"] for v in views.values()) / len(views), 4)
    entry = {"round": n_round, "model": os.path.abspath(a.model) if a.model else None, "renders": renders, "total": total,
             "align": a.align, "grid": a.grid, "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "remaining": [{k: c[k] for k in ("view", "region", "where", "score", "hint")} for c in over[:a.top]]}
    world_fail = [v for v, i in views.items() if not i["world"]["pass"]] if world else []
    if world:
        entry["world_iou"] = {v: i["world"]["iou"] for v, i in views.items()}
    rounds.append(entry)
    best = min(rounds, key=lambda r: r["total"])
    with open(ledger_path, "w", encoding="utf-8") as fh:
        json.dump(ledger, fh, indent=1)
    prev = rounds[-2]["total"] if len(rounds) > 1 else None
    res = {"ok": True, "recorded": True, "round": n_round, "max_rounds": max_rounds, "rounds_left": max_rounds - n_round,
           "total": total, "previous_total": prev, "improved": None if prev is None else total < prev,
           "best_round": best["round"], "best_model": best["model"], "align": a.align, "grid": a.grid,
           "colour_weight": cw, "views": views, "worst": worst, "regions_over_pass": len(over), "ledger": ledger_path}
    if world:
        res["world_gate"] = {"stage": a.stage, "iou_floor": iou_floor, "band_tolerance": band_tol,
                             "pass": not world_fail, "failing_views": world_fail}
    if world_fail and n_round < max_rounds:
        res.update(stop=False, next="World gate failed in %s: read round_%d_world_<view>.png (red = only in the reference, "
                   "blue = only in the model) and the bands (negative = model too narrow there, band 0 at the top); fix "
                   "scale, axis or ground contact first, then shape" % (", ".join(world_fail), n_round))
    elif not over and not world_fail:
        res.update(stop=True, stop_reason="every region under --pass %.2f" % a.pass_at,
                   next="Shape agrees with the references. Still read the renders against them: a low diff measures the "
                        "silhouette, it never accepts the look (materials, detail, style)")
    elif n_round >= max_rounds:
        res.update(stop=True, stop_reason="fix-round cap reached (%d)" % max_rounds, deliver=best["model"],
                   remaining=best["remaining"],
                   next="Deliver round %d's model (lowest total) and list its remaining regions as known defects" % best["round"])
    else:
        res.update(stop=False, next="For each worst region write 'reference -> model -> difference -> fix' (crop ref_box and "
                   "model_box, read the diff image: red = only in the reference, blue = only in the model), fix the top "
                   "ones, save a new numbered .blend, then run critique again")
    if a.align == "bbox" and any(v["proportion_off"] for v in views.values()):
        res["note"] = "proportions differ in a view; rerun with --align width (or height) to see which part is missing or extra"
    return emit(res)


# -- main



def _uv_coverage(uv, faces, w, h):  # texels inside any UV triangle; glTF v runs up
    from PIL import Image, ImageDraw
    m = Image.new("1", (w, h), 0)
    d = ImageDraw.Draw(m)
    px = uv * (w, -h) + (-0.5, h - 0.5)
    for t in px[faces]:
        d.polygon([tuple(q) for q in t], fill=1, outline=1)
    import numpy as np
    return np.asarray(m, dtype=bool)


def _uv_dilate(img, cov, passes):  # each pass: empty texels take the mean of covered 8-neighbours
    import numpy as np
    img, cov, (h, w) = img.astype(np.float32).copy(), cov.copy(), cov.shape
    for _ in range(passes):
        P, C = np.pad(img, ((1, 1), (1, 1), (0, 0))), np.pad(cov, 1)
        acc, cnt = np.zeros_like(img), np.zeros((h, w), np.float32)
        for dy, dx in [(y, x) for y in (0, 1, 2) for x in (0, 1, 2) if (y, x) != (1, 1)]:
            c = C[dy:dy + h, dx:dx + w]
            acc += P[dy:dy + h, dx:dx + w] * c[..., None]
            cnt += c
        grow = ~cov & (cnt > 0)
        if not grow.any():
            break
        img[grow] = acc[grow] / cnt[grow][:, None]
        cov |= grow
    return img, cov


def _mip_bleed(img, cov, level=3):  # mean 0-255 error on island-border texels read at a box-filtered mip
    import numpy as np
    f = 2 ** level
    H, W = cov.shape[0] // f * f, cov.shape[1] // f * f
    a, cov = img[:H, :W].astype(np.float32), cov[:H, :W]
    up = np.repeat(np.repeat(a.reshape(H // f, f, W // f, f, -1).mean(axis=(1, 3)), f, 0), f, 1)
    C = np.pad(cov, 1)
    border = cov & ~(C[:-2, 1:-1] & C[2:, 1:-1] & C[1:-1, :-2] & C[1:-1, 2:])
    return float(np.abs(up - a)[border].mean()) if border.any() else 0.0


def cmd_uvpad(a):
    """Gutter check around UV islands; --out dilates island colours --px texels out (threestudio exporter's UV padding)."""
    try:
        import numpy as np
        import trimesh
        from PIL import Image
    except ImportError:
        return emit({"ok": False, "error": "uvpad needs numpy, Pillow and trimesh"}, 1)
    mesh = trimesh.load(a.model, force="mesh")
    uv, mat = getattr(mesh.visual, "uv", None), getattr(mesh.visual, "material", None)
    tex = getattr(mat, "baseColorTexture", None) or getattr(mat, "image", None)
    if uv is None or tex is None:
        return emit({"ok": False, "error": "no UVs or base-colour texture in " + a.model}, 1)
    rgba = np.asarray(tex.convert("RGBA"))
    h, w = rgba.shape[:2]
    rgb = rgba[..., :3].astype(np.float32)
    cov = _uv_coverage(np.asarray(uv, np.float64) % 1.0, np.asarray(mesh.faces), w, h)
    near, reach = _uv_dilate(np.where(cov[..., None], rgb, 0), cov, a.px)
    ring = reach & ~cov
    filled = float((np.abs(near - rgb).mean(axis=2)[ring] < 24).mean()) if ring.any() else 1.0
    mean = rgb[cov].mean(axis=0)
    res = {"ok": True, "model": a.model, "texture": [w, h], "coverage": round(float(cov.mean()), 4),
           "gutter_filled": round(filled, 3), "mip_bleed": round(_mip_bleed(rgb, cov, a.level), 2)}
    if filled < 0.9:
        res["warning"] = "gutters mostly unfilled: seams show at a distance; run uvpad --out"
    if a.out:
        near[~reach] = mean  # far texels: island mean keeps deep mips near the right colour
        res["mip_bleed_after"] = round(_mip_bleed(near, cov, a.level), 2)
        img = Image.fromarray(np.concatenate([near.round().clip(0, 255).astype(np.uint8), rgba[..., 3:]], 2), "RGBA")
        if a.out.lower().endswith((".png", ".jpg", ".jpeg")):
            img.convert("RGB" if a.out.lower().endswith("g") and not a.out.lower().endswith(".png") else "RGBA").save(a.out)
        else:
            setattr(mat, "baseColorTexture" if hasattr(mat, "baseColorTexture") else "image", img)
            mesh.export(a.out)
        res["out"] = a.out
    return emit(res)


# -- exposure gate (idea from escapement, MIT; written fresh)

def _expo_frames(path):
    ff = shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError("ffmpeg not found")
    vf = ("fps=1," if path.lower().endswith((".mp4", ".mov", ".mkv", ".webm", ".gif")) else "") + "scale=320:180"
    r = run([ff, "-v", "error", "-i", path, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    if r.returncode or not r.stdout:
        raise RuntimeError("ffmpeg cannot read %s" % path)
    return r.stdout


def exposure_stats(buf):
    n = len(buf) // 3
    ys, clip, white, s1, s2, q1, q2 = [], 0, 0, 0.0, 0.0, 0.0, 0.0
    for i in range(0, n * 3, 3):
        r, g, b = buf[i], buf[i + 1], buf[i + 2]
        ys.append((0.2126 * r + 0.7152 * g + 0.0722 * b) / 255)
        clip += max(r, g, b) >= 254
        white += min(r, g, b) >= 235
        rg, yb = r - g, (r + g) / 2 - b
        s1 += rg; s2 += yb; q1 += rg * rg; q2 += yb * yb
    ys.sort()
    m1, m2 = s1 / n, s2 / n
    col = math.sqrt(max(0, q1 / n - m1 * m1) + max(0, q2 / n - m2 * m2)) + 0.3 * math.hypot(m1, m2)  # Hasler 2003
    q = lambda f: round(ys[int(f * (n - 1) + 0.5)], 4)
    return {"p5": q(.05), "p50": q(.5), "p95": q(.95), "p99": q(.99), "clipped_pct": round(100 * clip / n, 3),
            "white_pct": round(100 * white / n, 3), "colourfulness": round(col, 2)}


DEAD_P99 = 0.02  # dead frame, even low-key


def exposure_verdict(st, day=False, key="auto"):
    p50m, p5m = (0.58, 0.15) if day else (0.45, 0.08)
    low = key == "low" or (key == "auto" and st["p50"] < 0.08)
    rng = st["p95"] - st["p5"]
    tests = [(st["p99"] < DEAD_P99, "dead frame p99 %.3f < %.2f" % (st["p99"], DEAD_P99)),
             (st["clipped_pct"] > 0.5, "clipped %.2f%% > 0.5%%" % st["clipped_pct"]),
             (st["white_pct"] > 2, "near-white %.2f%% > 2%%" % st["white_pct"]),
             (st["p50"] > p50m, "median %.3f > %.2f" % (st["p50"], p50m)),
             (st["p5"] > p5m, "lifted blacks p5 %.3f > %.2f" % (st["p5"], p5m)),
             (not low and rng < 0.35, "flat range %.3f < 0.35" % rng),
             (not low and st["colourfulness"] < 18, "dull colourfulness %.1f < 18" % st["colourfulness"])]
    return [t for bad, t in tests if bad], low


def cmd_exposure(a):
    res = []
    for f in [g for x in a.files for g in (sorted(glob.glob(x)) or [x])]:
        buf = _expo_frames(f)
        st = exposure_stats(buf)
        why, low = exposure_verdict(st, a.day, a.key)
        st.update(file=f, frames=len(buf) // 172800, low_key=low, verdict="FAIL" if why else "PASS", reasons=why)
        res.append(st)
    bad = sum(r["verdict"] == "FAIL" for r in res)
    out = {"ok": not bad, "checked": len(res), "failed": bad, "results": res}
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, indent=1)
    return emit(out, 2 if bad else 0)


def main(argv=None):
    ap = Parser(prog="pw.py", description="polywright: 3D model work for AI agents (one JSON object per command)")
    ap.add_argument("--version", action="version", version=VERSION)
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("doctor", help="what is installed")
    p.add_argument("--host", help="ComfyUI URL(s), comma-separated")
    p.set_defaults(fn=cmd_doctor)

    p = sub.add_parser("inspect", help="report on a model file")
    p.add_argument("file")
    p.add_argument("--fast", action="store_true", help="skip topology checks (edges, parts, volume)")
    p.add_argument("--topology", action="store_true", help="also report quads, poles, flipped and stacked faces, loose parts, UV texel spread (Blender)")
    p.add_argument("--interior", action="store_true", help="count faces no path from outside reaches: hidden shells image-to-3D meshes carry (Blender)")
    p.add_argument("--interior-grid", type=int, default=256, help="voxels along the longest side for --interior")
    p.add_argument("--skin", action="store_true", help="check an auto-rig's skin weights in a .glb/.gltf, and which bones drag along a part far from them (no Blender)")
    p.add_argument("--max-influences", type=int, default=4, help="bones allowed per vertex for --skin (Roblox, Unity mobile: 4)")
    p.set_defaults(fn=cmd_inspect)

    p = sub.add_parser("skin-fix", help="limit bones per vertex, drop helper joints, renormalize a .glb skin (no Blender)")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--max-influences", type=int, default=4, help="bones kept per vertex (Roblox, Unity mobile, three.js: 4)")
    p.add_argument("--drop", help="regex of joint names to remove (e.g. Twist|_end$); weight goes to the nearest kept ancestor")
    p.add_argument("--drop-far", metavar="BONES", help="regex of bones, e.g. Leg|Thigh: cut loose what they drag far away "
                   "(inspect --skin lists it). For limbs; on a cape or robe it tears the cloth")
    p.set_defaults(fn=cmd_skin_fix)

    p = sub.add_parser("render", help="orthographic views and a contact sheet")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--views", default="front,right,back,left,top,iso", help="names, or auto:N (N views by newly seen surface, front first, coverage %%)")
    p.add_argument("--size", type=int, default=640)
    p.add_argument("--color", choices=["clay", "material", "texture"], default="clay")
    p.add_argument("--engine", choices=["workbench", "eevee", "cycles"], default="workbench")
    p.add_argument("--cols", type=int, default=3)
    p.add_argument("--no-sheet", action="store_true")
    p.add_argument("--cull", action="store_true", help="cull back faces as engines do: holes and flipped faces show as background")
    p.add_argument("--mannequin", type=float, default=0.0, metavar="M", help="stand a figure this tall (e.g. 1.78) beside the model for scale")
    p.set_defaults(fn=cmd_render)

    p = sub.add_parser("light", help="light version: voxel remesh, decimate, shrinkwrap, bake base colour, normal and ORM to one atlas")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--tris", type=int, default=20000)
    p.add_argument("--size", type=int, default=4096, help="atlas pixels per side")
    p.add_argument("--voxel", type=float, default=0.0, help="remesh voxel size (default bounding diagonal / --voxel-div)")
    p.add_argument("--voxel-div", type=int, default=200)
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--no-ao", action="store_true", help="skip the AO bake (ORM red = 1)")
    p.set_defaults(fn=cmd_light)

    p = sub.add_parser("snap", help="raycast hardpoint markers onto a model's surface")
    p.add_argument("file")
    p.add_argument("--points", required=True, help='JSON file: [{"name":..,"at":[x,y,z],"dir":[0,0,-1]}]')
    p.set_defaults(fn=cmd_snap)

    p = sub.add_parser("spritecam", help="fit a game's orthographic sprite camera from ground diamonds (groundBase corners) in a JSON file")
    p.add_argument("bases", help="any JSON holding groundBase {front,left,right} corners (a building registry) or bare {front,left,right} objects")
    p.add_argument("--tiles", type=int, default=2, help="footprint side in tiles of the diamonds to use")
    p.add_argument("--tile-px", type=int, default=48, help="canvas pixels per tile (canvas = tiles x tile-px)")
    p.add_argument("--tile-m", type=float, default=5.0, help="metres per tile in the model")
    p.add_argument("--max-rms", type=float, default=4.0, help="drop diamonds that fit worse than this (px)")
    p.add_argument("--like", help="name of one sprite whose footprint centre and scale the new one should take")
    p.add_argument("--out", help="camera.json to write")
    p.set_defaults(fn=cmd_spritecam)

    p = sub.add_parser("sprite", help="render a model through a sprite camera: beauty, clay, depth, normal, id, pos, line passes, loop frames, groundBase")
    p.add_argument("file", help="the model; a .blend keeps its scene properties sprite_parts, loop, rings, footprint_m")
    p.add_argument("--camera", required=True, help="camera.json from pw.py spritecam")
    p.add_argument("--out", required=True, help="output folder")
    p.add_argument("--passes", default="beauty,clay,depth,normal,id", help="comma list: beauty, clay, depth, normal, id, pos")
    p.add_argument("--frames", type=int, default=0, help="loop frames to render (the scene's loop property)")
    p.add_argument("--frame-passes", default="beauty,id", help="passes per loop frame (add pos for model-driven animation)")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--scale", type=float, default=0, help="render pixels per canvas pixel (default the camera's render_scale; 1024/96 for diffusion input)")
    p.add_argument("--hide", default="", help="comma list of object-name prefixes left out (a plate without the moving part)")
    p.add_argument("--footprint-m", help="X,Y footprint in metres when the scene does not say")
    p.add_argument("--pos-extent", type=float, default=2.5, help="pos pass: object coordinates in [-e, e] m map to 0..1")
    p.add_argument("--no-line", action="store_true", help="skip the line-art pass")
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--timeout", type=int, default=1800)
    p.set_defaults(fn=cmd_sprite)

    p = sub.add_parser("directions", help="render a model turned to N facings (and loop frames) under one fixed camera and sun: beauty, id, shadow, normal passes for a sprite sheet")
    p.add_argument("file", help="the model; a .blend keeps its scene properties sprite_parts and loop")
    p.add_argument("--out", required=True, help="output folder (images and directions.json)")
    p.add_argument("--directions", type=int, default=8, help="facings over the full circle, clockwise from north (away from the camera)")
    p.add_argument("--offset-deg", type=float, default=0.0, help="first facing; 45 with --directions 4 gives the isometric diagonals")
    p.add_argument("--front", default="-y", choices=["-y", "y", "x", "-x"], help="the model's front axis in Blender (a glTF's front lands on -y)")
    p.add_argument("--canvas", default="64", help="sprite size in game pixels, N or WxH; one fit serves every facing and frame")
    p.add_argument("--scale", type=int, default=8, help="render pixels per game pixel")
    p.add_argument("--px-per-m", type=float, help="fixed game pixels per metre, so a set of units shares one scale (default: fill the canvas)")
    p.add_argument("--elevation", type=float, help="camera angle above the ground in degrees (default 45; 30 is the 2:1 isometric angle, 90 straight down)")
    p.add_argument("--camera", help="camera.json from pw.py spritecam: takes its elevation, scale and sun")
    p.add_argument("--sun-dir", help="X,Y,Z towards the sun (x right, y away from the camera, z up; default upper left)")
    p.add_argument("--passes", default="beauty,id,shadow", help="comma list: beauty, clay, id, shadow, normal")
    p.add_argument("--frames", type=int, default=1, help="animation frames per facing, from the scene's loop property or its keyframes")
    p.add_argument("--clip", help="which animation to play when the file has several (walk, idle); all plays every one together")
    p.add_argument("--frame-range", help="FIRST,LAST keyframes to sample (default: the clip's whole range)")
    p.add_argument("--once", action="store_true", help="a one-shot, not a loop: the last frame is the last keyframe (a landing, a door)")
    p.add_argument("--sun-energy", type=float, default=3.2, help="strength of the sun")
    p.add_argument("--ambient", type=float, default=0.9, help="strength of the even light from all sides; 0.3 gives the deep shade of gritty pixel art")
    p.add_argument("--parts", help="comma list of NAME=PREFIX object-name prefixes for the id pass (default: the scene's sprite_parts)")
    p.add_argument("--pivot", default="centre", help="the turning axis: centre (of the bounds), origin, or X,Y in metres")
    p.add_argument("--pivot-px", help="X,Y: put the pivot on this pixel of the canvas instead of fitting it, so renders of one model with parts hidden or in other poses line up")
    p.add_argument("--ground", type=float, help="ground height in metres (default: the model's lowest point)")
    p.add_argument("--pad", type=float, default=2.0, help="clear pixels around the largest facing (an outline needs 1)")
    p.add_argument("--samples", type=int, default=32)
    p.add_argument("--hide", default="", help="comma list of object-name prefixes left out")
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--timeout", type=int, default=3600)
    p.set_defaults(fn=cmd_directions)

    p = sub.add_parser("project", help="put paintings of a model back onto it, so every pose and frame carries the same paint: repaint one directions render per pose, project, render again")
    p.add_argument("file", help="the model the pictures were rendered from")
    p.add_argument("--renders", required=True, help="the directions folder of those renders (one facing): its camera, scale and pivot")
    p.add_argument("--layer", action="append", required=True, help="KEYFRAME:painting.png[:prefix,...]: the painting of that pose, for objects with these name prefixes; one layer without prefixes takes the rest; repeatable, the first match wins")
    p.add_argument("--glow", action="append", default=[], help="PREFIX=KEYFRAME:unlit.png: lamps that blend from this picture to their layer's by the material's keyframed emission strength; repeatable")
    p.add_argument("--out", required=True, help="the painted .blend (the pictures are saved beside it)")
    p.add_argument("--timeout", type=int, default=1800)
    p.set_defaults(fn=cmd_project)

    p = sub.add_parser("framecam", help="grid-search perspective cameras that put named points in screen boxes and keep text bands clear")
    p.add_argument("problem", help="JSON: points, boxes, keep_in_frame, bands, keep_out_of_bands, size_measure, search (cli.md)")
    p.add_argument("--out", help="cameras.json to write or merge the presets into")
    p.add_argument("--name", default="framecam", help="preset name prefix (<name>_1 is the best)")
    p.add_argument("--top", type=int, default=3, help="how many cameras to keep (at least 1.5 position steps apart)")
    p.add_argument("--max-evals", type=int, default=3_000_000, help="refuse searches with more cameras than this")
    p.set_defaults(fn=cmd_framecam)

    p = sub.add_parser("scene", help="render a scene illustration's passes through a perspective camera preset: clay, beauty, depth, normal, id, line, scene.json")
    p.add_argument("file", help="the scene (.blend keeps its scene properties scene_parts, rings, scene_points)")
    p.add_argument("--cameras", required=True, help="cameras.json: {cameras: {NAME: {pos, target, lens_mm, depth_near_m, depth_far_m}}, sun, sky}")
    p.add_argument("--camera", required=True, help="preset name in cameras.json")
    p.add_argument("--out", required=True, help="output folder")
    p.add_argument("--size", default="1280x720", help="WxH; the paint workflow's first-pass size")
    p.add_argument("--passes", default=",".join(SCENE_PASSES), help="comma list: " + ", ".join(SCENE_PASSES))
    p.add_argument("--samples", type=int, default=48, help="Cycles samples for beauty")
    p.add_argument("--hide", default="", help="comma list of object-name prefixes left out (a plate without the hero)")
    p.add_argument("--keep-lights", action="store_true", help="keep the file's lights and world instead of the preset sun and sky")
    p.add_argument("--sky", help="TOP:HORIZON colours R,G,B:R,G,B (0-255): also write beauty_sky.png, the sky repainted through the id alpha")
    p.add_argument("--no-line", action="store_true", help="skip the line-art pass")
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--timeout", type=int, default=1800)
    p.set_defaults(fn=cmd_scene)

    p = sub.add_parser("match", help="render a model from an existing picture's camera (RGBA), paste it in, write a blend mask")
    p.add_argument("file", help="the model (.blend, .glb, ...), forward axis +X, up +Z")
    p.add_argument("--out", required=True, help="RGBA render (.png); with --still also <out>_paste.png and <out>_mask.png")
    p.add_argument("--still", help="the picture to match (sets the size) and paste into")
    p.add_argument("--size", default="1344x768", help="WxH when there is no --still")
    p.add_argument("--anchor-px", required=True, help="x,y pixel where the anchor lands (a hand holding it)")
    p.add_argument("--anchor-local", default="0,0,0", help="x,y,z of that point on the model, metres")
    p.add_argument("--aim-px", required=True, help="x,y pixel where the aim point must land (the tip)")
    p.add_argument("--aim-local", required=True, help="x,y,z of the aim point on the model (ahead of the anchor along +X)")
    p.add_argument("--depth", type=float, default=3.0, help="metres from camera to anchor: sets the size in frame (match a known width)")
    p.add_argument("--lens", type=float, default=35.0, help="mm on a 36 mm sensor")
    p.add_argument("--horizon", type=float, help="pixel row of the horizon (camera pitch); default the image centre")
    p.add_argument("--roll", type=float, default=0.0, help="degrees about the forward axis")
    p.add_argument("--sun-dir", default="-0.8,0.6,0.25", help="direction to the key light (x right, y into the picture, z up)")
    p.add_argument("--keep-lights", action="store_true", help="use the .blend's own lights")
    p.add_argument("--engine", choices=["cycles", "eevee"], default="cycles")
    p.add_argument("--gpu", action="store_true", help="Cycles on the GPU (default CPU: the GPU is often busy)")
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--hide", action="append", default=[], help="x0,y0,x1,y1 box of the render to drop (in front of the model); repeatable")
    p.add_argument("--grow", type=int, default=10, help="px to grow the mask around the model")
    p.add_argument("--mask-add", action="append", default=[], help="x0,y0,x1,y1 ellipse added to the mask (the hands); repeatable")
    p.set_defaults(fn=cmd_match)

    p = sub.add_parser("convert", help="convert, scale, decimate")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--scale", type=float, default=1.0)
    p.add_argument("--size-m", type=float, help="scale so the longest side is this many metres")
    p.add_argument("--ground", action="store_true", help="lowest point to z=0")
    p.add_argument("--center", action="store_true", help="centre on x and y")
    p.add_argument("--level", action="store_true", help="stand it on its base: the largest flat face of its hull near the bottom turned to face down (Pixal3D output leans by the camera's elevation)")
    p.add_argument("--tilt-deg", type=float, help="instead of --level: rotate this many degrees about X (a known camera elevation)")
    p.add_argument("--max-tilt-deg", type=float, default=45.0, help="--level only considers bases within this angle of down")
    p.add_argument("--join", action="store_true")
    p.add_argument("--apply", action="store_true", help="flatten hierarchy and apply transforms")
    p.add_argument("--max-tris", type=int)
    p.add_argument("--ratio", type=float, help="decimate ratio 0..1")
    p.add_argument("--uv", action="store_true", help="Smart UV Project every mesh (generated meshes have no UVs)")
    p.add_argument("--fix-winding", action="store_true", help="flip faces that wind against their neighbours (the flipped faces inspect --topology counts), keeping UVs")
    p.add_argument("--drop-interior", action="store_true", help="delete faces no path from outside reaches (exterior voxel flood fill), keeping UVs and skin weights; before rigging, baking or printing")
    p.add_argument("--interior-grid", type=int, default=256, help="voxels along the longest side for --drop-interior")
    p.add_argument("--draco", action="store_true")
    p.add_argument("--export-scale", type=float, default=1.0, help="global scale for OBJ/STL/PLY export (1000 for metres to mm)")
    p.add_argument("--fbx-bake-axes", action="store_true", help="FBX: bake the axis change into the mesh (Unity likes this)")
    add_clean_args(p)
    p.set_defaults(fn=cmd_convert)

    p = sub.add_parser("lods", help="levels of detail by decimation")
    p.add_argument("input")
    p.add_argument("--out", required=True)
    p.add_argument("--ratios", default="1,0.5,0.25,0.1")
    p.add_argument("--format", default="glb")
    add_clean_args(p)
    p.set_defaults(fn=cmd_lods)

    p = sub.add_parser("printable", help="any mesh to one watertight solid in mm")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--size-mm", type=float, default=100.0, help="the printed size along --size-axis, flat base included (default 100)")
    p.add_argument("--size-axis", choices=["longest", "height", "width", "depth"], default="longest")
    p.add_argument("--wall-mm", type=float, default=1.0, help="thickness given to open surfaces before remeshing")
    p.add_argument("--voxel-mm", type=float, help="remesh voxel; default size/500")
    p.add_argument("--base-cut-mm", type=float, default=0.6, help="how much of the underside is cut to a flat base (default 0.6); a height asked for stays")
    p.add_argument("--max-tris", type=int, default=400000)
    p.add_argument("--drop", help="comma-separated name or material substrings to delete first")
    p.add_argument("--up", choices=["z", "y"], default="z", help="y: source is Y-up and was not rotated on import")
    p.add_argument("--no-remesh", action="store_true")
    p.add_argument("--no-planar", action="store_true", help="keep the remesh's even triangles on flat faces")
    p.add_argument("--seal-mm", type=float, default=1.0, help="a hollow shell's openings up to this wide are sealed before its inside is filled (grooves this narrow fill too)")
    p.add_argument("--hollow", action="store_true", help="keep a hollow shell hollow (no cavity fill)")
    p.add_argument("--blend", help="also save the result as a .blend")
    p.add_argument("--timeout", type=int, default=3600)
    p.set_defaults(fn=cmd_printable)

    p = sub.add_parser("union", help="boolean-union the closed parts of a file into one solid")
    p.add_argument("input")
    p.add_argument("output")
    p.add_argument("--scale", type=float)
    p.add_argument("--solver", choices=["manifold", "exact"], default="manifold")
    p.add_argument("--voxel-fallback", type=float, help="voxel size to remesh with if the union is not watertight")
    p.add_argument("--timeout", type=int, default=3600)
    p.set_defaults(fn=cmd_union)

    p = sub.add_parser("3mf", help="pack STL/OBJ/GLB meshes (in mm) into one 3MF, one object each")
    p.add_argument("inputs", nargs="+")
    p.add_argument("--out", required=True)
    p.add_argument("--scale", type=float, default=1.0, help="e.g. 1000 when the meshes are in metres")
    p.set_defaults(fn=cmd_3mf)

    p = sub.add_parser("check", help="check a model against a target's budgets")
    p.add_argument("file", nargs="?")
    p.add_argument("--target")
    p.add_argument("--real-size-m", type=float, help="the real object's longest side, to catch unit mistakes")
    p.add_argument("--thickness-samples", type=int, default=20000, help="surface points for the wall-thickness pass (targets with min_feature)")
    p.add_argument("--no-thickness", action="store_true", help="skip the wall-thickness pass")
    p.add_argument("--list", action="store_true")
    p.add_argument("--rig", action="store_true", help="game character rules from the glTF alone: pivot_grounded, clip_roles, clip_root_travel")
    p.add_argument("--spin", nargs="?", const="auto", choices=("auto", "x", "y", "z"),
                   help="wheel, gear or other round turning part, from the glTF alone: spin_centred (pivot on the rim centre), "
                        "spin_round (rim not oval); the axis in node space, auto = the node's shortest side")
    p.add_argument("--spin-node", help="only mesh nodes whose name contains this (a wheel inside an assembly)")
    p.add_argument("--spin-tol", type=float, default=0.01, help="pivot offset and ovality allowed, as a share of the rim (default 0.01)")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("specs", help="check a model's size and counts against the 3-5 sourced real specs in brief.md")
    p.add_argument("file")
    p.add_argument("--specs", required=True, help="brief.md or any file with a '## Verified specs' list")
    p.add_argument("--tol", type=float, default=0.05, help="relative tolerance when a line gives none (default 0.05)")
    p.add_argument("--up", choices=("x", "y", "z"), help="vertical axis (default z; y for glTF read without Blender)")
    p.add_argument("--unit-scale", type=float, default=1.0, help="model units per metre (1000 for a mm print)")
    p.add_argument("--proportions", action="store_true", help="ignore overall scale, compare shape only")
    p.set_defaults(fn=cmd_specs)

    p = sub.add_parser("normalize", help="scale a .glb to a height and put its pivot at the feet or centre (no Blender)")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--height", type=float, help="target height in metres (glTF +Y)")
    p.add_argument("--ground", action="store_true", help="lowest point to y=0 (x/z unchanged)")
    p.add_argument("--origin", choices=["bottom", "center", "keep"], default="keep", help="bottom: feet at 0 and x/z centred")
    p.set_defaults(fn=cmd_normalize)

    p = sub.add_parser("new", help="scaffold an asset folder with a manifest")
    p.add_argument("dir")
    p.add_argument("--name", required=True)
    p.add_argument("--kind", choices=KINDS, default="imagined")
    p.add_argument("--route", choices=ROUTES, default="mixed")
    p.add_argument("--targets", default="")
    p.add_argument("--brief")
    p.add_argument("--real-size-m", type=float)
    p.add_argument("--force", action="store_true")
    p.set_defaults(fn=cmd_new)

    p = sub.add_parser("manifest", help="record sources, outputs, tools; validate")
    p.add_argument("dir")
    p.add_argument("--add-source")
    p.add_argument("--what")
    p.add_argument("--author")
    p.add_argument("--licence", help="of the source, or of the tool when no source is added")
    p.add_argument("--add-output")
    p.add_argument("--target")
    p.add_argument("--inspect", action="store_true", help="record tris, size and watertightness of the output")
    p.add_argument("--add-tool")
    p.add_argument("--tool-version")
    p.add_argument("--status", choices=["brief", "references", "blockout", "model", "review", "delivered"])
    p.add_argument("--validate", action="store_true", help="also compare output hashes")
    p.add_argument("--verify", action="store_true", help="re-import every output and diff tris, bone names, clip lengths, unloaded images and height against the record")
    p.add_argument("--height", type=float, help="verify: expected height in metres (default the manifest's real_size_m)")
    p.add_argument("--height-tol", type=float, default=0.01, help="verify: allowed height error as a fraction (default 0.01)")
    p.add_argument("--review", help="a review render (renders/<step>/sheet.png) to record with --verdict")
    p.add_argument("--verdict", help="what the review found")
    p.add_argument("--by", help="agent or user (default agent)")
    p.set_defaults(fn=cmd_manifest)

    p = sub.add_parser("turnaround", help="eye-level views of a textured model on flat grey, a video model's reference pictures")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--views", default="front,3q,side,back", help="front, 3q, side, 3q_back, back, 3q_left, left")
    p.add_argument("--yaw", type=float, default=0.0, help="degrees about +Z that turn the model's face to -Y")
    p.add_argument("--height-m", type=float, help="scale to this height first (the picture is framed either way)")
    p.add_argument("--size", default="768x1152")
    p.add_argument("--lens", type=float, default=85.0)
    p.add_argument("--elev", type=float, default=4.0, help="camera degrees above the model's middle (20 for props)")
    p.add_argument("--grey", type=float, default=0.5, help="backdrop as an sRGB value (0.5 = mid-grey)")
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--gpu", action="store_true")
    p.add_argument("--no-sheet", action="store_true")
    p.add_argument("--timeout", type=int, default=1800)
    p.set_defaults(fn=cmd_turnaround)

    p = sub.add_parser("mark", help="finish a generated figure: recolour, erase a smeared painted marking, put a clean one on, real size")
    p.add_argument("file")
    p.add_argument("--out", required=True, help="GLB (or any export format); the fixed texture lands beside it")
    p.add_argument("--recolour", help="H,S,V (0-1) measured on the photo's plastic: matching texels get hue H, "
                                      "saturation and value scaled so their medians become S and V")
    p.add_argument("--from-hue", default="0,1", help="only texels whose hue is in LO,HI")
    p.add_argument("--min-sat", type=float, default=0.12)
    p.add_argument("--min-val", type=float, default=0.0, help="leave darker texels alone (a black body's faint tint)")
    p.add_argument("--erase", choices=["white", "red"], help="clear this colour on the head's front faces only")
    p.add_argument("--head-frac", type=float, default=0.13, help="top share of the model that is the head")
    p.add_argument("--front-dot", type=float, default=0.5)
    p.add_argument("--text", help="the marking, e.g. A or 2, as a thin text mesh on the head's front face")
    p.add_argument("--colour", default="0.95,0.95,0.95", help="sRGB 0-1")
    p.add_argument("--font", help="a .ttf/.otf; Blender's built-in font otherwise")
    p.add_argument("--text-frac", type=float, default=0.75, help="letter height as a share of the face height")
    p.add_argument("--width-frac", type=float, default=0.92, help="and at most this share of its width")
    p.add_argument("--text-dx", type=float, default=0.0)
    p.add_argument("--text-dz", type=float, default=0.0)
    p.add_argument("--yaw", type=float, default=0.0)
    p.add_argument("--height-m", type=float)
    p.add_argument("--longest-m", type=float, help="scale by the longest side instead (props lying any way)")
    p.add_argument("--timeout", type=int, default=1800)
    p.set_defaults(fn=cmd_mark)

    p = sub.add_parser("lineup", help="a few generated figures on a table, teams on fixed sides: colour, clay, depth, mask")
    p.add_argument("--layout", required=True, help="JSON: size, lens, cam, aim, table, backdrop_m, figures (cli.md)")
    p.add_argument("--out", required=True)
    p.add_argument("--frames", default="", help="also loop the passes into control videos of these lengths, e.g. 107,362")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--card", default="lineup", help="control_<card>_<pass>_<n>f.mp4")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--preview", action="store_true", help="clay and depth only, half size")
    p.add_argument("--timeout", type=int, default=1800)
    p.set_defaults(fn=cmd_lineup)

    p = sub.add_parser("bpy", help="run a bpy script headless with condensed output")
    p.add_argument("script")
    p.add_argument("--blend", help="open this .blend first")
    p.add_argument("--timeout", type=int, default=1800)
    p.add_argument("--lines", type=int, default=40)
    p.add_argument("args", nargs=argparse.REMAINDER)
    p.set_defaults(fn=cmd_bpy)

    p = sub.add_parser("gen", help="image to 3D with Hunyuan3D-2 on ComfyUI")
    p.add_argument("--image", required=True, help="front view")
    p.add_argument("--left")
    p.add_argument("--back")
    p.add_argument("--right")
    p.add_argument("--out", required=True)
    p.add_argument("--host")
    p.add_argument("--ckpt")
    p.add_argument("--turbo", action="store_true")
    p.add_argument("--steps", type=int)
    p.add_argument("--octree", type=int, help="default 256")
    p.add_argument("--seed", type=int, help="with --workflow it goes into every seed input")
    p.add_argument("--no-prep", action="store_true")
    p.add_argument("--timeout", type=int, default=3600, help="seconds from the start of the job; time behind other jobs is not counted")
    p.add_argument("--workflow", help="any ComfyUI workflow (TRELLIS.2, Pixal3D, ...) instead of the built-in Hunyuan3D-2 graph: API format, or as the editor saved it when it has no subgraph")
    p.add_argument("--save-api", help="also write the graph as sent (API format), e.g. after converting a UI workflow")
    p.add_argument("--set", action="append", help="NODE.input=VALUE (node id or class_type; @file uploads an image); repeatable")
    p.add_argument("--unset", action="append", metavar="NODE.input", help="take an optional input away, e.g. a view you have no picture of; repeatable")
    p.set_defaults(fn=cmd_gen)

    p = sub.add_parser("place", help="a real place from OpenStreetMap and elevation data")
    p.add_argument("--bbox", help="S,W,N,E in degrees")
    p.add_argument("--center", help="LAT,LON")
    p.add_argument("--size-m", type=float, default=400.0)
    p.add_argument("--out", required=True)
    p.add_argument("--dem", choices=["auto", "usgs", "terrarium", "flat"], default="auto")
    p.add_argument("--res", type=float, help="terrain grid spacing in metres (default size/256, at least 1)")
    p.add_argument("--no-trees", action="store_true")
    p.add_argument("--wood-density", type=float, default=1.0, help="trees per 100 m2 scattered in woods")
    p.add_argument("--min-building-m2", type=float, default=6.0)
    p.add_argument("--max-km2", type=float, default=4.0)
    p.add_argument("--refresh", action="store_true", help="refetch instead of using data/ caches")
    p.add_argument("--print-mm", type=float, help="also build a print tile this many mm on its longest side")
    p.add_argument("--exaggerate", type=float, default=1.5, help="vertical exaggeration for the print tile")
    p.add_argument("--base-mm", type=float, default=3.0)
    p.add_argument("--min-feature-mm", type=float, default=1.2)
    p.add_argument("--print-roads", action="store_true")
    p.add_argument("--road-mm", type=float, default=0.4)
    p.add_argument("--no-union", action="store_true")
    p.set_defaults(fn=cmd_place)

    p = sub.add_parser("crowd", help="an army blockout in Blender with depth, pose, mask and clay passes for a video model")
    p.add_argument("--out", required=True, help="folder: depth/ mask/ clay/ pose/ PNGs, <pass>.mp4, joints.json, camera.json, sheet.png")
    p.add_argument("--size", default="832x480", help="WxH, both divisible by 16 for Wan")
    p.add_argument("--frames", type=int, default=81, help="4n+1 for Wan (49, 65, 81); 17k+5 for MiniMax H3 (56, 73, 209, with --fps 24)")
    p.add_argument("--fps", type=int, default=16)
    p.add_argument("--sides", type=int, choices=[1, 2], default=2)
    p.add_argument("--ranks", type=int, default=6, help="rows deep per side")
    p.add_argument("--cols", type=int, default=30, help="figures across the frontage per side")
    p.add_argument("--spacing", type=float, default=1.1, help="metres between figures in a rank")
    p.add_argument("--rank-spacing", type=float, default=1.4, help="metres between ranks")
    p.add_argument("--gap", type=float, help="metres between the front ranks at frame 1 (default: they meet on screen for clash and charge, 30 otherwise)")
    p.add_argument("--jitter", type=float, default=0.25, help="metres of random placement per figure")
    p.add_argument("--action", choices=["hold", "march", "advance", "charge", "clash"], default="march", help="side A (and B unless --action-b)")
    p.add_argument("--action-b", choices=["hold", "march", "advance", "charge", "clash"])
    p.add_argument("--jitter-b", type=float, help="side B's own jitter in metres; 1.5+ breaks its ranks into a loose swarm")
    p.add_argument("--kit-b", help="side B's own kit (default: --kit); empty for bare figures")
    p.add_argument("--scale-b", type=float, default=1.0, help="side B's height against side A (0.8 = shoulder-high)")
    p.add_argument("--stagger-b", type=float, default=0.4, help="side B charge: seconds of random start delay per figure")
    p.add_argument("--stab", type=float, help="spearmen on side A aim at side B figures that come within this reach in metres (2.4 suits the 2.6 m spear): the point goes through the chest or head and stays in while the figure falls. Starting positions match the same seed without it")
    p.add_argument("--spear-radius", type=float, help="spear shaft radius in metres (default 0.018); 0.04-0.06 gives a depth pass a shaft a video model can see at a distance. Starting positions match the same seed without it")
    p.add_argument("--spears-down", action="store_true", help="side A spears are levelled from frame 1, not raised until the rank reaches its line, so they are ready before the enemy closes. Starting positions match the same seed without it")
    p.add_argument("--stab-max", type=int, default=6, help="most stabs in the shot")
    p.add_argument("--kit", default="spear,shield,helmet", help="any of spear, shield, helmet; empty for bare figures")
    p.add_argument("--view", choices=["side", "behind", "high"], default="side")
    p.add_argument("--lens", type=float, default=50.0, help="mm on a 36 mm sensor; long lenses stack the ranks")
    p.add_argument("--cam-dist", type=float, help="metres (default: both armies fit the frame)")
    p.add_argument("--cam-height", type=float, default=6.0)
    p.add_argument("--cam", help="x,y,z camera position, overrides --view (battle line x=0, frontage along +y)")
    p.add_argument("--aim", help="x,y,z point the camera looks at")
    p.add_argument("--move", choices=["static", "push", "crane", "truck"], default="static")
    p.add_argument("--passes", default="depth,mask,clay,pose",
                   help="any of depth, mist, mask, clay, pose; mist is Blender's Mist pass, near white, 16-bit")
    p.add_argument("--pose-min-px", type=float, default=40, help="skip skeletons of figures shorter than this on screen")
    p.add_argument("--scatter", type=int, default=0, help="about this many standing background figures per side, scattered behind the last rank (Geometry Nodes instances; no skeletons)")
    p.add_argument("--scatter-gap", type=float, default=1.2, help="metres between scattered figures at least")
    p.add_argument("--scatter-depth", type=float, default=25.0, help="metres deep behind the last rank")
    p.add_argument("--far", type=float, help="metres where depth reaches black (default: past the farthest figure)")
    p.add_argument("--samples", type=int, default=4, help="Cycles samples for the depth pass")
    p.add_argument("--gpu", action="store_true", help="Cycles on the GPU (default CPU: the GPU is often busy)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--preview", action="store_true", help="render only the first, middle and last frame")
    p.add_argument("--save-blend", action="store_true", help="also save crowd.blend")
    p.add_argument("--any-size", action="store_true", help="skip the Wan size and frame-count check")
    p.add_argument("--camera-file", help="camera.json from pw.py camplan (or a crowd or duel run): one camera per frame, overrides --view, --cam and --move")
    p.add_argument("--timeout", type=int, default=3600)
    p.set_defaults(fn=cmd_crowd)

    p = sub.add_parser("duel", help="two posed fighters in a set, through the shot's camera: clay, Canny, depth, thick-blade depth and pose controls")
    p.add_argument("duel", help="the duel file (JSON): room, camera, fighters with marks and keyed poses, thrown props")
    p.add_argument("--out", help="folder (default: <the file's folder>/<name>)")
    p.add_argument("--preview", action="store_true", help="render only frame 1, the check_s frames and the last frame")
    p.add_argument("--check", action="store_true", help="validate the file and print the schedule; no Blender")
    p.add_argument("--gpu", action="store_true", help="Cycles on the GPU for the depth passes")
    p.add_argument("--samples", type=int, default=4)
    p.add_argument("--any-size", action="store_true", help="skip the Wan and H3 size and frame-count check")
    p.add_argument("--save-blend", action="store_true", help="also save duel.blend")
    p.add_argument("--camera-file", help="camera.json from pw.py camplan: one camera per frame instead of the file's camera")
    p.add_argument("--timeout", type=int, default=3600)
    p.set_defaults(fn=cmd_duel)

    p = sub.add_parser("camplan", help="timed, overlapping camera moves (dolly, orbit, follow, pan, zoom...) to a per-frame camera, a keyframed Blender camera and a framing check")
    p.add_argument("shot", help="SHOT.json: fps, duration_sec, size, camera {pos, aim, lens_mm} or {preset}, subjects, framing, operations")
    p.add_argument("--check", action="store_true", help="plan and check the framing only; no files, no Blender")
    p.add_argument("--out", help="folder for camera.json and framing.json (and camplan.blend with --blend)")
    p.add_argument("--blend", nargs="?", const="", help="also keyframe the camera into this room .blend (none: an empty scene) and save OUT/camplan.blend; needed for subjects given as objects")
    p.add_argument("--presets", help="cameras.json from pw.py framecam, for camera {preset: NAME}")
    p.add_argument("--timeout", type=int, default=900)
    p.set_defaults(fn=cmd_camplan)

    p = sub.add_parser("overlaps", help="find intersecting boxes in a scene dump (doors crossed by struts, props in doorways)")
    p.add_argument("boxes", help="JSON: a list (or {boxes: [...]}) of {name, min, max | center, size, group?, filler?}")
    p.add_argument("--shrink", type=float, default=0.02, help="shrink every box by this much first, so touching is not a clash")
    p.set_defaults(fn=cmd_overlaps)
    p = sub.add_parser("contacts", help="label part pairs intersecting, contact, near-gap or disjoint (trimesh, manifold3d)")
    p.add_argument("file")
    p.add_argument("--contact", type=float, default=0.01, help="gap counted as contact (model units)")
    p.add_argument("--near", type=float, default=0.5, help="gap counted as a near-gap")
    p.add_argument("--samples", type=int, default=4000)
    p.set_defaults(fn=cmd_contacts)
    p = sub.add_parser("compare", help="model vs reference mesh: Chamfer, Hausdorff-99, volume IoU (trimesh, manifold3d)")
    p.add_argument("model")
    p.add_argument("ref")
    p.add_argument("--samples", type=int, default=20000)
    p.add_argument("--align", choices=["none", "center"], default="none")
    p.add_argument("--max-h99-rel", type=float, help="exit 1 above this share of the ref's box diagonal")
    p.add_argument("--min-iou", type=float, help="exit 1 under this IoU")
    p.set_defaults(fn=cmd_compare)
    p = sub.add_parser("partdiff", help="two versions of one model, part by part: what changed, and exit 1 when a part outside --allow-change did (no Blender for .glb)")
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--allow-change", action="append", default=[], metavar="PART", help="a part this edit may change or add; exact name or a pattern (leg_*); repeat. Without it any part may change")
    p.add_argument("--allow-remove", action="append", default=[], metavar="PART", help="a part this edit may remove; a removal always fails otherwise")
    p.add_argument("--tol", type=float, help="how far two points may differ and still be the same, in model units (default 4e-6 of the largest coordinate: 7 microns on a 1.8 m bench)")
    p.add_argument("--min-tris-ratio", type=float, default=0.6, help="warn when a changed part keeps less than this share of its triangles")
    p.set_defaults(fn=cmd_partdiff)
    p = sub.add_parser("critique", help="region-by-region diff of a model's renders against reference images, worst regions first, fix rounds capped in a ledger")
    p.add_argument("model", nargs="?", help="the model to render (any file pw.py render reads); optional with --renders")
    p.add_argument("--ref", action="append", default=[], help="VIEW=IMAGE, a reference picture for one view (front, back, right, left, top, bottom, iso, iso_back); repeat per view")
    p.add_argument("--out", required=True, help="folder for renders, diff images and the ledger")
    p.add_argument("--renders", help="use view_<view>.png files from this folder instead of rendering")
    p.add_argument("--grid", type=int, default=4, help="regions per side of each view (default 4, so 16 regions)")
    p.add_argument("--align", choices=["bbox", "width", "height", "frame", "world"], default="bbox",
                   help="bbox stretches each subject to the grid; width or height keep one scale, bottom aligned, so a missing part shows; frame compares whole images; world renders through an ortho camera pinned to the reference's world window and adds IoU and band widths")
    p.add_argument("--m-per-px", type=float, help="world: metres per reference pixel")
    p.add_argument("--axis-col", type=float, help="world: image column of the vertical axis (world x=0 in front views, y=0 in side views)")
    p.add_argument("--ground-row", type=float, help="world: image row of the ground (world z=0)")
    p.add_argument("--world-view", action="append", help="world: VIEW=M,C,R for one view, overriding the three above")
    p.add_argument("--stage", choices=sorted(WORLD_STAGES), default="blockout",
                   help="world: IoU floor and band tolerance (blockout 0.85 and 0.05, forms 0.90 and 0.03)")
    p.add_argument("--supersample", type=int, default=4, help="world: render this many times larger, box-averaged to the reference size")
    p.add_argument("--top", type=int, default=6, help="how many worst regions to list")
    p.add_argument("--pass", dest="pass_at", type=float, default=0.1, help="a region scoring at or above this still needs work")
    p.add_argument("--color-weight", type=float, help="weight of the mean-colour difference (default 0 for clay renders, 0.5 otherwise)")
    p.add_argument("--threshold", type=int, default=30, help="how far from the corner colour a pixel must be to count as subject (0-255)")
    p.add_argument("--max-rounds", type=int, help="fix-round cap kept in the ledger (default 4)")
    p.add_argument("--ledger", help="round ledger JSON (default OUT/critique.json)")
    p.add_argument("--size", type=int, default=512)
    p.add_argument("--color", choices=["clay", "material", "texture"], default="clay")
    p.add_argument("--engine", choices=["workbench", "eevee", "cycles"], default="workbench")
    p.set_defaults(fn=cmd_critique)

    p = sub.add_parser("texture", help="quick height, normal and roughness maps from a photo")
    p.add_argument("image")
    p.add_argument("--out", required=True)
    p.add_argument("--seamless", action="store_true")
    p.add_argument("--delight", action="store_true", help="divide out broad light gradients baked into the photo (blur of 1/8 the image in linear light) before the other maps")
    p.add_argument("--strength", type=float, default=2.0)
    p.add_argument("--convention", choices=["opengl", "directx"], default="opengl")
    p.set_defaults(fn=cmd_texture)
    p = sub.add_parser("uvpad", help="check, and with --out fill, the gutter around UV islands so seams do not bleed at lower mips")
    p.add_argument("model")
    p.add_argument("--px", type=int, default=8, help="gutter width in texels")
    p.add_argument("--level", type=int, default=3, help="mip level for the bleed measure")
    p.add_argument("--out", help="padded .glb/.obj, or just the texture as .png/.jpg")
    p.set_defaults(fn=cmd_uvpad)
    p = sub.add_parser("exposure", help="exposure gate for stills and videos (1 fps); exit 2 on fail")
    p.add_argument("files", nargs="+")
    p.add_argument("--day", action="store_true", help="median up to 0.58, p5 up to 0.15")
    p.add_argument("--key", choices=["auto", "low", "normal"], default="auto", help="low: skip flat/dull (auto: median < 0.08)")
    p.add_argument("--json", help="also write the result here")
    p.set_defaults(fn=cmd_exposure)

    a = ap.parse_args(argv)
    if not getattr(a, "fn", None):
        ap.print_help()
        return 2
    if getattr(a, "args", None) and a.args[:1] == ["--"]:
        a.args = a.args[1:]
    try:
        return a.fn(a)
    except KeyboardInterrupt:
        return 130
    except Exception as e:  # fail soft: one JSON object, never a bare traceback
        return emit({"ok": False, "error": "%s: %s" % (type(e).__name__, e)}, 1)


if __name__ == "__main__":
    sys.exit(main())
