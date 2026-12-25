"""Render a long Blender animation so that it can be killed at any moment and picked up again.
harvestwright: sqv-render-lots https://github.com/Zambrini/squirrel-view-opus-5-6 tier A 2026-12-25 (method from notes, written fresh)

python render_lots.py scene.blend --out DIR [--start N --end N] [--step 4] [--lot 50] [--samples 32 --samples 1-48:64]
  [--keep | --redo] [--max-black 0.02] [--retries 2] [--frame-timeout SECONDS] [--name f####] [--setup hook.py] [--blender PATH]
Bake simulations first: frames are rendered out of order and in several processes. Finished frames are skipped, and a
frame gets its final name only when it is complete. Every 4th frame comes first, then the ones between:
`ffmpeg -f concat -i DIR/preview.ffconcat out.mp4` plays what is there at full length (PNG or JPEG frames). A new Blender
process starts after --lot frames, so memory a long run has gathered is given back. A frame whose share of pure black
jumps by more than --max-black over its neighbours is rendered again in a new process, and kept when it comes out the
same: a fade is black on purpose. Run the same command again to go on.
render_lots.json in DIR records what made each frame: the .blend, the --setup script, engine, resolution, format and
samples (not linked files or textures). When frames in the range were made otherwise, or nothing says how, the run stops
and changes nothing; --keep keeps them, --redo renders them again. One run per folder at a time.
Progress goes to stderr, one JSON line to stdout. Exit 0 all done, 1 some frames failed or the run stopped. File Output
nodes write under their own names and are not covered; the output is the scene's own still format.
"""
import argparse
import errno
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
import zlib

MORE = 10          # a lot's exit code for "start me again" (3 is a Python error, see --python-exit-code)
STATE, JOB, JOURNAL, LOCK = "render_lots.json", "render_lots.job.json", "render_lots.journal", "render_lots.lock"
MARK = "# render_lots.py wrote this list"     # second line of a preview that may be overwritten


class Stop(Exception):
    """A plain message for the user: the run ends, nothing was changed."""


def parse(argv):
    ap = argparse.ArgumentParser(prog="render_lots.py")
    ap.add_argument("blend")
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", type=int, help="default: the scene's")
    ap.add_argument("--end", type=int)
    ap.add_argument("--step", type=int, default=4, help="first pass renders every STEP-th frame; 1 = in order")
    ap.add_argument("--lot", type=int, default=50, help="frames per Blender process")
    ap.add_argument("--samples", action="append", default=[], metavar="N|A-B:N", help="for all frames, or for frames A to B; repeat; the last match counts")
    old = ap.add_mutually_exclusive_group()
    old.add_argument("--keep", action="store_true", help="keep frames that other settings or an unknown render made; a file that cannot be read is rendered again")
    old.add_argument("--redo", action="store_true", help="render those frames again and overwrite them")
    ap.add_argument("--max-black", type=float, default=0.02, help="allowed jump in the share of pure black pixels; 1 = no check")
    ap.add_argument("--retries", type=int, default=2, help="new tries for a frame that crashes, hangs or comes out black")
    ap.add_argument("--frame-timeout", type=float, default=0, help="limit for ONE frame in seconds, ten times that for opening the scene; a slower frame is stopped and fails, "
                    "since Blender says nothing while it renders. 0 (default) = no limit")
    ap.add_argument("--name", default="f####", help="file name, # = digits of the frame number")
    ap.add_argument("--setup", help="Python file run in every Blender process before the frames")
    ap.add_argument("--blender")
    a = ap.parse_args(argv)
    if a.step < 1 or a.lot < 1:
        ap.error("--step and --lot must be 1 or more")
    if a.retries < 0:
        ap.error("--retries must be 0 or more")
    if not (math.isfinite(a.max_black) and 0 <= a.max_black <= 1):
        ap.error("--max-black must be between 0 and 1")
    if not (math.isfinite(a.frame_timeout) and a.frame_timeout >= 0):
        ap.error("--frame-timeout must be 0 or more")
    if a.name.count("#") < 1 or not re.fullmatch(r"[^#/\\]*#+[^#/\\]*", a.name):
        ap.error("--name needs one run of # and no folder")
    if a.start is not None and a.end is not None and a.end < a.start:
        ap.error("--end is before --start")
    try:
        a.plan = [plan(s) for s in a.samples]
    except ValueError as e:
        ap.error("--samples: %s" % e)
    return a


