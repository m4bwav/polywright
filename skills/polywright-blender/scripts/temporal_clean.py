"""Steady a low-sample Cycles animation: average each pixel with the same surface point in neighbouring frames.
harvestwright: sqv-temporal-reproject https://github.com/Zambrini/squirrel-view-opus-5-6 tier A 2026-12-25 (method from notes, written fresh)

blender -b scene.blend --python temporal_clean.py -- --in DIR --out DIR2 [--start N --end N] [--reach 3] [--smooth 0.5]
  [--color-tol 0.035] [--dist-tol 0.05] [--distance auto|mist|depth] [--layer NAME]
--in holds one multilayer EXR per frame, rendered from this .blend with Cycles' denoiser ON, the passes Depth and Vector,
and an animated render seed (`cycles.use_animated_seed`; Blender's default is one seed for every frame). The output keeps
every pass; only Combined changes. Prints one JSON line. The camera comes from the .blend: do not move it before this pass.

For 16 samples or fewer: over three test scenes it gained 1.1 to 3.1 dB at 4 samples and 0.6 dB at 16 over
OpenImageDenoise alone, with 34 to 57 % less flicker on surfaces. At 32 samples it gained 0.2 dB (one scene) and at 64 it
LOSES 0.4 to 1.7 dB: skip it there. The gain is worth 1.5 to 2.1 times the samples at 4 and 1.2 to 1.3 times at 16, for
about 10 s of CPU per 1080p frame. It averages noise that differs from frame to frame, so with the camera at rest and a
fixed seed it gained nothing (42.27 to 42.25 dB) where an animated seed gained 1.46 dB. Strong depth of field cut the gain at 4 samples to 0.19 dB.
Objects that move by themselves are left as they were when the Vector pass is present. With motion blur (no Vector then)
the gain was 1.0 dB at 4 samples and 0.4 at 16, and a moving object lost up to 0.6 dB. Mirrors and glass are not tracked.
Mist can stand in for Depth. It is 0.1 dB better under motion blur, where Depth is one random moment of the shutter and
Mist an average, but only when its range holds the whole scene: with Blender's range (5 to 30 m) it lost 0.3 dB there.
"""
import argparse
import json
import math
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

FAR = 1e6


def parse(argv):
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    ap = argparse.ArgumentParser(prog="temporal_clean.py")
    ap.add_argument("--in", dest="inp", required=True, help="folder of multilayer EXR frames (the last number in a name is the frame)")
    ap.add_argument("--out", required=True, help="another folder; same file names")
    ap.add_argument("--start", type=int)
    ap.add_argument("--end", type=int)
    ap.add_argument("--reach", type=int, default=3, help="neighbour frames on each side")
    ap.add_argument("--smooth", type=float, default=0.5, help="blur of the correction in pixels: keeps resampling from softening texture")
    ap.add_argument("--color-tol", type=float, default=0.035)
    ap.add_argument("--dist-tol", type=float, default=0.05)
    ap.add_argument("--distance", choices=("auto", "mist", "depth"), default="auto", help="auto: Depth, or Mist when there is no Depth pass")
    ap.add_argument("--layer", help="view layer name, when the file holds several")
    a = ap.parse_args(argv)
    if a.reach < 1:
        ap.error("--reach must be 1 or more")
    if not (math.isfinite(a.smooth) and a.smooth >= 0):
        ap.error("--smooth must be 0 or more")
    for n in ("color_tol", "dist_tol"):
        if not (math.isfinite(getattr(a, n)) and getattr(a, n) > 0):
            ap.error("--%s must be above 0" % n.replace("_", "-"))
    return a


# ---------------------------------------------------------------- the maths (numpy only, no Blender)

def blur(a, s):
    r = max(1, int(3 * s + 0.5))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
    k = (k / k.sum()).astype(np.float32)
    for ax in (0, 1):
        p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge")
        a = sum(w * (p[i:i + a.shape[0]] if ax == 0 else p[:, i:i + a.shape[1]]) for i, w in enumerate(k))
    return a


def squash(c):
    """Colour for comparing: compressed so highlights do not dominate, blurred so leftover noise does not."""
    return blur(c / (c + 0.25), 1.4)


