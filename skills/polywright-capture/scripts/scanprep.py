"""From a video of an object to pictures COLMAP can place: the sharp frames, the length of a turn, a turntable's cameras.
harvestwright: barradeau-small-scan https://barradeau.com/blog/?p=1405 tier - 2026-12-31 (method from the article, written fresh)

python scanprep.py frames scan.mp4 --out images [--window 12 | --count 60] [--start S] [--end S]
python scanprep.py turn scan.mp4                           frames in one full turn; film a little more than one
python scanprep.py turntable database.db --images images --turn 480 --out model [--colmap PATH]

frames     cuts the video into windows and keeps the sharpest frame of each, as f<number>.png (the number is the frame's place
           in the video). Sharpness is ffmpeg's `blurdetect`, the width of edges. The usual measure, the variance of the
           Laplacian, reads noise and compression as detail.
turntable  a turntable's cameras stand on a circle. From starts at several height angles and both directions it triangulates the
           matches in the database and lets COLMAP's bundle adjustment move the cameras, round after round; the start that
           ends with the most and best observations wins. The true direction gains with every round, the mirrored one
           falls apart. Run feature_extractor and exhaustive_matcher first, the matcher with
           `--TwoViewGeometry.filter_stationary_matches 1`, or a sharp background wins the matching. Picture names must
           hold the frame's number, as `frames` writes them. `--turn` is the number of frames in one full turn; a few per cent
           wrong, or an unsteady turn, is put right when there are matches enough, and the result says so.

Standard library; ffmpeg 5.1 or newer for the first two, COLMAP for turntable. Prints one JSON object; exit 1 when it failed.
Tests: tests/test_scanprep.py. Numbers behind the choices: references/photogrammetry.md.
"""
import argparse
import glob
import json
import math
import os
import queue
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

MODELS = ["SIMPLE_PINHOLE", "PINHOLE", "SIMPLE_RADIAL", "RADIAL", "OPENCV", "OPENCV_FISHEYE", "FULL_OPENCV", "FOV",
          "SIMPLE_RADIAL_FISHEYE", "RADIAL_FISHEYE", "THIN_PRISM_FISHEYE"]
PARAMS = [3, 4, 4, 5, 8, 8, 12, 5, 4, 5, 12]
# matches a picture needs: for its cameras to be believed, and for cameras that left the steady turn to be believed. Of 76 rendered scenes
# every right model had 32 or more, every right one with free cameras 123 or more; wrong ones that passed the other limits had 27 or fewer
SETTLED, FREE = 30, 80
# degrees that the steady and the free cameras may lie apart, on average, in a model said to be steady. In 105 scenes 28 of the 31 that
# passed the other limits had 1.3 or less, all right; the other three had 2.5 (4.1 degrees off), 2.6 (2.9 off) and 2.7 (right)
OPEN = 2
TWO_FOCAL = {"PINHOLE", "OPENCV", "OPENCV_FISHEYE", "FULL_OPENCV", "FOV", "THIN_PRISM_FISHEYE"}


class Fail(Exception):
    pass


def ffmpeg(args, text=False, cwd=None):
    exe = shutil.which("ffmpeg")
    if not exe:
        raise Fail("ffmpeg not found")
    kw = dict(text=True, encoding="utf-8", errors="replace") if text else {}
    r = subprocess.run([exe, "-hide_banner", "-nostdin", "-v", "error"] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd, **kw)
    if r.returncode:
        e = r.stderr if text else r.stderr.decode("utf-8", "replace")
        if "blurdetect" in e:
            raise Fail("this ffmpeg has no blurdetect filter: 5.1 or newer is needed")
        raise Fail("ffmpeg: " + e.strip()[-300:])
    return r.stdout


# -- frames

def sharpness(video):
    """One number per frame, higher is sharper: minus the mean width of the edges. No edge at all is the worst."""
    out = ffmpeg(["-i", video, "-map", "0:v:0", "-vf", "format=gray,blurdetect,metadata=print:key=lavfi.blur:file=-",
                  "-fps_mode", "passthrough", "-f", "null", "-"], text=True)
    vals = []
    for part in re.split(r"(?m)^frame:", out)[1:]:
        m = re.search(r"lavfi\.blur=(\S+)", part)
        v = float(m.group(1)) if m else 0.0
        t = re.search(r"pts_time:(\S+)", part)
        vals.append((-v if v > 0 and math.isfinite(v) else -math.inf, float(t.group(1)) if t and t.group(1) != "NOPTS" else 0.0))
    if not vals:
        raise Fail("no frames in " + video)
    return vals