def plan(text):
    m = re.fullmatch(r"(?:(-?\d+)-(-?\d+):)?(\d+)", text.strip())
    if not m or int(m.group(3)) < 1 or (m.group(1) and int(m.group(2)) < int(m.group(1))):
        raise ValueError("%r is not N or A-B:N" % text)
    return [int(m.group(1)) if m.group(1) else None, int(m.group(2)) if m.group(1) else None, int(m.group(3))]


def samples_for(frame, rules):
    n = None
    for lo, hi, v in rules:
        if lo is None or lo <= frame <= hi:
            n = v
    return n


def order(start, end, step):
    """Every step-th frame, then halve the gap until none is left: 1 5 9 ... 3 7 ... 2 4 6 8. Returns [(pass, frame)]."""
    seen, out, n = set(), [], 0
    while True:
        for f in range(start, end + 1, step):
            if f not in seen:
                seen.add(f)
                out.append((n, f))
        if step == 1:
            return out
        step, n = max(1, step // 2), n + 1


def frame_name(pattern, frame, ext):
    return re.sub(r"#+", lambda m: ("%0" + str(len(m.group())) + "d") % frame, pattern) + ext


def suspicious(share, frame, done, max_black):
    """Did the black share jump over that of the nearest accepted frames on both sides?"""
    near = [max((f for f in done if f < frame), default=None), min((f for f in done if f > frame), default=None)]
    return share > max_black + max([done[f] for f in near if f is not None], default=0.0)


def spans(frames):
    """[1, 2, 3, 7] -> "1-3, 7"."""
    out = []
    for f in sorted(frames):
        if out and f == out[-1][1] + 1:
            out[-1][1] = f
        else:
            out.append([f, f])
    text = ["%d" % a if a == b else "%d-%d" % (a, b) for a, b in out]
    return ", ".join(text[:8] + (["and more"] if len(text) > 8 else []))


# ---------------------------------------------------------------- the folder: what made which frame, and whose it is

def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def crc(path):
    with open(path, "rb") as f:
        return zlib.crc32(f.read())


def stamp(path):
    st = os.stat(path)
    return {"size": st.st_size, "mtime": st.st_mtime_ns}


def record(path, black, job, samples):
    return dict(stamp(path), crc=crc(path), black=black, made=[[job, samples]])


def differs(rec, path, job, samples):
    """Why a frame is not this job's work: None when it is. rec["made"] holds every job it was made or kept for."""
    if not rec:
        return "nothing says what made them"
    now = stamp(path)
    if now["size"] != rec["size"] or (now["mtime"] != rec["mtime"] and crc(path) != rec["crc"]):
        return "the files were changed after they were rendered"
    if [job, samples] in rec["made"]:
        return None
    was, spp = rec["made"][0]
    if not was:
        return "nothing says what made them"
    words = {"blend": "made from another version of the .blend", "setup": "made with another --setup script", "engine": "engine %s, now %s",
             "size": "resolution %s, now %s", "format": "format %s, now %s"}
    out = [w % (was.get(k), job[k]) if "%" in w else w for k, w in words.items() if was.get(k) != job[k]]
    return "; ".join(out + (["samples %s, now %s" % (spp, samples)] if spp != samples else []))


def load(path):
    """The state file: (state, None), or (an empty state, what is wrong with it)."""
    empty = {"tool": "render_lots", "frames": {}, "blend": {}}
    try:
        with open(path, encoding="utf-8") as f:
            s = json.load(f)
        jobs, fine = s.pop("jobs"), s["tool"] == "render_lots" and isinstance(s["blend"], dict)
        for r in s["frames"].values():
            if not (fine and all(isinstance(r[k], int) for k in ("size", "mtime", "crc")) and 0 <= r["black"] <= 1 and r["made"]):
                raise ValueError
            r["made"] = [[None if i is None else dict(jobs[i]), n] for i, n in r["made"]]
        return (s, None) if fine else (empty, "%s is damaged" % STATE)
    except FileNotFoundError:
        return empty, None
    except (ValueError, LookupError, TypeError, AttributeError):
        return empty, "%s is damaged" % STATE


def save(path, obj):
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


def store(path, state):
    """Jobs are written once and frames point at them, or 10,000 frames would repeat the same hashes."""
    jobs, frames = [], {}
    for n, r in state["frames"].items():
        for j, _ in r["made"]:
            if j is not None and j not in jobs:
                jobs.append(j)
        frames[n] = dict(r, made=[[None if j is None else jobs.index(j), s] for j, s in r["made"]])
    save(path, dict(state, jobs=jobs, frames=frames))


def recover(out, state):
    """Frames a killed run finished but had no time to record: a line is written before the frame gets its name."""
    p = os.path.join(out, JOURNAL)
    if not os.path.isfile(p):
        return
    with open(p, encoding="utf-8", errors="replace") as f:
        for ln in f:
            try:
                n, rec = json.loads(ln)
                if stamp(os.path.join(out, n)) == {k: rec[k] for k in ("size", "mtime")}:
                    state["frames"][n] = rec
            except (ValueError, TypeError, KeyError, OSError):           # cut off, or killed before the rename
                pass


def tidy(out):
    """Remove what killed processes left: only names no one but this script gives."""
    for n in os.listdir(out):
        if re.search(r"\.render_lots-\d+\.part\.\w+$", n) or n in (JOB, JOB + ".part", STATE + ".part"):
            try:
                os.remove(os.path.join(out, n))
            except OSError:                                              # still open in a dying process: the next run gets it
                pass


BYTE = 1 << 20                          # byte locked by the driver; the next one by its Blender


def grab(fd, at, free=False):
    """Lock one byte. The system lets go of it when the process dies, so nobody has to judge whether a pid is still the same."""
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, at, 0)
        msvcrt.locking(fd, msvcrt.LK_UNLCK if free else msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.lockf(fd, fcntl.LOCK_UN if free else fcntl.LOCK_EX | fcntl.LOCK_NB, 1, at)


def lock(out, wait=30):
    """Take the folder. Returns the open lock file, or None where the file system has no locks."""
    p, busy = os.path.join(out, LOCK), (errno.EACCES, errno.EAGAIN, errno.EDEADLK)
    while True:
        fd = os.open(p, os.O_RDWR | os.O_CREAT)
        try:
            grab(fd, BYTE)
        except OSError as e:
            pid = os.read(fd, 20).decode("ascii", "replace").strip() if not os.lseek(fd, 0, 0) else ""
            os.close(fd)
            if e.errno not in busy:
                return None
            raise Stop("another render_lots.py, process %s, is rendering into this folder: wait for it, or give this one another --out" % (pid or "?"))
        try:
            if os.name == "nt" or os.stat(p).st_ino == os.fstat(fd).st_ino:
                break
        except FileNotFoundError:                                        # its last owner removed it between open and lock
            pass
        os.close(fd)
    end = time.time() + wait
    while True:                                                          # a killed driver's Blender ends by itself, but not at once
        try:
            grab(fd, BYTE + 1)
            grab(fd, BYTE + 1, free=True)
            break
        except OSError:
            if time.time() > end:
                os.close(fd)
                raise Stop("the Blender of a killed run is still busy in this folder: try again when it is gone")
            time.sleep(0.1)
    os.lseek(fd, 0, 0)
    os.write(fd, b"%-20d" % os.getpid())
    return fd


def unlock(out, fd):
    if fd is None:
        return
    p = os.path.join(out, LOCK)
    if os.name != "nt":
        os.remove(p)
    os.close(fd)
    if os.name == "nt":
        try:
            os.remove(p)
        except OSError:                                                  # the next run has it already
            pass


# ---------------------------------------------------------------- inside Blender: one lot

def black_share(path):
    """Share of visible pixels that are exactly black. Reads the whole file, so a cut-off one raises."""
    import OpenImageIO as oiio
    f = oiio.ImageInput.open(path)
    if not f:
        raise ValueError(oiio.geterror())
    names = list(f.spec().channelnames)
    px = f.read_image(0, 0, 0, len(names), "float")
    err = f.geterror()
    f.close()
    if px is None or err:
        raise ValueError(err or "unreadable")
    base = [i for i, c in enumerate(names) if re.search(r"(^|Combined\.)[RGB]$", c)][:3] or [0]
    alpha = [i for i, c in enumerate(names) if re.search(r"(^|Combined\.)A$", c)]
    dark = (px[..., base] <= 0).all(-1)
    if alpha:
        seen = px[..., alpha[0]] > 0
        return float((dark & seen).sum() / max(1, seen.sum()))
    return float(dark.mean())


def say(**kw):
    print("[lot] " + json.dumps(kw), flush=True)


def knob(sc):
    """Where the engine keeps its render samples: (settings, attribute), or None."""
    e = sc.render.engine
    return (sc.cycles, "samples") if e == "CYCLES" else (sc.eevee, "taa_render_samples") if e.startswith("BLENDER_EEVEE") else None


def literal(r, path):
    """The path as Blender must be told it: 5.0 and later read {name} as a template and {{ as a brace."""
    if "{" in path or "}" in path:
        r.filepath = twice = path.replace("{", "{{").replace("}", "}}")
        if "{{" not in r.frame_path(frame=1).replace(path, ""):
            return twice
    return path


def lot(job):
    """Render one lot. Its driver holds the other end of stdin: when that closes, the driver is dead and so is this."""
    threading.Thread(target=lambda: (os.read(0, 1), os._exit(4)), daemon=True).start()       # not sys.stdin: its lock would break a normal exit
    try:
        fd = os.open(os.path.join(job["out"], LOCK), os.O_RDWR)
        grab(fd, BYTE + 1)
    except OSError:                                                      # no locks on this file system
        pass
    try:
        code = frames(job)
    except Stop as e:
        say(event="stop", error=str(e))
        code = MORE
    sys.stdout.flush()
    sys.exit(code)


def frames(job):
    import bpy
    sc = bpy.context.scene
    r, img = sc.render, sc.render.image_settings
    if img.file_format in ("FFMPEG", "AVI_JPEG", "AVI_RAW") or getattr(img, "media_type", "") == "VIDEO":
        raise Stop("the scene writes a video file: set a still format (PNG, OpenEXR) in the Output properties or in --setup, so that single frames survive a stop")
    if not sc.camera and not any(m.camera for m in sc.timeline_markers) and not (r.use_sequencer and len(getattr(sc.sequence_editor, "strips_all", ()))):
        raise Stop("the scene has no camera: set one as the active scene camera")
    ext = r.file_extension
    start = sc.frame_start if job["start"] is None else job["start"]
    end = sc.frame_end if job["end"] is None else job["end"]
    if end < start:
        raise Stop("no frames to render: --start %d --end %d, and the scene runs from %d to %d" % (start, end, sc.frame_start, sc.frame_end))
    at, warn = knob(sc), []
    own = getattr(*at) if at else None
    if job["plan"] and not at:
        warn.append("--samples does nothing with the engine %s" % r.engine)
    look = dict(job["look"], engine=r.engine, format=" ".join(str(getattr(img, k, "")) for k in ("file_format", "color_mode", "color_depth", "exr_codec", "quality")),
                size="%d x %d" % (r.resolution_x * r.resolution_percentage // 100, r.resolution_y * r.resolution_percentage // 100))
    look = json.loads(json.dumps(look))
    spp = {f: (samples_for(f, job["plan"]) or own) if at else None for f in range(start, end + 1)}
    done, skip, todo, late, odd = {}, set(job["skip"]), [], [], {}
    for n, f in order(start, end, job["step"]):
        name = frame_name(job["name"], f, ext)
        p, rec = os.path.join(job["out"], name), job["frames"].get(name)
        why = differs(rec, p, look, spp[f]) if os.path.isfile(p) and os.path.getsize(p) else ""      # an empty file is Blender's own placeholder
        if why and job["keep"]:
            try:
                if rec and not differs(dict(rec, made=[[look, spp[f]]]), p, look, spp[f]):
                    rec = dict(rec, made=rec["made"] + [[look, spp[f]]])
                else:                                                    # read it once: an old render may have left half a file
                    rec = dict(record(p, black_share(p), None, None), made=[[None, None], [look, spp[f]]])
                say(event="kept", file=name, rec=rec)
                why = None
            except ValueError:
                pass
        if why and not job["keep"] and not job["redo"]:
            odd.setdefault(why, []).append(f)
        if why is None:
            done[f] = rec["black"]
            if rec["mtime"] != stamp(p)["mtime"]:                        # a copied folder: compare the contents once, not in every lot
                say(event="kept", file=name, rec=dict(rec, **stamp(p)))
        elif f not in skip:
            (late if f in job["late"] else todo).append((n, f, p, bool(why)))
    if odd:
        raise Stop("frames already in %s are not this job's work: %s. Run again with --keep to keep them and render only what is missing, or with --redo to render them "
                   "again and overwrite them. Nothing was changed" % (job["out"], ". ".join("Frames %s: %s" % (spans(v), k) for k, v in odd.items())))
    todo += late
    say(event="plan", start=start, end=end, ext=ext, fps=r.fps / r.fps_base, todo=len(todo), done=done, warn=warn)
    r.use_file_extension, r.use_overwrite, r.use_placeholder = False, True, False
    for n, f, p, over in todo[:job["lot"]]:
        say(event="start", frame=f)
        t, tmp = time.time(), "%s.render_lots-%d.part%s" % (p, os.getpid(), ext)
        try:
            if at:
                setattr(*at, own)
            sc.frame_set(f)
            if at and spp[f] != own:
                setattr(*at, spp[f])
            r.filepath = literal(r, tmp)
            bpy.ops.render.render(write_still=True)
            if not os.path.isfile(tmp):
                raise ValueError("Blender wrote no file %s" % os.path.basename(tmp))
            black = black_share(tmp)
            again = job["black"].get(str(f), [])
            same = any(abs(black - b) <= 0.01 * max(b, 0.01) for b in again)     # twice the same: the scene, not a fault
            if not same and suspicious(black, f, done, job["max_black"]):
                say(event="black", frame=f, black=black)
                return MORE
            if not over and os.path.isfile(p) and os.path.getsize(p):
                raise ValueError("another program wrote %s meanwhile: it was left alone" % os.path.basename(p))
            rec = record(tmp, black, look, spp[f])
            with open(os.path.join(job["out"], JOURNAL), "a", encoding="utf-8") as j:
                j.write("\n" + json.dumps([os.path.basename(p), rec]))
            os.replace(tmp, p)
        except Exception as e:
            say(event="error", frame=f, error=" ".join(str(e).split()) or type(e).__name__)
            return MORE
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        done[f] = black
        say(event="done", frame=f, file=os.path.basename(p), rec=rec, seconds=round(time.time() - t, 2), level=n)
    return MORE if len(todo) > job["lot"] else 0


# ---------------------------------------------------------------- outside Blender: the loop

def find_blender(path):
    if path:
        return path if os.path.isfile(path) else None
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "polywright", "scripts"))
    try:
        import pw
        b = pw.backend()
        return b[1] if b and b[0] == "blender" else None
    except ImportError:
        import shutil
        return os.environ.get("POLYWRIGHT_BLENDER") or shutil.which("blender")


def preview(a, info, done):
    """An ffmpeg concat list that holds each finished frame until the next one, so a part-done film plays at full length."""
    fr = sorted(f for f in done if info["start"] <= f <= info["end"])
    if not fr:
        return None
    rows = ["ffconcat version 1.0", MARK]
    for f, g in zip(fr, fr[1:] + [max(info["end"], fr[-1]) + 1]):
        rows += ["file '%s'" % frame_name(a.name, f, info["ext"]).replace("'", "'\\''"), "duration %.6f" % ((g - f) / info["fps"])]
    for name in ("preview.ffconcat", "preview.render_lots.ffconcat"):
        p = os.path.join(a.out, name)
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                if MARK not in f.read(200):
                    continue                                             # somebody else's list
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(rows) + "\n")
        return p
    return None


