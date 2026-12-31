"""From a video of an object to pictures COLMAP can place: the sharp frames, the length of a turn, a turntable's cameras.
harvestwright: barradeau-small-scan https://barradeau.com/blog/?p=1405 tier - 2026-12-31 (method from the article, written fresh)

python scanprep.py frames scan.mp4 --out images [--window 12 | --count 60] [--start S] [--end S]
python scanprep.py turn scan.mp4                           frames in one full turn; film a little more than one
python scanprep.py turntable database.db --images images --turn 480 --out model [--colmap PATH]

frames     cuts the video into windows and keeps the sharpest frame of each, as f<number>.png (the number is the frame's place
           in the video). Sharpness is ffmpeg's `blurdetect`, the width of edges. The usual measure, the variance of the
           Laplacian, reads noise and compression as detail.
turntable  when `colmap mapper` places only some of the pictures: a turntable's cameras stand on a circle, so only
           the height angle, the direction, the aim and the focal length are unknown. Every guess is triangulated with the matches in the database; the guess
           with the most observations that fit well wins. Run feature_extractor and exhaustive_matcher first, the matcher with
           `--TwoViewGeometry.filter_stationary_matches 1`, or a sharp background wins the matching. `--turn` is the number
           of frames in one full turn, which must be steady; 2 % wrong turns the cameras by 2 to 3 degrees. Picture
           names must hold the frame's number, as `frames` writes them.

Standard library; ffmpeg 5.1 or newer for the first two, COLMAP for turntable. Prints one JSON object; exit 1 when it failed.
Tests: tests/test_scanprep.py. Numbers behind the choices: references/photogrammetry.md.
"""
import argparse
import glob
import json
import math
import os
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile

MODELS = ["SIMPLE_PINHOLE", "PINHOLE", "SIMPLE_RADIAL", "RADIAL", "OPENCV", "OPENCV_FISHEYE", "FULL_OPENCV", "FOV",
          "SIMPLE_RADIAL_FISHEYE", "RADIAL_FISHEYE", "THIN_PRISM_FISHEYE"]
TWO_FOCAL = {"PINHOLE", "OPENCV", "OPENCV_FISHEYE", "FULL_OPENCV", "FOV", "THIN_PRISM_FISHEYE"}


class Fail(Exception):
    pass


