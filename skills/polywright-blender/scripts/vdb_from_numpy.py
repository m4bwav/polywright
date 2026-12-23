"""Write a 3D numpy float field to an OpenVDB fog volume with Blender's bundled openvdb module.
harvestwright: ink-dragon https://github.com/Leonxlnx/ink-dragon tier - 2026-12-03 (method from notes, written fresh)

blender -b --factory-startup --python vdb_from_numpy.py -- --in f.npy --out o.vdb --voxel V [--origin x,y,z]
  [--half] [--tolerance T] [--blend o.blend]. Axes (x, y, z); index ijk sits at origin + ijk * voxel. One JSON line.
"""
import argparse
import json
import os
import re
import sys


class Parser(argparse.ArgumentParser):
    """Python before 3.14 refuses a value such as -0.64,-0.64,0 ("expected one argument")."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._negative_number_matcher = re.compile(r"-\.?\d")


def parse(argv):
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    ap = Parser(prog="vdb_from_numpy.py")
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--voxel", type=float, required=True)
    ap.add_argument("--origin", default="0,0,0", help="world position of index (0,0,0): x,y,z")
    ap.add_argument("--half", action="store_true", help="store 16-bit floats in the file")
    ap.add_argument("--tolerance", type=float, default=0.0, help="values at or below this stay inactive")
    ap.add_argument("--blend", help="also save a .blend with a Volume object and an absorption shader")
    a = ap.parse_args(argv)
    a.origin = [float(v) for v in a.origin.replace(" ", ",").split(",") if v]
    if len(a.origin) != 3 or a.voxel <= 0:
        ap.error("--origin needs x,y,z and --voxel must be positive")
    return a


def write_vdb(a):
    import numpy as np
    import openvdb as vdb
    arr = np.load(a.inp).astype(np.float32)
    if arr.ndim != 3:
        raise ValueError("expected a 3D array, got shape %s" % (arr.shape,))
    grid = vdb.FloatGrid()
    grid.copyFromArray(arr, tolerance=a.tolerance)
    grid.name = "density"
    grid.gridClass = vdb.GridClass.FOG_VOLUME
    m = vdb.createLinearTransform(voxelSize=a.voxel)
    m.postTranslate(tuple(a.origin))
    grid.transform = m
    grid.saveFloatAsHalf = bool(a.half)
    vdb.write(a.out, grids=[grid])
    (i0, j0, k0), (i1, j1, k1) = grid.evalActiveVoxelBoundingBox()
    lo = [a.origin[n] + v * a.voxel for n, v in enumerate((i0, j0, k0))]
    hi = [a.origin[n] + v * a.voxel for n, v in enumerate((i1, j1, k1))]
    n_active = int(grid.activeVoxelCount())
    bbox = [[round(v, 6) for v in lo], [round(v, 6) for v in hi]] if n_active else None
    return {"ok": True, "out": a.out, "grid": "density", "shape": list(arr.shape),
            "active_voxels": n_active, "bbox": bbox,
            "min": float(arr.min()), "max": float(arr.max())}


def write_blend(a, res):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vol = bpy.data.volumes.new("density")
    vol.filepath = os.path.abspath(a.out)
    vol.grids.load()
    res["grids"] = [g.name for g in vol.grids]
    ob = bpy.data.objects.new("density", vol)
    bpy.context.scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("ink_absorption")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    attr = nt.nodes.new("ShaderNodeAttribute"); attr.attribute_name = "density"
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.label = "DensityScale"
    mul.inputs[1].default_value = 10.0                     # adapt: the knob that sets how dark the volume reads
    absn = nt.nodes.new("ShaderNodeVolumeAbsorption")
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(attr.outputs["Fac"], mul.inputs[0])
    nt.links.new(mul.outputs[0], absn.inputs["Density"])
    nt.links.new(absn.outputs[0], outn.inputs["Volume"])
    vol.materials.append(mat)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a.blend))
    res["blend"] = a.blend


def main():
    a = parse(sys.argv)
    try:
        res = write_vdb(a)
        if a.blend:
            write_blend(a, res)
    except Exception as e:  # one JSON line either way
        res = {"ok": False, "error": "%s: %s" % (type(e).__name__, e)}
    print(json.dumps(res))
    sys.stdout.flush()
    if not res["ok"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