def reason(tail):
    """The line of Blender's output that says what went wrong, not the one that says that something did."""
    for ln in reversed(tail):
        if re.search(r"\b(\w*Error|ERROR|\w*Exception)\b", ln) and "script failed" not in ln:
            return " ".join(ln.split())
    return " | ".join(ln.strip() for ln in tail[-3:]) or "it said nothing"


def run_lot(cmd, timeout, on):
    """Run one process, hand each [lot] line to `on`, stop it when a frame takes too long. Returns (exit code, last lines, stopped)."""
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    tail, hung, last, over, started = [], [], [time.time()], threading.Event(), []

    def watch():
        while not over.wait(min(1.0, timeout / 4)):
            if time.time() - last[0] > timeout * (1 if started else 10):      # opening a big scene takes long
                hung.append(1)
                p.kill()
                return
    if timeout:
        threading.Thread(target=watch, daemon=True).start()
    try:
        for ln in p.stdout:
            if ln.startswith("[lot] "):
                last[0] = time.time()
                started.append(1)
                on(json.loads(ln[6:]))
            elif ln.strip():
                tail = (tail + [ln.rstrip()])[-40:]
        code = p.wait()
    except BaseException:                    # Ctrl-C: do not leave Blender running on its own
        p.kill()
        p.wait()
        raise
    finally:
        over.set()
        p.stdout.close()
        p.stdin.close()
    return code, tail, bool(hung)