class Cam:
    """One frame's camera: world matrix, the four corners of its view (top right, bottom right, bottom left, top left)."""
    def __init__(self, matrix, view, ortho=False, name=""):
        self.m, self.v, self.ortho, self.name = np.asarray(matrix, float), np.asarray(view, float), ortho, name

    def points(self, dist, axial):
        """World point behind every pixel. `axial`: dist runs along the camera's axis (Depth), not along the ray (Mist)."""
        h, w = dist.shape
        tr, br, bl, tl = self.v
        u, v = ((np.arange(w) + 0.5) / w)[None, :, None], ((np.arange(h) + 0.5) / h)[:, None, None]
        p = tl + (tr - tl) * u + (bl - tl) * v
        if self.ortho:
            p[..., 2] = -dist
        else:
            p *= (dist / (-p[..., 2] if axial else np.linalg.norm(p, axis=-1)))[..., None]
        return p @ self.m[:3, :3].T + self.m[:3, 3]

    def pixels(self, p, w, h, axial):
        """Pixel x, y of world points, their distance in the same measure as `dist`, and which lie in front."""
        q = (p - self.m[:3, 3]) @ np.linalg.inv(self.m[:3, :3]).T
        tr, br, bl, tl = self.v
        z = -q[..., 2]
        s = 1.0 if self.ortho else -tl[2] / np.maximum(z, 1e-9)
        x = (q[..., 0] * s - tl[0]) / (tr[0] - tl[0]) * w - 0.5
        y = (q[..., 1] * s - tl[1]) / (bl[1] - tl[1]) * h - 0.5
        return x, y, (z if self.ortho or axial else np.linalg.norm(q, axis=-1)).astype(np.float32), z > 0


def linear(a, x, y):
    h, w = a.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    i, j = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - i).astype(np.float32), (y - j).astype(np.float32)
    return (a[j, i] * (1 - fx) + a[j, i + 1] * fx) * (1 - fy) + (a[j + 1, i] * (1 - fx) + a[j + 1, i + 1] * fx) * fy


def cubic(a, x, y):
    """Catmull-Rom sampling held inside the four nearest pixels, so it neither softens texture nor rings."""
    h, w = a.shape[:2]
    x, y = np.clip(x, 1, w - 3.001), np.clip(y, 1, h - 3.001)
    i, j = x.astype(np.int32), y.astype(np.int32)

    def k(t):
        return [v.astype(np.float32)[..., None] for v in (-.5 * t + t * t - .5 * t ** 3, 1 - 2.5 * t * t + 1.5 * t ** 3,
                                                          .5 * t + 2 * t * t - 1.5 * t ** 3, -.5 * t * t + .5 * t ** 3)]
    kx, ky, out, near = k(x - i), k(y - j), 0, []
    for r in range(4):
        row = [a[j + r - 1, i + c - 1] for c in range(4)]
        out = out + ky[r] * sum(kx[c] * row[c] for c in range(4))
        near += row[1:3] if r in (1, 2) else []
    return np.clip(out, np.minimum.reduce(near), np.maximum.reduce(near))


def still(i, frames, xy):
    """Pixels whose Vector pass agrees with the camera's motion to within a pixel: they belong to nothing that moves."""
    vec = frames[i]["vector"]
    ok = np.ones(vec.shape[:2], bool)
    h, w = ok.shape
    gy, gx = np.mgrid[0:h, 0:w]
    for j, k, s in ((i - 1, 0, 1), (i + 1, 2, -1)):          # X, Y: to the frame before; Z, W: from the frame after; y up
        if j in xy:
            x, y = xy[j]
            with np.errstate(invalid="ignore"):
                ok &= np.hypot(vec[..., k] * s - (x - gx), -vec[..., k + 1] * s - (y - gy)) < 1
    return ok


def clean(i, frames, cams, reach=3, color_tol=0.035, dist_tol=0.05, smooth=0.5, axial=False):
    """frames: {number: {color, distance[, vector]}}, linear colour. Returns the new colour and a report."""
    raw, dist = frames[i]["color"], frames[i]["distance"]
    h, w = dist.shape
    good = np.isfinite(raw).all(-1)
    col = np.where(good[..., None], raw, 0).astype(np.float32)
    near = [j for n in range(1, reach + 1) for j in (i - n, i + n)
            if j in frames and cams[j].name == cams[i].name and frames[j]["distance"].shape == dist.shape]
    if not near or min(h, w) < 5:
        return raw, {"neighbours": 0}
    ref = squash(np.maximum(col, 0))
    pts = cams[i].points(np.minimum(dist, FAR), axial)

    def one(j):
        x, y, d, front = cams[j].pixels(pts, w, h, axial)
        c = np.nan_to_num(frames[j]["color"], nan=-1e6, posinf=-1e6, neginf=-1e6)     # a broken pixel spoils its neighbours: weight 0
        q, z = cubic(c, x, y), linear(np.minimum(frames[j]["distance"], FAR), x, y)
        bad = ~front | (x < 1) | (y < 1) | (x > w - 3) | (y > h - 3) | (q.min(-1) < -1e3)
        q = np.maximum(q, 0)
        t = np.abs(squash(q) - ref).max(-1) / color_tol
        t[~good] = 0                                            # nothing to compare a broken pixel with: distance decides
        wt = np.exp(-((z - d) / (dist_tol * d + 0.004)) ** 2 - t ** 2) * (0.98 - 0.08 * min(abs(i - j), 11))
        wt[bad | ~np.isfinite(wt)] = 0
        return j, x, y, q, wt.astype(np.float32)

    acc, tot, xy = col * good[..., None], good.astype(np.float32), {}
    with ThreadPoolExecutor(min(len(near), os.cpu_count() or 1)) as pool:
        for j, x, y, q, wt in pool.map(one, near):
            acc = acc + q * wt[..., None]
            tot = tot + wt
            if abs(i - j) == 1:
                xy[j] = (x, y)
    new = np.where(tot[..., None] > 0, acc / np.maximum(tot, 1e-6)[..., None], col)
    rep = {"neighbours": len(near), "weight": round(float(tot.mean()), 2), "repaired": int((~good & (tot > 0)).sum())}
    diff = np.where(good[..., None], new - col, 0).astype(np.float32)
    if frames[i].get("vector") is not None and xy:
        s = still(i, frames, xy)
        rep["still"] = round(float(s.mean()), 3)
        diff *= s[..., None]
    if smooth > 0:
        diff = blur(diff, smooth)
    out = np.maximum(col + diff, np.minimum(col, 0))
    return np.where(good[..., None], out, new).astype(np.float32), rep


