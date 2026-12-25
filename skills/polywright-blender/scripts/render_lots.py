"""Render a long Blender animation so that it can be killed at any moment and picked up again.
harvestwright: sqv-render-lots https://github.com/Zambrini/squirrel-view-opus-5-6 tier A 2026-12-25 (method from notes, written fresh)

python render_lots.py scene.blend --out DIR [--start N --end N] [--step 4] [--lot 50] [--samples 32 --samples 1-48:64]
  [--max-black 0.02] [--retries 2] [--frame-timeout SECONDS] [--name f####] [--setup hook.py] [--blender PATH]
Finished frames are skipped, and a frame gets its final name only when it is complete. Every 4th frame comes first,
then the ones between: `ffmpeg -f concat -i DIR/preview.ffconcat out.mp4` plays what is there at full length (PNG or JPEG
frames). A new Blender process starts after --lot frames, so memory a long run has gathered is given back. A frame
whose share of pure black jumps by more than --max-black over its neighbours is rendered again in a new process, and
kept when it comes out the same: a fade is black on purpose. Run the same command again to go on. Progress goes to
stderr, one JSON line to stdout. Exit 0 all done, 1 some frames failed. File Output nodes write under their own names
and are not covered; the output is the scene's own still format.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import threading
import time

MORE = 10          # a lot's exit code for "start me again" (3 is a Python error, see --python-exit-code)
STATE = "render_lots.json"


def parse(argv):
    ap = argparse.ArgumentParser(prog="render_lots.py")
    ap.add_argument("blend")
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", type=int, help="default: the scene's")
    ap.add_argument("--end", type=int)
    ap.add_argument("--step", type=int, default=4, help="first pass renders every STEP-th frame; 1 = in order")
    ap.add_argument("--lot", type=int, default=50, help="frames per Blender process")
    ap.add_argument("--samples", action="append", default=[], metavar="N|A-B:N", help="for all frames, or for frames A to B; repeat; the last match counts")
    ap.add_argument("--max-black", type=float, default=0.02, help="allowed jump in the share of pure black pixels; 1 = no check")
    ap.add_argument("--retries", type=int, default=2, help="new tries for a frame that crashes, hangs or comes out black")
    ap.add_argument("--frame-timeout", type=float, default=0, help="stop Blender when nothing is printed for this long (ten times that while the scene opens); 0 = never")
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


def lot(job):
    import bpy
    sc = bpy.context.scene
    r = sc.render
    if r.image_settings.file_format in ("FFMPEG", "AVI_JPEG", "AVI_RAW") or getattr(r.image_settings, "media_type", "") == "VIDEO":
        raise ValueError("the scene writes a video: set a still format (PNG, OpenEXR) so that single frames survive a stop")
    if not sc.camera:
        raise ValueError("the scene has no camera")
    ext = r.file_extension
    start = sc.frame_start if job["start"] is None else job["start"]
    end = sc.frame_end if job["end"] is None else job["end"]
    if end < start:
        raise ValueError("no frames: start %d, end %d" % (start, end))
    done, skip = {int(k): v for k, v in job["done"].items()}, set(job["skip"])
    todo, passes = [], order(start, end, job["step"])
    for n, f in passes:
        p = os.path.join(job["out"], frame_name(job["name"], f, ext))
        there = os.path.isfile(p) and os.path.getsize(p) > 0
        if there and f not in done:                    # not ours yet: read it once, an old render may have left half a file
            try:
                done[f] = black_share(p)
                say(event="found", frame=f, black=done[f])
            except ValueError:
                there = False
        if not there and f not in skip:
            done.pop(f, None)
            todo.append((n, f, p))
    say(event="plan", start=start, end=end, ext=ext, fps=r.fps / r.fps_base, todo=len(todo))
    r.use_file_extension, r.use_overwrite, r.use_placeholder = False, True, False
    for n, f, p in todo[:job["lot"]]:
        spp = samples_for(f, job["plan"])
        if spp and r.engine == "CYCLES":
            sc.cycles.samples = spp
        elif spp and hasattr(sc, "eevee"):
            sc.eevee.taa_render_samples = spp
        say(event="start", frame=f)
        t, tmp = time.time(), "%s.%d.part%s" % (p, os.getpid(), ext)
        try:
            sc.frame_set(f)
            r.filepath = tmp
            bpy.ops.render.render(write_still=True)
            black = black_share(tmp)
            again = job["black"].get(str(f), [])
            same = any(abs(black - b) <= 0.01 * max(b, 0.01) for b in again)     # twice the same: the scene, not a fault
            if not same and suspicious(black, f, done, job["max_black"]):
                say(event="black", frame=f, black=black)
                sys.exit(MORE)
            os.replace(tmp, p)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        done[f] = black
        say(event="done", frame=f, black=black, seconds=round(time.time() - t, 2), level=n)
    sys.stdout.flush()
    sys.exit(MORE if len(todo) > job["lot"] else 0)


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


def save(path, obj):
    tmp = path + ".part"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


def preview(a, info, done):
    """An ffmpeg concat list that holds each finished frame until the next one, so a part-done film plays at full length."""
    fr = sorted(f for f in done if info["start"] <= f <= info["end"])
    if not fr:
        return None
    rows = ["ffconcat version 1.0"]
    for f, g in zip(fr, fr[1:] + [max(info["end"], fr[-1]) + 1]):
        rows += ["file '%s'" % frame_name(a.name, f, info["ext"]).replace("'", "'\\''"), "duration %.6f" % ((g - f) / info["fps"])]
    p = os.path.join(a.out, "preview.ffconcat")
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(rows) + "\n")
    return p


def run_lot(cmd, timeout, on):
    """Run one process, hand each [lot] line to `on`, stop it when it goes quiet. Returns (exit code, last lines, hung)."""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    tail, hung, last, over, started = [], [], [time.time()], threading.Event(), []

    def watch():
        while not over.wait(min(1.0, timeout / 4)):
            if time.time() - last[0] > timeout * (1 if started else 10):      # opening a big scene is quiet for long
                hung.append(1)
                p.kill()
                return
    if timeout:
        threading.Thread(target=watch, daemon=True).start()
    try:
        for ln in p.stdout:
            last[0] = time.time()
            if ln.startswith("[lot] "):
                started.append(1)
                on(json.loads(ln[6:]))
            elif ln.strip():
                tail = (tail + [ln.rstrip()])[-15:]
        code = p.wait()
    except BaseException:                    # Ctrl-C: do not leave Blender running on its own
        p.kill()
        p.wait()
        raise
    finally:
        over.set()
        p.stdout.close()
    return code, tail, bool(hung)


def drive(a):
    a.blend, a.out = os.path.abspath(a.blend), os.path.abspath(a.out)
    if not os.path.isfile(a.blend):
        raise ValueError("no such file: %s" % a.blend)
    if a.setup and not os.path.isfile(a.setup):
        raise ValueError("no such file: %s" % a.setup)
    exe = find_blender(a.blender)
    if not exe:
        raise ValueError("Blender not found: give --blender or set POLYWRIGHT_BLENDER")
    os.makedirs(a.out, exist_ok=True)
    state, sp, note = {}, os.path.join(a.out, STATE), []
    try:
        with open(sp, encoding="utf-8") as f:
            state = json.load(f)
        if not isinstance(state.get("done"), dict):
            raise ValueError
    except FileNotFoundError:
        state = {}
    except (ValueError, AttributeError):
        state = {}
        note.append("%s was unreadable: finished frames were read again" % STATE)
    st = os.stat(a.blend)
    stamp = [st.st_size, int(st.st_mtime)]
    if state.get("blend", stamp) != stamp and state.get("done"):
        note.append("the .blend changed since the first frames were rendered: delete those that must be redone")
    state = {"done": state.get("done", {}), "blend": state.get("blend", stamp), "name": a.name}
    done, fails, black, info, t0 = state["done"], {}, {}, {}, time.time()
    res = {"ok": True, "out": a.out, "rendered": 0, "processes": 0, "black_retries": 0, "failed": {}, "warnings": note}
    skip, idle, error, coarse = set(), 0, "", None

    while True:
        now = {"frame": None, "events": 0}

        def on(e):
            nonlocal coarse
            f = e.get("frame")
            if e["event"] == "plan":
                info.update(e)
                now["todo"] = e["todo"]
            elif e["event"] == "start":
                now["frame"] = f
            elif e["event"] == "found":
                done[str(f)] = e["black"]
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
                done[str(f)] = e["black"]
                res["rendered"] += 1
                if e["level"] and coarse is None:
                    coarse = round(time.time() - t0, 1)
                    preview(a, info, [int(k) for k in done])
                    print("first pass complete after %.0f s: preview.ffconcat plays the whole length" % coarse, file=sys.stderr)
                save(sp, state)
                left = now["todo"] - now["events"]
                rate = (time.time() - t0) / res["rendered"]
                print("frame %d: %.1f s, %d to go, about %.0f min" % (f, e["seconds"], left, left * rate / 60), file=sys.stderr)

        job = {"out": a.out, "name": a.name, "start": a.start, "end": a.end, "step": a.step, "lot": a.lot, "plan": a.plan,
               "max_black": a.max_black, "done": done, "skip": sorted(skip), "black": black}
        jp = os.path.join(a.out, "render_lots.job.json")
        save(jp, job)
        cmd = [exe, "--background", a.blend, "--python-exit-code", "3"]
        cmd += (["--python", os.path.abspath(a.setup)] if a.setup else []) + ["--python", os.path.abspath(__file__), "--", "--job", jp]
        code, tail, hung = run_lot(cmd, a.frame_timeout, on)
        res["processes"] += 1
        if code == 0:
            break
        if code == MORE:
            idle = 0
            continue
        f, error = now["frame"], ("no output for %g s" % a.frame_timeout if hung else "Blender exit code %s" % code)
        if f is None:                                   # it died before or between frames
            idle = 0 if now["events"] else idle + 1
            if idle > a.retries or code == 3:
                res.update(ok=False, error="%s before any frame: %s" % (error, " | ".join(tail[-6:])))
                break
            continue
        fails[f] = fails.get(f, 0) + 1
        print("frame %d: %s (try %d)" % (f, error, fails[f]), file=sys.stderr)
        if fails[f] > a.retries:
            skip.add(f)
            res["failed"][str(f)] = "%s: %s" % (error, " | ".join(tail[-3:]))
    for n in os.listdir(a.out):                          # what killed processes left behind
        if re.search(r"\.\d+\.part\.\w+$", n) or n == "render_lots.job.json":
            os.remove(os.path.join(a.out, n))
    save(sp, state)
    if info:
        res["preview"] = preview(a, info, [int(k) for k in done])
        inside = [f for f in done if info["start"] <= int(f) <= info["end"]]
        res.update(start=info["start"], end=info["end"], complete=len(inside))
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
    except (OSError, ValueError) as e:
        res = {"ok": False, "error": str(e)}
    print(json.dumps(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