def drive(a):
    a.blend, a.out = os.path.abspath(a.blend), os.path.abspath(a.out)
    for p in (a.blend, a.setup):
        if p and not os.path.isfile(p):
            raise Stop("no such file: %s" % p)
    exe = find_blender(a.blender)
    if not exe:
        raise Stop("Blender not found: give --blender or set POLYWRIGHT_BLENDER")
    new = not os.path.isdir(a.out)
    os.makedirs(a.out, exist_ok=True)
    fd = lock(a.out)
    try:
        return render(a, exe, [] if fd is not None else ["this file system has no file locks: do not start a second run in this folder"])
    finally:
        tidy(a.out)
        unlock(a.out, fd)
        if new and not os.listdir(a.out):
            os.rmdir(a.out)


def render(a, exe, note):
    sp = os.path.join(a.out, STATE)
    state, bad = load(sp)
    recover(a.out, state)
    t0, made = time.time(), state["frames"]
    look = {"setup": digest(a.setup) if a.setup else None}

    def blend():
        """The file's hash; read again only when its size or date moved."""
        now = stamp(a.blend)
        if {k: state["blend"].get(k) for k in now} != now or not isinstance(state["blend"].get("sha256"), str):
            state["blend"] = dict(now, sha256=digest(a.blend))
        return state["blend"]["sha256"]

    def keep_state(idle=True):
        """Write the state, then drop the journal: from here on the state knows those frames. Not while Blender adds to it."""
        nonlocal bad
        if bad:
            n = 1
            while os.path.exists("%s.damaged-%d" % (sp, n)):
                n += 1
            os.rename(sp, "%s.damaged-%d" % (sp, n))
            note.append("%s and was set aside as %s.damaged-%d" % (bad, STATE, n))
            bad = None
        store(sp, state)
        if idle and os.path.exists(os.path.join(a.out, JOURNAL)):
            os.remove(os.path.join(a.out, JOURNAL))

    look["blend"] = blend()
    done, fails, black, info = {}, {}, {}, {}
    res = {"ok": True, "out": a.out, "rendered": 0, "processes": 0, "black_retries": 0, "failed": {}, "warnings": note}
    skip, idle, coarse, streak = set(), 0, None, {}

    while True:
        now = {"frame": None, "events": 0}

        def on(e):
            nonlocal coarse
            f = e.get("frame")
            if e["event"] == "stop":
                now["stop"] = e["error"]
            elif e["event"] == "plan":
                info.update(e)
                now["todo"] = e["todo"]
                done.clear()
                done.update({int(k): v for k, v in e["done"].items()})
                note.extend(w for w in e["warn"] if w not in note)
                if now.get("kept"):
                    keep_state(idle=False)
            elif e["event"] == "start":
                now["frame"] = f
            elif e["event"] == "kept":
                made[e["file"]], now["kept"] = e["rec"], True
            elif e["event"] == "error":
                now["error"] = e["error"]
            elif e["event"] == "black":
                black.setdefault(f, []).append(e["black"])
                res["black_retries"] += 1
                now["frame"] = None
                print("frame %d: %.2f %% pure black, more than its neighbours; again in a new process" % (f, 100 * e["black"]), file=sys.stderr)
                if len(black[f]) > a.retries:
                    skip.add(f)
                    res["failed"][str(f)] = "pure black share %s, different each time" % ", ".join("%.4f" % b for b in black[f])
            elif e["event"] == "done":
                now.update(frame=None, events=now["events"] + 1)
                done[f], made[e["file"]] = e["rec"]["black"], e["rec"]
                streak.clear()
                res["rendered"] += 1
                if e["level"] and coarse is None:
                    coarse = round(time.time() - t0, 1)
                    p = preview(a, info, done)
                    print("first pass complete after %.0f s: %s plays the whole length" % (coarse, p), file=sys.stderr)
                left = now["todo"] - now["events"]
                rate = (time.time() - t0) / res["rendered"]
                print("frame %d: %.1f s, %d to go, about %.0f min" % (f, e["seconds"], left, left * rate / 60), file=sys.stderr)

        if blend() != look["blend"]:
            res.update(ok=False, error="the .blend changed while it was being rendered; the %d frames rendered so far show the old version. Run again with --keep to keep "
                       "them, or with --redo to render them again" % res["rendered"])
            break
        jp = os.path.join(a.out, JOB)
        save(jp, {"out": a.out, "name": a.name, "start": a.start, "end": a.end, "step": a.step, "lot": a.lot, "plan": a.plan, "max_black": a.max_black,
                  "keep": a.keep, "redo": a.redo, "look": look, "frames": made, "skip": sorted(skip), "late": sorted(fails), "black": black})
        cmd = [exe, "--background", a.blend, "--python-exit-code", "3"]
        cmd += (["--python", os.path.abspath(a.setup)] if a.setup else []) + ["--python", os.path.abspath(__file__), "--", "--job", jp]
        code, tail, hung = run_lot(cmd, a.frame_timeout, on)
        res["processes"] += 1
        if "stop" in now:
            raise Stop(now["stop"] + (" (%s, so what it knew about them is lost)" % bad if bad else ""))
        if info:
            recover(a.out, state)                        # it may have died between the rename and the message
            keep_state()
        if code == 0:
            break
        f = now["frame"]
        if code == MORE and "error" not in now:
            idle = 0
            continue
        why = now.get("error") or ("stopped by --frame-timeout: longer than %g s" % a.frame_timeout if hung else "Blender ended with code %s: %s" % (code, reason(tail)))
        if f is None:                                   # it died before or between frames
            print("\n".join(tail), file=sys.stderr)
            idle = 0 if now["events"] else idle + 1
            if idle > a.retries or code == 3:
                res.update(ok=False, error="no frame could start: %s" % (reason(tail) if code == 3 else why))
                break
            continue
        fails[f] = fails.get(f, 0) + 1
        print("frame %d: %s (try %d)" % (f, why, fails[f]), file=sys.stderr)
        res["failed"][str(f)] = why
        if fails[f] > a.retries:
            skip.add(f)
        streak.setdefault(re.sub(r"\d+", "#", why), set()).add(f)      # a failed frame goes to the end of the queue, so these are different frames
        if len(streak) == 1 and len(streak[re.sub(r"\d+", "#", why)]) >= (20 if done else 3):
            res.update(ok=False, error="stopped: frames %s all failed the same way: %s" % (spans(*streak.values()), why))
            break
    if info:
        res["failed"] = {f: w for f, w in res["failed"].items() if int(f) not in done}
        res.update(preview=preview(a, info, done), start=info["start"], end=info["end"], complete=len(done))
    res.update(first_pass_seconds=coarse, seconds=round(time.time() - t0, 1))
    if res["failed"]:
        res["ok"] = False
        res.setdefault("error", "%d frames failed; run again to retry them" % len(res["failed"]))
    return res


def main():
    if "--job" in sys.argv:
        with open(sys.argv[sys.argv.index("--job") + 1], encoding="utf-8") as f:
            job = json.load(f)
        return lot(job)
    a = parse(sys.argv[1:])
    try:
        res = drive(a)
    except KeyboardInterrupt:
        res = {"ok": False, "error": "stopped; run the same command to go on"}
    except (Stop, OSError, ValueError) as e:
        res = {"ok": False, "error": str(e)}
    print(json.dumps(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