# ---------------------------------------------------------------- files and the scene

def read(path, layer=None):
    """All parts of an EXR plus where Combined, Mist, Depth and Vector sit: {pass: {channel letter: (part, index)}}."""
    import OpenImageIO as oiio
    f = oiio.ImageInput.open(path)
    if not f:
        raise ValueError("%s: %s" % (os.path.basename(path), oiio.geterror()))
    specs, data, where, s = [], [], {}, 0
    while f.seek_subimage(s, 0):
        sp = oiio.ImageSpec(f.spec())
        px = f.read_image(s, 0, 0, sp.nchannels, "float")
        if px is None:
            raise ValueError("%s: %s" % (os.path.basename(path), f.geterror()))
        for n, ch in enumerate(sp.channelnames):
            part = ch.split(".")
            if len(part) >= 3 and (layer is None or ".".join(part[:-2]) == layer):
                lay = ".".join(part[:-2])
                if layer is None and where and lay != where["layer"]:
                    continue
                where.setdefault("layer", lay)
                where.setdefault(part[-2], {})[part[-1]] = (s, n)
        specs.append(sp)
        data.append(px)
        s += 1
    f.close()
    return specs, data, where


def write(path, specs, data):
    import OpenImageIO as oiio
    tmp = path + ".part.exr"
    o = oiio.ImageOutput.create(tmp)
    if not o or not (o.open(tmp, tuple(specs)) if len(specs) > 1 else o.open(tmp, specs[0])):
        raise ValueError("cannot write %s: %s" % (path, (o.geterror() if o else oiio.geterror())))
    for s, (sp, px) in enumerate(zip(specs, data)):
        if s and not o.open(tmp, sp, "AppendSubimage"):
            raise ValueError("cannot write part %d of %s: %s" % (s, path, o.geterror()))
        if not o.write_image(px):
            raise ValueError("cannot write %s: %s" % (path, o.geterror()))
    o.close()
    os.replace(tmp, path)


def pick(data, where, name, letters):
    at = where.get(name, {})
    if not all(c in at for c in letters):
        return None
    v = [data[at[c][0]][..., at[c][1]] for c in letters]
    return np.stack(v, -1) if len(v) > 1 else v[0]


def unmist(m, start, depth, falloff):
    """Mist value back to distance."""
    m = np.clip(np.nan_to_num(m, nan=1.0), 0, 1)
    m = {"QUADRATIC": np.sqrt, "INVERSE_QUADRATIC": np.square}.get(falloff, lambda v: v)(m)
    return (start + m * depth).astype(np.float32)


def list_frames(folder):
    out = {}
    for n in sorted(os.listdir(folder)):
        m = re.search(r"(\d+)\.exr$", n, re.I)
        if m and not n.endswith(".part.exr"):
            if int(m.group(1)) in out:
                raise ValueError("two files for frame %s in %s" % (m.group(1), folder))
            out[int(m.group(1))] = n
    return out