def pick(scores, window, count=None):
    """Index of the best of each window; a rest shorter than half a window is left out. `count` cuts as many even windows."""
    n, res = len(scores), []
    if count:
        k = min(count, n)
        cuts = [(n * i // k, n * (i + 1) // k) for i in range(k)]
    else:
        cuts = [(i, min(i + window, n)) for i in range(0, n, window)]
        if len(cuts) > 1 and (cuts[-1][1] - cuts[-1][0]) * 2 < window:
            cuts.pop()
    for i, j in cuts:
        w = scores[i:j]
        res.append(i + max(range(len(w)), key=lambda k: (w[k], -abs(k - (len(w) - 1) / 2))))
    return res


def cmd_frames(a):
    vals = sharpness(a.video)
    t0 = vals[0][1]
    ids = [i for i, (_, t) in enumerate(vals) if (a.start is None or t - t0 >= a.start) and (a.end is None or t - t0 <= a.end)]
    if not ids:
        raise Fail("no frames between --start and --end; the video is %.1f s long" % (vals[-1][1] - t0))
    first, sc = ids[0], [vals[i][0] for i in ids]
    got = pick(sc, a.window, a.count)
    blind = [i for i in got if sc[i] == -math.inf]
    got = [i for i in got if sc[i] > -math.inf]
    if not got:
        raise Fail("no frame has an edge to measure: out of focus, or empty")
    os.makedirs(a.out, exist_ok=True)
    old = glob.glob(os.path.join(glob.escape(a.out), "f[0-9]*.png"))
    if old and not a.force:
        raise Fail("%s holds %d frames of an earlier run; --force replaces them" % (a.out, len(old)))
    for f in old:
        os.remove(f)
    tmp = tempfile.mkdtemp(dir=a.out)
    try:
        # a filter script would do for any length, but its option was renamed in ffmpeg 7: ask in lots instead
        for k in range(0, len(got), 80):
            lot = got[k:k + 80]
            ffmpeg(["-i", os.path.abspath(a.video), "-map", "0:v:0", "-vf", "select='%s'" % "+".join("eq(n,%d)" % (i + first) for i in lot),
                    "-fps_mode", "passthrough", "-start_number", str(k), "%06d.png"], cwd=tmp)   # from inside: a % in the path would be read as a pattern
        made = sorted(os.listdir(tmp))
        if len(made) != len(got):
            raise Fail("ffmpeg wrote %d of %d frames" % (len(made), len(got)))
        wide = len(str(max(len(vals) - 1, 9999)))
        for f, i in zip(made, got):
            os.replace(os.path.join(tmp, f), os.path.join(a.out, "f%0*d.png" % (wide, i + first)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    blur = [-sc[i] for i in got]
    mid = sorted(blur)[len(blur) // 2]
    soft = [i + first for i, b in zip(got, blur) if b > 1.5 * mid]
    alls = sorted(-s for s in sc if s > -math.inf)
    res = {"ok": True, "frames": len(ids), "window": a.window or round(len(ids) / min(a.count, len(ids)), 1), "kept": len(got), "out": a.out,
           "edge_width_px": {"kept": round(mid, 2), "all": round(alls[len(alls) // 2], 2), "worst_kept": round(max(blur), 2)}}
    if soft:
        res["soft"] = soft
        res["note"] = "the frames in `soft` are the best of their window and still blurred: film those places again, or delete them if the neighbours overlap"
    if blind:
        res["empty_windows"] = [i + first for i in blind]
    return res


# -- turn

def level(frame):
    """The picture without its brightness and contrast, so that light that drifts does not count."""
    n = len(frame)
    m = sum(frame) / n
    d = math.sqrt(sum((v - m) ** 2 for v in frame) / n) or 1.0
    return [round((v - m) * 64 / d) for v in frame]


def full_turn(frames):
    """(frames in one turn, difference there / usual difference, at the end, later shifts that look as alike): the shift at which the video looks most like
    itself, counted from where it has stopped looking like its own next frames."""
    frames = [level(f) for f in frames]
    n, size = len(frames), len(frames[0]) if frames else 0
    diff = []
    for T in range(1, n - 2):
        over = n - T
        at = sorted({over * k // 12 for k in range(12)})
        diff.append(sum(sum(map(abs, map(int.__sub__, frames[i], frames[i + T]))) for i in at) / (len(at) * size))
    if len(diff) < 20:
        raise Fail("too short to hold a turn: %d frames" % n)
    usual = sorted(diff)[len(diff) // 2]
    if not usual:
        raise Fail("nothing moves in this video")
    past = next(i for i, d in enumerate(diff) if d >= 0.9 * usual)
    low = min(diff[past:])
    # several turns repeat at every multiple: take the first dip nearly as deep as the deepest
    lim = low + 0.15 * (usual - low)
    i = next(i for i in range(past, len(diff)) if diff[i] <= lim)
    while i + 1 < len(diff) and diff[i + 1] <= diff[i]:
        i += 1
    dips = [k + 1 for k in range(i + 1, len(diff) - 1) if diff[k] <= lim and diff[k] == min(diff[max(0, k - i // 3):k + i // 3 + 1])]
    return i + 1, diff[i] / usual, i == len(diff) - 1, dips


def cmd_turn(a):
    w, h = 64, 48
    raw = ffmpeg(["-i", a.video, "-map", "0:v:0", "-vf", "scale=%d:%d:flags=area,format=gray" % (w, h), "-fps_mode", "passthrough",
                  "-f", "rawvideo", "-pix_fmt", "gray", "-"])
    T, ratio, edge, more = full_turn([raw[i:i + w * h] for i in range(0, len(raw), w * h)])
    if ratio > 0.5 or edge:
        raise Fail("the video never comes back to an earlier view: it holds less than one full turn, or the light or camera moved")
    res = {"ok": True, "turn": T, "frames": len(raw) // (w * h), "difference_there": round(ratio, 3), "use": "scanprep.py turntable ... --turn %d" % T}
    if more:
        res["also"] = more
        res["note"] = "it looks the same after the shifts in `also`: the video holds several turns, or the object looks the same from several sides and one of those is the turn"
    return res


# -- turntable

def read_db(path):
    if not os.path.isfile(path):
        raise Fail("no database at " + path)
    c = sqlite3.connect("file:%s?mode=ro" % os.path.abspath(path).replace("\\", "/").replace("%", "%25").replace("?", "%3f").replace("#", "%23"), uri=True)
    try:
        cams = {i: (m, w, h, struct.unpack("<%dd" % (len(p) // 8), p)) for i, m, w, h, p in c.execute("SELECT camera_id, model, width, height, params FROM cameras")}
        ims = c.execute("SELECT image_id, name, camera_id FROM images ORDER BY image_id").fetchall()
        pairs = c.execute("SELECT COUNT(*) FROM two_view_geometries WHERE rows > 0").fetchone()[0]
    except sqlite3.Error as e:
        raise Fail("not a COLMAP database: %s" % e)
    finally:
        c.close()
    if not ims:
        raise Fail("the database holds no pictures: run colmap feature_extractor first")
    if not pairs:
        raise Fail("the database holds no pair of pictures with verified matches: run colmap exhaustive_matcher; if it ran, the pictures match too badly")
    return cams, ims


def frame_number(name):
    m = re.findall(r"\d+", os.path.splitext(os.path.basename(name))[0])
    if not m:
        raise Fail("no frame number in the picture name " + name)
    return int(m[-1])


def quaternion(R):
    q = [1 + R[0][0] + R[1][1] + R[2][2], 1 + R[0][0] - R[1][1] - R[2][2], 1 - R[0][0] + R[1][1] - R[2][2], 1 - R[0][0] - R[1][1] + R[2][2]]
    k = max(range(4), key=lambda i: q[i])
    s = 2 * math.sqrt(q[k])
    a, b, c = R[2][1] - R[1][2], R[0][2] - R[2][0], R[1][0] - R[0][1]
    d, e, f = R[0][1] + R[1][0], R[0][2] + R[2][0], R[1][2] + R[2][1]
    return [(s / 4, a / s, b / s, c / s), (a / s, s / 4, d / s, e / s), (b / s, d / s, s / 4, f / s), (c / s, e / s, f / s, s / 4)][k]


def rotation(q):
    w, x, y, z = q
    return ((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
            (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
            (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)))


def times(A, B):
    return tuple(tuple(sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def turned_by(a):
    return ((math.cos(a), -math.sin(a), 0.0), (math.sin(a), math.cos(a), 0.0), (0.0, 0.0, 1.0))


def round_axis(R0, C0, names, per_turn, way):
    """One camera and the frames' places in the turn: {name: (world-to-camera rotation, place)}, the axis is z."""
    out = {}
    for n in names:
        T = turned_by(way * 2 * math.pi * frame_number(n) / per_turn)
        out[n] = times(R0, tuple(zip(*T))), tuple(sum(T[i][k] * C0[k] for k in range(3)) for i in range(3))
    return out


def first_circle(names, per_turn, way, elevation):
    """A level camera at distance 1 that looks at the middle, from this height angle."""
    c, s = math.cos(math.radians(elevation)), math.sin(math.radians(elevation))
    return round_axis(((0.0, 1.0, 0.0), (s, 0.0, -c), (-c, 0.0, -s)), (c, 0.0, s), names, per_turn, way)


def nearest_circle(poses, per_turn, way):
    """The steady turn of one fixed camera that lies nearest to these cameras; stray ones count little."""
    names = sorted(poses, key=frame_number)
    u = measure({n: poses[n][0] for n in names})[3]
    e = min(range(3), key=lambda i: abs(u[i]))
    x = [(1.0 if i == e else 0.0) - u[e] * u[i] for i in range(3)]
    size = math.sqrt(sum(v * v for v in x))
    x = tuple(v / size for v in x)
    y = (u[1] * x[2] - u[2] * x[1], u[2] * x[0] - u[0] * x[2], u[0] * x[1] - u[1] * x[0])
    B = (x, y, tuple(u))
    angle = [way * 2 * math.pi * frame_number(n) / per_turn for n in names]
    at = [[sum(B[i][k] * poses[n][1][k] for k in range(3)) for i in range(3)] for n in names]
    # place = middle + arm turned by the angle: a straight-line fit in complex numbers
    P, E, w = [complex(p[0], p[1]) for p in at], [complex(math.cos(a), math.sin(a)) for a in angle], [1.0] * len(names)
    for _ in range(12):
        W = sum(w)
        pm, em = sum(a * b for a, b in zip(w, P)) / W, sum(a * b for a, b in zip(w, E)) / W
        arm = sum(k * (p - pm) * (q - em).conjugate() for k, p, q in zip(w, P, E)) / sum(k * abs(q - em) ** 2 for k, q in zip(w, E))
        mid = pm - arm * em
        w = [1 / max(abs(p - mid - arm * q), 1e-3 * abs(arm), 1e-9) for p, q in zip(P, E)]
    high = sorted(p[2] for p in at)[len(at) // 2]
    Q = [quaternion(times(times(poses[n][0], tuple(zip(*B))), turned_by(a))) for n, a in zip(names, angle)]
    mean = max(Q, key=lambda q: sum(abs(sum(a * b for a, b in zip(q, o))) for o in Q))   # the one most like all others
    for _ in range(8):
        S = [0.0] * 4
        for q in Q:
            dot = sum(a * b for a, b in zip(q, mean))
            k = (1 if dot >= 0 else -1) / max(math.sqrt(max(0.0, 1 - dot * dot)), 1e-3)
            S = [a + k * b for a, b in zip(S, q)]
        size = math.sqrt(sum(v * v for v in S))
        mean = [v / size for v in S]
    size = abs(arm) or 1.0
    return round_axis(rotation(mean), (arm.real / size, arm.imag / size, high / size), names, per_turn, way)


def write_model(folder, cams, ims, poses):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "cameras.txt"), "w", encoding="utf-8", newline="\n") as f:
        for i, (m, w, h, p) in cams.items():
            f.write("%d %s %d %d %s\n" % (i, MODELS[m], w, h, " ".join("%.10g" % v for v in p)))
    with open(os.path.join(folder, "images.txt"), "w", encoding="utf-8", newline="\n") as f:
        for i, name, cam in ims:   # the ids of the database: they do not follow the names
            R, C = poses[name]
            t = tuple(-sum(r[k] * C[k] for k in range(3)) for r in R)
            f.write("%d %s %d %s\n\n" % (i, " ".join("%.10g" % v for v in quaternion(R) + t), cam, name))
    open(os.path.join(folder, "points3D.txt"), "w").close()


def count_points(folder):
    """(points, observations, worth) of a COLMAP points3D.bin. An observation is worth 1 at no reprojection error and 0 at
    4 px, COLMAP's own limit: the bare count is flat near the right angles."""
    with open(os.path.join(folder, "points3D.bin"), "rb") as f:
        d = f.read()
    n, = struct.unpack_from("<Q", d, 0)
    at, obs, worth = 8, 0, 0.0
    for _ in range(n):
        err, k = struct.unpack_from("<dQ", d, at + 35)
        obs += k
        worth += k * max(0.0, 1 - max(err, 0.0) / 4)
        at += 51 + 8 * k
    return n, obs, worth


def read_model(folder):
    """({camera id: (model, width, height, parameters)}, {picture name: (world-to-camera rotation, place)}) of a COLMAP model."""
    with open(os.path.join(folder, "images.bin"), "rb") as f:
        d = f.read()
    n, = struct.unpack_from("<Q", d, 0)
    at, out = 8, {}
    for _ in range(n):
        v = struct.unpack_from("<7d", d, at + 4)
        end = d.index(b"\0", at + 64)
        R = rotation(v[:4])
        out[d[at + 64:end].decode("utf-8")] = R, tuple(-sum(R[k][i] * v[4 + k] for k in range(3)) for i in range(3))
        k, = struct.unpack_from("<Q", d, end + 1)
        at = end + 9 + 24 * k
    with open(os.path.join(folder, "cameras.bin"), "rb") as f:
        d = f.read()
    n, = struct.unpack_from("<Q", d, 0)
    at, cams = 8, {}
    for _ in range(n):
        i, m, w, h = struct.unpack_from("<IiQQ", d, at)
        cams[i] = m, w, h, struct.unpack_from("<%dd" % PARAMS[m], d, at + 24)
        at += 24 + 8 * PARAMS[m]
    return cams, out


def measure(poses):
    """What the cameras did, from their rotations in the order of the frame numbers: degrees turned up to each picture,
    counter-clockwise seen from above; degrees the camera looks down; frames in a turn at the middle one of all speeds; the axis, upwards."""
    names = sorted(poses, key=frame_number)
    turned, axis, steps = [0.0], [0.0, 0.0, 0.0], []
    for a, b in zip(names, names[1:]):
        A, B = poses[a], poses[b]
        M = [[sum(B[k][i] * A[k][j] for k in range(3)) for j in range(3)] for i in range(3)]   # from camera a to b, in the world
        v = (M[2][1] - M[1][2], M[0][2] - M[2][0], M[1][0] - M[0][1])                           # axis, 2 sin(angle) long
        up = -sum(v[i] * A[1][i] for i in range(3))                                              # is it the camera's up or down?
        sin = math.sqrt(sum(c * c for c in v)) / 2
        ang = math.degrees(math.atan2(sin, (M[0][0] + M[1][1] + M[2][2] - 1) / 2)) * (1 if up >= 0 else -1)
        steps.append(ang)
        turned.append(turned[-1] + ang)
        axis = [p + (c if up >= 0 else -c) for p, c in zip(axis, v)]
    size = math.sqrt(sum(c * c for c in axis)) or 1.0
    down = [math.degrees(math.asin(max(-1.0, min(1.0, -sum(p * c for p, c in zip(axis, poses[n][2])) / size)))) for n in names]
    speeds = sorted(s / (frame_number(b) - frame_number(a)) for s, a, b in zip(steps, names, names[1:]))
    middle = speeds[len(speeds) // 2]
    return turned, sum(down) / len(down), 360 / abs(middle) if middle else math.inf, [c / size for c in axis]


def apart(one, other):
    """Mean angle in degrees between two sets of world-to-camera rotations, whatever world each is in."""
    q = [quaternion(times(tuple(zip(*one[n])), other[n])) for n in one]
    q = [v if sum(x * y for x, y in zip(v, q[0])) > 0 else [-x for x in v] for v in q]
    mid = [sum(v) for v in zip(*q)]
    size = math.sqrt(sum(v * v for v in mid))
    return sum(2 * math.degrees(math.acos(min(1, abs(sum(x * y for x, y in zip(v, mid))) / size))) for v in q) / len(q)


def cmd_turntable(a):
    exe = a.colmap or shutil.which("colmap")
    if not exe or not (os.path.isfile(exe) or shutil.which(exe)):
        raise Fail("colmap not found: put it on PATH or give --colmap PATH")
    cams, ims = read_db(a.database)
    for i, (m, w, h, p) in cams.items():
        if m >= len(MODELS):
            raise Fail("camera model %d is not known here; extract with --ImageReader.camera_model SIMPLE_RADIAL" % m)
        if a.focal:
            f = 2 if MODELS[m] in TWO_FOCAL else 1
            cams[i] = (m, w, h, (a.focal,) * f + tuple(p[f:]))
    if len({frame_number(n) for _, n, _ in ims}) < len(ims):
        raise Fail("two pictures have the same frame number in their names")
    if len(ims) < 3:
        raise Fail("three pictures are the least")
    gone = [n for _, n, _ in ims if not os.path.isfile(os.path.join(a.images, n))]
    if gone:
        raise Fail("%d of %d pictures of the database are not in %s, %s for one" % (len(gone), len(ims), a.images, gone[0]))
    env = dict(os.environ)
    plugins = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(shutil.which(exe) or exe))), "plugins")
    if os.name == "nt" and os.path.isdir(plugins):
        env.setdefault("QT_PLUGIN_PATH", plugins)   # as COLMAP.bat does; without it colmap.exe can wait behind a dialog
    two = any(MODELS[m] in TWO_FOCAL for m, _, _, _ in cams.values())
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="scanprep", dir=out)

    def colmap(cmd, *args):
        r = subprocess.run([exe, cmd] + list(args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=env)
        return r.returncode, r.stdout.decode("utf-8", "replace").strip()[-400:]

    copies = queue.Queue()   # colmap opens the database for writing: one copy per worker
    workers = max(1, min(4, (os.cpu_count() or 2) // 2, 1 + (4 << 30) // (os.path.getsize(a.database) + 1)))
    failed = []

    def triangulate(start, src):
        dst = tempfile.mkdtemp(prefix="t", dir=start["dir"])
        db = copies.get()
        try:
            code, text = colmap("point_triangulator", "--database_path", db, "--image_path", a.images, "--input_path", src, "--output_path", dst)
        finally:
            copies.put(db)
        if code or not os.path.isfile(os.path.join(dst, "points3D.bin")):
            failed.append(text)
            return None, (0, 0, 0.0)
        return dst, count_points(dst)

    def one_round(start, steady=True):
        """Adjust the cameras to the points, put them back onto one steady turn, and make the points anew. True while it gains."""
        adj = os.path.join(start["dir"], "b%d" % len(start["log"]))
        os.makedirs(adj)
        code, _ = colmap("bundle_adjuster", "--input_path", start["model"], "--output_path", adj, "--BundleAdjustment.refine_extra_params", "0",
                         "--BundleAdjustment.refine_focal_length", "1" if steady or not two else "0")   # a wrong start bends the lens
        got, model = (0, 0, 0.0), None
        if not code and steady:
            new, poses = read_model(adj)
            # height and focal length along the picture's y trade against each other on a circle: one focal length for both
            new = {i: (m, w, h, (math.sqrt(p[0] * p[1]),) * 2 + p[2:]) if MODELS[m] in TWO_FOCAL and p[0] * p[1] > 0 else (m, w, h, p) for i, (m, w, h, p) in new.items()}
            real = measure({n: p[0] for n, p in poses.items()})[2]
            for per in [start["turn"]] + ([real] if 0.005 < abs(real / start["turn"] - 1) < 9 else []):
                src = os.path.join(start["dir"], "c")
                write_model(src, new, ims, nearest_circle(poses, per, start["way"]))
                m, g = triangulate(start, src)
                if g[2] > got[2] * (1.05 if model else 1):   # few points bend the turn a little to please themselves
                    if model:
                        shutil.rmtree(model, ignore_errors=True)
                    got, model, turn = g, m, per
                elif m:
                    shutil.rmtree(m, ignore_errors=True)
        elif not code:
            model, got = triangulate(start, adj)
        shutil.rmtree(adj, ignore_errors=True)
        was = start["log"][-1][2]
        if got[2] <= was:   # keep what there was
            if model:
                shutil.rmtree(model, ignore_errors=True)
            return False
        shutil.rmtree(start["model"], ignore_errors=True)
        if steady:
            start["turn"] = turn
        start["model"] = model
        start["log"].append(got)
        return got[2] > was * 1.002

    def begin(k):
        way, el = starts[k]
        s = {"way": way, "turn": a.turn, "dir": os.path.join(tmp, "s%d" % k), "log": [], "model": None, "going": True}
        write_model(os.path.join(s["dir"], "in"), cams, ims, first_circle(names, a.turn, way, el))
        s["model"], got = triangulate(s, os.path.join(s["dir"], "in"))
        s["log"].append(got)
        return go_on(s, 3)

    def go_on(s, rounds, **kw):
        while rounds and s["model"] and s["going"]:
            s["going"], rounds = one_round(s, **kw), rounds - 1
        return s

    def freed(s):
        """A copy of this start with every camera fitted by itself."""
        c = dict(s, dir=tempfile.mkdtemp(prefix="f", dir=tmp), log=s["log"][-1:], going=True)
        c["model"] = shutil.copytree(s["model"], os.path.join(c["dir"], "m"))
        return go_on(c, 12, steady=False)

    worth = lambda s: s["log"][-1][2]
    names = sorted((n for _, n, _ in ims), key=frame_number)
    try:
        for i in range(workers):
            db = os.path.join(tmp, "db%d.db" % i)
            old_db, new_db = sqlite3.connect(a.database), sqlite3.connect(db)
            with new_db:
                old_db.backup(new_db)   # a plain copy would miss what still sits in the -wal file
            old_db.close()
            new_db.close()
            copies.put(db)
        ways = {"both": (1, -1), "ccw": (1,), "cw": (-1,)}[a.direction]
        starts = [(w, e) for w in ways for e in ([a.elevation] if a.elevation is not None else [-10, 5, 20, 35, 50, 70])]
        with ThreadPoolExecutor(workers) as pool:
            runs = list(pool.map(begin, range(len(starts))))
            if len(failed) >= len(starts):
                raise Fail("colmap point_triangulator: " + failed[0])
            # the best three of each direction go on until they gain no more
            keep = [s for w in ways for s in sorted((s for s in runs if s["way"] == w), key=worth, reverse=True)[:3] if s["model"]]
            keep = list(pool.map(lambda s: go_on(s, 25), keep))
        if not keep or not max(map(worth, keep)):
            raise Fail("nothing fits these matches")
        best = max(keep, key=worth)
        # two directions that are close: a table that did not turn steadily fits neither well, so compare them with free cameras
        other, close = max((s for s in keep if s["way"] != best["way"]), key=worth, default=None), None
        if other and worth(other) > 0.8 * worth(best):
            close = worth(freed(other)) / worth(freed(best))
            if close > 1.05:
                best, other, close = other, best, 1 / close
        steady = os.path.join(tmp, "steady")
        for _ in range(4):
            look = measure({n: p[0] for n, p in read_model(best["model"])[1].items()})
            circle = worth(best)
            shutil.rmtree(steady, ignore_errors=True)
            shutil.copytree(best["model"], steady)
            best["going"] = True
            go_on(best, 12, steady=False)
            gain = worth(best) / circle
            # free cameras tell the turn better; does a steady one of that length fit better than the one before?
            poses = read_model(best["model"])[1]
            real = measure({n: p[0] for n, p in poses.items()})[2]
            if gain < 1.005 or not 0.005 < abs(real / best["turn"] - 1) < 9:
                break
            s = {"way": best["way"], "turn": real, "dir": os.path.join(tmp, "r%d" % len(keep)), "log": [], "model": None, "going": True}
            write_model(os.path.join(s["dir"], "in"), read_model(best["model"])[0], ims, nearest_circle(poses, real, best["way"]))
            s["model"], got = triangulate(s, os.path.join(s["dir"], "in"))
            s["log"].append(got)
            go_on(s, 25)
            if worth(s) < 1.02 * circle:
                break
            keep[keep.index(best)] = s
            best = s
        n, obs, value = count_points(steady)
        # free cameras always fit a little better, the more so the fewer points there are: six numbers for each picture. More
        # than that means that the table did not turn steadily
        unsteady = gain - 1 > max(0.02, 3.0 * len(ims) / max(1, obs))
        loose = unsteady and obs >= FREE * len(ims)   # with fewer, free cameras follow the noise: keep the steady turn
        model = best["model"] if loose else steady
        # the steady cameras and the free ones fit about equally well: as far as they lie apart, so far the matches leave it open
        open_by = apart(*({n: p[0] for n, p in read_model(m)[1].items()} for m in (steady, best["model"])))
        # another end that is not this one: it turns the other way, looks down from another height, or turns at another speed
        rival = 0.0
        for s in keep:
            t, d, z, _ = measure({n: p[0] for n, p in read_model(s["model"])[1].items()})
            if s is not best and (t[-1] * look[0][-1] < 0 or abs(d - look[1]) > 3 or abs(z / look[2] - 1) > 0.05):
                rival = max(rival, close if s is other and close else worth(s) / (worth(best) if loose else circle))
        n, obs, value = count_points(model)
        for f in os.listdir(model):
            os.replace(os.path.join(model, f), os.path.join(out, f))
        cams, places = read_model(out)
        poses = {n: p[0] for n, p in places.items()}
        turned, down, real, _ = measure(poses)
        focal = cams[ims[0][2]][3][0]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if not os.listdir(out):
            os.rmdir(out)
    ideal = [360 / real * (frame_number(k) - frame_number(names[0])) * (1 if turned[-1] > 0 else -1) for k in names]
    gap = sorted(t - i for t, i in zip(turned, ideal))
    off, per, err = (gap[-1] - gap[0]) / 2, obs / n, 4 * (1 - value / obs)
    res = {"ok": True, "out": a.out, "pictures": len(ims), "points": n, "observations": obs, "pictures_per_point": round(per, 2),
           "error_px": round(err, 2), "looks_down_deg": round(down, 1), "direction": "ccw" if turned[-1] > 0 else "cw", "focal_px": round(focal),
           "turn_measured": round(real, 1), "steady": not loose, "runner_up": round(rival, 2)}
    if loose:
        res["uneven_deg"] = round(off, 1)
    else:
        res["open_by_deg"] = round(open_by, 2)
    if obs < SETTLED * len(ims) or unsteady and not loose:
        res["ok"] = False
        res["error"] = "too few matches (%d in a picture) to tell right cameras from wrong ones%s: the model may be wrong. Use more texture, more light, sharper or more pictures" % (
            obs / len(ims), " or an uneven table from a steady one" if unsteady else "")
    elif not loose and open_by > OPEN:
        res["ok"] = False
        res["error"] = "the matches settle the cameras only to about %.0f degrees: the table may have turned a little unevenly, or frames are missing. More texture, less blur or more pictures would tell" % max(2, open_by)
    elif per < 3 or err > 1.2 or rival > 0.93 or n < 50:
        res["ok"] = False
        res["error"] = "the matches do not settle where the cameras stood: the model may be wrong. Usual reasons: an object that looks the same from several sides (put marks on the table), too little texture, or no --TwoViewGeometry.filter_stationary_matches 1"
    elif loose and off > 20:
        res["ok"] = False
        res["error"] = "the cameras do not go round evenly at --turn %g: if the table was steady, try --turn %d" % (a.turn, round(real))
    elif loose:
        res["note"] = "the table did not turn steadily, or frames are missing: every camera was fitted by itself, up to %.0f degrees from a steady turn" % off
    elif abs(real / a.turn - 1) > 0.005:
        res["note"] = "the matches say %.1f frames in a turn, not %g; the model uses that" % (real, a.turn)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("frames", help="the sharpest frame of every window")
    p.add_argument("video")
    p.add_argument("--out", required=True, help="folder for the pictures")
    p.add_argument("--window", type=int, help="frames per window (default 12)")
    p.add_argument("--count", type=int, help="or: this many pictures")
    p.add_argument("--start", type=float, help="seconds")
    p.add_argument("--end", type=float, help="seconds")
    p.add_argument("--force", action="store_true", help="replace the frames of an earlier run")
    p.set_defaults(fn=cmd_frames)
    p = sub.add_parser("turn", help="frames in one full turn, from a video of a little more than one")
    p.add_argument("video")
    p.set_defaults(fn=cmd_turn)
    p = sub.add_parser("turntable", help="the cameras round a turntable, from the matches")
    p.add_argument("database")
    p.add_argument("--images", required=True)
    p.add_argument("--turn", type=float, required=True, help="frames in one full turn")
    p.add_argument("--out", required=True, help="folder for the COLMAP model")
    p.add_argument("--elevation", type=float, help="start from this height angle only (default: from six)")
    p.add_argument("--direction", choices=["both", "cw", "ccw"], default="both", help="way the camera goes round the object, seen from above")
    p.add_argument("--focal", type=float, help="focal length in pixels to start from, if known")
    p.add_argument("--colmap", help="path of the colmap program")
    p.set_defaults(fn=cmd_turntable)
    a = ap.parse_args(argv)
    if a.cmd == "frames":
        if a.window is not None and a.count is not None:
            ap.error("--window or --count, not both")
        if a.window is None and a.count is None:
            a.window = 12
        if (a.count if a.window is None else a.window) < 1:
            ap.error("--window and --count start at 1")
    if a.cmd == "turntable" and not a.turn > 0:
        ap.error("--turn must be above 0")
    try:
        if a.cmd != "turntable" and not os.path.isfile(a.video):
            raise Fail("no file " + a.video)
        res = a.fn(a)
    except (Fail, OSError) as e:
        res = {"ok": False, "error": str(e)}
    print(json.dumps(res, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