def ffmpeg(args, text=False):
    exe = shutil.which("ffmpeg")
    if not exe:
        raise Fail("ffmpeg not found")
    kw = dict(text=True, encoding="utf-8", errors="replace") if text else {}
    r = subprocess.run([exe, "-hide_banner", "-nostdin", "-v", "error"] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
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


def pick(scores, window):
    """Index of the best of each window; a rest shorter than half a window is left out."""
    res = []
    for i in range(0, len(scores), window):
        w = scores[i:i + window]
        if res and len(w) * 2 < window:
            break
        res.append(i + max(range(len(w)), key=lambda k: (w[k], -abs(k - (len(w) - 1) / 2))))
    return res


def cmd_frames(a):
    vals = sharpness(a.video)
    t0 = vals[0][1]
    ids = [i for i, (_, t) in enumerate(vals) if (a.start is None or t - t0 >= a.start) and (a.end is None or t - t0 <= a.end)]
    if not ids:
        raise Fail("no frames between --start and --end; the video is %.1f s long" % (vals[-1][1] - t0))
    first, sc = ids[0], [vals[i][0] for i in ids]
    window = a.window or max(1, len(ids) // a.count)
    got = pick(sc, window)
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
            ffmpeg(["-i", a.video, "-map", "0:v:0", "-vf", "select='%s'" % "+".join("eq(n,%d)" % (i + first) for i in lot),
                    "-fps_mode", "passthrough", "-start_number", str(k), os.path.join(tmp, "%06d.png")])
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
    res = {"ok": True, "frames": len(ids), "window": window, "kept": len(got), "out": a.out,
           "edge_width_px": {"kept": round(mid, 2), "all": round(alls[len(alls) // 2], 2), "worst_kept": round(max(blur), 2)}}
    if soft:
        res["soft"] = soft
        res["note"] = "the frames in `soft` are the best of their window and still blurred: film those places again, or delete them if the neighbours overlap"
    if blind:
        res["empty_windows"] = [i + first for i in blind]
    return res


# -- turn

def full_turn(frames, least=20):
    """(frames in one turn, difference there / usual difference): the shift at which the video looks most like itself."""
    n, size = len(frames), len(frames[0])
    diff = {}
    for T in range(least, n - 2):
        over = n - T
        at = sorted({over * k // 12 for k in range(12)})
        diff[T] = sum(sum(map(abs, map(int.__sub__, frames[i], frames[i + T]))) for i in at) / (len(at) * size)
    if not diff:
        raise Fail("too short to hold a turn: %d frames" % n)
    usual, low = sorted(diff.values())[len(diff) // 2], min(diff.values())
    # several turns repeat at every multiple: take the first dip nearly as deep as the deepest
    lim = low + 0.15 * (usual - low)
    T = next(t for t in sorted(diff) if diff[t] <= lim)
    while T + 1 in diff and diff[T + 1] <= diff[T]:
        T += 1
    return T, (diff[T] / usual if usual else 1.0), T == max(diff)


def cmd_turn(a):
    w, h = 64, 48
    raw = ffmpeg(["-i", a.video, "-map", "0:v:0", "-vf", "scale=%d:%d:flags=area,format=gray" % (w, h), "-fps_mode", "passthrough",
                  "-f", "rawvideo", "-pix_fmt", "gray", "-"])
    T, ratio, edge = full_turn([raw[i:i + w * h] for i in range(0, len(raw), w * h)])
    if ratio > 0.5 or edge:
        raise Fail("the video never comes back to an earlier view: it holds less than one full turn, or the light or camera moved")
    return {"ok": True, "turn": T, "frames": len(raw) // (w * h), "difference_there": round(ratio, 3), "use": "scanprep.py turntable ... --turn %d" % T}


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
        raise Fail("the database holds no matches: run colmap exhaustive_matcher first")
    return cams, ims


def frame_number(name):
    m = re.findall(r"\d+", os.path.splitext(os.path.basename(name))[0])
    if not m:
        raise Fail("no frame number in the picture name " + name)
    return int(m[-1])


def pose(turn, elevation, aim=0.0, roll=0.0):
    """World to camera (quaternion w x y z, translation) for a camera at distance 1 from the axis' middle; radians."""
    ce, se, ct, st = math.cos(elevation), math.sin(elevation), math.cos(turn), math.sin(turn)
    C = (ce * ct, ce * st, se)
    z = (-C[0], -C[1], -C[2])                      # forward, to the middle
    x = (-st, ct, 0.0)
    y = (z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0])
    ca, sa, cr, sr = math.cos(aim), math.sin(aim), math.cos(roll), math.sin(roll)
    # aim turns the camera about the upright axis, as a stand does, so that a level camera has no roll
    x, y, z = ((ca * v[0] - sa * v[1], sa * v[0] + ca * v[1], v[2]) for v in (x, y, z))
    x, y = tuple(cr * p + sr * q for p, q in zip(x, y)), tuple(-sr * p + cr * q for p, q in zip(x, y))
    R = (x, y, z)
    t = tuple(-sum(r[k] * C[k] for k in range(3)) for r in R)
    q = [1 + R[0][0] + R[1][1] + R[2][2], 1 + R[0][0] - R[1][1] - R[2][2], 1 - R[0][0] + R[1][1] - R[2][2], 1 - R[0][0] - R[1][1] + R[2][2]]
    k = max(range(4), key=lambda i: q[i])
    s = 2 * math.sqrt(q[k])
    a, b, c = R[2][1] - R[1][2], R[0][2] - R[2][0], R[1][0] - R[0][1]
    d, e, f = R[0][1] + R[1][0], R[0][2] + R[2][0], R[1][2] + R[2][1]
    Q = [(s / 4, a / s, b / s, c / s), (a / s, s / 4, d / s, e / s), (b / s, d / s, s / 4, f / s), (c / s, e / s, f / s, s / 4)][k]
    return Q, t


def write_model(folder, cams, ims, per_turn, way, elevation, aim, roll):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "cameras.txt"), "w", encoding="utf-8", newline="\n") as f:
        for i, (m, w, h, p) in cams.items():
            f.write("%d %s %d %d %s\n" % (i, MODELS[m], w, h, " ".join("%.10g" % v for v in p)))
    with open(os.path.join(folder, "images.txt"), "w", encoding="utf-8", newline="\n") as f:
        for i, name, cam in ims:   # the ids of the database: they do not follow the names
            q, t = pose(way * 2 * math.pi * frame_number(name) / per_turn, math.radians(elevation), math.radians(aim), math.radians(roll))
            f.write("%d %s %d %s\n\n" % (i, " ".join("%.10g" % v for v in q + t), cam, name))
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


def focals(model):
    return 2 if MODELS[model] in TWO_FOCAL else 1


def zoomed(cams, by):
    """The cameras with every focal length times e^by."""
    return {i: (m, w, h, tuple(v * math.exp(by) for v in p[:focals(m)]) + tuple(p[focals(m):])) for i, (m, w, h, p) in cams.items()}


def cmd_turntable(a):
    exe = a.colmap or shutil.which("colmap")
    if not exe or not (os.path.isfile(exe) or shutil.which(exe)):
        raise Fail("colmap not found: put it on PATH or give --colmap PATH")
    cams, ims = read_db(a.database)
    for i, (m, w, h, p) in cams.items():
        if m >= len(MODELS):
            raise Fail("camera model %d is not known here; extract with --ImageReader.camera_model SIMPLE_RADIAL" % m)
        if a.focal:
            cams[i] = (m, w, h, (a.focal,) * focals(m) + tuple(p[focals(m):]))
    if len({frame_number(n) % a.turn for _, n, _ in ims}) < len(ims):
        raise Fail("two pictures stand at the same place of the turn: is --turn %g right, and does each name hold its own frame number?" % a.turn)
    tmp = tempfile.mkdtemp(prefix="scanprep")
    tried = {}

    def worth(key):   # a camera on a stand is nearly level: roll must earn its place
        return tried[key][2] * (1 - 0.01 * abs(key[3]))

    def score(way, el, aim=0.0, roll=0.0, zoom=0.0, out=None):
        key = (way, round(el, 3), round(aim, 3), round(roll, 3), round(zoom, 4))
        if key in tried and not out:
            return worth(key)
        src, dst = os.path.join(tmp, "in"), out or os.path.join(tmp, "out")
        shutil.rmtree(os.path.join(tmp, "out"), ignore_errors=True)
        os.makedirs(dst, exist_ok=True)
        write_model(src, zoomed(cams, zoom), ims, a.turn, way, el, aim, roll)
        r = subprocess.run([exe, "point_triangulator", "--database_path", a.database, "--image_path", a.images, "--input_path", src, "--output_path", dst],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        if r.returncode or not os.path.isfile(os.path.join(dst, "points3D.bin")):
            raise Fail("colmap point_triangulator: " + r.stdout.decode("utf-8", "replace").strip()[-400:])
        tried[key] = count_points(dst)
        return worth(key)

    try:
        ways = {"both": (1, -1), "ccw": (1,), "cw": (-1,)}[a.direction]
        grid = [a.elevation] if a.elevation is not None else [5, 15, 25, 35, 45, 55, 65, 75]
        first = {(w, e): score(w, e) for w in ways for e in grid}
        way, el = max(first, key=first.get)
        other = max([tried[w, round(e, 3), 0.0, 0.0, 0.0][1] for w, e in first if w != way] or [0])
        at, best = [el, 0.0, 0.0, 0.0], first[way, el]
        # elevation and aim first; roll and aim pull the same way, so roll only joins for the last degrees
        lens = 0.0 if a.focal else 0.2
        for step in ([5.0 if a.elevation is None else 2.0, 4.0, 0.0, 0.0], [1.0, 1.0, 1.0, lens]):
            while max(step[:3]) >= 0.25:
                before = best
                for k in range(4):
                    for s in (step[k], -step[k]) if step[k] else ():
                        p = list(at)
                        p[k] += s
                        if not -89 < p[0] < 89 or abs(p[3]) > 1:
                            continue
                        v = score(way, *p)
                        if v > best:
                            best, at = v, p
                            break
                if best <= before * 1.002:
                    step = [s / 2 for s in step]
        os.makedirs(a.out, exist_ok=True)
        score(way, *at, out=a.out)
        n, obs, _ = tried[way, round(at[0], 3), round(at[1], 3), round(at[2], 3), round(at[3], 4)]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    res = {"ok": True, "out": a.out, "pictures": len(ims), "points": n, "observations": obs, "pictures_per_point": round(obs / n, 2) if n else 0,
           "elevation_deg": round(at[0], 2), "aim_deg": round(at[1], 2), "roll_deg": round(at[2], 2), "focal_px": round(zoomed(cams, at[3])[ims[0][2]][3][0]), "direction": "ccw" if way > 0 else "cw",
           "other_direction_observations": other if len(ways) > 1 else None, "tried": len(tried)}
    per = obs / n if n else 0
    if per < 3.6 or obs < 1.25 * other:
        res["ok"] = False
        res["error"] = "no circle fits the matches clearly: check --turn (frames in one full turn, steady speed) and that the matcher ran with --TwoViewGeometry.filter_stationary_matches 1"
    elif obs < 1.5 * other:
        res["note"] = "the other direction fits nearly as well, as it does for a low camera: look at the points before you go on, or give --direction"
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("frames", help="the sharpest frame of every window")
    p.add_argument("video")
    p.add_argument("--out", required=True, help="folder for the pictures")
    p.add_argument("--window", type=int, help="frames per window (default 12)")
    p.add_argument("--count", type=int, help="or: about this many pictures")
    p.add_argument("--start", type=float, help="seconds")
    p.add_argument("--end", type=float, help="seconds")
    p.add_argument("--force", action="store_true", help="replace the frames of an earlier run")
    p.set_defaults(fn=cmd_frames)
    p = sub.add_parser("turn", help="frames in one full turn, from a video of a little more than one")
    p.add_argument("video")
    p.set_defaults(fn=cmd_turn)
    p = sub.add_parser("turntable", help="cameras on a circle, found from the matches")
    p.add_argument("database")
    p.add_argument("--images", required=True)
    p.add_argument("--turn", type=float, required=True, help="frames in one full turn")
    p.add_argument("--out", required=True, help="folder for the COLMAP model")
    p.add_argument("--elevation", type=float, help="height angle of the camera in degrees, if known (default: searched)")
    p.add_argument("--direction", choices=["both", "cw", "ccw"], default="both", help="way the camera goes round the object, seen from above")
    p.add_argument("--focal", type=float, help="focal length in pixels, if known")
    p.add_argument("--colmap", help="path of the colmap program")
    p.set_defaults(fn=cmd_turntable)
    a = ap.parse_args(argv)
    if a.cmd == "frames":
        if a.window and a.count:
            ap.error("--window or --count, not both")
        if not a.window and not a.count:
            a.window = 12
        if (a.window or a.count) < 1:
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