def main_run(a):
    import bpy
    src, dst = os.path.abspath(a.inp), os.path.abspath(a.out)
    if not os.path.isdir(src):
        raise ValueError("no such folder: %s" % a.inp)
    if os.path.normcase(os.path.realpath(src)) == os.path.normcase(os.path.realpath(dst)):
        raise ValueError("--out must be another folder than --in: cleaned frames must not feed their neighbours")
    names = list_frames(src)
    todo = [i for i in names if (a.start is None or i >= a.start) and (a.end is None or i <= a.end)]
    if not todo:
        raise ValueError("no EXR frames in %s%s" % (a.inp, "" if not names else " between --start and --end"))
    sc = bpy.context.scene
    if not sc.camera:
        raise ValueError("the .blend has no scene camera (open the file the frames were rendered from)")
    os.makedirs(dst, exist_ok=True)
    mist = sc.world.mist_settings if sc.world else None
    store, cams, kind, cut, seeds = {}, {}, a.distance, [], {}
    res = {"ok": True, "out": dst, "frames": 0, "warnings": []}

    def load(i):
        nonlocal kind
        specs, data, where = read(os.path.join(src, names[i]), a.layer)
        col = pick(data, where, "Combined", "RGB")
        if col is None:
            raise ValueError("%s has no Combined pass%s: save as OpenEXR MultiLayer" % (names[i], " in layer " + a.layer if a.layer else ""))
        if kind == "auto":
            kind = "depth" if "Depth" in where or "Mist" not in where else "mist"     # Depth has no range that could be wrong
        d = pick(data, where, kind.capitalize(), "Z")
        if d is None or (kind == "mist" and not mist):
            raise ValueError("%s has no %s pass: turn on Depth and Vector in the view layer and render again" % (names[i], kind.capitalize()))
        if kind == "mist":
            far = pick(data, where, "Depth", "Z")                  # without Depth a full Mist value may just as well be the sky
            cut.append(float(((d <= 0) | ((d >= 1) & (far < FAR) if far is not None else False)).mean()))
            d = unmist(d, mist.start, mist.depth, mist.falloff)
        sc.frame_set(i)
        o = sc.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
        if o.data.type == "PANO":
            raise ValueError("panoramic cameras are not supported")
        cams[i] = Cam([list(r) for r in o.matrix_world.normalized()], [list(v) for v in o.data.view_frame(scene=sc)], o.data.type == "ORTHO", sc.camera.name)
        seeds[i] = None if sc.cycles.use_animated_seed else sc.cycles.seed
        store[i] = {"color": col, "distance": np.nan_to_num(np.maximum(d, 0), nan=FAR, posinf=FAR), "vector": pick(data, where, "Vector", "XYZW"),
                    "file": (specs, data, where)}

    stats, samples, vector = [], None, True
    for i in todo:
        for j in [j for j in store if abs(j - i) > a.reach]:
            del store[j]
        for j in range(i - a.reach, i + a.reach + 1):
            if j in names and j not in store:
                load(j)
        col, rep = clean(i, store, cams, a.reach, a.color_tol, a.dist_tol, a.smooth, kind == "depth")
        specs, data, where = store[i]["file"]
        data = [p.copy() for p in data]
        for c, ch in enumerate("RGB"):
            s, n = where["Combined"][ch]
            data[s][..., n] = col[..., c]
        write(os.path.join(dst, names[i]), specs, data)
        samples = samples or next((at.value for sp in specs for at in sp.extra_attribs if re.match(r"cycles\..*\.samples$", at.name)), None)
        stats.append(rep)
        vector = vector and store[i]["vector"] is not None
        res["frames"] += 1
    with_n = [r for r in stats if r["neighbours"]]
    res.update(distance=kind, repaired_pixels=sum(r.get("repaired", 0) for r in stats),
               mean_weight=round(sum(r["weight"] for r in with_n) / len(with_n), 2) if with_n else 1.0)
    st = [r["still"] for r in with_n if "still" in r]
    if st:
        res["still_share"] = round(sum(st) / len(st), 3)
        if res["still_share"] < 0.5:
            res["warnings"].append("most pixels move differently from this .blend's camera: is it the file, camera and Mist range the frames were rendered with?")
    if not vector:
        res["warnings"].append("no Vector pass: moving objects are protected by the colour and distance tests alone")
    if cut and max(cut) > 0.01:
        res["warnings"].append("the Mist range (%g to %g) cuts off up to %d %% of a frame, where distances are wrong: use Depth, or set the range past the scene and render again"
                               % (mist.start, mist.start + mist.depth, math.ceil(100 * max(cut))))
    rest = sum(seeds[i] is not None and seeds.get(i + 1) == seeds[i] and np.allclose(cams[i].m, cams[i + 1].m, atol=1e-5) for i in seeds)
    if rest:
        res["warnings"].append("this .blend renders every frame with the same seed and its camera rests in %d of %d frames: equal noise does not average out. "
                               "Turn on cycles.use_animated_seed and render again" % (rest + 1, len(seeds)))
    if not with_n:
        res["warnings"].append("no frame had a neighbour: nothing was changed")
    try:
        if samples and int(samples) >= 48:
            res["warnings"].append("%s samples: above about 40 this pass softens more than it cleans" % samples)
    except ValueError:
        pass
    return res


def main():
    a = parse(sys.argv)
    try:
        res = main_run(a)
    except Exception as e:  # one JSON line either way
        res = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
    print(json.dumps(res))
    sys.stdout.flush()
    if not res["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
