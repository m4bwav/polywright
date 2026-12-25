"""A stand-in for Blender, so that the driver of render_lots.py is tested where no Blender is installed (stdlib only).

    python tests/fake_blender.py --background SCENE.json [--python FILE ...] -- ARGS   plays Blender: a scene is a JSON file, a frame a small JSON file
    python tests/fake_blender.py --drive ARGS                                          runs render_lots.py with that Blender

The scene's "slow" is the seconds a frame takes, "chat" makes it print meanwhile, "black" gives {frame: share of black}. The path template
rule ({x} is an error, {{ is a brace) and the error text were copied from Blender 5.3.1; tests/test_render_lots.py checks the real one too.
"""
import json
import os
import re
import runpy
import subprocess
import sys
import time
import types

NS, HERE = types.SimpleNamespace, os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "skills", "polywright-blender", "scripts", "render_lots.py")


def play(argv):
    """Popen arguments that start this file in place of Blender."""
    return [sys.executable, os.path.abspath(__file__)] + argv[1:]


class Pixels(float):
    """Just enough of an image array for black_share: every operation hands the share of black on."""
    def __getitem__(self, key):
        return self

    def __le__(self, other):
        return self

    def all(self, axis):
        return self

    def mean(self):
        return float(self)


class Image:
    def __init__(self, path):
        with open(path, encoding="utf-8") as f:
            self.black = json.load(f)["black"]              # half a file raises ValueError, as the real reader's wrapper does

    def spec(self):
        return NS(channelnames=["R", "G", "B"])

    def read_image(self, *a):
        return Pixels(self.black)

    def geterror(self):
        return ""

    def close(self):
        pass


def scene(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    pics = NS(file_format=d.get("format", "PNG"), color_mode="RGB", color_depth="8", media_type="VIDEO" if d.get("format") == "FFMPEG" else "IMAGE")
    r = NS(engine=d.get("engine", "CYCLES"), resolution_x=32, resolution_y=18, resolution_percentage=100, fps=24, fps_base=1.0, image_settings=pics,
           file_extension={"PNG": ".png", "OPEN_EXR": ".exr"}.get(pics.file_format, ".mp4"), filepath="", use_file_extension=True, use_overwrite=True,
           use_placeholder=False, use_sequencer=True)
    sc = NS(frame_start=1, frame_end=d.get("end", 8), frame_current=1, camera=None if d.get("camera") is False else NS(name="c"), render=r,
            cycles=NS(samples=d.get("samples", 2)), eevee=NS(taa_render_samples=64), timeline_markers=[], sequence_editor=None)
    sc.frame_set = lambda f: setattr(sc, "frame_current", f)
    on = NS(render_pre=[], frame_change_pre=[])

    def real(p):
        bad = re.findall(r"(?<!\{)\{(\w+)\}(?!\})", p.replace("{{", "\0").replace("}}", "\1"))
        if bad:
            raise RuntimeError("Error: Parse errors in path '%s':\n- Unknown variable referenced in template expression '{%s}'.\n" % (p, bad[0]))
        return p.replace("{{", "{").replace("}}", "}")
    r.frame_path = lambda frame=1: real(r.filepath)

    def render(write_still):
        for h in on.render_pre:
            h(sc)
        end = time.time() + d.get("slow", 0)
        while time.time() < end:
            time.sleep(0.05)
            if d.get("chat"):
                print("Fra:%d still at it" % sc.frame_current, flush=True)
        out = {"frame": sc.frame_current, "samples": sc.cycles.samples, "size": r.resolution_x, "look": d.get("look"), "black": d.get("black", {}).get(str(sc.frame_current), 0.0)}
        with open(real(r.filepath), "w", encoding="utf-8") as f:
            json.dump(out, f)
    bpy = types.ModuleType("bpy")
    bpy.context, bpy.ops, bpy.app = NS(scene=sc), NS(render=NS(render=render)), NS(handlers=on, version_string="0.0.0 stand-in", version=(5, 3, 1))
    oiio = types.ModuleType("OpenImageIO")
    oiio.ImageInput = NS(open=Image)
    sys.modules.update(bpy=bpy, OpenImageIO=oiio)


def main():
    if sys.argv[1] == "--drive":
        sys.path.insert(0, os.path.dirname(SCRIPT))
        import render_lots
        real = subprocess.Popen
        render_lots.subprocess = NS(Popen=lambda cmd, **k: real(play(cmd), **k), PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL, STDOUT=subprocess.STDOUT)
        render_lots.find_blender = lambda path: sys.executable
        sys.argv = [SCRIPT] + sys.argv[2:]
        return render_lots.main()
    own = sys.argv[1:sys.argv.index("--")]
    try:
        scene(own[own.index("--background") + 1])
        for i, a in enumerate(own):
            if a == "--python":
                runpy.run_path(own[i + 1], run_name="__main__")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("Error: script failed, file: '%s', exiting.\nBlender 0.0.0\n\nBlender quit" % type(e).__name__, flush=True)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
