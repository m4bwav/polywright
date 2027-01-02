"""pw_bpy.py - the Blender side of polywright. Run by pw.py, not by hand:
harvestwright: mm-world-registered-silhouette-gate https://github.com/majidmanzarpour tier - 2026-11-28
harvestwright: mm-export-roundtrip-verify https://github.com/majidmanzarpour tier - 2026-11-28

    blender --background --factory-startup --python-exit-code 3 --python pw_bpy.py -- <action> <params.json> <result.json>

or with any Python that can `import bpy` (the bpy module from PyPI):

    python pw_bpy.py -- <action> <params.json> <result.json>

Actions: inspect (with an optional wall-thickness pass), render, match, convert, printable, union, crowd, duel, turnaround, mark, lineup. Each reads its parameters from params.json and writes one
JSON object to result.json. Units: Blender scene units are treated as metres, except in `printable` and
`union`, which work in millimetres because their output is for a slicer.
Checked against Blender 5.2.1 LTS (2026-10-11).
"""
# harvestwright: hsl-cover https://github.com/humansensinglab/CoVeR tier - 2026-12-01 (render --views auto:N)
import contextlib
import json
import math
import os
import re
import sys
import time

import bpy
import bmesh
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pw import hidden_face_points  # noqa: E402  plain maths, shared with pw.py and tested there

try:
    import numpy as np
except ImportError:  # Blender always ships numpy; the bpy wheel depends on it
    np = None

IMPORTERS = {
    ".glb": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".obj": lambda p: bpy.ops.wm.obj_import(filepath=p),
    ".stl": lambda p: bpy.ops.wm.stl_import(filepath=p),
    ".ply": lambda p: bpy.ops.wm.ply_import(filepath=p),
    ".fbx": lambda p: bpy.ops.import_scene.fbx(filepath=p),
    ".usd": lambda p: bpy.ops.wm.usd_import(filepath=p),
    ".usda": lambda p: bpy.ops.wm.usd_import(filepath=p),
    ".usdc": lambda p: bpy.ops.wm.usd_import(filepath=p),
    ".usdz": lambda p: bpy.ops.wm.usd_import(filepath=p),
    ".abc": lambda p: bpy.ops.wm.alembic_import(filepath=p),
}


def log(msg):
    print("[pw] " + str(msg), flush=True)


# -- scene helpers

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def load(path):
    """Import or open a file. Returns the mesh objects now in the scene."""
    ext = os.path.splitext(path)[1].lower()
    if not os.path.isfile(path):
        raise ValueError("file not found: %s" % path)
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=path)
    elif ext in IMPORTERS:
        reset()
        IMPORTERS[ext](path)
        # a rigged glTF brings a 2 m sphere along, the importer's picture of a bone: never part of the model
        helpers = bpy.data.collections.get("glTF_not_exported")
        for o in list(helpers.objects) if helpers else []:
            bpy.data.objects.remove(o, do_unlink=True)
    else:
        raise ValueError("Blender cannot import %s here (3MF: convert with trimesh or a slicer first)" % ext)
    return mesh_objects()


def mesh_objects():
    return [o for o in bpy.context.scene.objects if o.type == "MESH"]


def world_coords(obj, me):
    n = len(me.vertices)
    co = np.empty(n * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    m = np.array(obj.matrix_world, dtype=np.float64)
    return co @ m[:3, :3].T + m[:3, 3]


def bounds(objs):
    lo = [math.inf] * 3
    hi = [-math.inf] * 3
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        if len(me.vertices):
            w = world_coords(o, me)
            lo = [min(lo[i], float(w[:, i].min())) for i in range(3)]
            hi = [max(hi[i], float(w[:, i].max())) for i in range(3)]
        oe.to_mesh_clear()
    if lo[0] == math.inf:
        return [0, 0, 0], [0, 0, 0]
    return lo, hi


def islands(nverts, edge_verts):
    """Connected components over vertices; returns a label per vertex. Union-find, path halving."""
    parent = list(range(nverts))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in edge_verts:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    return [find(i) for i in range(nverts)]


def mesh_stats(obj, me, deep=True):
    me.calc_loop_triangles()
    tris = len(me.loop_triangles)
    st = {"name": obj.name, "tris": tris, "verts": len(me.vertices), "faces": len(me.polygons),
          "materials": [m.name for m in me.materials if m],
          "uv_layers": [u.name for u in me.uv_layers],
          "color_attributes": [a.name for a in getattr(me, "color_attributes", [])],
          "modifiers": [m.type for m in obj.modifiers],
          "scale": [round(s, 4) for s in obj.scale],
          "shape_keys": len(me.shape_keys.key_blocks) if me.shape_keys else 0}
    if not deep or not len(me.edges):
        return st
    # Topology on welded positions: glTF and STL split vertices per face, which would make every closed
    # mesh look open. Positions are snapped to 1e-6 of the object's size, the way a slicer sees them.
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    span = float(np.ptp(co, axis=0).max()) if len(co) else 1.0
    _, weld = np.unique(np.round(co / max(span * 1e-6, 1e-12)).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.reshape(-1)
    tv = np.empty(tris * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", tv)
    t = weld[tv.reshape(-1, 3)]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    _, counts = np.unique(e, axis=0, return_counts=True)
    st["boundary_edges"] = int((counts == 1).sum())
    st["non_manifold_edges"] = int((counts > 2).sum())
    if weld.max(initial=-1) + 1 <= 2_000_000 and len(e):
        labels = islands(int(weld.max()) + 1, np.unique(e, axis=0).tolist())
        used = np.unique(t)
        st["parts"] = len({labels[i] for i in used.tolist()})
    if st["boundary_edges"] == 0 and st["non_manifold_edges"] == 0 and len(t):
        w = world_coords(obj, me)
        tri = w[tv.reshape(-1, 3)]
        vol = float(np.einsum("ij,ij->i", tri[:, 0], np.cross(tri[:, 1], tri[:, 2])).sum() / 6.0)
        st["volume"] = vol
        st["inside_out"] = vol < 0
    return st


def topology_report(me):
    """Face sides, poles, winding, stacked faces, loose parts and UV texel spread, on welded positions (glTF and
    STL split vertices per face). A winding mismatch is an edge two faces walk the same way: a flipped face,
    which a game or web renderer culls into a hole. Poles count interior vertices with other than four edges;
    they matter on quad meshes that bend (Squeaky Clean Topology: five edges at most near joints)."""
    nf = len(me.polygons)
    if not nf:
        return {}
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    span = float(np.ptp(co, axis=0).max()) if len(co) else 1.0
    _, w = np.unique(np.round(co / max(span * 1e-6, 1e-12)).astype(np.int64), axis=0, return_inverse=True)
    w = w.reshape(-1)
    nv = int(w.max()) + 1
    lt = np.empty(nf, dtype=np.int64)
    ls = np.empty(nf, dtype=np.int64)
    me.polygons.foreach_get("loop_total", lt)
    me.polygons.foreach_get("loop_start", ls)
    lv = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    lw = w[lv]
    nxt = np.arange(len(lw)) + 1
    nxt[ls + lt - 1] = ls
    a, b = lw, lw[nxt]
    a, b = a[a != b], b[a != b]
    uk, inv, cnt = np.unique(np.minimum(a, b) * nv + np.maximum(a, b), return_inverse=True, return_counts=True)
    fwd = np.bincount(inv.reshape(-1), weights=(a < b).astype(np.float64), minlength=len(uk))
    two = cnt == 2
    e0, e1 = uk // nv, uk % nv
    val = np.bincount(e0, minlength=nv) + np.bincount(e1, minlength=nv)
    border = np.zeros(nv, bool)
    border[e0[~two]] = border[e1[~two]] = True
    used = np.zeros(nv, bool)
    used[lw] = True
    inner = used & ~border
    vals, vc = np.unique(val[inner], return_counts=True)
    # faces with the same corners: double-sided copies or stacked faces, which z-fight
    small = lt <= 4
    pad = np.full((nf, 4), -1, dtype=np.int64)
    for k in range(4):
        m = small & (lt > k)
        pad[m, k] = lw[ls[m] + k]
    keys = np.sort(pad[small], axis=1)
    dup = len(keys) - len(np.unique(keys, axis=0)) if len(keys) else 0
    seen = set()
    for i in np.nonzero(~small)[0].tolist():
        s = tuple(sorted(lw[ls[i]:ls[i] + lt[i]].tolist()))
        dup += s in seen
        seen.add(s)
    me.calc_loop_triangles()
    nt = len(me.loop_triangles)
    tv = np.empty(nt * 3, dtype=np.int64)
    tp = np.empty(nt, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", tv)
    me.loop_triangles.foreach_get("polygon_index", tp)
    P = co[tv.reshape(-1, 3)]
    farea = np.bincount(tp, weights=0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1), minlength=nf)
    el = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("edge_index", el)
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get("vertices", ev)
    rep = {"tris": int((lt == 3).sum()), "quads": int((lt == 4).sum()), "ngons": int((lt > 4).sum()),
           "quad_share": round(float((lt == 4).mean()), 3),
           "poles": {str(int(k)): int(c) for k, c in zip(vals, vc) if k != 4},
           "max_pole_valence": int(val[inner].max()) if inner.any() else 0,
           "winding_mismatch": int((two & ((fwd == 0) | (fwd == 2))).sum()),
           "duplicate_faces": int(dup), "zero_area_faces": int((farea <= span * span * 1e-12).sum()),
           "loose_edges": int(len(me.edges) - len(np.unique(el))),
           "loose_verts": int(len(me.vertices) - len(np.unique(ev)))}
    if me.uv_layers.active and nt:
        uv = np.empty(len(me.loops) * 2, dtype=np.float64)
        me.uv_layers.active.data.foreach_get("uv", uv)
        tl = np.empty(nt * 3, dtype=np.int64)
        me.loop_triangles.foreach_get("loops", tl)
        U = uv.reshape(-1, 2)[tl.reshape(-1, 3)]
        d1, d2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]
        fuv = np.bincount(tp, weights=0.5 * np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]), minlength=nf)
        ok = (farea > 0) & (fuv > 0)
        rep["uv_area"] = round(float(fuv.sum()), 4)
        rep["uv_zero_faces"] = int((fuv <= 0).sum())
        if ok.any():
            # texel density per face against the mesh's mean (1.0 = even); percentiles weighted by surface area,
            # so seam slivers do not decide
            ratio = (fuv[ok] / fuv[ok].sum()) / (farea[ok] / farea[ok].sum())
            order = np.argsort(ratio)
            cw = np.cumsum(farea[ok][order])
            cw /= cw[-1]
            pick = lambda q: float(ratio[order][min(int(np.searchsorted(cw, q)), len(ratio) - 1)])
            p5, p95 = pick(0.05), pick(0.95)
            rep.update(uv_texel_p5=round(p5, 3), uv_texel_p95=round(p95, 3), uv_spread=round(p95 / p5, 2) if p5 > 0 else None)
        rep.update(uv_share(U))
        if len(me.uv_layers) > 1:  # what engines read as the lightmap set
            second = me.uv_layers[1 if me.uv_layers.active_index == 0 else 0]
            second.data.foreach_get("uv", uv)
            got = uv_share(uv.reshape(-1, 2)[tl.reshape(-1, 3)])
            rep["uv2_overlap"] = got.get("uv_overlap")
    rep["area"] = float(farea.sum())
    return rep


def uv_share(U, grid=1024, most=30_000_000):
    """UV triangles (n, 3, 2) laid on a grid: uv_use, the share of the 0 to 1 map that any face covers, and uv_overlap,
    the share of those cells that two or more faces cover. A bake into such a cell keeps one face's value for all of
    them. Faces outside 0 to 1 tile on purpose: then only uv_outside, their share of the faces."""
    fin = np.isfinite(U).all(axis=(1, 2))
    U = U[fin]
    if not len(U):
        return {}
    out = ((U < -0.001) | (U > 1.001)).any(axis=(1, 2)).mean()
    if out > 0:
        return {"uv_outside": round(float(out), 3)}
    while True:
        P = U * grid
        lo = np.maximum(np.ceil(P.min(1) - 0.5), 0).astype(np.int64)
        n = np.minimum(np.floor(P.max(1) - 0.5), grid - 1).astype(np.int64) - lo + 1
        cells = np.maximum(n[:, 0], 0) * np.maximum(n[:, 1], 0)
        if cells.sum() <= most or grid <= 64:
            break
        grid //= 2
    d = P[:, 1:] - P[:, :1]
    det = d[:, 0, 0] * d[:, 1, 1] - d[:, 0, 1] * d[:, 1, 0]
    cells[np.abs(det) < 1e-9] = 0
    hits = np.zeros(grid * grid, dtype=np.int64)
    ids = np.nonzero(cells)[0]
    ends = np.cumsum(cells[ids])
    s = 0
    while s < len(ids):  # blocks of some million cells, so a dense mesh does not fill the memory
        e = max(s + 1, int(np.searchsorted(ends, (ends[s - 1] if s else 0) + 4_000_000)))
        t = ids[s:e]
        c = cells[t]
        r = np.repeat(t, c)
        k = np.arange(len(r)) - np.repeat(np.cumsum(c) - c, c)
        x, y = lo[r, 0] + k % n[r, 0], lo[r, 1] + k // n[r, 0]
        px, py = x + 0.5 - P[r, 0, 0], y + 0.5 - P[r, 0, 1]
        b = (px * d[r, 1, 1] - py * d[r, 1, 0]) / det[r]
        a = (py * d[r, 0, 0] - px * d[r, 0, 1]) / det[r]
        m = (a > 1e-6) & (b > 1e-6) & (a + b < 1 - 1e-6)  # strictly inside: neighbours share an edge, not a cell
        hits += np.bincount(y[m] * grid + x[m], minlength=grid * grid)
        s = e
    used = int((hits > 0).sum())
    return {"uv_use": round(used / float(grid * grid), 3), "uv_overlap": round(int((hits > 1).sum()) / float(used), 3)} if used else {}


def fix_winding(obj):
    """Flip the faces that wind against their neighbours, on welded positions, without merging vertices (so UVs
    and split normals stay). Per connected part the larger surface keeps its winding. Returns faces flipped."""
    me = obj.data
    nf = len(me.polygons)
    if not nf:
        return 0
    co = np.empty(len(me.vertices) * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    span = float(np.ptp(co, axis=0).max()) if len(co) else 1.0
    _, w = np.unique(np.round(co / max(span * 1e-6, 1e-12)).astype(np.int64), axis=0, return_inverse=True)
    w = w.reshape(-1)
    nv = int(w.max()) + 1
    lt = np.empty(nf, dtype=np.int64)
    ls = np.empty(nf, dtype=np.int64)
    me.polygons.foreach_get("loop_total", lt)
    me.polygons.foreach_get("loop_start", ls)
    lv = np.empty(len(me.loops), dtype=np.int64)
    me.loops.foreach_get("vertex_index", lv)
    lw = w[lv]
    nxt = np.arange(len(lw)) + 1
    nxt[ls + lt - 1] = ls
    fl = np.repeat(np.arange(nf), lt)
    a, b = lw, lw[nxt]
    keep = a != b
    a, b, fl = a[keep], b[keep], fl[keep]
    _, inv, cnt = np.unique(np.minimum(a, b) * nv + np.maximum(a, b), return_inverse=True, return_counts=True)
    inv = inv.reshape(-1)
    order = np.argsort(inv, kind="stable")
    start = np.concatenate([[0], np.cumsum(cnt)[:-1]])[cnt == 2]
    f1, f2 = fl[order][start], fl[order][start + 1]
    d = (a < b)[order]
    same = (d[start] == d[start + 1]).astype(np.int8)  # same walk: the two faces disagree
    adj = [[] for _ in range(nf)]
    for x, y, s in zip(f1.tolist(), f2.tolist(), same.tolist()):
        if x != y:
            adj[x].append((y, s))
            adj[y].append((x, s))
    me.calc_loop_triangles()
    tv = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    tp = np.empty(len(me.loop_triangles), dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", tv)
    me.loop_triangles.foreach_get("polygon_index", tp)
    P = co[tv.reshape(-1, 3)]
    area = np.bincount(tp, weights=np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1), minlength=nf).tolist()
    flip = [-1] * nf
    out = []
    for seed in range(nf):
        if flip[seed] >= 0:
            continue
        flip[seed] = 0
        part, stack = [seed], [seed]
        while stack:
            f = stack.pop()
            for g, s in adj[f]:
                if flip[g] < 0:
                    flip[g] = flip[f] ^ s
                    part.append(g)
                    stack.append(g)
        a1 = sum(area[f] for f in part if flip[f])
        if a1 * 2 > sum(area[f] for f in part):
            out += [f for f in part if not flip[f]]
        else:
            out += [f for f in part if flip[f]]
    for f in out:
        me.polygons[f].flip()
    me.update()
    return len(out)


def smart_uv(obj, margin=2 / 1024.0):
    """Smart UV Project of a whole object; returns the margin used, None for the operator's own. The margin is the free
    edge around each island as a share of the map (2 texels at 1024 px, so 4 between islands). The operator's own SCALED
    margin grows with the number of islands: 0.02 left 3 to 7% of the map in use on characters of 1,000 islands, where
    this leaves 32 to 39%. With too many islands the packer leaves the map or shrinks them to nothing, so the margin is
    cut until they fit. From some 100,000 units of size on none does (Blender 5.2): then SCALED after all, a narrow one."""
    select_only([obj], obj)
    me = obj.data

    def unwrap(gap, method):
        """Share of the map that the faces fill, 0 when they leave it."""
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=gap, margin_method=method)
        bpy.ops.object.mode_set(mode="OBJECT")
        me.calc_loop_triangles()
        tl = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
        me.loop_triangles.foreach_get("loops", tl)
        uv = np.empty(len(me.loops) * 2, dtype=np.float64)
        me.uv_layers.active.data.foreach_get("uv", uv)
        U = uv.reshape(-1, 2)[tl.reshape(-1, 3)]
        d, e = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]
        return 0.5 * np.abs(d[:, 0] * e[:, 1] - d[:, 1] * e[:, 0]).sum() if U.min() > -0.001 and U.max() < 1.001 else 0.0

    if not me.polygons:
        return margin
    tries = [(margin / 4 ** k, "FRACTION") for k in range(4)] + [(0.003, "SCALED")]
    got = []
    for t in tries:
        got.append(unwrap(*t))
        if got[-1] > 0.05:
            return t[0] if t[1] == "FRACTION" else None
    if max(got) < 1e-5:
        return None
    best = next(k for k, a in enumerate(got) if a >= 0.8 * max(got))  # one long thin strip fills little whatever the gap
    if best < len(tries) - 1:
        unwrap(*tries[best])
    return tries[best][0] if tries[best][1] == "FRACTION" else None


def topology_total(reps):
    """One report for the file: counts summed, poles merged, UV spread of the worst object that holds at least
    2% of the surface (each object has its own UV space)."""
    reps = [r for r in reps if r]
    if not reps:
        return {}
    tot = {k: sum(r[k] for r in reps) for k in ("tris", "quads", "ngons", "winding_mismatch", "duplicate_faces",
                                                 "zero_area_faces", "loose_edges", "loose_verts")}
    faces = tot["tris"] + tot["quads"] + tot["ngons"]
    tot["quad_share"] = round(tot["quads"] / float(faces), 3) if faces else 0.0
    poles = {}
    for r in reps:
        for k, c in r["poles"].items():
            poles[k] = poles.get(k, 0) + c
    tot["poles"] = dict(sorted(poles.items(), key=lambda kv: int(kv[0])))
    tot["max_pole_valence"] = max(r["max_pole_valence"] for r in reps)
    area = sum(r["area"] for r in reps) or 1.0
    uv = [r for r in reps if r.get("uv_spread") and r["area"] >= 0.02 * area]
    if uv:
        worst = max(uv, key=lambda r: r["uv_spread"])
        tot.update(uv_spread=worst["uv_spread"], uv_texel_p5=worst["uv_texel_p5"], uv_texel_p95=worst["uv_texel_p95"])
    big = [r for r in reps if r["area"] >= 0.02 * area]
    for k in ("uv_overlap", "uv2_overlap", "uv_outside"):  # the worst object
        got = [r[k] for r in big if r.get(k) is not None]
        if got:
            tot[k] = max(got)
    if big and max(big, key=lambda r: r["area"]).get("uv_use") is not None:  # the largest object
        tot["uv_use"] = max(big, key=lambda r: r["area"])["uv_use"]
    return tot


def select_only(objs, active=None):
    for o in bpy.context.scene.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)


def flatten_hierarchy():
    """Clear parents keeping world transforms (glTF and FBX often put the axis fix on a parent empty),
    switch to Euler rotation, apply transforms, delete non-mesh objects."""
    meshes = mesh_objects()
    for o in meshes:
        o.rotation_mode = "XYZ"
    select_only(meshes)
    if meshes:
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        bpy.ops.object.make_single_user(object=True, obdata=True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.context.scene.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.context.view_layer.update()
    return mesh_objects()


def join_all(name="joined"):
    meshes = mesh_objects()
    if not meshes:
        raise ValueError("no mesh objects")
    select_only(meshes, meshes[0])
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    return obj


def apply_modifier(obj, mod):
    select_only([obj], obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def transform_mesh(obj, scale=1.0, offset=(0, 0, 0)):
    obj.data.transform(Matrix.Translation(Vector(offset)) @ Matrix.Scale(scale, 4))
    obj.data.update()


def keep_largest_part(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    labels = islands(len(bm.verts), [(e.verts[0].index, e.verts[1].index) for e in bm.edges])
    sizes = {}
    for lab in labels:
        sizes[lab] = sizes.get(lab, 0) + 1
    if len(sizes) > 1:
        keep = max(sizes, key=sizes.get)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if labels[v.index] != keep], context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    return len(sizes)


def cleanup(obj, merge=0.0):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if merge > 0:
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bad = [e for e in bm.edges if not e.is_manifold]
    if bad:
        bmesh.ops.holes_fill(bm, edges=bad, sides=64)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def decimate_to(obj, max_tris):
    obj.data.calc_loop_triangles()
    tris = len(obj.data.loop_triangles)
    if max_tris and tris > max_tris:
        m = obj.modifiers.new("pw_decimate", "DECIMATE")
        m.decimate_type = "COLLAPSE"
        m.ratio = max(0.001, max_tris / float(tris))
        m.use_collapse_triangulate = True
        apply_modifier(obj, m)
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


# -- clean-first decimation and its verify gate
# After RemeshingAgent (arXiv:2611.20533), written fresh from the paper's description: weld seam duplicates and
# drop dust components before collapsing, then check the result against the input and retry the weld distance.

WELD_LADDER = (1e-3, 3e-4, 1e-4, 1e-6, 3e-3)  # fractions of the bounding diagonal; the chosen --weld goes first


def world_tris(objs):
    """All objects' loop triangles in world space: (corners (n, 3, 3) float64)."""
    out = []
    for o in objs:
        me = o.data
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        if not nt:
            continue
        tv = np.empty(nt * 3, dtype=np.int64)
        me.loop_triangles.foreach_get("vertices", tv)
        out.append(world_coords(o, me)[tv.reshape(-1, 3)])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def tri_metrics(T, span=None):
    """Faces, boundary and non-manifold edges and connected parts of a triangle soup, on positions welded at 1e-6
    of the span (the way inspect counts them: glTF splits vertices at UV seams and hard edges)."""
    nt = len(T)
    if not nt:
        return {"faces": 0, "boundary_edges": 0, "non_manifold_edges": 0, "components": 0}
    co = T.reshape(-1, 3)
    span = span or float(np.ptp(co, axis=0).max()) or 1.0
    _, w = np.unique(np.round(co / (span * 1e-6)).astype(np.int64), axis=0, return_inverse=True)
    t = w.reshape(-1, 3)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    ue, counts = np.unique(e, axis=0, return_counts=True)
    labels = np.asarray(islands(int(w.max()) + 1, ue.tolist()))
    return {"faces": int(nt), "boundary_edges": int((counts == 1).sum()), "non_manifold_edges": int((counts > 2).sum()),
            "components": int(len(np.unique(labels[np.unique(t)])))}


def area_samples(T, n, seed=11):
    """n points on the surface, area-weighted."""
    if not len(T):
        return np.zeros((0, 3))
    a = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
    rng = np.random.default_rng(seed)
    idx = rng.choice(len(T), n, p=a / a.sum()) if a.sum() > 0 else rng.integers(0, len(T), n)
    r1, r2 = rng.random(n), rng.random(n)
    s = np.sqrt(r1)
    u, v = 1 - s, s * (1 - r2)
    P = T[idx]
    return P[:, 0] * u[:, None] + P[:, 1] * v[:, None] + P[:, 2] * (1 - u - v)[:, None]


def tri_bvh(T):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons(T.reshape(-1, 3).tolist(), np.arange(len(T) * 3).reshape(-1, 3).tolist())


def mean_dist(points, bvh):
    d = []
    for p_ in points.tolist():
        hit = bvh.find_nearest(p_)
        if hit[0] is not None:
            d.append(hit[3])
    return float(np.mean(d)) if d else math.inf


def chamfer(Ta, bvh_a, Tb, diag, n=20000):
    """Symmetric mean point-to-surface distance between two meshes, over the input's bounding diagonal."""
    if not len(Tb):
        return math.inf
    d = 0.5 * (mean_dist(area_samples(Ta, n), tri_bvh(Tb)) + mean_dist(area_samples(Tb, n, seed=12), bvh_a))
    return round(d / diag, 6)


def weld_and_dust(objs, weld_dist, dust_faces):
    """Weld vertices closer than weld_dist, dissolve faces that collapsed, then delete connected parts with fewer
    than dust_faces faces (never an object's largest). Merging keeps per-loop UVs. Returns counts."""
    welded = dust = 0
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        n0 = len(bm.verts)
        if weld_dist > 0:
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld_dist)
            bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=weld_dist * 1e-3)
        welded += n0 - len(bm.verts)
        if dust_faces > 0 and len(bm.faces):
            bm.verts.index_update()
            labels = islands(len(bm.verts), [(e.verts[0].index, e.verts[1].index) for e in bm.edges])
            size = {}
            for f in bm.faces:
                k = labels[f.verts[0].index]
                size[k] = size.get(k, 0) + 1
            big = max(size, key=size.get)
            kill = [f for f in bm.faces if labels[f.verts[0].index] != big and size[labels[f.verts[0].index]] < dust_faces]
            if kill:
                bmesh.ops.delete(bm, geom=kill, context="FACES")
                loose = [v for v in bm.verts if not v.link_faces]
                if loose:
                    bmesh.ops.delete(bm, geom=loose, context="VERTS")
                dust += len(kill)
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
    return {"verts_welded": welded, "dust_faces_removed": dust}


def decimate_objs(objs, target_total, passes=3):
    """Collapse every object in proportion until the total is within 5% of target_total (collapse can stop short
    once seams are welded, so it repeats up to passes times)."""
    for _ in range(passes):
        total = sum(len(o.data.loop_triangles) for o in objs if o.data.calc_loop_triangles() is None)
        if total <= target_total * 1.05:
            break
        for o in objs:
            o.data.calc_loop_triangles()
            n = len(o.data.loop_triangles)
            decimate_to(o, max(int(n * target_total / float(total)), 4))
    return sum(len(o.data.loop_triangles) for o in objs if o.data.calc_loop_triangles() is None)


def judge(m, inp, target, max_chamfer, band=0.2):
    """Failed checks of one try against the input: faces in band, no new open or non-manifold edges, no new
    parts, Chamfer under max_chamfer."""
    fails = []
    if not (target * (1 - band) <= m["faces"] <= target * (1 + band)):
        fails.append("faces %d outside %d +-%d%%" % (m["faces"], target, round(band * 100)))
    for k in ("boundary_edges", "non_manifold_edges", "components"):
        if m[k] > inp[k]:
            fails.append("%s %d > input %d" % (k, m[k], inp[k]))
    if m["chamfer"] > max_chamfer:
        fails.append("chamfer %.5f > %.5f" % (m["chamfer"], max_chamfer))
    return fails


def clean_decimate(objs, target, p):
    """--clean-first [--verify]: weld + dust, then decimate; with verify, measure each try against the input and
    walk the weld ladder until one passes, keeping the best. Returns (objs, report)."""
    T_in = world_tris(objs)
    span = float(np.ptp(T_in.reshape(-1, 3), axis=0).max()) if len(T_in) else 1.0
    diag = float(np.linalg.norm(np.ptp(T_in.reshape(-1, 3), axis=0))) if len(T_in) else 1.0
    dust_faces = float(p.get("dust", 0.001)) * len(T_in)
    first = float(p.get("weld", 1e-3))
    ladder = [first] + [w for w in WELD_LADDER if abs(w - first) > 1e-12] if p.get("verify") else [first]
    rep = {"weld_ladder": ladder, "dust_faces_below": int(dust_faces), "target": int(target)}
    verify = bool(p.get("verify"))
    if verify:
        inp = tri_metrics(T_in, span)
        bvh_in = tri_bvh(T_in)
        rep["input"] = inp
        max_ch = float(p.get("max_chamfer") or 0.005)
        rep["max_chamfer"] = max_ch
    originals = {o.name: o.data.copy() for o in objs}
    tries, best = [], None
    for i, wf in enumerate(ladder):
        if i:
            for o in objs:
                old = o.data
                o.data = originals[o.name].copy()
                bpy.data.meshes.remove(old)
        t1 = time.time()
        row = {"weld": wf}
        row.update(weld_and_dust(objs, wf * diag, dust_faces))
        decimate_objs(objs, target)
        if verify:
            T = world_tris(objs)
            row.update(tri_metrics(T, span))
            row["chamfer"] = chamfer(T_in, bvh_in, T, diag)
            row["fails"] = judge(row, inp, target, max_ch)
            row["seconds"] = round(time.time() - t1, 2)
            # budget and shape first (a torn-free mesh that missed the budget or melted is no use), then topology
            shape = sum(f.startswith(("faces", "chamfer")) for f in row["fails"])
            excess = sum(max(0, row[k] - inp[k]) for k in ("boundary_edges", "non_manifold_edges", "components"))
            key = (shape, len(row["fails"]), excess, row["chamfer"])
            if best is None or key < best[0]:
                best = (key, i, {o.name: o.data.copy() for o in objs})
        tries.append(row)
        if not verify or not row["fails"]:
            break
    if verify:
        _, bi, keep = best
        for o in objs:
            old = o.data
            o.data = keep[o.name]
            bpy.data.meshes.remove(old)
        rep.update(tries=tries, chosen=bi, ok=not tries[bi]["fails"])
    else:
        rep.update(tries=tries)
    for m in originals.values():
        bpy.data.meshes.remove(m)
    return objs, rep


# -- actions

def act_inspect(p):
    t0 = time.time()
    objs = load(p["file"])
    deep = p.get("deep", True)
    dg = bpy.context.evaluated_depsgraph_get()
    rows, topo = [], []
    for o in objs:
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        rows.append(mesh_stats(o, me, deep))
        if p.get("topology"):
            t = topology_report(me)
            topo.append(t)
            rows[-1]["topology"] = {k: v for k, v in t.items() if k != "area"}
        oe.to_mesh_clear()
    lo, hi = bounds(objs)
    dims = [hi[i] - lo[i] for i in range(3)]
    images = []
    for img in bpy.data.images:
        if img.type == "IMAGE":
            images.append({"name": img.name, "size": list(img.size), "colorspace": img.colorspace_settings.name,
                           "loaded": bool(img.size[0] and img.size[1])})
    rows.sort(key=lambda r: -r["tris"])
    tot = lambda k: sum(r.get(k, 0) for r in rows)
    res = {
        "file": p["file"], "objects": len(rows), "tris": tot("tris"), "verts": tot("verts"),
        "bbox_min": [round(v, 5) for v in lo], "bbox_max": [round(v, 5) for v in hi],
        "dims": [round(v, 5) for v in dims],
        "units_note": "Blender units; metres unless the source used other units (an STL in mm reads as 1000x too big)",
        "materials": sorted({m for r in rows for m in r["materials"]}),
        "images": images, "max_image_px": max([max(i["size"]) for i in images] or [0]),
        "uv_missing": [r["name"] for r in rows if not r["uv_layers"]][:20],
        "armatures": len([o for o in bpy.data.objects if o.type == "ARMATURE"]),
        "actions": len(bpy.data.actions),
        "bones": sorted(b.name for o in bpy.data.objects if o.type == "ARMATURE" for b in o.data.bones),
        "fps": round(bpy.context.scene.render.fps / bpy.context.scene.render.fps_base, 4),
        "clips": {act.name: round((act.frame_range[1] - act.frame_range[0]) * bpy.context.scene.render.fps_base
                                  / bpy.context.scene.render.fps, 4) for act in bpy.data.actions},
        "cameras": len([o for o in bpy.data.objects if o.type == "CAMERA"]),
        "lights": len([o for o in bpy.data.objects if o.type == "LIGHT"]),
        "unapplied_scale": [r["name"] for r in rows if any(abs(s - 1) > 1e-4 for s in r["scale"])][:20],
        "seconds": round(time.time() - t0, 2),
    }
    if deep:
        res.update({"boundary_edges": tot("boundary_edges"), "non_manifold_edges": tot("non_manifold_edges"),
                    "parts": tot("parts"),
                    "watertight": all(r.get("boundary_edges", 1) == 0 and r.get("non_manifold_edges", 1) == 0 for r in rows) and bool(rows)})
        if res["watertight"]:
            res["volume"] = round(sum(r.get("volume", 0) for r in rows), 6)
            res["inside_out"] = [r["name"] for r in rows if r.get("inside_out")]
    res["object_rows"] = rows[: p.get("max_rows", 25)]
    if p["file"].lower().endswith(".fbx"):
        facts = fbx_facts(p["file"])
        if facts:
            res["fbx"] = facts
    if p.get("topology"):
        res["topology"] = topology_total(topo)
    if p.get("interior"):
        t1 = time.time()
        flags, vox = interior_faces(objs, int(p.get("interior_grid", 256)))
        res["interior_faces"] = int(sum(int(f.sum()) for f in flags.values()))
        res["interior_note"] = "faces no path from outside reaches (voxel %.4g, %.2f s); convert --drop-interior removes them" % (vox, time.time() - t1)
    if p.get("thickness_min"):
        res["thickness"] = wall_thickness(objs, float(p["thickness_min"]), int(p.get("thickness_samples", 20000)))
    return res


def wall_thickness(objs, minimum, samples=20000, seed=7):
    """Local wall thickness by inward rays, the method of Blender's 3D-Print Toolbox thickness check:
    from points on the surface, cast a ray along the inward normal and measure where it leaves the solid
    (the first hit on a face pointing the same way). Points are spread over the surface by area, so
    `thin_fraction` is the share of the surface thinner than `minimum`. Units are the file's."""
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    verts, tris = [], []
    for o in objs:
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        me.calc_loop_triangles()
        mw, base = o.matrix_world, len(verts)
        verts.extend(mw @ v.co for v in me.vertices)
        tris.extend(tuple(base + i for i in t.vertices) for t in me.loop_triangles)
        oe.to_mesh_clear()
    if not tris:
        return {"status": "unchecked", "detail": "no faces"}
    tree = BVHTree.FromPolygons(verts, tris, all_triangles=True)
    v = np.array([tuple(x) for x in verts], dtype=np.float64)
    t = np.array(tris, dtype=np.int64)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    cross = np.cross(b - a, c - a)
    area2 = np.linalg.norm(cross, axis=1)
    keep = area2 > 1e-18
    if not keep.any():
        return {"status": "unchecked", "detail": "degenerate faces only"}
    normals = np.zeros_like(cross)
    normals[keep] = cross[keep] / area2[keep, None]
    rng = np.random.default_rng(seed)
    n = int(min(samples, max(len(t), 1) * 4))
    pick = rng.choice(len(t), size=n, p=area2 / area2.sum())
    r1, r2 = rng.random(n), rng.random(n)
    flip = r1 + r2 > 1
    r1[flip], r2[flip] = 1 - r1[flip], 1 - r2[flip]
    pts = a[pick] + (b[pick] - a[pick]) * r1[:, None] + (c[pick] - a[pick]) * r2[:, None]
    diag = float(np.linalg.norm(v.max(axis=0) - v.min(axis=0))) or 1.0
    eps, reach = diag * 1e-6, minimum * 4.0
    depth = np.full(n, np.inf)
    for i in range(n):
        nrm = normals[pick[i]]
        if not nrm.any():
            continue
        d = Vector(-nrm)
        origin = Vector(pts[i]) + d * eps
        travelled = 0.0
        for _ in range(8):  # step past faces that point back at the ray (internal or overlapping shells)
            hit, hn, idx, dist = tree.ray_cast(origin, d, reach - travelled)
            if hit is None:
                break
            travelled += dist
            if hn.dot(d) > 0:
                depth[i] = travelled + eps
                break
            origin = hit + d * eps
    thin = depth < minimum
    finite = depth[np.isfinite(depth)]
    res = {"minimum": minimum, "samples": n, "thin_fraction": round(float(thin.mean()), 4),
           "thinnest": round(float(finite.min()), 4) if finite.size else None,
           "p05": round(float(np.percentile(finite, 5)), 4) if finite.size else None,
           "method": "inward rays from %d surface points, area-weighted" % n}
    spots = []
    for i in np.argsort(depth)[:200]:
        if not thin[i]:
            break
        p_ = pts[i]
        if all(np.linalg.norm(p_ - np.array(s["at"])) > minimum * 5 for s in spots):
            spots.append({"at": [round(float(x), 3) for x in p_], "thickness": round(float(depth[i]), 3)})
        if len(spots) == 5:
            break
    res["thin_spots"] = spots
    return res


VIEW_DIRS = {
    "front": (0, -1, 0), "back": (0, 1, 0), "right": (1, 0, 0), "left": (-1, 0, 0),
    "top": (0, 0, 1), "bottom": (0, 0, -1), "iso": (-1, -1, 0.8), "iso_back": (1, 1, 0.8),
}


def setup_render(p):
    sc = bpy.context.scene
    engines = [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items]
    want = {"workbench": "BLENDER_WORKBENCH", "eevee": "BLENDER_EEVEE", "cycles": "CYCLES"}[p.get("engine", "workbench")]
    if want not in engines:
        want = next((e for e in engines if e.startswith(want)), "BLENDER_WORKBENCH")
    sc.render.engine = want
    size = int(p.get("size", 640))
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.film_transparent = False
    if sc.world is None:
        sc.world = bpy.data.worlds.new("pw_world")
    sc.world.color = (0.82, 0.83, 0.85)
    if want == "BLENDER_WORKBENCH":
        sh = sc.display.shading
        sh.light = "STUDIO"
        sh.color_type = {"clay": "SINGLE", "material": "MATERIAL", "texture": "TEXTURE"}[p.get("color", "clay")]
        sh.single_color = (0.72, 0.70, 0.66)
        sh.show_cavity = True
        sh.cavity_type = "BOTH"
        sh.show_object_outline = True
        sh.show_specular_highlight = True
        sh.show_shadows = True  # without cast shadows, flat roofs vanish into flat ground in a top view
        sh.shadow_intensity = 0.45
        sc.display.light_direction = (0.45, -0.35, 0.82)
        sc.display.shadow_shift = 0.1
    elif want == "CYCLES":
        sc.cycles.samples = int(p.get("samples", 32))
    if want != "BLENDER_WORKBENCH" and not any(o.type == "LIGHT" for o in sc.objects):
        sun = bpy.data.objects.new("pw_sun", bpy.data.lights.new("pw_sun", "SUN"))
        sun.data.energy = 3.0
        sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
        sc.collection.objects.link(sun)
        sc.world.use_nodes = True
        bg = sc.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[1].default_value = 0.6
    return size


def scale_cavity(radius):
    """Workbench's world-space cavity distance is in scene units: scale it to the model, or a model in
    millimetres (hundreds of units) gets no ambient occlusion and flat roofs vanish into flat ground."""
    sc = bpy.context.scene
    if sc.render.engine == "BLENDER_WORKBENCH":
        sc.display.matcap_ssao_distance = radius * 0.04
        sc.display.matcap_ssao_attenuation = 1.0
        sh = sc.display.shading
        sh.cavity_ridge_factor = sh.cavity_valley_factor = 1.25
        sh.curvature_ridge_factor = sh.curvature_valley_factor = 1.25


def auto_views(objs, n, fixed, samples=6000):
    """--views auto:N. harvestwright: hsl-cover https://github.com/humansensinglab/CoVeR tier - 2026-12-01"""
    from pw import fib_dirs, view_name, cover_pick, cover_cum
    T = world_tris(objs)
    a = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    ar = np.linalg.norm(a, axis=1)
    T, a, ar = T[ar > 0], a[ar > 0], ar[ar > 0]
    rng = np.random.default_rng(7)
    i = rng.choice(len(T), samples, p=ar / ar.sum())
    r, r2 = np.sqrt(rng.random(samples))[:, None], rng.random(samples)[:, None]
    nrm = a[i] / ar[i][:, None]
    pts = T[i, 0] * (1 - r) + T[i, 1] * r * (1 - r2) + T[i, 2] * r * r2
    eps, bvh = float(np.ptp(T, axis=(0, 1)).max()) * 1e-4, tri_bvh(T)
    dirs = [Vector(VIEW_DIRS["front"]).normalized()] + [Vector(d) for d in fib_dirs()] + [Vector(VIEW_DIRS[v]).normalized() for v in fixed]
    sets = []
    for d in dirs:  # two-sided, as the clay render shows back faces: a plane is seen from above and below
        c = nrm @ np.array(d)
        sets.append({j for j in np.nonzero(abs(c) > 0.02)[0].tolist() if bvh.ray_cast(Vector(pts[j] + nrm[j] * eps * np.sign(c[j])), d)[0] is None})
    ch, cov = cover_pick(sets, n, k=65)
    views = [("~" + view_name(tuple(dirs[j])) if k else "front", tuple(dirs[j])) for k, j in enumerate(ch)]
    return views, {"views": ["%s %s%%" % (v[0], c) for v, c in zip(views, cov)], "percent": cov[-1],
                   "fixed": dict(zip(fixed, cover_cum(sets, range(65, 65 + len(fixed))))), "count": len(ch),
                   "fixed_each": {v: cover_cum(sets, [65 + k])[0] for k, v in enumerate(fixed)}}


def act_render(p):
    objs = load(p["file"])
    if not objs:
        raise ValueError("no mesh objects to render")
    out = p["out"]
    os.makedirs(out, exist_ok=True)
    size = setup_render(p)
    lo, hi = bounds(objs)
    if p.get("cull"):
        # what a game or web engine shows: back faces culled, so holes and flipped faces read as background
        bpy.context.scene.display.shading.show_backface_culling = True
        for m in bpy.data.materials:
            m.use_backface_culling = True
    if p.get("mannequin"):
        objs = objs + add_mannequin(lo, hi, float(p["mannequin"]))
        lo, hi = bounds(objs)
    c = Vector([(lo[i] + hi[i]) / 2 for i in range(3)])
    ext = Vector([hi[i] - lo[i] for i in range(3)])
    radius = max(ext.length / 2, 1e-6)
    scale_cavity(radius)
    corners = [Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    sc = bpy.context.scene
    cam_data = bpy.data.cameras.new("pw_cam")
    cam = bpy.data.objects.new("pw_cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    shots, cover = [], None
    views = p.get("views", ["front", "right", "back", "left", "top", "iso"])
    m = re.match(r"auto(?::(\d+))?$", views[0]) if len(views) == 1 else None
    if m:
        if not 1 <= int(m.group(1) or 3) <= 16:
            raise ValueError("--views auto:N takes N from 1 to 16")
        views, cover = auto_views(objs, int(m.group(1) or 3), ["front", "right", "back", "left", "top", "iso"])
    for k, view in enumerate(views):
        if isinstance(view, tuple):
            view, d = view[0], Vector(view[1])
        elif view not in VIEW_DIRS:
            raise ValueError("unknown view %s (known: %s, auto:N)" % (view, ", ".join(VIEW_DIRS)))
        else:
            d = Vector(VIEW_DIRS[view]).normalized()
        rot = (-d).to_track_quat("-Z", "Y")
        cam.rotation_euler = rot.to_euler()
        ortho = view not in ("iso", "iso_back") or p.get("ortho_iso", False)
        if ortho:
            cam_data.type = "ORTHO"
            m = rot.to_matrix()
            right, up = m.col[0], m.col[1]
            w = max(abs((q - c).dot(right)) for q in corners) * 2
            h = max(abs((q - c).dot(up)) for q in corners) * 2
            cam_data.ortho_scale = max(w, h, 1e-6) * 1.08
            cam.location = c + d * (radius * 4 + 1)
            cam_data.clip_end = radius * 10 + 10
        else:
            cam_data.type = "PERSP"
            cam_data.lens = 50
            fov = 2 * math.atan(36 / 2 / 50)
            cam.location = c + d * (radius / math.sin(fov / 2) * 1.05)
            cam_data.clip_end = radius * 20 + 10
        cam_data.clip_start = max(radius / 1000, 1e-4)
        path = os.path.join(out, "view_%s.png" % (view if not cover else "%d%s" % (k + 1, view.replace("~", "_"))))
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        shot = {"view": view, "path": path, "projection": "ortho" if ortho else "perspective"}
        if ortho:
            shot["metres_per_px"] = round(cam_data.ortho_scale / size, 6)
        shots.append(shot)
    res = {"shots": shots, "dims": [round(v, 5) for v in ext], "engine": sc.render.engine}
    if cover:
        res["coverage"] = cover
    if p.get("sheet", True) and len(shots) > 1 and np is not None:
        res["sheet"] = stitch([s["path"] for s in shots], os.path.join(out, "sheet.png"), min(int(p.get("cols", 3)), len(shots)))
    return res


def act_worldmask(p):
    """Silhouette masks through orthographic cameras pinned to each reference's world window: ortho scale is the
    picture's width in metres, the axis column and ground row fix where world x=0 and z=0 fall. Nothing is
    recentred or rescaled, so a model too short or off axis shows as missing area. Flat black on transparent film,
    rendered `ss` times larger, box-averaged and thresholded at 0.5 back to the reference size."""
    objs = load(p["file"])
    if not objs:
        raise ValueError("no mesh objects to render")
    if np is None:
        raise ValueError("worldmask needs numpy in Blender's Python")
    out = p["out"]
    os.makedirs(out, exist_ok=True)
    sc = bpy.context.scene
    engines = [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_WORKBENCH" if "BLENDER_WORKBENCH" in engines else engines[0]
    sc.render.film_transparent = True
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sh = sc.display.shading
    sh.light = "FLAT"
    sh.color_type = "SINGLE"
    sh.single_color = (0, 0, 0)
    sh.show_cavity = sh.show_shadows = sh.show_object_outline = sh.show_specular_highlight = False
    sc.display.render_aa = "OFF"
    lo, hi = bounds(objs)
    radius = max(Vector([hi[i] - lo[i] for i in range(3)]).length, 1.0)
    cam_data = bpy.data.cameras.new("pw_wcam")
    cam = bpy.data.objects.new("pw_wcam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam_data.type = "ORTHO"
    cam_data.sensor_fit = "HORIZONTAL"
    ss = max(1, int(p.get("ss", 4)))
    masks = []
    for v in p["views"]:
        view, w, h, m = v["view"], int(v["w"]), int(v["h"]), float(v["m_per_px"])
        if view not in VIEW_DIRS:
            raise ValueError("unknown view %s" % view)
        d = Vector(VIEW_DIRS[view]).normalized()
        rot = (-d).to_track_quat("-Z", "Y")
        cam.rotation_euler = rot.to_euler()
        mat = rot.to_matrix()
        right, up = mat.col[0], mat.col[1]
        centre = right * ((w / 2 - float(v["axis_col"])) * m) + up * ((float(v["ground_row"]) - h / 2) * m)
        cam.location = centre + d * (radius * 4 + 1)
        cam_data.ortho_scale = w * m
        cam_data.clip_start = 1e-4
        cam_data.clip_end = radius * 10 + 10
        sc.render.resolution_x, sc.render.resolution_y = w * ss, h * ss
        big = os.path.join(out, "_ss_%s.png" % view)
        sc.render.filepath = big
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(big, check_existing=False)
        a = np.array(img.pixels[:], dtype=np.float32).reshape(h * ss, w * ss, 4)[:, :, 3]
        bpy.data.images.remove(img)
        os.remove(big)
        on = a.reshape(h, ss, w, ss).mean(axis=(1, 3)) >= 0.5  # rows bottom up, as Blender stores them
        px = np.zeros((h, w, 4), dtype=np.float32)
        px[on, 3] = 1.0
        mimg = bpy.data.images.new("pw_mask_" + view, w, h, alpha=True)
        mimg.pixels[:] = px.ravel().tolist()
        path = os.path.join(out, "mask_%s.png" % view)
        mimg.filepath_raw = path
        mimg.file_format = "PNG"
        mimg.save()
        bpy.data.images.remove(mimg)
        masks.append({"view": view, "path": path, "ortho_scale": round(w * m, 6), "subject_px": int(on.sum())})
    return {"masks": masks, "supersample": ss}


def act_match(p):
    """Render a model from the camera of an existing picture, RGBA, so it can be pasted into it.

    The picture's camera is unknown, so fix the lens and the horizon row, then pose the model in camera space:
    the local anchor point (a hand's grip) lands on anchor_px at the guessed depth, and the local aim point (a
    tip) lands exactly on aim_px. The model's forward axis is +X and up is +Z; up stays as near world up as the
    aim allows, then roll turns it about the forward axis."""
    objs = load(p["file"])
    if not objs:
        raise ValueError("no mesh objects to render")
    sc = bpy.context.scene
    W, H = (int(v) for v in p["size"])
    lens = float(p.get("lens", 35.0))
    f_px = W * lens / 36.0
    horizon = p.get("horizon")
    pitch = math.atan(((horizon if horizon is not None else H / 2) - H / 2) / f_px)
    cam_data = bpy.data.cameras.new("pw_match")
    cam_data.lens, cam_data.sensor_width, cam_data.sensor_fit = lens, 36.0, "HORIZONTAL"
    cam_data.clip_start = 0.01
    cam = bpy.data.objects.new("pw_match", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.rotation_euler = (math.pi / 2 + pitch, 0, 0)
    bpy.context.view_layer.update()
    R = cam.matrix_world.to_3x3()

    def ray(px, py):
        return (R @ Vector(((px - W / 2) / f_px, -(py - H / 2) / f_px, -1.0))).normalized()

    def project(q):
        d = R.transposed() @ (q - cam.location)
        return [round(W / 2 + f_px * d.x / -d.z, 1), round(H / 2 - f_px * d.y / -d.z, 1)]

    anchor_l, aim_l = Vector(p["anchor_local"]), Vector(p["aim_local"])
    off = aim_l - anchor_l
    if off.x <= 0:
        raise ValueError("aim_local must lie ahead of anchor_local along +X (the model's forward axis)")
    G = ray(*p["anchor_px"]) * float(p.get("depth", 3.0))
    rt = ray(*p["aim_px"])
    up_w = Vector((0, 0, 1))
    roll = math.radians(float(p.get("roll", 0.0)))

    def frame(u):
        v = (up_w - up_w.dot(u) * u)
        if v.length < 1e-6:
            raise ValueError("the aim points straight up or down; give a different aim_px or depth")
        v = Matrix.Rotation(roll, 3, u) @ v.normalized()
        return v, u.cross(v)

    u = (rt * (G.length + off.length) - G).normalized()
    for _ in range(60):  # fixed point: the axis direction that puts the (off-axis) aim point on its ray
        v, w = frame(u)
        lateral = v * off.z + w * off.y
        b = rt.dot(lateral + G)
        disc = b * b - ((lateral + G).length_squared - off.x ** 2)
        if disc < 0:
            raise ValueError("no pose reaches aim_px from anchor_px at this depth; try a larger depth")
        u = (rt * (b + math.sqrt(disc)) - lateral - G).normalized()
    v, w = frame(u)
    M = Matrix.Translation(G) @ Matrix((u, w, v)).transposed().to_4x4() @ Matrix.Translation(-anchor_l)
    root = bpy.data.objects.new("pw_match_root", None)
    sc.collection.objects.link(root)
    for o in sc.objects:
        if o.parent is None and o not in (cam, root) and o.type != "LIGHT":
            o.parent = root
    root.matrix_world = M
    bpy.context.view_layer.update()

    if not p.get("keep_lights") or not any(o.type == "LIGHT" for o in sc.objects):
        for o in [o for o in sc.objects if o.type == "LIGHT"]:
            bpy.data.objects.remove(o)
        sun = bpy.data.objects.new("pw_key", bpy.data.lights.new("pw_key", "SUN"))
        sun.data.energy = float(p.get("sun_energy", 3.0))
        sun.data.angle = math.radians(12)
        sd = Vector(p.get("sun_dir", (-0.8, 0.6, 0.25))).normalized()  # direction TO the light, world axes
        sun.rotation_euler = (-sd).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(sun)
    if sc.world is None:
        sc.world = bpy.data.worlds.new("pw_world")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (*p.get("world_rgb", (0.32, 0.30, 0.27)), 1)
        bg.inputs[1].default_value = float(p.get("world_strength", 0.6))
    engines = [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "CYCLES" if p.get("engine", "cycles") == "cycles" else next(e for e in engines if e.startswith("BLENDER_EEVEE"))
    if sc.render.engine == "CYCLES":
        sc.cycles.device = "GPU" if p.get("gpu") else "CPU"  # CPU by default: the GPU is often busy (training, video)
        sc.cycles.samples = int(p.get("samples", 128))
        sc.cycles.use_denoising = True
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    sc.render.filepath = os.path.abspath(p["out"])  # relative render paths do not land in the working folder
    bpy.ops.render.render(write_still=True)
    aim_w = M @ aim_l
    return {"out": sc.render.filepath, "aim_lands": project(aim_w), "aim_px": list(p["aim_px"]),
            "anchor_lands": project(M @ anchor_l), "aim_depth_m": round((aim_w - cam.location).length, 3),
            "forward_pitch_deg": round(math.degrees(math.asin(max(-1, min(1, u.z)))), 2),
            "forward_yaw_deg": round(math.degrees(math.atan2(u.x, u.y)), 2), "f_px": round(f_px, 1)}


def stitch(paths, out, cols):
    imgs = [bpy.data.images.load(pth) for pth in paths]
    w, h = imgs[0].size
    rows = (len(imgs) + cols - 1) // cols
    sheet = np.ones((rows * h, cols * w, 4), dtype=np.float32)
    for i, img in enumerate(imgs):
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, 4)
        r, cidx = divmod(i, cols)
        y0 = (rows - 1 - r) * h  # Blender pixel rows run bottom-up
        sheet[y0:y0 + h, cidx * w:(cidx + 1) * w] = px
    im = bpy.data.images.new("pw_sheet", cols * w, rows * h, alpha=True)
    im.pixels.foreach_set(sheet.ravel())
    im.filepath_raw = out
    im.file_format = "PNG"
    im.save()
    return {"path": out, "layout": "%d columns, row-major in the order of shots" % cols}


EXPORT_NOTES = {}


# harvestwright: mind-melding-unity-and-blender-for Grey, Mind-Melding Unity and Blender, ch. 6, 7, 13 tier A 2027-01-02
@contextlib.contextmanager
def mended_fbx_bake():
    """Blender's FBX "Apply Transform" puts the child of a child in the wrong place: to find a child's place it asks
    for the parent's own matrix, and gets it with the grandparent's correction already in it (or, below a bone, with the
    bone's length). While this is open that question is answered with the plain matrix. Seen in Blender 3.6 and 5.2."""
    from io_scene_fbx import fbx_utils
    wrap = fbx_utils.ObjectWrapper
    old = wrap.fbx_object_matrix

    def matrix(self, scene_data, rest=False, local_space=False, global_space=False):
        if local_space and self.use_bake_space_transform(scene_data):
            return self.matrix_local @ scene_data.settings.global_matrix_inv
        return old(self, scene_data, rest=rest, local_space=local_space, global_space=global_space)
    wrap.fbx_object_matrix = matrix
    try:
        yield
    finally:
        wrap.fbx_object_matrix = old


def one_movement():
    """Objects that move by actions of their own (a door with two leaves) and no rig: (names, first frame, last frame).
    Exported action by action, every clip moves one part only. None when a part has more actions than the one it
    shows now: one clip would drop the others."""
    obs = [o for o in bpy.context.scene.objects if o.animation_data]
    if any(o.type == "ARMATURE" and (o.animation_data.action or o.animation_data.nla_tracks) for o in obs):
        return None
    moving = [o for o in obs if o.animation_data.action]
    used = {o.animation_data.action for o in moving}
    if len(moving) < 2 or any(a not in used for a in bpy.data.actions):
        return None
    ends = [o.animation_data.action.frame_range for o in moving]
    return [o.name for o in moving], int(math.floor(min(e[0] for e in ends))), int(math.ceil(max(e[1] for e in ends)))


def fbx_facts(path):
    """What an engine will read in an FBX and Blender's importer hides: turn and scale of the top objects, clips, and
    which objects move in them. None for a text FBX or one that cannot be read."""
    try:
        from io_scene_fbx import parse_fbx
        top = {e.id: e for e in parse_fbx.parse(path)[0].elems}
        models, nodes, stacks, layers, vals, still = {}, {}, {}, {}, {}, set()
        z_up = any(q.props[0] == b"UpAxis" and q.props[4] == 2 for b in top[b"GlobalSettings"].elems for q in b.elems
                   if q.props) if b"GlobalSettings" in top else False
        for e in top[b"Objects"].elems:
            uid, name = e.props[0], e.props[1].split(b"\0")[0].decode("utf-8", "replace")
            if e.id == b"Model":
                models[uid] = (name, e.props[2])
                vals[uid] = {q.props[0]: list(q.props[4:7]) for b in e.elems if b.id == b"Properties70" for q in b.elems}
            elif e.id in (b"AnimationStack", b"AnimationLayer", b"AnimationCurveNode"):
                {b"AnimationStack": stacks, b"AnimationLayer": layers, b"AnimationCurveNode": nodes}[e.id][uid] = name
            elif e.id == b"AnimationCurve" and all(len(k.props[0]) < 2 for k in e.elems if k.id == b"KeyValueFloat"):
                still.add(uid)  # one key: engines make no track of it. A level line of many keys does become one
        links = [c.props for c in top[b"Connections"].elems] if b"Connections" in top else []
        under = {c[1]: c[2] for c in links if c[1] in models and (c[2] in models or c[2] == 0)}
        stack_of = {c[1]: c[2] for c in links if c[1] in layers and c[2] in stacks}
        curves = {c[2] for c in links if c[1] not in still}
        moves = {c[1]: c[2] for c in links if c[1] in nodes and c[2] in models and c[1] in curves}
        clips = {s: set() for s in stacks}
        for c in links:
            if c[1] in moves and c[2] in stack_of:
                clips[stack_of[c[2]]].add(moves[c[1]])
    except Exception as e:
        log("FBX facts not read: %s" % e)
        return None
    clips = {s: v for s, v in clips.items() if v}  # an empty take is no clip
    bones = [m for m, (_, kind) in models.items() if kind in (b"LimbNode", b"Limb")]
    heads = [m for m in models if under.get(m, 0) == 0]
    seen = [m for m in heads if models[m][1] in (b"Mesh", b"Null")]

    def lying(m):  # the object's own Z points up in the file: a Z-up mesh stood up by a turn of its object
        pre, own, post = (Euler([math.radians(v) for v in vals[m].get(k, [0, 0, 0])]).to_matrix()
                          for k in (b"PreRotation", b"Lcl Rotation", b"PostRotation"))  # 3ds Max keeps the turn in the first
        up = pre @ own @ post.inverted() @ Vector((0, 0, 1))
        return up[2 if z_up else 1] > 0.7  # in a file that is Z-up as a whole the engine turns what stands straight
    return {"turned": [models[m][0] for m in seen if lying(m)],
            "top": [{"name": models[m][0], "rotation": [round(v, 2) for v in vals[m].get(b"Lcl Rotation", [0, 0, 0])],
                     "scale": [round(v, 4) for v in vals[m].get(b"Lcl Scaling", [1, 1, 1])]} for m in seen[:10]],
            "bones": len(bones), "clips": len(clips), "moving": len(set().union(*clips.values())) if clips else 0,
            "moves_one_each": len(clips) > 1 and all(len(v) == 1 for v in clips.values()),
            "top_moves": len(heads) == 1 and heads == seen and any(heads[0] in v for v in clips.values())}


def export_fbx(path, p):
    bake = bool(p.get("fbx_bake_axes", False))
    kw, notes = {}, []
    parts = one_movement()
    if parts:
        sc = bpy.context.scene
        sc.frame_start, sc.frame_end = parts[1], max(parts[2], parts[1] + 1)
        kw = dict(bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False)
        notes.append("%d moving parts in one clip, frames %d to %d" % (len(parts[0]), sc.frame_start, sc.frame_end))
    below = [o.name for o in bpy.context.scene.objects if o.parent and o.parent.type in ("LIGHT", "CAMERA") and o.type not in ("LIGHT", "CAMERA")]
    if below:  # FBX looks along another axis there, and neither Blender nor Unity turns the children back
        notes.append("parts below a lamp or camera arrive turned, parent them to an empty beside it: " + ", ".join(below[:10]))
    with mended_fbx_bake() if bake else contextlib.nullcontext():
        bpy.ops.export_scene.fbx(filepath=path, use_mesh_modifiers=True, apply_scale_options="FBX_SCALE_UNITS",
                                 axis_forward="-Z", axis_up="Y", bake_space_transform=bake, add_leaf_bones=False,
                                 path_mode="COPY", embed_textures=True, **kw)
    return notes


def export(path, p):
    ext = os.path.splitext(path)[1].lower()
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    if ext in (".glb", ".gltf"):
        kw = dict(filepath=path, export_format="GLB" if ext == ".glb" else "GLTF_SEPARATE", export_apply=True)
        if p.get("draco"):
            kw["export_draco_mesh_compression_enable"] = True
        bpy.ops.export_scene.gltf(**kw)
    elif ext == ".obj":
        bpy.ops.wm.obj_export(filepath=path, apply_modifiers=True, export_materials=True, global_scale=p.get("export_scale", 1.0))
    elif ext == ".stl":
        bpy.ops.wm.stl_export(filepath=path, apply_modifiers=True, ascii_format=False, global_scale=p.get("export_scale", 1.0))
    elif ext == ".ply":
        bpy.ops.wm.ply_export(filepath=path, apply_modifiers=True, global_scale=p.get("export_scale", 1.0))
    elif ext == ".fbx":
        p["_fbx"] = export_fbx(path, p)
    elif ext in (".usd", ".usda", ".usdc", ".usdz"):
        bpy.ops.wm.usd_export(filepath=path)
    elif ext == ".abc":
        bpy.ops.wm.alembic_export(filepath=path)
    elif ext == ".blend":
        bpy.ops.wm.save_as_mainfile(filepath=path)
    else:
        raise ValueError("cannot export %s" % ext)
    if not os.path.isfile(path):  # a cancelled operator raises nothing
        raise RuntimeError("export wrote nothing: %s" % path)
    return {"path": path, "bytes": os.path.getsize(path)}


def level_rotation(objs, max_tilt_deg=45.0, samples=60000, seed=3):
    """The rotation that stands a model on its base: the largest flat face of its convex hull whose normal is
    within max_tilt_deg of straight down, turned to face straight down. Image-to-3D models built in the camera's
    frame (Pixal3D) lean by the camera's elevation; a pedestal, a plinth or two feet span such a face."""
    pts = []
    for o in objs:
        mw = o.matrix_world
        pts.extend(mw @ v.co for v in o.data.vertices)
    if len(pts) < 4:
        return None, {"error": "too few vertices"}
    if len(pts) > samples:
        rng = np.random.default_rng(seed)
        arr = np.array([tuple(p_) for p_ in pts])
        keep = set(rng.choice(len(pts), samples, replace=False).tolist())
        for ax in range(3):  # keep the extremes so the sampled hull still touches the real base
            keep.update(np.argsort(arr[:, ax])[:200].tolist())
            keep.update(np.argsort(arr[:, ax])[-200:].tolist())
        low = arr[:, 2] < np.percentile(arr[:, 2], 8)
        keep.update(np.nonzero(low)[0][:samples].tolist())
        pts = [pts[i] for i in sorted(keep)]
    bm = bmesh.new()
    for p_ in pts:
        bm.verts.new(p_)
    bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bm.faces.ensure_lookup_table()
    down, best, groups = Vector((0, 0, -1)), None, []
    cos_max = math.cos(math.radians(max_tilt_deg))
    for f in bm.faces:
        n = f.normal
        if n.length < 0.5 or n.dot(down) < cos_max:
            continue
        for g in groups:  # merge nearly coplanar hull faces into one candidate base
            if g["n"].dot(n) > math.cos(math.radians(2.0)):
                g["area"] += f.calc_area()
                g["sum"] += n * f.calc_area()
                break
        else:
            groups.append({"n": n.copy(), "area": f.calc_area(), "sum": n * f.calc_area()})
    total = sum(f.calc_area() for f in bm.faces)
    bm.free()
    if not groups:
        return None, {"error": "no hull face within %.0f degrees of down" % max_tilt_deg}
    best = max(groups, key=lambda g: g["area"])
    n = best["sum"].normalized()
    rot = n.rotation_difference(down).to_matrix().to_4x4()
    return rot, {"tilt_deg": round(math.degrees(n.angle(down)), 2), "base_share": round(best["area"] / total, 4),
                 "base_normal": [round(x, 4) for x in n]}


def act_convert(p):
    objs = load(p["file"])
    notes = []
    if p.get("level") or p.get("tilt_deg"):
        objs = flatten_hierarchy()
        if p.get("tilt_deg"):
            rot = Matrix.Rotation(math.radians(float(p["tilt_deg"])), 4, "X")
            info = {"tilt_deg": float(p["tilt_deg"]), "how": "given"}
        else:
            rot, info = level_rotation(objs, float(p.get("max_tilt_deg", 45)))
            info["how"] = "hull base"
        if rot is not None:
            for o in objs:
                o.data.transform(rot)
                o.data.update()
            notes.append("levelled by %.2f deg (%s)" % (info["tilt_deg"], info["how"]))
        else:
            notes.append("not levelled: %s" % info.get("error"))
        p["_level"] = info
    if p.get("apply") or p.get("join") or p.get("uv") or p.get("size_m") or p.get("ground") or p.get("center") or p.get("max_tris") or p.get("ratio") or p.get("fix_winding"):
        objs = flatten_hierarchy()
        notes.append("hierarchy flattened, transforms applied, non-mesh objects removed")
    if p.get("join") and len(objs) > 1:
        objs = [join_all(p.get("name") or "joined")]
    scale = float(p.get("scale", 1.0))
    if p.get("size_m"):
        lo, hi = bounds(objs)
        longest = max(hi[i] - lo[i] for i in range(3))
        scale *= float(p["size_m"]) / longest if longest else 1.0
    if scale != 1.0:
        for o in objs:
            transform_mesh(o, scale)
        notes.append("scaled by %.6g" % scale)
    if p.get("ground") or p.get("center"):
        lo, hi = bounds(objs)
        off = [-(lo[0] + hi[0]) / 2 if p.get("center") else 0, -(lo[1] + hi[1]) / 2 if p.get("center") else 0, -lo[2] if p.get("ground") else 0]
        for o in objs:
            transform_mesh(o, 1.0, off)
    if p.get("drop_interior"):  # before decimating, so hidden shells are not paid for in the budget
        objs = [o for o in objs if o.type == "MESH"] or mesh_objects()
        t1 = time.time()
        n = drop_interior(objs, int(p.get("interior_grid", 256)))
        notes.append("%d interior face(s) removed (%.2f s)" % (n, time.time() - t1))
        p["_interior"] = n
    if p.get("ratio") or p.get("max_tris"):
        for o in objs:
            o.data.calc_loop_triangles()
        total = sum(len(o.data.loop_triangles) for o in objs)
        goal = int(total * float(p["ratio"])) if p.get("ratio") else min(total, int(p["max_tris"]))
        if p.get("clean_first") or p.get("verify"):
            objs, p["_clean"] = clean_decimate(objs, max(goal, 4), p)
        elif goal < total:
            before = tri_metrics(world_tris(objs))
            for o in objs:
                o.data.calc_loop_triangles()
                n = len(o.data.loop_triangles)
                decimate_to(o, max(int(n * goal / float(max(total, 1))), 4))
            after = tri_metrics(world_tris(objs))
            p["_topology"] = {"before": before, "after": after}
            if after["boundary_edges"] > 2 * before["boundary_edges"] + 50 or after["components"] > 2 * before["components"] + 10:
                p["_warn"] = ("decimation tore the mesh: open edges %d -> %d, parts %d -> %d (UV-seam splits pulled apart); "
                              "rerun with --clean-first --verify" % (before["boundary_edges"], after["boundary_edges"],
                                                                     before["components"], after["components"]))
    if p.get("fix_winding"):
        n = sum(fix_winding(o) for o in objs)
        notes.append("%d face(s) flipped to agree with their neighbours" % n)
        p["_flipped"] = n
    if p.get("uv") and objs:
        gaps = [smart_uv(o) for o in objs]
        known = [g for g in gaps if g is not None]
        notes.append("Smart UV Project on %d object(s)" % len(objs))
        if known:
            notes[-1] += ", islands %.1f texels apart at 1024 px%s" % (
                2048 * min(known), "" if min(known) * 1024 >= 1.99 else ": very many small islands; decimate first or use a larger map")
        if len(known) < len(gaps):
            notes[-1] += "; %d with another gap (no surface, far too small, or coordinates of 100,000 and more): look at the layout" % (len(gaps) - len(known))
    lo, hi = bounds(objs)
    tris = 0
    for o in objs:
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
    res = export(p["out"], p)
    notes += p.get("_fbx", [])
    res.update({"tris": tris, "dims": [round(hi[i] - lo[i], 6) for i in range(3)], "notes": notes})
    if "_level" in p:
        res["level"] = p["_level"]
    if "_flipped" in p:
        res["faces_flipped"] = p["_flipped"]
    if "_interior" in p:
        res["interior_removed"] = p["_interior"]
    if "_clean" in p:
        res["clean"] = p["_clean"]
    if "_topology" in p:
        res["topology"] = p["_topology"]
    if "_warn" in p:
        res["warnings"] = [p["_warn"]]
    return res


def act_printable(p):
    """Any mesh to one watertight solid sized in millimetres with a flat base."""
    load(p["file"])
    drop = [d.lower() for d in p.get("drop", []) if d]
    for o in list(mesh_objects()):
        hay = (o.name + " " + " ".join(m.name for m in o.data.materials if m)).lower()
        if any(d in hay for d in drop):
            bpy.data.objects.remove(o, do_unlink=True)
    flatten_hierarchy()
    obj = join_all(p.get("name") or "printable")
    lo, hi = bounds([obj])
    dims = [hi[i] - lo[i] for i in range(3)]
    if p.get("up") == "y":  # a Y-up source that came in unrotated (STL or OBJ from a Y-up tool)
        obj.data.transform(Matrix.Rotation(math.radians(90), 4, "X"))
        lo, hi = bounds([obj])
        dims = [hi[i] - lo[i] for i in range(3)]
    size = float(p.get("size_mm", 100))
    axis = p.get("size_axis", "longest")
    key = {"longest": max(dims), "height": dims[2], "width": dims[0], "depth": dims[1]}[axis]
    cut = max(float(p.get("base_cut_mm", 0.6)), 0.0)
    upright = axis == "height" or axis == "longest" and dims[2] == max(dims)
    s = (size + (cut if upright else 0)) / key if key else 1.0  # the flat base takes `cut` off the height: a size in z means the printed height
    transform_mesh(obj, s, (0, 0, 0))
    lo, hi = bounds([obj])
    transform_mesh(obj, 1.0, (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    steps = ["scaled x%.4g to %.1f mm (%s)" % (s, size, p.get("size_axis", "longest"))]
    obj.data.calc_loop_triangles()
    if len(obj.data.loop_triangles) > int(p.get("pre_tris", 450000)):
        decimate_to(obj, int(p.get("pre_tris", 450000)))
        steps.append("pre-decimated to %d tris" % len(obj.data.loop_triangles))
    st = mesh_stats(obj, obj.data)
    open_mesh = st.get("boundary_edges", 0) > 0 or st.get("non_manifold_edges", 0) > 0
    if open_mesh and p.get("wall_mm", 1.0) > 0:
        m = obj.modifiers.new("pw_solidify", "SOLIDIFY")
        m.thickness = float(p.get("wall_mm", 1.0))
        m.offset = -1.0
        m.use_even_offset = False  # even offset makes spikes at sharp corners (Blender issue 110057)
        m.thickness_clamp = 1.0
        apply_modifier(obj, m)
        steps.append("open surface: solidified %.2f mm inward" % m.thickness)
    voxel = float(p.get("voxel_mm") or max(size / 500.0, 0.05))
    if p.get("remesh", True):
        m = obj.modifiers.new("pw_remesh", "REMESH")
        m.mode = "VOXEL"
        m.voxel_size = voxel
        m.adaptivity = 0.0
        apply_modifier(obj, m)
        steps.append("voxel remesh %.3f mm" % voxel)
    parts = keep_largest_part(obj)
    if parts > 1:
        steps.append("kept the largest of %d parts" % parts)
    if p.get("remesh", True) and not p.get("hollow"):
        # image-to-3D meshes are often thin double-walled shells: the remesh above keeps them hollow, with
        # walls a slicer drops. Fill what the outside cannot reach when it is a real share of the volume.
        vol = mesh_stats(obj, obj.data).get("volume", 0) or 0
        filled, cell, core = fill_cavities(obj, float(p.get("seal_mm", 1.0)))
        if core is not None and vol > 0 and filled > float(p.get("fill_ratio", 0.1)) * vol:
            select_only([obj, core], obj)
            bpy.ops.object.join()
            m = obj.modifiers.new("pw_remesh_fill", "REMESH")
            m.mode = "VOXEL"
            m.voxel_size = voxel
            m.adaptivity = 0.0
            apply_modifier(obj, m)
            keep_largest_part(obj)
            steps.append("hollow shell: filled %.0f mm3 the outside cannot reach (seal %.2f mm, %.3f mm cells)" % (
                filled, float(p.get("seal_mm", 1.0)), cell))
        elif core is not None:
            bpy.data.objects.remove(core, do_unlink=True)
    lo, hi = bounds([obj])  # solidify can push an open surface below z=0: sit it on the ground again first
    transform_mesh(obj, 1.0, (0, 0, -lo[2]))
    if cut > 0:
        for v in obj.data.vertices:
            if v.co.z < cut:
                v.co.z = cut
        transform_mesh(obj, 1.0, (0, 0, -cut))
        steps.append("flat base: clamped below %.2f mm" % cut)
    tris = decimate_to(obj, int(p.get("max_tris", 400000)))
    cleanup(obj, merge=voxel * 0.01)
    if p.get("planar", True):
        # A voxel remesh tiles flat faces as finely as curves. Try merging coplanar faces on a copy decimated to
        # planar_tris first (dissolve is slow on hundreds of thousands of faces), and keep it only when it stays
        # watertight and the dissolve itself at least halves the faces; organic shapes keep their full-detail mesh.
        keep = obj.data.copy()
        before = len(obj.data.polygons)
        decimate_to(obj, int(p.get("planar_tris", 100000)))
        mid = len(obj.data.polygons)
        m = obj.modifiers.new("pw_planar", "DECIMATE")
        m.decimate_type = "DISSOLVE"
        m.angle_limit = math.radians(float(p.get("planar_deg", 0.5)))
        apply_modifier(obj, m)
        m = obj.modifiers.new("pw_tri", "TRIANGULATE")
        apply_modifier(obj, m)
        cleanup(obj)
        st = mesh_stats(obj, obj.data)
        after = len(obj.data.polygons)
        if st.get("boundary_edges") or st.get("non_manifold_edges") or after > mid / 2:
            obj.data = keep
            steps.append("planar dissolve not kept (%s)" % ("it broke the solid" if st.get("boundary_edges") or st.get("non_manifold_edges") else "little flat area"))
        else:
            steps.append("planar dissolve %.1f deg: %d -> %d faces" % (float(p.get("planar_deg", 0.5)), before, after))
    st = mesh_stats(obj, obj.data)
    lo, hi = bounds([obj])
    out = export(p["out"], p)
    if p.get("blend"):
        bpy.ops.wm.save_as_mainfile(filepath=p["blend"])
    return {"out": out, "steps": steps, "tris": st["tris"], "dims_mm": [round(hi[i] - lo[i], 3) for i in range(3)],
            "boundary_edges": st.get("boundary_edges"), "non_manifold_edges": st.get("non_manifold_edges"),
            "parts": st.get("parts"), "volume_cm3": round(st.get("volume", 0) / 1000.0, 3),
            "watertight": st.get("boundary_edges") == 0 and st.get("non_manifold_edges") == 0}


def _shift_or(a, k=1):
    """Dilate a boolean grid by k voxels, 6-connected (an L1 ball)."""
    for _ in range(k):
        b = a.copy()
        b[1:] |= a[:-1]
        b[:-1] |= a[1:]
        b[:, 1:] |= a[:, :-1]
        b[:, :-1] |= a[:, 1:]
        b[:, :, 1:] |= a[:, :, :-1]
        b[:, :, :-1] |= a[:, :, 1:]
        a = b
    return a


def _flood_outside(free):
    """Cells of `free` connected to the grid's border, by sweeping whole runs of free cells along each axis in
    turn until nothing changes (a few sweeps reach any pocket a path with a few turns can)."""
    out = np.zeros_like(free)
    out[0], out[-1], out[:, 0], out[:, -1], out[:, :, 0], out[:, :, -1] = (free[0], free[-1], free[:, 0], free[:, -1],
                                                                          free[:, :, 0], free[:, :, -1])
    for _ in range(200):
        before = int(out.sum())
        for ax in range(3):
            f = np.moveaxis(free, ax, -1).reshape(-1, free.shape[ax])
            o = np.moveaxis(out, ax, -1).reshape(-1, free.shape[ax])
            start = f.copy()
            start[:, 1:] &= ~f[:, :-1]
            ids = np.cumsum(start.ravel()).reshape(f.shape)
            hit = np.bincount(ids[f], weights=o[f], minlength=int(ids.max()) + 1) > 0
            o = f & hit[ids]
            out = np.moveaxis(o.reshape(np.moveaxis(free, ax, -1).shape), -1, ax).copy()
        if int(out.sum()) == before:
            break
    return out


def interior_faces(objs, grid=256):
    """Faces no path from outside reaches (hidden shells inside a generated mesh). Voxelise every face of every
    object in one world grid, flood the empty cells from the grid's border, and call a face interior when none of
    its sample points lies within two cells of that outside region. Gaps are not sealed: a hole lets the flood
    in, so an open mesh keeps its faces (sealing gaps by one cell removed visible faces on a generated figure). Returns ({object name: boolean array, True = interior}, voxel size)."""
    data = []
    for o in objs:
        me = o.data
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        if not nt:
            continue
        tv = np.empty(nt * 3, dtype=np.int64)
        tp = np.empty(nt, dtype=np.int64)
        me.loop_triangles.foreach_get("vertices", tv)
        me.loop_triangles.foreach_get("polygon_index", tp)
        data.append((o, world_coords(o, me)[tv.reshape(-1, 3)], tp, len(me.polygons)))
    if not data:
        return {}, 0.0
    allp = np.concatenate([d[1].reshape(-1, 3) for d in data])
    lo, hi = allp.min(0), allp.max(0)
    vox = float((hi - lo).max()) / max(grid - 6, 8) or 1.0
    lo = lo - 3 * vox
    shape = tuple(int(v) for v in np.ceil((hi - lo) / vox).astype(int) + 4)

    def samples(T):  # points on each triangle no further apart than half a voxel; (points, triangle index)
        e = np.maximum(np.linalg.norm(T[:, 1] - T[:, 0], axis=1), np.linalg.norm(T[:, 2] - T[:, 0], axis=1))
        e = np.maximum(e, np.linalg.norm(T[:, 2] - T[:, 1], axis=1))
        k = np.clip(np.ceil(e / (0.5 * vox)).astype(int), 1, 2 * grid)  # a gap in a big face would let the flood in
        pts, idx = [], []
        for kk in np.unique(k):
            u, w = np.meshgrid(np.arange(kk + 1), np.arange(kk + 1))
            m = (u + w) <= kk
            u = np.concatenate([u[m] / kk, [1 / 3]])
            w = np.concatenate([w[m] / kk, [1 / 3]])
            all_sel = np.nonzero(k == kk)[0]
            step = max(1, 4_000_000 // len(u))
            for j in range(0, len(all_sel), step):
                sel = all_sel[j:j + step]
                A = T[sel, 0][:, None]
                P = A + u[None, :, None] * (T[sel, 1] - T[sel, 0])[:, None] + w[None, :, None] * (T[sel, 2] - T[sel, 0])[:, None]
                pts.append(P.reshape(-1, 3))
                idx.append(np.repeat(sel, len(u)))
        return np.concatenate(pts), np.concatenate(idx)

    occ = np.zeros(shape, dtype=bool)
    cells = []
    for o, T, tp, nf in data:
        P, ti = samples(T)
        c = np.clip(np.floor((P - lo) / vox).astype(np.int64), 0, np.array(shape) - 1)
        occ[c[:, 0], c[:, 1], c[:, 2]] = True
        cells.append((c, tp[ti]))
    out = _flood_outside(~occ)
    near = _shift_or(out, 2)  # one cell missed the surface on 2-5% of a generated figure's faces (speckled holes)
    res = {}
    for (o, T, tp, nf), (c, fi) in zip(data, cells):
        seen = np.bincount(fi, weights=near[c[:, 0], c[:, 1], c[:, 2]], minlength=nf)
        res[o.name] = seen == 0
    return res, vox


def drop_interior(objs, grid=256):
    """Delete the faces interior_faces finds, with the edges and vertices only they used. bmesh keeps every
    other face's UVs, colours and vertex-group (skin) weights. Returns faces removed."""
    flags, _ = interior_faces(objs, grid)
    n = 0
    for o in objs:
        f = flags.get(o.name)
        if f is None or not f.any():
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        kill = [bm.faces[i] for i in np.nonzero(f)[0].tolist()]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
        n += len(kill)
    return n


def fill_cavities(obj, seal_mm=1.0, max_cells=12_000_000):
    """Make a solid out of a model that is a closed or nearly closed thin shell (image-to-3D meshes often are:
    the surface is two thin walls with air between). Voxelise the surface, seal gaps narrower than seal_mm,
    flood the outside from the border, and build a core of every cell the outside cannot reach, ending about a
    cell inside the surface, so a voxel remesh of the two joined unions them. Grooves narrower than seal_mm
    fill too. Returns (mm3 enclosed, cell size, core object or None); the caller joins or deletes the core."""
    me = obj.data
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    t = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get("vertices", t)
    t = t.reshape(-1, 3)
    lo, hi = v.min(axis=0), v.max(axis=0)
    ext = hi - lo
    g = max(float(np.cbrt(np.prod(ext + 1e-9) / max_cells)), 1e-6)
    k = max(1, int(round(seal_mm / 2.0 / g)))
    pad = k + 2
    origin = lo - pad * g
    shape = tuple(int(x) for x in np.ceil(ext / g) + 2 * pad + 1)
    surf = np.zeros(shape, dtype=bool)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    longest = np.maximum(np.maximum(np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1)), np.linalg.norm(a - c, axis=1))
    steps = np.clip(np.ceil(longest / (g * 0.5)).astype(np.int64), 1, 400)
    for s in np.unique(steps):  # sample each triangle on a barycentric grid finer than half a cell
        sel = steps == s
        i, j = np.meshgrid(np.arange(s + 1), np.arange(s + 1), indexing="ij")
        m = (i + j) <= s
        u, w = (i[m] / s)[None, :, None], (j[m] / s)[None, :, None]
        pts = a[sel][:, None] + (b[sel] - a[sel])[:, None] * u + (c[sel] - a[sel])[:, None] * w
        idx = np.floor((pts.reshape(-1, 3) - origin) / g).astype(np.int64)
        surf[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    shell = _shift_or(surf, k)
    outside = _flood_outside(~shell)
    core = ~_shift_or(outside, k + 1)
    # air only: cells the outside reaches through the gaps (unsealed) but not once they are sealed. Counting the
    # whole core would count a solid's own inside and send solid models and terrain sheets through the fill.
    reach = _flood_outside(~_shift_or(surf, 1))
    cavity = core & reach
    filled = float(cavity.sum()) * g ** 3
    if not core.any():
        return 0.0, g, None
    # boundary faces of the core cells as quads
    verts, faces, index = [], [], {}

    def vid(x, y, z):
        key = (x, y, z)
        if key not in index:
            index[key] = len(verts)
            verts.append((origin[0] + x * g, origin[1] + y * g, origin[2] + z * g))
        return index[key]

    padded = np.pad(core, 1)
    for ax in range(3):
        for sign in (1, -1):
            nb = np.roll(padded, -sign, axis=ax)[1:-1, 1:-1, 1:-1]
            for x, y, z in np.argwhere(core & ~nb):
                o = [x, y, z]
                o[ax] += 1 if sign > 0 else 0
                e1, e2 = [0, 0, 0], [0, 0, 0]
                e1[(ax + 1) % 3], e2[(ax + 2) % 3] = 1, 1
                quad = [o, [o[i] + e1[i] for i in range(3)], [o[i] + e1[i] + e2[i] for i in range(3)], [o[i] + e2[i] for i in range(3)]]
                if sign < 0:
                    quad.reverse()
                faces.append([vid(*q) for q in quad])
    core_me = bpy.data.meshes.new("pw_core")
    core_me.from_pydata(verts, [], faces)
    core_obj = bpy.data.objects.new("pw_core", core_me)
    bpy.context.scene.collection.objects.link(core_obj)
    core_obj.matrix_world = obj.matrix_world.copy()
    return filled, g, core_obj


def act_union(p):
    """Union closed parts (terrain block plus building prisms, a body plus a base) into one solid."""
    load(p["file"])
    flatten_hierarchy()
    objs = mesh_objects()
    if len(objs) == 1:  # an STL arrives as one object holding every shell: split it
        select_only(objs, objs[0])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="LOOSE")
        bpy.ops.object.mode_set(mode="OBJECT")
        objs = mesh_objects()
    if p.get("scale"):
        for o in objs:
            transform_mesh(o, float(p["scale"]))
    objs.sort(key=lambda o: -len(o.data.vertices))
    open_parts = [o.name for o in objs if (lambda st: st.get("boundary_edges", 0) or st.get("non_manifold_edges", 0))(mesh_stats(o, o.data))]
    want_lo, want_hi = bounds(objs)
    base = objs[0]
    rest = objs[1:]
    solver = None
    if rest:
        keep = bpy.data.meshes.new_from_object(base)  # to retry with EXACT if MANIFOLD drops operands
        col = bpy.data.collections.new("pw_operands")
        bpy.context.scene.collection.children.link(col)
        for o in rest:
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
        m = base.modifiers.new("pw_union", "BOOLEAN")
        m.operation = "UNION"
        m.operand_type = "COLLECTION"
        m.collection = col
        solvers = [e.identifier for e in m.bl_rna.properties["solver"].enum_items]
        solver = "MANIFOLD" if "MANIFOLD" in solvers and p.get("solver", "manifold") == "manifold" else "EXACT"
        m.solver = solver
        apply_modifier(base, m)
        lo, hi = bounds([base])
        lost = any(abs(lo[i] - want_lo[i]) > 1e-3 * max(1.0, abs(want_hi[i] - want_lo[i])) or
                   abs(hi[i] - want_hi[i]) > 1e-3 * max(1.0, abs(want_hi[i] - want_lo[i])) for i in range(3))
        if lost and solver == "MANIFOLD":  # Manifold skips operands it finds non-manifold, silently
            base.data = keep
            m = base.modifiers.new("pw_union", "BOOLEAN")
            m.operation = "UNION"
            m.operand_type = "COLLECTION"
            m.collection = col
            m.solver = solver = "EXACT"
            apply_modifier(base, m)
            solver = "EXACT (MANIFOLD dropped operands)"
        for o in rest:
            bpy.data.objects.remove(o, do_unlink=True)
    st = mesh_stats(base, base.data)
    if (st.get("boundary_edges") or st.get("non_manifold_edges")) and p.get("voxel_fallback_mm"):
        m = base.modifiers.new("pw_remesh", "REMESH")
        m.mode = "VOXEL"
        m.voxel_size = float(p["voxel_fallback_mm"])
        apply_modifier(base, m)
        solver = (solver or "") + "+voxel"
        st = mesh_stats(base, base.data)
    lo, hi = bounds([base])
    out = export(p["out"], p)
    return {"out": out, "solver": solver, "parts_in": len(objs), "open_parts_in": open_parts[:20], "tris": st["tris"],
            "dims": [round(hi[i] - lo[i], 4) for i in range(3)],
            "boundary_edges": st.get("boundary_edges"), "non_manifold_edges": st.get("non_manifold_edges"),
            "watertight": st.get("boundary_edges") == 0 and st.get("non_manifold_edges") == 0}


# -- crowd

# OpenPose COCO-18 order: nose, neck, r shoulder, r elbow, r wrist, l shoulder, l elbow, l wrist, r hip, r knee,
# r ankle, l hip, l knee, l ankle, r eye, l eye, r ear, l ear. A figure faces local +X with up +Z, so its right
# is local -Y.
CROWD_ACTIONS = {  # step cycles per second, metres per second, leg swing (rad), forward lean (rad)
    "hold": (0.0, 0.0, 0.0, 0.02), "march": (0.9, 1.3, 0.35, 0.05), "advance": (1.1, 2.0, 0.45, 0.1),
    "charge": (1.5, 5.0, 0.7, 0.25), "clash": (1.1, 2.0, 0.45, 0.1),
}
CROWD_PARTS = ["torso", "head", "rthigh", "lthigh", "rshin", "lshin", "rupper", "lupper", "rfore", "lfore"]


def make(name, build):
    bm = bmesh.new()
    build(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def cyl(r, length, segs=6):
    """A cylinder whose origin is its top end, hanging along -Z."""
    return lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=length,
                                            matrix=Matrix.Translation((0, 0, -length / 2)))


def box(sx, sy, sz, z0=0.0):
    def b(bm):
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
        bmesh.ops.translate(bm, vec=(0, 0, z0 + sz / 2), verts=bm.verts)
    return b


def sphere(r, u=8, v=6):
    return lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)


def crowd_meshes(kit, spear_r=0.018):
    """Low-poly parts shared by every figure. Limbs hang from their origin along -Z."""
    m = {"torso": make("pw_torso", box(0.24, 0.40, 0.55)),
         "head": make("pw_head", sphere(0.12)),
         "thigh": make("pw_thigh", cyl(0.075, 0.46)), "shin": make("pw_shin", cyl(0.06, 0.46)),
         "upper": make("pw_upper", cyl(0.055, 0.30)), "fore": make("pw_fore", cyl(0.05, 0.30))}
    if "spear" in kit:
        m["spear"] = make("pw_spear", cyl(spear_r, 2.6, 5))
    if "shield" in kit:
        m["shield"] = make("pw_shield", box(0.05, 0.55, 0.75, -0.375))
    if "helmet" in kit:
        m["helmet"] = make("pw_helmet", lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.15,
                                                                         radius2=0.03, depth=0.2))
    return m


def seg(top, d):
    """Matrix for a part whose origin is its top end and which hangs along -Z, turned to point along d."""
    return Matrix.Translation(top) @ d.normalized().to_track_quat("-Z", "Y").to_matrix().to_4x4()


def crowd_fall(fig, t):
    """Backward pitch in radians of a figure a spear has hit: it hangs on the spear a moment, then drops."""
    if fig.get("hit") is None:
        return 0.0
    u = min(1.0, max(0.0, (t - fig["hit"] - 0.25) / 0.7))
    return -1.45 * u * u


def crowd_target(fig, t, height):
    """World point `height` metres above a figure's feet, following its run and its fall."""
    _, speed, _, _ = CROWD_ACTIONS[fig["action"]]
    run_t = min(t, fig["hit"]) if fig.get("hit") is not None else t
    travel = speed * fig["speed"] * max(0.0, run_t - fig["delay"])
    if fig["stop"] is not None:
        travel = min(travel, fig["stop"])
    yaw = Matrix.Rotation(fig["yaw"], 3, "Z")
    tilt = Matrix.Rotation(crowd_fall(fig, t), 3, "Y")
    return Vector(fig["pos"]) + yaw @ (Vector((travel, 0, 0)) + tilt @ Vector((0, 0, height * fig["scale"])))


STAB_WINDUP, STAB_DRIVE, STAB_HOLD, STAB_DRAW = 0.3, 0.1, 0.6, 0.3  # seconds around the moment the point goes in


def crowd_plan_stabs(figs, reach, limit, fps, frames):
    """Pair spearmen with enemies at the moment one comes within reach. Uses no random numbers, so a layout with
    stabs keeps every starting position of the same seed without them. Each enemy is hit once; strikes go to
    chest and head in turn."""
    spears = [f for f in figs if f["side"] == "a" and "spear" in f["kit"]]
    free = [f for f in figs if f["side"] == "b"]
    busy = {id(f): 0.0 for f in spears}
    count = 0
    for k in range(frames):
        t = k / fps
        for f in spears:
            if count >= limit or busy[id(f)] > t:
                continue
            hand = crowd_target(f, t, 1.3)
            best, best_d = None, reach
            for e in free:
                pt = crowd_target(e, t + STAB_WINDUP, 1.35)
                d = (pt - hand).length
                ahead = pt.x - hand.x
                if ahead > 0.5 and abs(pt.y - hand.y) < ahead * 1.2 and d < best_d:
                    best, best_d = e, d
            if best is None:
                continue
            hit = t + STAB_WINDUP
            f.setdefault("stabs", []).append({"target": best, "t": hit, "height": 1.35 if count % 2 == 0 else 1.62})
            best["hit"] = hit
            free.remove(best)
            busy[id(f)] = hit + STAB_HOLD + STAB_DRAW
            count += 1
    return count


def crowd_stab_spear(fig, t, hand, level):
    """(direction, tip) of a spear during a stab, or None. The point stops short, drives through the body, stays
    in while the enemy hangs on it, then draws out as the spear swings back to level."""
    for st in fig.get("stabs", ()):
        rel = t - st["t"]
        if not -STAB_WINDUP <= rel <= STAB_HOLD + STAB_DRAW:
            continue
        pt = crowd_target(st["target"], t, st["height"])
        aim = (pt - hand).normalized()
        k = min(1.0, (rel + STAB_WINDUP) / 0.12, (STAB_HOLD + STAB_DRAW - rel) / 0.12)
        d = level.lerp(aim, max(0.0, k)).normalized()
        if rel < -STAB_DRIVE:
            off = -0.7
        elif rel < 0:
            off = -0.7 + 1.05 * (rel + STAB_DRIVE) / STAB_DRIVE
        elif rel < STAB_HOLD:
            off = 0.35
        else:
            off = 0.35 - 1.05 * (rel - STAB_HOLD) / STAB_DRAW
        return d, pt + d * off
    return None


def crowd_gait(stride, cycle):
    """(hip height above the resting ankles, {side: ankle (x, z)}) at `cycle` step cycles, in metres of a figure 1.62 m
    tall. A foot on the ground goes back exactly as fast as the body goes forward, so it stays where it was put down;
    a stride longer than the legs reach is a run, with both feet off the ground in between. stride 0: steps on the spot."""
    def reach(x):
        return math.sqrt(0.918 ** 2 - x * x)

    on = min(0.6, 1.0 / stride) if stride else 0.6  # share of the cycle a foot is down
    step = stride * on                              # it lands 0.4 of this ahead of the hip and leaves 0.6 behind it
    heel, lift = step / 9, min(0.25, 0.03 + 0.025 * stride * stride)
    feet = {}
    for side, ahead in (("r", 0.0), ("l", 0.5)):
        u = (cycle - 0.25 + ahead) % 1.0  # a foot lands when its leg is furthest forward
        if u < on:  # the heel comes up over the last part of the step
            r = max(0.0, u / on - 0.6) / 0.4
            feet[side] = (0.4 * step - stride * u, heel * r * r * (3 - 2 * r))
        else:
            w = math.pi * (u - on) / (1 - on)
            feet[side] = (-step * (0.1 + 0.5 * math.cos(w)), heel * (1 + math.cos(w)) / 2 + lift * math.sin(w))
    hip, v = min(reach(0.4 * step), heel + reach(0.6 * step)), (cycle - 0.25) % 0.5
    if on > 0.5:  # a walk: low on both feet, high over one
        hip += min(0.06, max(0.0, 0.905 - hip)) * math.sin(math.pi * max(0.0, (v - on + 0.5) / (1 - on))) ** 2
    elif v < on:  # a run: the knee gives under the weight, then a small arc through the air
        hip -= 0.04 * math.sin(math.pi * v / on)
    else:
        hip += 2.4 * (v - on) * (0.5 - v)
    return hip, feet


def crowd_pose(fig, t):
    """World matrices of each part and the 18 OpenPose joints of one figure at time t (seconds)."""
    cad, speed, amp, lean = CROWD_ACTIONS[fig["action"]]
    wall_t, fall = t, crowd_fall(fig, t)
    if fig.get("hit") is not None:  # struck: it stops where the spear caught it
        t = min(t, fig["hit"])
    moving = t - fig["delay"]
    t = max(0.0, moving)
    travel = speed * fig["speed"] * t
    stopped = fig["stop"] is not None and travel >= fig["stop"]
    halt = 0.0
    if stopped:  # a clash rank that reached its line: small steps, lean in, spear thrusts
        halt = min(1.0, (t - fig["stop"] / (speed * fig["speed"])) / 0.25)  # a quarter of a second to come to a stand
        travel, amp, lean = fig["stop"], amp + (0.08 - amp) * halt, lean + (0.12 - lean) * halt
    phase = fig["phase"] + 2 * math.pi * cad * fig["speed"] * t
    sw = amp * math.sin(phase)
    yaw = Matrix.Rotation(fig["yaw"], 4, "Z")
    s = fig["scale"]
    root = Vector(fig["pos"]) + (yaw.to_3x3() @ Vector((travel, 0, 0)))
    Rt = Matrix.Rotation(lean, 3, "Y")

    def Ry(a):
        return Matrix.Rotation(a, 3, "Y")

    down = Vector((0, 0, -1))
    hip_z, feet = crowd_gait(speed / (cad * s) if cad else 0.0, phase / (2 * math.pi))
    if halt or not cad:
        z1, spot = crowd_gait(0.0, phase / (2 * math.pi)) if cad else (0.918, {"r": (0.0, 0.0), "l": (0.0, 0.0)})
        k = halt if cad else 1.0
        hip_z, feet = hip_z + (z1 - hip_z) * k, {i: tuple(a + (b - a) * k for a, b in zip(feet[i], spot[i])) for i in feet}
    still = 1.0 - min(1.0, max(0.0, moving) / 0.2)  # who waits, or was struck in mid-stride, has a foot on the ground
    if fig.get("hit") is not None:
        still = max(still, min(1.0, max(0.0, wall_t - fig["hit"]) / 0.2))
    ground = still * min(z for _, z in feet.values())
    L = {}  # joints relative to the hip centre, metres, before scale
    for side, sgn in (("r", -1), ("l", 1)):
        hip, (x, z) = Vector((0, 0.1 * sgn, 0)), feet[side]
        knee, ankle = ik(hip, Vector((x, 0.1 * sgn, z - hip_z)), 0.46, 0.46, Vector((1, 0, 0)))
        L[side + "hip"], L[side + "knee"], L[side + "ankle"] = hip, knee, ankle
        L[side + "thigh_d"], L[side + "shin_d"] = knee - hip, ankle - knee
    L["neck"] = Rt @ Vector((0, 0, 0.55))
    L["head"] = L["neck"] + Rt @ Vector((0, 0, 0.15))
    thrust = 0.35 * halt * math.sin(phase * 2.2)
    for side, sgn in (("r", -1), ("l", 1)):
        sh = Rt @ Vector((0, 0.22 * sgn, 0.48))
        if side == "r" and "spear" in fig["kit"]:  # spear hand: forearm forward
            up_d, fo_d = Rt @ (Ry(-0.25 - thrust) @ down), Rt @ (Ry(-1.45 - thrust) @ down)
        elif side == "l" and "shield" in fig["kit"]:  # shield arm: forearm across the front
            up_d, fo_d = Rt @ (Ry(-0.3) @ down), Rt @ Vector((0.6, -0.8, 0.05)).normalized()
        else:
            a = (-sw if side == "r" else sw) * 0.8
            up_d, fo_d = Rt @ (Ry(-a) @ down), Rt @ (Ry(-a - 0.35) @ down)
        L[side + "sh"], L[side + "up_d"], L[side + "fo_d"] = sh, up_d, fo_d
        L[side + "elbow"] = sh + up_d * 0.30
        L[side + "wrist"] = L[side + "elbow"] + fo_d * 0.30
    lift = 0.06 + hip_z - ground  # an ankle at rest stands 6 cm above the ground
    base = (Matrix.Translation(root) @ yaw @ Matrix.Rotation(fall, 4, "Y") @ Matrix.Diagonal((s, s, s, 1.0))
            @ Matrix.Translation((0, 0, lift)))
    parts = {"torso": base @ Rt.to_4x4(), "head": base @ Matrix.Translation(L["head"])}
    for side in "rl":
        parts[side + "thigh"] = base @ seg(L[side + "hip"], L[side + "thigh_d"])
        parts[side + "shin"] = base @ seg(L[side + "knee"], L[side + "shin_d"])
        parts[side + "upper"] = base @ seg(L[side + "sh"], L[side + "up_d"])
        parts[side + "fore"] = base @ seg(L[side + "elbow"], L[side + "fo_d"])
    if "helmet" in fig["kit"]:
        parts["helmet"] = base @ Matrix.Translation(L["head"] + Rt @ Vector((0, 0, 0.12)))
    if "spear" in fig["kit"]:
        levelled = fig["action"] == "charge" or stopped or fig.get("spears_down")
        sd = (Rt @ Vector((1, 0, 0.08))).normalized() if levelled else Vector((0.05, 0, 1)).normalized()
        parts["spear"] = base @ seg(L["rwrist"] + sd * 1.0, -sd)
        hand = base @ L["rwrist"]
        stab = crowd_stab_spear(fig, wall_t, hand, (base.to_3x3() @ Vector((1, 0, 0.08))).normalized())
        if stab:  # world space: this part follows its target, not the figure's own frame
            parts["spear"] = seg(stab[1], -stab[0])
    if "shield" in fig["kit"]:
        parts["shield"] = base @ (Matrix.Translation(L["lwrist"] + Rt @ Vector((0.08, 0.1, 0.25))) @ Rt.to_4x4())
    fwd, hd = Rt @ Vector((1, 0, 0)), L["head"]
    joints = [hd + fwd * 0.12, L["neck"], L["rsh"], L["relbow"], L["rwrist"], L["lsh"], L["lelbow"], L["lwrist"],
              L["rhip"], L["rknee"], L["rankle"], L["lhip"], L["lknee"], L["lankle"],
              hd + fwd * 0.1 + Rt @ Vector((0, -0.045, 0.03)), hd + fwd * 0.1 + Rt @ Vector((0, 0.045, 0.03)),
              hd + Rt @ Vector((0, -0.12, 0)), hd + Rt @ Vector((0, 0.12, 0))]
    return parts, [base @ j for j in joints]


def crowd_gap(p):
    """Metres between the front ranks at frame 1. Default: what both sides close in two thirds of the shot,
    so a clash or charge meets on screen; 30 m when both sides only march or hold."""
    if p.get("gap"):
        return float(p["gap"])
    secs = int(p.get("frames", 81)) / float(p.get("fps", 16))
    acts = [p.get("action", "march"), p.get("action_b") or p.get("action", "march")]
    if not any(a in ("clash", "charge") for a in acts):
        return 30.0
    v = sum(CROWD_ACTIONS[a][1] for a in acts if a in CROWD_ACTIONS)
    return max(4.0, v * secs * 0.66)


def crowd_layout(p):
    """Two blocks facing each other across the battle line x = 0. Side A starts on the left and moves +X (screen
    right in the side view), side B the other way, so screen direction never flips. Every figure gets its own
    step phase, pace, height and jitter: no two read as clones."""
    import random
    rng = random.Random(int(p.get("seed", 1)))
    gap = crowd_gap(p)
    sp, rs = float(p.get("spacing", 1.1)), float(p.get("rank_spacing", 1.4))
    jit = float(p.get("jitter", 0.25))
    kit = set(p.get("kit", ["spear", "shield", "helmet"]))
    figs = []
    sides = [("a", -1, p.get("action", "march")), ("b", 1, p.get("action_b") or p.get("action", "march"))]
    for side, sgn, action in sides[:int(p.get("sides", 2))]:
        if action not in CROWD_ACTIONS:
            raise ValueError("unknown action %s (%s)" % (action, ", ".join(CROWD_ACTIONS)))
        b = side == "b"
        jit = float(p["jitter_b"]) if b and p.get("jitter_b") is not None else float(p.get("jitter", 0.25))
        size = float(p.get("scale_b", 1.0)) if b else 1.0
        stagger = float(p.get("stagger_b", 0.4)) if b else 0.4
        side_kit = set(p["kit_b"]) if b and p.get("kit_b") is not None else kit
        for r in range(int(p.get("ranks", 6))):
            for c in range(int(p.get("cols", 30))):
                x0 = sgn * (gap / 2 + r * rs) + rng.uniform(-jit, jit)
                # a loose side B (--jitter-b) runs right up to the line instead of halting rank by rank
                stop = max(0.0, abs(x0) - (0.45 + (0 if b and p.get("jitter_b") is not None else r * rs) + rng.uniform(0, 2 * min(jit, 0.25)))) if action in ("clash", "charge") else None  # ranks halt in order
                figs.append({"side": side, "action": action, "kit": side_kit, "rank": r, "stop": stop,
                             "pos": (x0, c * sp + rng.uniform(-jit, jit), 0.0),
                             "yaw": (0.0 if side == "a" else math.pi) + rng.uniform(-0.1, 0.1),
                             "phase": rng.uniform(0, 2 * math.pi), "speed": rng.uniform(0.9, 1.1),
                             "scale": size * rng.uniform(0.94, 1.06),
                             "delay": rng.uniform(0, stagger) if action == "charge" else 0.0})
    if p.get("spears_down"):
        for f in figs:
            if f["side"] == "a":
                f["spears_down"] = True
    if p.get("stab"):
        crowd_plan_stabs(figs, float(p["stab"]), int(p.get("stab_max") or 6), int(p.get("fps", 16)), int(p.get("frames", 81)))
    return figs


def scatter_tree(name, bank, gap, density, seed):
    """Geometry Nodes: Poisson points on the carrier's faces (at least `gap` apart), one child of `bank` per
    point picked at random, random yaw and scale. Instances stay instances: cheap to render; realize them only
    for one printable or measurable mesh. The carrier's own faces are not output."""
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    pts = N.new("GeometryNodeDistributePointsOnFaces")
    pts.distribute_method = "POISSON"
    pts.inputs["Distance Min"].default_value = gap
    pts.inputs["Density Max"].default_value = density
    pts.inputs["Seed"].default_value = seed
    info = N.new("GeometryNodeCollectionInfo")
    info.inputs["Collection"].default_value = bank
    info.inputs["Separate Children"].default_value = True
    info.inputs["Reset Children"].default_value = True
    inst = N.new("GeometryNodeInstanceOnPoints")
    inst.inputs["Pick Instance"].default_value = True

    def rnd(kind, lo, hi, s):
        n = N.new("FunctionNodeRandomValue")
        n.data_type = kind
        for sock in n.inputs:
            if sock.enabled and sock.name in ("Min", "Max", "Seed"):
                sock.default_value = {"Min": lo, "Max": hi, "Seed": s}[sock.name]
        return next(o for o in n.outputs if o.enabled)  # the output follows data_type; never index it

    yaw = N.new("ShaderNodeCombineXYZ")
    L.new(gi.outputs["Geometry"], pts.inputs["Mesh"])
    L.new(pts.outputs["Points"], inst.inputs["Points"])
    L.new(info.outputs[0], inst.inputs["Instance"])
    L.new(rnd("INT", 0, len(bank.objects) - 1, seed + 1), inst.inputs["Instance Index"])
    L.new(rnd("FLOAT", -0.26, 0.26, seed + 2), yaw.inputs["Z"])
    L.new(yaw.outputs[0], inst.inputs["Rotation"])
    L.new(rnd("FLOAT", 0.94, 1.06, seed + 3), inst.inputs["Scale"])
    L.new(inst.outputs[0], go.inputs["Geometry"])
    return ng


def crowd_scatter(p, meshes, kit):
    """Background figures behind each side's last rank: a few standing variants per side, joined into one mesh
    each and scattered by Geometry Nodes (Poisson, a minimum gap). They hold still and draw no skeletons.
    A side whose rear the camera stands in (the behind view) gets none: its figures would block the lens.
    Returns ({side: (carrier object, variant objects)}, [skipped sides])."""
    n = int(p.get("scatter", 0))
    gap, deep = float(p.get("scatter_gap", 1.2)), float(p.get("scatter_depth", 25.0))
    front = crowd_gap(p) / 2 + int(p.get("ranks", 6)) * float(p.get("rank_spacing", 1.4)) + 2.0
    width = int(p.get("cols", 30)) * float(p.get("spacing", 1.1)) + 4.0
    out, skipped = {}, []
    cam_x = crowd_camera(p)[0].x
    for side, sgn in (("a", -1), ("b", 1))[:int(p.get("sides", 2))]:
        if sgn * cam_x > front - 5.0:
            skipped.append(side)
            continue
        bank = bpy.data.collections.new("pw_scatter_bank_" + side)  # not linked to the scene: instanced only
        variants = []
        for v, (scale, drop) in enumerate(((0.95, ""), (1.0, "helmet"), (1.05, "shield"))):
            fk = set(kit) - {drop}
            f = {"side": side, "action": "hold", "kit": fk, "rank": 0, "stop": None, "pos": (0, 0, 0),
                 "yaw": 0.0 if side == "a" else math.pi, "phase": 1.3 * v, "speed": 1.0, "scale": scale, "delay": 0.0}
            parts, _ = crowd_pose(f, 0.0)
            bm = bmesh.new()
            for part, M in parts.items():
                k = len(bm.verts)
                bm.from_mesh(meshes[part[1:]] if part[0] in "rl" else meshes[part])
                bm.verts.ensure_lookup_table()
                bmesh.ops.transform(bm, matrix=M, verts=bm.verts[k:])
            me = bpy.data.meshes.new("pw_bg_%s%d" % (side, v))
            bm.to_mesh(me)
            bm.free()
            o = bpy.data.objects.new(me.name, me)
            bank.objects.link(o)
            variants.append(o)
        carrier = bpy.data.objects.new("pw_scatter_" + side, bpy.data.meshes.new("pw_scatter_" + side))
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.scale(bm, vec=(deep, width, 1), verts=bm.verts)
        bmesh.ops.translate(bm, vec=(sgn * (front + deep / 2), width / 2 - 2.0, 0), verts=bm.verts)
        bm.to_mesh(carrier.data)
        bm.free()
        bpy.context.scene.collection.objects.link(carrier)
        mod = carrier.modifiers.new("scatter", "NODES")
        mod.node_group = scatter_tree("pw_scatter_" + side, bank, gap, n / (deep * width), int(p.get("seed", 1)) * 7 + len(out))
        out[side] = (carrier, variants)
    return out, skipped


def count_instances(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    names = {o.name for o in objs}
    return sum(1 for i in dg.object_instances if i.is_instance and i.parent and i.parent.original.name in names)


def crowd_camera(p):
    frontage = int(p.get("cols", 30)) * float(p.get("spacing", 1.1))
    reach = crowd_gap(p) / 2 + int(p.get("ranks", 6)) * float(p.get("rank_spacing", 1.4))
    lens = float(p.get("lens", 50))
    # default distance: both armies' depth fits the frame width (half width = distance * 18 / lens)
    dist = float(p.get("cam_dist") or reach * lens / 18 * 0.6)
    h, view = float(p.get("cam_height", 6.0)), p.get("view", "side")
    if p.get("cam"):
        return Vector(p["cam"]), Vector(p.get("aim") or (0, frontage * 0.4, 1.0))
    if view == "side":  # on the battle line, looking down the frontage: both sides, depth stacked by the lens
        return Vector((0, -dist, h)), Vector((0, frontage * 0.25, 0.8))
    if view == "behind":  # behind side A's last rank, looking at the enemy over the shoulders
        back = reach
        return Vector((-back - dist * 0.5, frontage * 0.5, max(h, 2.5))), Vector((0, frontage * 0.5, 1.0))
    if view == "high":  # crane or god's eye
        return Vector((0, -dist * 0.7, max(h, dist))), Vector((0, frontage * 0.4, 0.0))
    raise ValueError("unknown view %s (side, behind, high, or cam and aim points)" % view)


def depth_material(near, far):
    """Inverse depth as emission, near white to far black, one range for the whole shot (a range per frame pulses)."""
    mat = bpy.data.materials.new("pw_depth")
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    cd, outn = nt.nodes.new("ShaderNodeCameraData"), nt.nodes.new("ShaderNodeOutputMaterial")
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "DIVIDE"
    inv.inputs[0].default_value = 1.0
    nt.links.new(cd.outputs["View Z Depth"], inv.inputs[1])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.inputs["From Min"].default_value = 1.0 / far
    mr.inputs["From Max"].default_value = 1.0 / near
    nt.links.new(inv.outputs[0], mr.inputs["Value"])
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1, 1, 1, 1)
    nt.links.new(mr.outputs["Result"], em.inputs["Strength"])
    nt.links.new(em.outputs[0], outn.inputs["Surface"])
    return mat


def render_depth(path, mat, p):
    """One depth frame in Cycles with every object drawn by `mat` and the world black."""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU" if p.get("gpu") else "CPU"
    sc.cycles.samples = int(p.get("samples", 4))
    sc.cycles.use_denoising = False
    sc.view_settings.view_transform = "Raw"  # write the emission value as it is
    if sc.world is None:
        sc.world = bpy.data.worlds.new("pw_world")
    sc.world.color = (0, 0, 0)
    if sc.world.node_tree and sc.world.node_tree.nodes.get("Background"):
        sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    bpy.context.view_layer.material_override = mat
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.context.view_layer.material_override = None


def mist_output(out, near, far):
    """Blender's Mist pass over the shot's one depth range, inverted to near white like the depth pass, written
    by a File Output node as a 16-bit grey PNG (`m_Mist.png`) after each Cycles render. Returns the node group;
    set it as the scene's compositor only for the Cycles render."""
    sc = bpy.context.scene
    ms = sc.world.mist_settings
    ms.start, ms.depth, ms.falloff = near, far - near, "LINEAR"
    sc.view_layers[0].use_pass_mist = True
    ng = bpy.data.node_groups.new("pw_mist", "CompositorNodeTree")
    rl, inv = ng.nodes.new("CompositorNodeRLayers"), ng.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    fo = ng.nodes.new("CompositorNodeOutputFile")
    fo.directory, fo.file_name = out, "m_"
    fo.format.media_type, fo.format.file_format = "IMAGE", "PNG"
    fo.format.color_mode, fo.format.color_depth = "BW", "16"
    fo.file_output_items.new("FLOAT", "Mist")
    ng.links.new(rl.outputs["Mist"], inv.inputs[1])
    ng.links.new(inv.outputs[0], fo.inputs["Mist"])
    return ng


def act_crowd(p):
    """An army blockout and its control passes for a video model, one PNG per frame and pass: depth (inverse
    depth, near white, one range for the whole shot), mist (Blender's Mist pass over the same range, inverted to
    near white, 16-bit, from the same Cycles render), mask (side A red, side B blue, all else black), clay (a
    lit grey render to repaint as a start frame), and 2D OpenPose joints in joints.json for pw.py to draw."""
    from bpy_extras.object_utils import world_to_camera_view
    reset()
    sc = bpy.context.scene
    W, H = (int(v) for v in p["size"])
    frames, fps = int(p.get("frames", 81)), int(p.get("fps", 16))
    out = os.path.abspath(p["out"])
    kit = set(p.get("kit", ["spear", "shield", "helmet"]))
    figs = crowd_layout(p)
    meshes = crowd_meshes(kit, p.get("spear_radius") or 0.018)
    col = bpy.data.collections.new("pw_crowd")
    sc.collection.children.link(col)
    objs = []  # (figure index, part, object)
    for i, f in enumerate(figs):
        for n in CROWD_PARTS + [k for k in ("spear", "shield", "helmet") if k in f["kit"]]:
            o = bpy.data.objects.new("f%d_%s" % (i, n), meshes[n[1:]] if n[0] in "rl" else meshes[n])
            col.objects.link(o)
            objs.append((i, n, o))
    ground = bpy.data.objects.new("pw_ground", bpy.data.meshes.new("pw_ground"))
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=float(p.get("ground_m", 600)))
    bm.to_mesh(ground.data)
    bm.free()
    sc.collection.objects.link(ground)
    scat, scat_skipped = crowd_scatter(p, meshes, kit) if int(p.get("scatter", 0)) > 0 else ({}, [])

    cam_data = bpy.data.cameras.new("pw_cam")
    cam_data.lens, cam_data.sensor_width, cam_data.sensor_fit = float(p.get("lens", 50)), 36.0, "HORIZONTAL"
    cam_data.clip_start, cam_data.clip_end = 0.1, 5000
    cam = bpy.data.objects.new("pw_cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    loc0, aim = crowd_camera(p)
    move, span = p.get("move", "static"), aim - loc0
    if move not in ("static", "push", "crane", "truck"):
        raise ValueError("unknown move %s (static, push, crane, truck)" % move)

    cf = p.get("camera_file")

    def cam_at(k):
        if cf:
            return camfile_set(cam, cf, k)
        u = k / max(frames - 1, 1)
        e = u * u * (3 - 2 * u)  # ease in and out
        loc = {"static": loc0, "push": loc0 + span * 0.25 * e,
               "crane": loc0 + Vector((0, 0, span.length * 0.35 * e)),
               "truck": loc0 + Vector((span.length * 0.2 * e, 0, 0))}[move]
        cam.location = loc
        cam.rotation_euler = (aim - loc).to_track_quat("-Z", "Y").to_euler()
        return loc

    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.fps = fps
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    if sc.world is None:
        sc.world = bpy.data.worlds.new("pw_world")

    # One depth range for the whole shot: a range per frame makes the depth video pulse.
    # It spans the nearest ground in frame (bottom edge) to beyond the farthest figure, sampled over the shot.
    near, far = math.inf, 0.0
    for k in list(range(0, frames, max(1, frames // 8))) + [frames - 1]:
        loc = cam_at(k)
        bpy.context.view_layer.update()
        R = cam.matrix_world.to_3x3()
        fwd = R @ Vector((0, 0, -1))
        bottom = R @ Vector((0, -(H / 2) / (W * cam_data.lens / 36.0), -1.0))
        if bottom.z < 0:
            hit = bottom * (-loc.z / bottom.z)
            near = min(near, hit.dot(fwd))
        for f in figs:
            neck = crowd_pose(f, k / fps)[1][1]
            d = (neck - loc).dot(fwd)
            if d > 0:
                near, far = min(near, d - 1.0), max(far, d)
        for carrier, _ in scat.values():  # the far edge of each scatter, so its figures do not clip to black
            lo_c, hi_c = bounds([carrier])
            for x in (lo_c[0], hi_c[0]):
                d = (Vector((x, (lo_c[1] + hi_c[1]) / 2, 1.5)) - loc).dot(fwd)
                if d > 0:
                    far = max(far, d)
    near = max(0.3, near if near < math.inf else 1.0)
    far = float(p.get("far") or max(far, near + 1) * 1.3)

    depth_mat = depth_material(near, far)

    side_rgb = {"a": (1.0, 0.0, 0.0, 1), "b": (0.0, 0.0, 1.0, 1)}
    clay_rgb = {"a": (0.55, 0.42, 0.36, 1), "b": (0.36, 0.42, 0.52, 1)}
    passes = list(p.get("passes", ["depth", "mask", "clay", "pose"]))
    os.makedirs(out, exist_ok=True)  # pose alone writes only joints.json here
    for d in passes:
        if d != "pose":
            os.makedirs(os.path.join(out, d), exist_ok=True)
    mist_ng = mist_output(os.path.join(out, "mist"), near, far) if "mist" in passes else None
    keys = sorted({0, frames // 2, frames - 1}) if p.get("preview") else list(range(frames))
    pose_min = float(p.get("pose_min_px", 40))
    joints_out = []
    aa_clay, dither_clay = sc.display.render_aa, sc.render.dither_intensity
    t0 = time.time()
    for k in keys:
        cam_at(k)
        for f in figs:
            f["_parts"], f["_j"] = crowd_pose(f, k / fps)
        for i, n, o in objs:
            o.matrix_world = figs[i]["_parts"][n]
        bpy.context.view_layer.update()
        if "pose" in passes:
            people = []
            for f in figs:
                pj = [world_to_camera_view(sc, cam, v) for v in f["_j"]]
                if min(q.z for q in pj) <= 0.1:
                    continue
                px = [(q.x * W, (1 - q.y) * H) for q in pj]
                tall = abs(px[0][1] - (px[10][1] + px[13][1]) / 2)
                if tall < pose_min or not any(0 <= x < W and 0 <= y < H for x, y in px):
                    continue
                for i in hidden_face_points(f["_j"], cam.matrix_world.translation):
                    px[i] = (-1, -1)  # a detector would not see them; drawn, they turn a back into a face
                people.append([round(sum(q.z for q in pj) / 18, 2), [[round(x, 1), round(y, 1)] for x, y in px]])
            people.sort(key=lambda q: -q[0])  # far first, so near skeletons draw on top
            joints_out.append({"frame": k + 1, "people": people})
        name = "%04d.png" % (k + 1)
        if "mist" in passes:  # inside this loop: the .blend keeps only the last pose (L-012)
            sc.compositing_node_group = mist_ng
        if "depth" in passes or "mist" in passes:
            dpath = os.path.join(out, "depth" if "depth" in passes else "mist", name)
            render_depth(dpath, depth_mat, p)
        if "mist" in passes:
            sc.compositing_node_group = None
            os.replace(os.path.join(out, "mist", "m_Mist.png"), os.path.join(out, "mist", name))
        for pas in ("mask", "clay"):
            if pas not in passes:
                continue
            flat = pas == "mask"
            sc.render.engine = "BLENDER_WORKBENCH"
            sc.display.render_aa = "OFF" if flat else aa_clay  # a mask holds only its exact side colours:
            sc.render.dither_intensity = 0.0 if flat else dither_clay  # no blended edges, no +-1 dither noise
            sc.view_settings.view_transform = "Standard"
            sh = sc.display.shading
            sh.color_type = "OBJECT"
            sh.light = "FLAT" if flat else "STUDIO"
            sh.show_shadows = sh.show_cavity = sh.show_specular_highlight = not flat
            sh.show_object_outline = False
            sh.shadow_intensity = 0.5
            sc.display.light_direction = (0.45, -0.35, 0.82)
            for i, n, o in objs:
                o.color = (side_rgb if flat else clay_rgb)[figs[i]["side"]]
            for s, (carrier, variants) in scat.items():
                for o in [carrier] + variants:
                    o.color = (side_rgb if flat else clay_rgb)[s]
            ground.color = (0, 0, 0, 1) if flat else (0.48, 0.45, 0.38, 1)
            sc.world.color = (0, 0, 0) if flat else (0.62, 0.66, 0.72)
            sc.render.filepath = os.path.join(out, pas, name)
            bpy.ops.render.render(write_still=True)
        sc.display.render_aa, sc.render.dither_intensity = aa_clay, dither_clay  # the next frame's depth and mist as before
    if "pose" in passes:
        with open(os.path.join(out, "joints.json"), "w", encoding="utf-8") as fh:
            json.dump({"size": [W, H], "frames": joints_out}, fh, separators=(",", ":"))
    cams = []
    for k in range(frames):
        cam_at(k)
        bpy.context.view_layer.update()
        cams.append([round(v, 5) for row in cam.matrix_world for v in row])
    with open(os.path.join(out, "camera.json"), "w", encoding="utf-8") as fh:
        json.dump({"lens_mm": cam_data.lens, "sensor_mm": 36.0, "size": [W, H], "fps": fps,
                   "matrix_world_rows": cams}, fh, separators=(",", ":"))
    if p.get("save_blend"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "crowd.blend"))
    return {"out": out, "figures": {s: sum(1 for f in figs if f["side"] == s) for s in ("a", "b")},
            "objects": len(objs), "frames_rendered": len(keys), "frames": frames, "fps": fps, "size": [W, H],
            "near_m": round(near, 2), "far_m": round(far, 2), "camera": [round(v, 2) for v in loc0],
            "aim": [round(v, 2) for v in aim], "passes": passes, "render_seconds": round(time.time() - t0, 1),
            **({"scatter": {s: count_instances([c]) for s, (c, _) in scat.items()}} if scat else {}),
            **({"scatter_skipped": "side %s: the camera stands in its rear" % ",".join(scat_skipped)} if scat_skipped else {})}


# -- duel

def ik(a, t, l1, l2, pole):
    """Two-bone IK: (middle joint, end) of a limb from a toward t with segment lengths l1 and l2, bent toward pole."""
    d = t - a
    dist = max(min(d.length, (l1 + l2) * 0.999), 0.05)
    dn = d.normalized()
    x = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(l1 * l1 - x * x, 0.0))
    side = pole - dn * pole.dot(dn)
    if side.length < 1e-6:
        side = Vector((0, 0, 1)) - dn * dn.z
    return a + dn * x + side.normalized() * h, a + dn * dist


def duel_figure(f, q):
    """World matrices of each part and the 18 COCO joints of fighter f in the resolved pose q (pw.py's
    duel_pose_at): the crowd mannequin posed by IK to hand and foot targets, blades rigid on the wrists."""
    s = f["scale"]
    base = (Matrix.Translation((f["mark"][0], f["mark"][1], 0)) @ Matrix.Rotation(math.radians(90 - f["facing"]), 4, "Z")
            @ Matrix.Translation((q["root"][0], q["root"][1], 0)) @ Matrix.Rotation(math.radians(q["yaw"]), 4, "Z")
            @ Matrix.Diagonal((s, s, s, 1.0)))
    up = Vector(q["spine"]).normalized()
    fw = Vector(q["chest"])
    fw = (fw - up * fw.dot(up)).normalized()
    lf = up.cross(fw)
    T3 = Matrix((fw, lf, up)).transposed()
    pelvis = Vector((0, 0, q["pelvis_z"]))
    neck = pelvis + up * 0.55
    head = neck + up * 0.15
    J = {}
    parts = {"torso": base @ Matrix.Translation(pelvis) @ T3.to_4x4(), "head": base @ Matrix.Translation(head)}
    for side, sg in (("r", -1), ("l", 1)):
        hip, sh = pelvis + lf * 0.1 * sg, pelvis + up * 0.48 + lf * 0.2 * sg
        knee, ank = ik(hip, Vector(q[side + "foot"]), 0.46, 0.46, fw + lf * 0.15 * sg)
        elb, wri = ik(sh, sh + Vector(q[side + "hand"]), 0.30, 0.30, T3 @ Vector((-0.3, 0.6 * sg, -1)))
        J.update({side + "hip": hip, side + "knee": knee, side + "ankle": ank, side + "sh": sh, side + "elbow": elb, side + "wrist": wri})
        parts[side + "thigh"], parts[side + "shin"] = base @ seg(hip, knee - hip), base @ seg(knee, ank - knee)
        parts[side + "upper"], parts[side + "fore"] = base @ seg(sh, elb - sh), base @ seg(elb, wri - elb)
        if f["weapons"].get({"r": "right", "l": "left"}[side]) and q[side + "blade"] is not None:
            bd = Vector(q[side + "blade"]).normalized()
            parts[side + "guard"] = base @ Matrix.Translation(wri + bd * 0.06)
            parts[side + "blade"] = base @ seg(wri + bd * 0.08, bd)
    if f.get("cloak"):
        parts["hood"] = base @ Matrix.Translation(head - fw * 0.025 + up * 0.01)
        parts["cloak"] = base @ Matrix.Translation(pelvis + up * 0.52 - fw * 0.15) @ T3.to_4x4()
    joints = [head + fw * 0.12, neck, J["rsh"], J["relbow"], J["rwrist"], J["lsh"], J["lelbow"], J["lwrist"],
              J["rhip"], J["rknee"], J["rankle"], J["lhip"], J["lknee"], J["lankle"],
              head + fw * 0.1 + up * 0.03 - lf * 0.045, head + fw * 0.1 + up * 0.03 + lf * 0.045, head - lf * 0.12, head + lf * 0.12]
    return parts, [base @ j for j in joints]


def duel_room(p):
    """The set: a .blend opened, a script run (it sees the duel file as DUEL; `call` names a function to run
    after it), or a plain floor. Returns the room's objects."""
    reset()
    room = p["spec"].get("room") or {}
    if room.get("blend"):
        bpy.ops.wm.open_mainfile(filepath=room["blend"])
    elif room.get("script"):
        g = {"__file__": room["script"], "__name__": "pw_duel_room", "DUEL": p["spec"]}
        with open(room["script"], encoding="utf-8") as fh:
            exec(compile(fh.read(), room["script"], "exec"), g)
        if room.get("call"):
            g[room["call"]]()
    else:
        floor = bpy.data.objects.new("pw_floor", make("pw_floor", lambda bm: bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=15)))
        bpy.context.scene.collection.objects.link(floor)
    return [o for o in bpy.context.scene.objects if o.type in ("MESH", "CURVE", "SURFACE", "META", "FONT")]


def duel_camera(c):
    sc = bpy.context.scene
    if c.get("object"):
        cam = bpy.data.objects.get(c["object"])
        if cam is None or cam.type != "CAMERA":
            raise ValueError("no camera object %r in the room" % c["object"])
    else:
        cam = bpy.data.objects.new("pw_duel_cam", bpy.data.cameras.new("pw_duel_cam"))
        sc.collection.objects.link(cam)
        cam.location = Vector(c["pos"])
        cam.rotation_euler = (Vector(c["aim"]) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.sensor_width = 36.0
    if c.get("lens"):
        cam.data.lens = float(c["lens"])
    cam.data.sensor_fit = "HORIZONTAL"
    sc.camera = cam
    return cam


def canny(g, lo, hi):
    """Edges (bool) of a grey image (rows top first, 0-255) as OpenCV's Canny after a 3x3 Gaussian: Sobel, L1
    magnitude, non-maximum suppression in four directions, hysteresis between lo and hi."""
    H, W = g.shape

    def conv(a, k):
        pad = np.pad(a, 1, mode="edge")
        return sum(k[i][j] * pad[i:i + H, j:j + W] for i in range(3) for j in range(3) if k[i][j])

    g = conv(g, [[1 / 16, 2 / 16, 1 / 16], [2 / 16, 4 / 16, 2 / 16], [1 / 16, 2 / 16, 1 / 16]])
    gx, gy = conv(g, [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]), conv(g, [[-1, -2, -1], [0, 0, 0], [1, 2, 1]])
    mag = np.abs(gx) + np.abs(gy)
    ang = np.degrees(np.arctan2(gy, gx)) % 180
    pad = np.pad(mag, 1)
    nb = lambda dy, dx: pad[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]  # noqa: E731
    thin = np.zeros((H, W), bool)
    for a0, a1, dy, dx in ((0, 22.5, 0, 1), (157.5, 181, 0, 1), (22.5, 67.5, 1, 1), (67.5, 112.5, 1, 0), (112.5, 157.5, 1, -1)):
        thin |= (ang >= a0) & (ang < a1) & (mag > nb(dy, dx)) & (mag >= nb(-dy, -dx))
    weak, edges = thin & (mag >= lo), thin & (mag >= hi)
    for _ in range(2000):  # grow strong edges along weak ones until nothing changes
        e = np.pad(edges, 1)
        grown = weak & np.logical_or.reduce([e[1 + dy:1 + dy + H, 1 + dx:1 + dx + W] for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
        if (grown == edges).all():
            break
        edges = grown
    return edges


def canny_png(src, dst, factor, lo, hi):
    """Canny of a rendered PNG, shrunk by an integer factor first (an area average, as the clay is rendered large)."""
    img = bpy.data.images.load(src, check_existing=False)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    g = (px.reshape(h, w, 4)[::-1, :, :3] @ np.array([0.299, 0.587, 0.114], np.float32)) * 255
    g = g[:h - h % factor, :w - w % factor].reshape(h // factor, factor, w // factor, factor).mean(axis=(1, 3))
    e = canny(g, lo, hi)[::-1].astype(np.float32)
    out = bpy.data.images.new("pw_canny", e.shape[1], e.shape[0])
    rgba = np.ones((e.size, 4), np.float32)
    rgba[:, :3] = e.reshape(-1, 1)
    out.pixels.foreach_set(rgba.ravel())
    out.filepath_raw, out.file_format = dst, "PNG"
    out.save()
    bpy.data.images.remove(out)


def act_duel(p):
    """Two (or more) posed fighters in a set, through the shot's camera, one PNG per frame and pass: depth (real
    blades), depth_thick (blades thick_blade_m square, so a far blade stays a bar), clay (Workbench at twice the
    size, fighters tinted) and its Canny, and COCO-18 joints in joints.json with face points turned from the lens
    left out. Poses come resolved per frame from pw.py."""
    from bpy_extras.object_utils import world_to_camera_view
    spec, poses = p["spec"], p["poses"]
    room = duel_room(p)
    sc = bpy.context.scene
    cf = p.get("camera_file")
    cam = duel_camera(spec["camera"] if not cf else {"pos": [0, 0, 0], "aim": [1, 0, 0]})
    W, H = p["size"]
    fps, out, frames = int(p["fps"]), os.path.abspath(p["out"]), p["render"]
    figs = spec["fighters"]
    mesh = crowd_meshes(())
    mesh.update({"guard": make("pw_guard", sphere(0.05)), "hood": make("pw_hood", sphere(0.155, 12, 8)),
                 "cloak": make("pw_cloak", box(0.10, 0.62, 1.15, -1.15))})
    col = bpy.data.collections.new("pw_duel")
    sc.collection.children.link(col)
    objs = {}  # fighter -> part -> object
    for fn, f in figs.items():
        names = ["torso", "head"] + [s + n for s in "rl" for n in ("thigh", "shin", "upper", "fore")]
        for hand, length in f["weapons"].items():
            mesh["%s_%s" % (fn, hand)] = make("pw_blade", box(0.016, 0.006, length, -length))
            names += [hand[0] + "guard", hand[0] + "blade"]
        names += ["hood", "cloak"] if f.get("cloak") else []
        objs[fn] = {}
        for n in names:
            me = mesh["%s_%s" % (fn, {"r": "right", "l": "left"}[n[0]])] if n.endswith("blade") else mesh[n[1:] if n[1:] in mesh and n[0] in "rl" else n]
            o = bpy.data.objects.new("%s_%s" % (fn, n), me)
            col.objects.link(o)
            objs[fn][n] = o
    rest = {}

    def flown(fn, part, t, held):
        """A part in flight: from where it was at t0 to its mark on the floor, arcing and spinning; its lead part
        (the first listed) carries the others, so a hood stays on its cloak."""
        for i, x in enumerate(spec["fly"]):
            if x["fighter"] != fn or part not in x["parts"]:
                continue
            if t < x["t0"]:
                return held
            if i not in rest:
                rest[i] = duel_figure(figs[fn], x["pose_t0"])[0]
            m0, p0 = rest[i].get(part), rest[i][x["parts"][0]].to_translation()
            if m0 is None:
                return None
            u = min(1.0, (t - x["t0"]) / (x["t1"] - x["t0"]))
            e = u * u * (3 - 2 * u)
            rot = m0.to_quaternion().slerp(Quaternion((0, 1, 0), math.pi / 2) @ Quaternion((0, 0, 1), math.radians(x.get("land_yaw", 0))), e)
            if x.get("spin"):
                rot = Quaternion((0, 0, 1), 2 * math.pi * x["spin"] * e) @ rot
            end = Vector((x["to"][0], x["to"][1], x.get("rest_z", 0.05)))
            pos = p0.lerp(end, e) + Vector((0, 0, x.get("arc", 0.4) * math.sin(math.pi * u))) + (m0.to_translation() - p0) * (1 - e)
            return Matrix.Translation(pos) @ rot.to_matrix().to_4x4()
        return held

    def place(i, thick):
        joints = {}
        for fn, f in figs.items():
            parts, joints[fn] = duel_figure(f, poses[fn][i])
            for n, o in objs[fn].items():
                m = flown(fn, n, frames[i] / fps, parts.get(n))
                o.hide_render = m is None
                if m is not None:
                    o.matrix_world = m @ Matrix.Diagonal((thick / 0.016, thick / 0.006, 1, 1)) if thick and n.endswith("blade") else m
        bpy.context.view_layer.update()
        return joints

    sc.render.resolution_x, sc.render.resolution_y, sc.render.fps = W, H, fps
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    if sc.world is None:
        sc.world = bpy.data.worlds.new("pw_world")
    depth_mat = depth_material(spec["near"], spec["far"])
    for d in ("depth", "depth_thick", "clay", "canny"):
        os.makedirs(os.path.join(out, d), exist_ok=True)
    for o in room:
        o.color = (0.75, 0.75, 0.75, 1)
    for fn, f in figs.items():
        for n, o in objs[fn].items():
            o.color = (0.95, 0.95, 0.95, 1) if n.endswith(("blade", "guard")) else tuple(f.get("tint", (0.6, 0.6, 0.6))[:3]) + (1,)
    cpos = cam.matrix_world.translation
    joints_out, in_frame, cams = [], {fn: {} for fn in figs}, []
    t0 = time.time()
    for i, k in enumerate(frames):
        name = "%04d.png" % (k + 1)
        if cf:
            cpos = camfile_set(cam, cf, k)
            cams.append([round(v, 5) for row in cam.matrix_world for v in row])
        sc.render.resolution_percentage = 100
        J = place(i, 0)
        render_depth(os.path.join(out, "depth", name), depth_mat, p)
        people = []
        for fn, js in J.items():
            pj = [world_to_camera_view(sc, cam, v) for v in js]
            inside = sum(1 for q in pj if q.z > 0 and 0 <= q.x <= 1 and 0 <= q.y <= 1) / 18.0
            if i in (0, len(frames) - 1):
                in_frame[fn]["first" if i == 0 else "last"] = round(inside, 2)
            hide = set(hidden_face_points(js, cpos))
            people.append([round(sum(q.z for q in pj) / 18, 2),
                           [[round(q.x * W, 1), round((1 - q.y) * H, 1)] if q.z > 0.1 and j not in hide else [-1, -1] for j, q in enumerate(pj)]])
        people.sort(key=lambda q: -q[0])  # far first, so the near skeleton draws on top
        joints_out.append({"frame": k + 1, "people": people})
        sc.render.engine = "BLENDER_WORKBENCH"
        sc.render.resolution_percentage = 200  # clay large: a clean Canny after the shrink, and a sharp start frame
        sc.view_settings.view_transform = "Standard"
        sh = sc.display.shading
        sh.light, sh.color_type, sh.background_type = "STUDIO", "OBJECT", "WORLD"
        sh.show_cavity, sh.show_shadows, sh.show_object_outline = True, True, False
        sh.cavity_type, sh.cavity_ridge_factor, sh.cavity_valley_factor = "BOTH", 1.5, 1.5
        sc.world.color = (0, 0, 0)
        sc.render.filepath = os.path.join(out, "clay", name)
        bpy.ops.render.render(write_still=True)
        canny_png(os.path.join(out, "clay", name), os.path.join(out, "canny", name), 2, *spec["canny"])
        sc.render.resolution_percentage = 100
        place(i, spec["thick_blade_m"])
        render_depth(os.path.join(out, "depth_thick", name), depth_mat, p)
    with open(os.path.join(out, "joints.json"), "w", encoding="utf-8") as fh:
        json.dump({"size": [W, H], "frames": joints_out}, fh, separators=(",", ":"))
    with open(os.path.join(out, "camera.json"), "w", encoding="utf-8") as fh:
        json.dump({"lens_mm": cam.data.lens, "sensor_mm": cam.data.sensor_width, "size": [W, H], "fps": fps,
                   "matrix_world_rows": cams or [round(v, 5) for row in cam.matrix_world for v in row]}, fh)
    if p.get("save_blend"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "duel.blend"))
    return {"out": out, "frames_rendered": len(frames), "in_frame": in_frame, "room_objects": len(room),
            "near_m": spec["near"], "far_m": spec["far"], "render_seconds": round(time.time() - t0, 1)}


# -- video references from a generated mesh

TURN_AZ = {"front": 0, "3q": 45, "side": 90, "3q_back": 135, "back": 180, "3q_left": -45, "left": -90}


def srgb_to_linear(c):
    return ((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92


def stand_up(objs, yaw=0.0, height_m=None, longest_m=None):
    """Parent everything to one root, turn it by yaw about +Z, scale to a height (or a longest side), stand it on
    z = 0 centred on the origin. Returns the root and the new bounds."""
    sc = bpy.context.scene
    root = bpy.data.objects.new("pw_root", None)
    sc.collection.objects.link(root)
    for o in list(sc.objects):
        if o.parent is None and o is not root and o.type != "CAMERA" and o.type != "LIGHT":
            o.parent = root
    root.rotation_euler = (0, 0, math.radians(yaw))
    bpy.context.view_layer.update()
    lo, hi = bounds(objs)
    ext = [hi[i] - lo[i] for i in range(3)]
    s = (longest_m / max(max(ext), 1e-9)) if longest_m else (height_m / max(ext[2], 1e-9)) if height_m else 1.0
    root.scale = (s, s, s)
    bpy.context.view_layer.update()
    lo, hi = bounds(objs)
    root.location = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    bpy.context.view_layer.update()
    lo, hi = bounds(objs)
    return root, Vector(lo), Vector(hi), s


def grey_studio(grey=0.5, light=1.0):
    """Flat light: a white world lights the model, a mid-grey world is what the camera sees behind it."""
    sc = bpy.context.scene
    w = bpy.data.worlds.new("pw_grey")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    lp, lit, bg = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeBackground")
    lit.inputs["Color"].default_value = (1, 1, 1, 1)
    lit.inputs["Strength"].default_value = light
    g = srgb_to_linear(grey)
    bg.inputs["Color"].default_value = (g, g, g, 1)
    mix, out = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(lit.outputs[0], mix.inputs[1])
    nt.links.new(bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


def act_turnaround(p):
    """Eye-level perspective views of a textured model on flat mid-grey, for a video model's reference pictures
    (MiniMax H3 --ref, Wan or Kling references): long lens, shadowless light, Cycles on the CPU."""
    objs = load(p["file"])
    if not objs:
        raise ValueError("no mesh objects to render")
    _, lo, hi, s = stand_up(objs, p.get("yaw", 0.0), p.get("height_m"))
    ext = hi - lo
    grey_studio(p.get("grey", 0.5))
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU" if p.get("gpu") else "CPU"
    sc.cycles.samples = int(p.get("samples", 48))
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = "Standard"
    W, H = (int(v) for v in p.get("size", [768, 1152]))
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    lens = float(p.get("lens", 85))
    cam_data = bpy.data.cameras.new("pw_cam")
    cam_data.lens, cam_data.sensor_fit, cam_data.sensor_width = lens, "AUTO", 36
    cam = bpy.data.objects.new("pw_cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    long_side = 18.0 / lens  # tan of half the field of view across the longer image side
    tan_v = long_side * (min(W, H) / max(W, H) if W > H else 1.0)
    tan_h = long_side * (min(W, H) / max(W, H) if H > W else 1.0)
    foot = math.hypot(ext.x, ext.y)
    dist = max(ext.z / 2 / tan_v, foot / 2 / tan_h) * float(p.get("margin", 1.12)) + foot / 2
    cam_data.clip_start, cam_data.clip_end = dist / 100, dist * 10
    centre = Vector((0, 0, ext.z / 2))
    el = math.radians(float(p.get("elev", 4.0)))
    os.makedirs(p["out"], exist_ok=True)
    shots = []
    for v in p.get("views", ["front", "3q", "side", "back"]):
        if v not in TURN_AZ:
            raise ValueError("unknown view %s (known: %s)" % (v, ", ".join(TURN_AZ)))
        az = math.radians(TURN_AZ[v])
        d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        cam.location = centre + d * dist
        cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        path = os.path.join(p["out"], "view_%s.png" % v)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        shots.append({"view": v, "path": path, "azimuth_deg": TURN_AZ[v]})
    res = {"shots": shots, "dims_m": [round(x, 5) for x in ext], "scale": s, "lens": lens, "size": [W, H]}
    if p.get("sheet", True) and len(shots) > 1 and np is not None:
        res["sheet"] = stitch([x["path"] for x in shots], os.path.join(p["out"], "sheet.png"), len(shots))
    return res


def rgb_to_hsv_np(rgb):
    mx, mn = rgb.max(-1), rgb.min(-1)
    d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-9), 0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    dd = np.maximum(d, 1e-9)
    h = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) / 6.0
    h = np.where(d > 0, h, 0)
    return np.stack([h % 1.0, s, mx], -1)


def hsv_to_rgb_np(hsv):
    h, s, v = hsv[..., 0] * 6.0, hsv[..., 1], hsv[..., 2]
    i = np.floor(h).astype(np.int32) % 6
    f = h - np.floor(h)
    pp, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    choices = [(v, t, pp), (q, v, pp), (pp, v, t), (pp, q, v), (t, pp, v), (v, pp, q)]
    out = np.zeros(hsv.shape, dtype=np.float32)
    for k, (r, g, b) in enumerate(choices):
        m = i == k
        out[..., 0][m], out[..., 1][m], out[..., 2][m] = r[m], g[m], b[m]
    return out


def base_colour_nodes(objs):
    """The image texture node feeding each material's Principled Base Color (through mix nodes)."""
    found = []
    for o in objs:
        for slot in o.material_slots:
            m = slot.material
            if not m or not m.use_nodes:
                continue
            bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            node = bsdf.inputs["Base Color"].links[0].from_node if bsdf and bsdf.inputs["Base Color"].links else None
            while node is not None and node.type != "TEX_IMAGE":
                ins = [l.from_node for i in node.inputs for l in i.links]
                node = ins[0] if ins else None
            if node is not None and node.image is not None and node not in found:
                found.append(node)
    return found


def head_front_mask(objs, img_w, img_h, head_frac, front_dot):
    """Texels inside the UV triangles of front-facing (-Y) faces in the top head_frac of the model."""
    lo, hi = bounds(objs)
    top = hi[2] - head_frac * (hi[2] - lo[2])
    mask = np.zeros((img_h, img_w), dtype=bool)
    tris = 0
    for o in objs:
        me = o.data
        uvl = me.uv_layers.active
        if uvl is None:
            continue
        me.calc_loop_triangles()
        mw = o.matrix_world
        rot = mw.to_3x3()
        for lt in me.loop_triangles:
            c = mw @ Vector(lt.center)
            n = (rot @ Vector(lt.normal)).normalized()
            if c.z < top or -n.y < front_dot:
                continue
            tris += 1
            uv = np.array([uvl.data[li].uv[:] for li in lt.loops]) * [img_w, img_h]
            x0, y0 = np.floor(uv.min(0)).astype(int)
            x1, y1 = np.ceil(uv.max(0)).astype(int)
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, img_w - 1), min(y1, img_h - 1)
            if x1 < x0 or y1 < y0:
                continue
            ys, xs = np.mgrid[y0:y1 + 1, x0:x1 + 1]
            (ax, ay), (bx, by), (cx, cy) = uv
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-12:
                continue
            px, py = xs + 0.5, ys + 0.5
            w0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
            w1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
            inside = (w0 >= -0.02) & (w1 >= -0.02) & (w0 + w1 <= 1.02)
            mask[y0:y1 + 1, x0:x1 + 1] |= inside
    return mask, tris


def dilate(m, r):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def fix_base_colour(objs, p, out_png):
    """Recolour the plastic toward measured photo values and erase a smeared painted marking on the head front,
    on the base colour image; saves it as out_png and swaps it into the materials."""
    nodes = base_colour_nodes(objs)
    if not nodes:
        return {"skipped": "no base colour texture"}
    img = nodes[0].image
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    rgb = px[..., :3].copy()
    res = {"size": [w, h]}
    er = p.get("erase")
    if er:
        region, tris = head_front_mask(objs, w, h, float(p.get("head_frac", 0.13)), float(p.get("front_dot", 0.5)))
        hsv = rgb_to_hsv_np(rgb)
        if er == "white":
            mark = (rgb.min(-1) > 0.55) & (hsv[..., 1] < 0.3)
        elif er == "red":
            mark = ((hsv[..., 0] < 0.06) | (hsv[..., 0] > 0.92)) & (hsv[..., 1] > 0.35) & (hsv[..., 2] > 0.2)
        else:
            raise ValueError("--erase takes white or red")
        hit = dilate(mark & region, 3) & region
        rest = region & ~hit
        fill = np.median(rgb[rest], 0) if rest.any() else np.array([0.1, 0.1, 0.1], dtype=np.float32)
        rgb[hit] = fill
        res["erase"] = {"head_triangles": tris, "region_px": int(region.sum()), "erased_px": int(hit.sum()),
                        "fill_rgb": [round(float(x) * 255) for x in fill]}
    rc = p.get("recolour")
    if rc:
        hsv = rgb_to_hsv_np(rgb)
        lo_h, hi_h = rc.get("from_hue", [0.0, 1.0])
        m = (hsv[..., 1] > rc.get("min_sat", 0.12)) & (hsv[..., 2] > rc.get("min_val", 0.0)) & \
            (hsv[..., 0] >= lo_h) & (hsv[..., 0] <= hi_h)
        if m.any():
            ms, mv = float(np.median(hsv[..., 1][m])), float(np.median(hsv[..., 2][m]))
            hsv[..., 0][m] = rc["hue"]
            if rc.get("sat") is not None:
                hsv[..., 1][m] = np.clip(hsv[..., 1][m] * rc["sat"] / max(ms, 1e-6), 0, 1)
            if rc.get("val") is not None:
                hsv[..., 2][m] = np.clip(hsv[..., 2][m] * rc["val"] / max(mv, 1e-6), 0, 1)
            rgb = hsv_to_rgb_np(hsv)
            res["recolour"] = {"texels": int(m.sum()), "from_median_sat_val": [round(ms, 3), round(mv, 3)]}
        else:
            res["recolour"] = {"texels": 0, "note": "no texel matched --from-hue/--min-sat/--min-val"}
    px[..., :3] = rgb
    new = bpy.data.images.new("pw_basecolour", w, h, alpha=True)
    new.pixels.foreach_set(px.ravel())
    new.filepath_raw = out_png
    new.file_format = "PNG"
    new.save()
    saved = bpy.data.images.load(out_png)
    for n in nodes:
        n.image = saved
    res["texture"] = out_png
    return res


def act_mark(p):
    """Finish a generated figure for video: fix its base colour, put a clean painted marking (a letter or number)
    on the head's front face as a thin text mesh, scale it to real size, export."""
    objs = load(p["file"])
    if not objs:
        raise ValueError("no mesh objects")
    res = {}
    out = p["out"]
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    if p.get("recolour") or p.get("erase"):
        res["texture"] = fix_base_colour(objs, p, os.path.splitext(out)[0] + "_basecolor.png")
    _, lo, hi, s = stand_up(objs, p.get("yaw", 0.0), p.get("height_m"), p.get("longest_m"))
    res["dims_m"] = [round(v, 5) for v in hi - lo]
    res["scale"] = s
    text = p.get("text")
    if text:
        sc = bpy.context.scene
        deps = bpy.context.evaluated_depsgraph_get()
        H = hi.z - lo.z
        top = hi.z - float(p.get("head_frac", 0.13)) * H
        hits, N = [], 41
        for i in range(N):
            for j in range(N):
                o = Vector((lo.x + (hi.x - lo.x) * i / (N - 1), lo.y - 1, top + (hi.z - top) * j / (N - 1)))
                ok, loc, nrm, _, _, _ = sc.ray_cast(deps, o, Vector((0, 1, 0)))
                if ok and nrm.y < -0.7:
                    hits.append(loc.copy())
        if len(hits) < 10:
            raise ValueError("head front not found (%d ray hits): check --yaw (the face must look at -Y) and --head-frac" % len(hits))
        yf = sorted(hh.y for hh in hits)[len(hits) // 2]
        face = [hh for hh in hits if abs(hh.y - yf) < 0.04 * H]  # the flat front, not the jaw or neck
        k = max(1, len(face) // 40)
        xs, zs = sorted(hh.x for hh in face), sorted(hh.z for hh in face)
        x0, x1, z0, z1 = xs[k], xs[-k - 1], zs[k], zs[-k - 1]
        yfront = sorted(hh.y for hh in face)[len(face) // 50]  # the most forward part, so no stroke sinks in
        fw, fh = x1 - x0, z1 - z0
        curve = bpy.data.curves.new("pw_mark", "FONT")
        curve.body = text
        if p.get("font"):
            try:
                curve.font = bpy.data.fonts.load(p["font"])
            except Exception as e:
                res["font_error"] = str(e)[:120]
        curve.align_x, curve.align_y = "CENTER", "CENTER"
        curve.extrude = 0.02
        txt = bpy.data.objects.new("pw_mark", curve)
        sc.collection.objects.link(txt)
        select_only([txt], txt)
        bpy.ops.object.convert(target="MESH")
        txt = bpy.context.active_object
        vs = [v.co.copy() for v in txt.data.vertices]
        tx0, tx1 = min(v.x for v in vs), max(v.x for v in vs)
        ty0, ty1 = min(v.y for v in vs), max(v.y for v in vs)
        for v in txt.data.vertices:
            v.co.x -= (tx0 + tx1) / 2
            v.co.y -= (ty0 + ty1) / 2
        tw, th = tx1 - tx0, ty1 - ty0
        sz = min(float(p.get("text_frac", 0.75)) * fh / th, float(p.get("width_frac", 0.92)) * fw / tw)
        txt.scale = (sz, sz, sz * 0.5)
        txt.rotation_euler = (math.radians(90), 0, 0)
        gap = 0.003 * H
        txt.location = Vector(((x0 + x1) / 2 + float(p.get("text_dx", 0)) * fw, yfront - gap - 0.01 * sz,
                               (z0 + z1) / 2 + float(p.get("text_dz", 0)) * fh))
        mat = bpy.data.materials.new("pw_mark_paint")
        mat.use_nodes = True
        col = [srgb_to_linear(float(c)) for c in p.get("colour", [0.95, 0.95, 0.95])]
        bs = mat.node_tree.nodes["Principled BSDF"]
        bs.inputs["Base Color"].default_value = col + [1]
        bs.inputs["Roughness"].default_value = 0.6
        txt.data.materials.append(mat)
        res["mark"] = {"text": text, "face_m": [round(fw, 5), round(fh, 5)], "letter_h_m": round(th * sz, 5),
                       "ray_hits": len(face)}
    res["export"] = export(out, {})
    return res


def act_lineup(p):
    """A few generated figures stood on a table with teams on fixed sides, and its control passes for a video
    model: colour (textured, Cycles CPU), clay (Workbench), inverse depth (near white, one range), team mask."""
    L = p["layout"]
    out = p["out"]
    os.makedirs(out, exist_ok=True)
    reset()
    sc = bpy.context.scene
    W, H = L.get("size", [864, 480])
    if p.get("preview"):
        W, H = W // 2, H // 2
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"
    figs = []
    for f in L["figures"]:
        before = set(sc.objects)
        ext = os.path.splitext(f["file"])[1].lower()
        if ext not in IMPORTERS:
            raise ValueError("cannot import %s" % f["file"])
        IMPORTERS[ext](f["file"])
        new = [o for o in sc.objects if o not in before]
        root = bpy.data.objects.new("fig_" + f["name"], None)
        sc.collection.objects.link(root)
        for o in new:
            if o.parent is None:
                o.parent = root
        meshes = [o for o in new if o.type == "MESH"]
        face = str(f.get("face", "+x"))
        heading = {"+x": 90.0, "-x": -90.0, "-y": 0.0, "+y": 180.0}.get(face)
        heading = float(face) if heading is None else heading
        root.rotation_euler = (0, 0, math.radians(float(f.get("yaw", 0.0)) + heading))
        bpy.context.view_layer.update()
        lo, hi = bounds(meshes)
        s = float(f.get("height_m", 0.13)) / max(hi[2] - lo[2], 1e-9)
        root.scale = (s, s, s)
        bpy.context.view_layer.update()
        lo, hi = bounds(meshes)
        x, y = f["at"]
        root.location = Vector((x - (lo[0] + hi[0]) / 2, y - (lo[1] + hi[1]) / 2, -lo[2]))
        bpy.context.view_layer.update()
        figs.append({"cfg": f, "root": root, "meshes": meshes})
    T = L.get("table", {})
    ts = float(T.get("size_m", 1.6))

    def plane(name, loc, rot, colour):
        bpy.ops.mesh.primitive_plane_add(size=ts, location=loc, rotation=rot)
        ob = bpy.context.active_object
        ob.name = name
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = [srgb_to_linear(c) for c in colour] + [1]
        ob.data.materials.append(m)
        return ob

    table = plane("table", (0, 0, 0), (0, 0, 0), T.get("colour", [0.62, 0.45, 0.30]))
    back = None
    if L.get("backdrop_m"):
        back = plane("backdrop", (0, L["backdrop_m"], ts / 2), (math.pi / 2, 0, 0), L.get("backdrop_colour", [0.76, 0.74, 0.70]))
    cam_data = bpy.data.cameras.new("cam")
    cam_data.lens, cam_data.sensor_fit, cam_data.sensor_width = float(L.get("lens", 35)), "HORIZONTAL", 36
    cam = bpy.data.objects.new("cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = Vector(L["cam"])
    cam.rotation_euler = (Vector(L["aim"]) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.clip_start, cam_data.clip_end = 0.01, 50
    bpy.context.view_layer.update()
    R = cam.matrix_world.to_3x3()
    fwd = R @ Vector((0, 0, -1))
    bottom = R @ Vector((0, -(H / 2) / (W * cam_data.lens / 36.0), -1.0))
    near = 0.05
    if bottom.z < 0:
        near = max(0.02, (bottom * (-cam.location.z / bottom.z)).dot(fwd) * 0.9)
    far = max((fg["root"].location - cam.location).dot(fwd) for fg in figs) * 1.6
    if back is not None:
        far = max(far, (Vector((0, L["backdrop_m"], cam.location.z)) - cam.location).dot(fwd) * 1.05)
    from bpy_extras.object_utils import world_to_camera_view
    boxes = {}
    for fg in figs:
        lo, hi = bounds(fg["meshes"])
        pts = [Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        uv = [world_to_camera_view(sc, cam, q) for q in pts]
        boxes[fg["cfg"]["name"]] = [round(min(q.x for q in uv) * W), round((1 - max(q.y for q in uv)) * H),
                                    round(max(q.x for q in uv) * W), round((1 - min(q.y for q in uv)) * H)]

    def emission(name, colour=(1, 1, 1), depth=False):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        em, on = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
        em.inputs["Color"].default_value = list(colour) + [1]
        if depth:
            cd, inv, mr = nt.nodes.new("ShaderNodeCameraData"), nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeMapRange")
            inv.operation = "DIVIDE"
            inv.inputs[0].default_value = 1.0
            nt.links.new(cd.outputs["View Z Depth"], inv.inputs[1])
            mr.clamp = True
            mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 1.0 / far, 1.0 / near
            nt.links.new(inv.outputs[0], mr.inputs["Value"])
            nt.links.new(mr.outputs["Result"], em.inputs["Strength"])
        nt.links.new(em.outputs[0], on.inputs["Surface"])
        return m

    def world(colour, strength):
        w = bpy.data.worlds.new("w")
        w.use_nodes = True
        bgn = w.node_tree.nodes["Background"]
        bgn.inputs["Color"].default_value, bgn.inputs["Strength"].default_value = list(colour) + [1], strength
        sc.world = w

    everything = [o for fg in figs for o in fg["meshes"]] + [table] + ([back] if back else [])
    team = {o.name: fg["cfg"].get("team", "a") for fg in figs for o in fg["meshes"]}

    def override(mat_for):
        for o in everything:
            m = mat_for(o)
            if not o.material_slots:
                o.data.materials.append(m)
            for slot in o.material_slots:
                slot.link, slot.material = "OBJECT", m

    def restore():
        for o in everything:
            for slot in o.material_slots:
                slot.link = "DATA"

    def render(name):
        path = os.path.join(out, name + ".png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        return path

    passes = {}
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.single_color = "STUDIO", "SINGLE", (0.6, 0.6, 0.6)
    world((0.05, 0.05, 0.05), 1)
    passes["clay"] = render("clay")
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples, sc.cycles.use_denoising = 1, False
    sc.render.filter_size = 0.01  # hard edges: one sample of flat emission is exact
    world((0, 0, 0), 0)
    dmat = emission("pw_depth", depth=True)
    override(lambda o: dmat)
    passes["depth"] = render("depth")
    if not p.get("preview"):
        mats = {"a": emission("pw_team_a", (1, 0, 0)), "b": emission("pw_team_b", (0, 0, 1)), None: emission("pw_none", (0, 0, 0))}
        override(lambda o: mats[team.get(o.name)])
        passes["mask"] = render("mask")
    restore()
    sc.render.filter_size = 1.5
    if not p.get("preview"):
        sc.cycles.samples, sc.cycles.use_denoising = int(p.get("samples", 64)), True
        world((0.9, 0.92, 1.0), 0.35)
        key = bpy.data.objects.new("key", bpy.data.lights.new("key", "AREA"))
        key.data.energy, key.data.size, key.data.color = 6.0 * (cam.location.length / 0.5) ** 2, 0.8, (1.0, 0.93, 0.82)
        key.location = cam.location + Vector((-0.4, -0.2, 0.7))
        key.rotation_euler = (Vector((0, 0, 0.06)) - key.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(key)
        passes["colour"] = render("colour")
    res = {"size": [W, H], "lens": cam_data.lens, "cam": [round(v, 4) for v in cam.location], "aim": L["aim"],
           "near_m": round(near, 4), "far_m": round(far, 4), "depth": "inverse 1/z from 1/far (black) to 1/near (white)",
           "boxes_px": boxes, "passes": passes}
    with open(os.path.join(out, "lineup.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    return res


def act_encode(p):
    """PNG sequences to H.264 MP4 through Blender's own FFmpeg (the sequencer), for machines without ffmpeg.
    p["jobs"]: [{"src": folder of 0001.png..., "dst": out.mp4}], p["fps"]. Values pass through unchanged
    (Standard view transform), so depth and masks keep their levels."""
    done = {}
    for job in p["jobs"]:
        reset()
        sc = bpy.context.scene
        names = sorted(n for n in os.listdir(job["src"]) if n.lower().endswith(".png"))
        first = bpy.data.images.load(os.path.join(job["src"], names[0]))
        sc.render.resolution_x, sc.render.resolution_y = first.size
        sc.render.resolution_percentage = 100
        sc.render.fps, sc.frame_start, sc.frame_end = int(p.get("fps", 16)), 1, len(names)
        sc.view_settings.view_transform = "Standard"
        ed = sc.sequence_editor_create()
        strip = ed.strips.new_image("frames", os.path.join(job["src"], names[0]), channel=1, frame_start=1)
        for n in names[1:]:
            strip.elements.append(n)
        im = sc.render.image_settings
        im.media_type = "VIDEO"  # before the file format, or FFMPEG is not offered
        im.file_format = "FFMPEG"
        ff = sc.render.ffmpeg
        ff.format, ff.codec, ff.constant_rate_factor = "MPEG4", "H264", "PERC_LOSSLESS"
        stem = os.path.join(os.path.dirname(os.path.abspath(job["dst"])), "_pw_encode_")
        sc.render.filepath = stem
        bpy.ops.render.render(animation=True)
        made = [f for f in os.listdir(os.path.dirname(stem)) if f.startswith("_pw_encode_") and f.endswith(".mp4")]
        if made:
            os.replace(os.path.join(os.path.dirname(stem), made[0]), os.path.abspath(job["dst"]))
            done[job["dst"]] = len(names)
    return {"videos": done}


# -- sprite

SPRITE_ID_COLOURS = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, 0, 1), (0, 1, 1), (1, 0.5, 0), (0.5, 0, 1),
                     (0.5, 0.5, 0.5), (0, 0.5, 0), (0.5, 0, 0), (0, 0, 0.5)]


def _sprite_emission(name, build):
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    build(nt, em)
    return m


def _normal_build(nt, em):
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    vt = nt.nodes.new("ShaderNodeVectorTransform")
    vt.vector_type, vt.convert_from, vt.convert_to = "NORMAL", "WORLD", "CAMERA"
    vm = nt.nodes.new("ShaderNodeVectorMath")
    vm.operation = "MULTIPLY_ADD"
    vm.inputs[1].default_value, vm.inputs[2].default_value = (0.5, 0.5, -0.5), (0.5, 0.5, 0.5)
    nt.links.new(geo.outputs["Normal"], vt.inputs["Vector"])
    nt.links.new(vt.outputs["Vector"], vm.inputs[0])
    nt.links.new(vm.outputs["Vector"], em.inputs["Color"])


def act_sprite(p):
    """Render a game sprite's passes through a fitted orthographic sprite camera (pw.py spritecam).

    Passes: beauty (lit, sRGB Standard), clay, depth (near white), normal (camera space), id (flat part colours,
    no anti-aliasing), pos (object-space coordinates of the visible surface, 16-bit TIFF: for parts built in their
    pivot's space this is the point on the moving body, the same in every frame). Parts come from the scene's
    "sprite_parts" property (name -> object-name prefix) or p["parts"]; the loop from the scene's "loop" property
    (pivot rotations and cos-wave translations); rings (wheels, millstones) from "rings", projected to pixels."""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Matrix, Vector
    f = p["file"]
    if f.lower().endswith(".blend"):
        bpy.ops.wm.open_mainfile(filepath=f)
    else:
        load(f)
    sc = bpy.context.scene
    C = p["camera"]
    out = p["out"]
    os.makedirs(out, exist_ok=True)
    parts = p.get("parts") or json.loads(sc.get("sprite_parts", "{}"))
    footprint = p.get("footprint_m") or json.loads(sc.get("footprint_m", "null")) or \
        [C["footprint_tiles"][0] * C["tile_m"], C["footprint_tiles"][1] * C["tile_m"]]
    loop = json.loads(sc.get("loop", "[]"))
    rings = json.loads(sc.get("rings", "{}"))
    for ob in sc.objects:
        if any(ob.name.startswith(hh) for hh in p.get("hide", [])):
            ob.hide_render = True
    # camera: front footprint corner at the origin, footprint along +X (right corner) and +Y (left corner)
    a, e = math.radians(C["yaw_deg"]), math.radians(C["elevation_deg"])
    right = Vector((math.sin(a), -math.cos(a), 0.0))
    fwd = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), -math.sin(e)))
    up = (-fwd).cross(right)
    w, h = C["canvas_px"]
    k = float(p.get("scale") or C.get("render_scale", 8))
    cd = bpy.data.cameras.new("sprite_cam")
    cd.type = "ORTHO"
    cd.ortho_scale = max(w, h) / C["px_per_tile"] * C["tile_m"]
    cx, cy = C["footprint_centre_px"]
    cd.shift_x = -(cx - w / 2) / max(w, h)
    cd.shift_y = (cy - h / 2) / max(w, h)
    cd.clip_start, cd.clip_end = 0.1, 1000.0
    cam = bpy.data.objects.new("sprite_cam", cd)
    sc.collection.objects.link(cam)
    target = Vector((footprint[0] / 2, footprint[1] / 2, 0.0))
    cam.matrix_world = Matrix.Translation(target - fwd * 200.0) @ Matrix((right, up, -fwd)).transposed().to_4x4()
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = int(round(w * k)), int(round(h * k))
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sun = bpy.data.lights.new("sprite_sun", "SUN")
    sun.energy = float(p.get("sun_energy", 3.2))
    sun.angle = math.radians(25)
    so = bpy.data.objects.new("sprite_sun", sun)
    sc.collection.objects.link(so)
    so.rotation_euler = Vector(C.get("sun_dir", (-0.75, -0.35, 0.85))).normalized().to_track_quat("Z", "Y").to_euler()
    world = bpy.data.worlds.new("sprite_world")
    if not world.node_tree:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.62, 0.66, 0.72, 1.0)
    bg.inputs["Strength"].default_value = float(p.get("ambient", 0.9))
    sc.world = world
    id_map = {name: SPRITE_ID_COLOURS[i % len(SPRITE_ID_COLOURS)] for i, name in enumerate(parts)}
    for ob in sc.objects:
        for name, prefix in parts.items():
            if ob.name.startswith(prefix):
                ob.color = (*id_map[name], 1.0)
                break
    vl = sc.view_layers[0]
    zs = [(o.matrix_world @ Vector(c) - cam.matrix_world.translation).dot(fwd)
          for o in sc.objects if o.type == "MESH" and not o.hide_render for c in o.bound_box]
    near, far = (min(zs) - 0.5, max(zs) + 0.5) if zs else (0.1, 100.0)
    ext = float(p.get("pos_extent", 2.5))

    def depth_build(nt, em):
        cdn = nt.nodes.new("ShaderNodeCameraData")
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = near, far
        mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0, 0.0
        nt.links.new(cdn.outputs["View Z Depth"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], em.inputs["Color"])

    def pos_build(nt, em):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value, vm.inputs[2].default_value = (0.5 / ext,) * 3, (0.5, 0.5, 0.5)
        nt.links.new(tc.outputs["Object"], vm.inputs[0])
        nt.links.new(vm.outputs["Vector"], em.inputs["Color"])

    overrides = {}

    def override(name):
        if name not in overrides:
            if name == "clay":
                m = bpy.data.materials.new("pass_clay")
                if not m.node_tree:
                    m.use_nodes = True
                b = m.node_tree.nodes.get("Principled BSDF")
                b.inputs["Base Color"].default_value = (0.7, 0.7, 0.7, 1)
                b.inputs["Roughness"].default_value = 0.9
                overrides[name] = m
            else:
                builds = {"depth": depth_build, "normal": _normal_build, "pos": pos_build}
                overrides[name] = _sprite_emission("pass_" + name, builds[name])
        return overrides[name]

    def cycles(samples, denoise, width=1.5):
        sc.render.engine = "CYCLES"
        sc.cycles.device = "GPU" if p.get("gpu") else "CPU"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = denoise
        sc.cycles.filter_width = width

    def view(t):
        sc.view_settings.view_transform = t
        sc.view_settings.look = "None"

    written = {}

    def render(name, path):
        vl.material_override = None
        samples = int(p.get("samples", 64))
        if name == "beauty":
            cycles(samples, True)
            view("Standard")
        elif name == "clay":
            cycles(max(16, samples // 2), True)
            view("Standard")
            vl.material_override = override("clay")
        elif name in ("depth", "normal"):
            cycles(4, False)
            view("Standard")
            vl.material_override = override(name)
        elif name == "pos":
            cycles(1, False, 0.01)
            view("Raw")
            vl.material_override = override("pos")
        elif name == "id":
            sc.render.engine = "BLENDER_WORKBENCH"
            view("Standard")
            sh = sc.display.shading
            sh.light, sh.color_type = "FLAT", "OBJECT"
            sh.show_object_outline = sh.show_cavity = sh.show_shadows = sh.show_specular_highlight = False
            sc.display.render_aa = "OFF"
        else:
            raise ValueError("unknown pass %s (beauty, clay, depth, normal, id, pos)" % name)
        sixteen = name == "pos"
        path = os.path.splitext(path)[0] + (".tif" if sixteen else ".png")
        sc.render.filepath = path
        # TIFF for 16-bit data: Pillow and imageio cut 16-bit RGBA PNG to 8 bits on read
        sc.render.image_settings.file_format = "TIFF" if sixteen else "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.image_settings.color_depth = "16" if sixteen else "8"  # after file_format, which resets it
        bpy.ops.render.render(write_still=True)
        if not os.path.isfile(path):
            raise RuntimeError("render wrote nothing: %s" % path)
        written.setdefault(name, []).append(path)

    base = {}
    for it in loop:
        ob = bpy.data.objects[it["object"]]
        base[ob.name] = (tuple(ob.location), tuple(ob.rotation_euler))

    def phase(t):
        for it in loop:
            ob = bpy.data.objects[it["object"]]
            loc, rot = base[ob.name]
            ob.location, ob.rotation_euler = loc, rot
            if "rotate_axis" in it:
                r = list(rot)
                r["XYZ".index(it["rotate_axis"])] += math.radians(it["degrees"]) * t
                ob.rotation_euler = r
            if "translate" in it:
                wv = math.cos(2 * math.pi * t * it.get("cycles", 1)) if it.get("wave") == "cos" else t
                ob.location = Vector(loc) + Vector(it["translate"]) * wv

    def px(q):
        v = world_to_camera_view(sc, cam, Vector(q))
        return [round(v.x * sc.render.resolution_x, 2), round((1 - v.y) * sc.render.resolution_y, 2)]

    phase(0.0)
    for name in p.get("passes", ["beauty", "clay", "depth", "normal", "id"]):
        render(name, os.path.join(out, name + ".png"))
    frames = int(p.get("frames", 0) or 0)
    if frames:
        fdir = os.path.join(out, "frames")
        os.makedirs(fdir, exist_ok=True)
        for i in range(frames):
            phase(i / frames)
            for name in p.get("frame_passes", ["beauty", "id"]):
                render(name, os.path.join(fdir, "%s_%03d.png" % (name, i)))
        phase(0.0)
    fx, fy = footprint
    gb = {}
    for key, q in (("front", (0, 0, 0)), ("left", (0, fy, 0)), ("right", (fx, 0, 0)), ("back", (fx, fy, 0))):
        v = world_to_camera_view(sc, cam, Vector(q))
        gb[key] = {"x": round(v.x * w, 1), "y": round((1 - v.y) * h, 1)}
    rg = {}
    for name, r in rings.items():
        ax = "XYZ".index(r["axis"])
        u, v2 = [i for i in range(3) if i != ax]
        face = sorted(r["faces"], key=lambda z: abs(z - cam.matrix_world.translation[ax]))[0]
        rim = []
        for j in range(72):
            q = list(r["centre"])
            q[ax] = face
            q[u] += r["radius"] * math.cos(2 * math.pi * j / 72)
            q[v2] += r["radius"] * math.sin(2 * math.pi * j / 72)
            rim.append(px(q))
        c = list(r["centre"])
        c[ax] = face
        rg[name] = {"rim_px": rim, "centre_px": px(c), "arms": r.get("arms", 0), "angles": 72}
    meta = {"camera": C, "groundBase": gb, "rings": rg, "pos_extent": ext, "frames": frames, "loop": loop,
            "id_colours": {k2: [round(c, 3) for c in v] for k2, v in id_map.items()},
            "id_colour_space": "linear object colours; the id PNG is written through sRGB",
            "render_px": [sc.render.resolution_x, sc.render.resolution_y]}
    with open(os.path.join(out, "sprite.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1)
    return {"out": out, "groundBase": gb, "passes": {k2: len(v) for k2, v in written.items()},
            "parts": list(parts), "rings": list(rg), "frames": frames}


# -- directions

def play_clip(clip):
    """Make one animation clip the one that plays. Importers keep a file's clips (walk, idle, attack) as muted NLA
    tracks or loose actions and play only the first. Returns (the clips' names, [first, last] keyframe or None)."""
    owners = []
    for o in bpy.context.scene.objects:
        owners += [v.animation_data for v in (o, getattr(o.data, "shape_keys", None)) if v and v.animation_data]
    tracks = [t for ad in owners for t in ad.nla_tracks if t.strips]
    names = sorted({t.name for t in tracks}) or sorted(a.name for a in bpy.data.actions)
    if clip:
        if clip != "all" and clip not in names:
            raise ValueError("no clip %s; the file has: %s" % (clip, ", ".join(names) or "none"))
        if tracks:
            for ad in owners:
                if any(t.strips for t in ad.nla_tracks):
                    ad.action = None  # an active action would cover the tracks
                for t in ad.nla_tracks:
                    t.mute = clip not in ("all", t.name)
        elif clip != "all":
            for ad in owners:
                if ad.action:
                    ad.action = bpy.data.actions[clip]
                    slots = getattr(ad, "action_suitable_slots", None)
                    if slots and not ad.action_slot:
                        ad.action_slot = slots[0]
    spans = [tuple(ad.action.frame_range) for ad in owners if ad.action]
    spans += [(s.frame_start, s.frame_end) for ad in owners if ad.use_nla for t in ad.nla_tracks if not t.mute
              for s in t.strips if not s.mute]
    return names if tracks or len(names) > 1 else [], [min(s[0] for s in spans), max(s[1] for s in spans)] if spans else None


def act_directions(p):
    """Render a model turned to N facings under a camera and a sun that stay put, for a sheet of game sprites.

    The model turns on a vertical axis through its pivot, so the light, the scale and the pivot's pixel are the same
    in every image. The canvas is fitted once, over every facing and frame. Passes: beauty, clay, normal (camera
    space), id (flat part colours, no anti-aliasing) and shadow (the cast shadow alone, on a canvas of its own with
    its own pivot, because it is longer than the body). Facings are degrees clockwise from north, where north points
    away from the camera. Motion comes from the scene's "loop" property (see act_sprite) or from its keyframes."""
    from mathutils import Matrix, Vector
    load(p["file"])
    sc = bpy.context.scene
    out = p["out"]
    os.makedirs(out, exist_ok=True)
    names = p["passes"]
    w, h = p["canvas_px"]
    k = int(p["scale"])
    pad = float(p["pad"])
    e = math.radians(p["elevation_deg"])
    parts = p.get("parts") or json.loads(sc.get("sprite_parts", "{}"))
    if len(parts) > len(SPRITE_ID_COLOURS):
        raise ValueError("%d parts; the id pass has %d colours" % (len(parts), len(SPRITE_ID_COLOURS)))
    loop = json.loads(sc.get("loop", "[]"))
    for ob in sc.objects:
        if ob.type == "LIGHT" or any(ob.name.startswith(v) for v in p.get("hide", [])):
            ob.hide_render = True
    shown = set()

    def visit(lc):  # what a render shows: a collection can be switched off for renders or for the view layer
        if not lc.exclude and not lc.collection.hide_render:
            shown.update(o.name for o in lc.collection.objects)
            for c in lc.children:
                visit(c)
    visit(sc.view_layers[0].layer_collection)
    body = [o for o in sc.objects if o.type in ("MESH", "CURVE", "SURFACE", "FONT", "META") and not o.hide_render
            and o.name in shown]
    if not body:
        raise ValueError("nothing to render in %s" % p["file"])

    # motion: the scene's loop, else its keyframes; the last sample stops one step short, so the loop does not stutter.
    # A one-shot (a landing, a door) must end on its last pose, so there the samples include both ends.
    frames = max(1, int(p.get("frames") or 1))
    steps = frames - 1 if p.get("once") and frames > 1 else frames
    clips, span = ([], None) if loop else play_clip(p.get("clip"))
    tracks = {t.name for o in sc.objects if o.animation_data for t in o.animation_data.nla_tracks if t.strips}
    if frames > 1 and len(tracks) > 1 and not p.get("clip"):
        raise ValueError("the file has several clips; pick one with --clip (all plays every one): " + ", ".join(sorted(tracks)))
    span = p.get("frame_range") or span
    if frames > 1 and not loop and not span:
        raise ValueError("--frames %d, but the model has no loop property and no keyframes" % frames)
    base = {it["object"]: (tuple(bpy.data.objects[it["object"]].location),
                           tuple(bpy.data.objects[it["object"]].rotation_euler)) for it in loop}

    def phase(t):
        if not loop and span:
            f = span[0] + (span[1] - span[0]) * t
            sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
        for it in loop:
            ob = bpy.data.objects[it["object"]]
            loc, rot = base[it["object"]]
            ob.location, ob.rotation_euler = loc, rot
            if "rotate_axis" in it:
                r = list(rot)
                r["XYZ".index(it["rotate_axis"])] += math.radians(it["degrees"]) * t
                ob.rotation_euler = r
            if "translate" in it:
                wv = math.cos(2 * math.pi * t * it.get("cycles", 1)) if it.get("wave") == "cos" else t
                ob.location = Vector(loc) + Vector(it["translate"]) * wv
        bpy.context.view_layer.update()

    def points():
        dg = bpy.context.evaluated_depsgraph_get()
        got = []
        for o in body:
            oe = o.evaluated_get(dg)
            me = oe.to_mesh()
            if me and len(me.vertices):
                got.append(world_coords(oe, me))
            oe.to_mesh_clear()
        if not got:
            raise ValueError("the model has no vertices")
        return np.concatenate(got)

    phase(0.0)
    rest = points()
    lo, hi = rest.min(0), rest.max(0)
    piv = {"centre": [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2], "origin": [0.0, 0.0]}.get(p["pivot"], p["pivot"])
    ground = float(p["ground"]) if p.get("ground") is not None else float(lo[2])
    pivot = np.array([piv[0], piv[1], ground], dtype=float)

    count = int(p["directions"])
    turn0 = {"-y": 0.0, "y": 180.0, "x": -90.0, "-x": 90.0}[p["front"]]
    facings = [(p["offset_deg"] + 360.0 * i / count) % 360.0 for i in range(count)]
    turns = [math.radians(180.0 - f + turn0) for f in facings]
    sun = Vector(p["sun_dir"]).normalized()
    if sun.z <= 0.05:
        raise ValueError("the sun is at or under the horizon: sun_dir needs a z above 0")

    # one fit for the whole sheet: extents in metres right of and above the pivot, for the body and for its shadow
    box = {"body": [math.inf, -math.inf, math.inf, -math.inf], "shadow": [math.inf, -math.inf, math.inf, -math.inf]}

    def widen(key, q):
        x, y = q[:, 0], q[:, 1] * math.sin(e) + q[:, 2] * math.cos(e)
        b = box[key]
        box[key] = [min(b[0], x.min()), max(b[1], x.max()), min(b[2], y.min()), max(b[3], y.max())]
    for i in range(frames):
        phase(i / steps)
        q0 = points() - pivot
        for t in turns:
            c, s = math.cos(t), math.sin(t)
            q = np.stack([q0[:, 0] * c - q0[:, 1] * s, q0[:, 0] * s + q0[:, 1] * c, q0[:, 2]], 1)
            widen("body", q)
            up = np.clip(q[:, 2:3], 0, None)
            widen("shadow", np.concatenate([q[:, :2] - up * np.array([sun.x, sun.y]) / sun.z, up * 0], 1))
    phase(0.0)
    x0, x1, y0, y1 = [float(v) for v in box["body"]]
    reach = max(-x0, x1, 1e-9)
    ppm = float(p.get("px_per_m") or min((w - 2 * pad) / (2 * reach), (h - 2 * pad - 1) / max(y1 - y0, 1e-9)))
    px = [w // 2, int(round(h / 2 + (y1 + y0) / 2 * ppm))]  # a whole pixel, so an engine can place it exactly
    if p.get("pivot_px"):
        px = [int(v) for v in p["pivot_px"]]
    over = {"left": -(px[0] + x0 * ppm), "right": px[0] + x1 * ppm - w, "top": -(px[1] - y1 * ppm),
            "bottom": px[1] - y0 * ppm - h}
    clipped = {n: round(v, 2) for n, v in over.items() if v > 0.01}
    b = [float(v) for v in box["shadow"]]
    # margins that differ by whole pixels, so the shadow's pivot is a whole pixel too
    sm = [int(math.ceil(max(0, v * ppm) + 2)) for v in (-b[0], b[1], b[3], -b[2])]
    shadow_canvas, shadow_px = [sm[0] + sm[1], sm[2] + sm[3]], [sm[0], sm[2]]

    spin = bpy.data.objects.new("dir_spin", None)
    sc.collection.objects.link(spin)
    spin.location = pivot
    bpy.context.view_layer.update()
    inv = spin.matrix_world.inverted()
    for ob in list(sc.objects):
        if ob.parent is None and ob is not spin:
            ob.parent = spin
            ob.matrix_parent_inverse = inv

    right, up = Vector((1, 0, 0)), Vector((0, math.sin(e), math.cos(e)))
    fwd = Vector((0, math.cos(e), -math.sin(e)))
    size = float(np.linalg.norm(hi - lo)) + 1.0
    cd = bpy.data.cameras.new("dir_cam")
    cd.type = "ORTHO"
    cam = bpy.data.objects.new("dir_cam", cd)
    sc.collection.objects.link(cam)
    far = 20.0 * size
    cam.matrix_world = Matrix.Translation(Vector(pivot) - fwd * far) @ Matrix((right, up, -fwd)).transposed().to_4x4()
    cd.clip_start, cd.clip_end = far * 0.01, far * 4
    sc.camera = cam
    sl = bpy.data.lights.new("dir_sun", "SUN")
    so = bpy.data.objects.new("dir_sun", sl)
    sc.collection.objects.link(so)
    so.rotation_euler = sun.to_track_quat("Z", "Y").to_euler()
    world = bpy.data.worlds.new("dir_world")
    if not world.node_tree:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.62, 0.66, 0.72, 1.0)
    sc.world = world
    r = 50.0 * size
    fm = bpy.data.meshes.new("dir_ground")
    fm.from_pydata([(pivot[0] + sx * r, pivot[1] + sy * r, ground) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))],
                   [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new("dir_ground", fm)
    sc.collection.objects.link(floor)
    floor.is_shadow_catcher = True
    ids = {}
    for i, (name, prefix) in enumerate(parts.items()):
        ids[name] = SPRITE_ID_COLOURS[i]
    for ob in body:
        ob.color = (1.0, 1.0, 1.0, 1.0)
        for name, prefix in parts.items():
            if ob.name.startswith(prefix):
                ob.color = (*ids[name], 1.0)
                break
    vl = sc.view_layers[0]
    clay = bpy.data.materials.new("pass_clay")
    if not clay.node_tree:
        clay.use_nodes = True
    cb = clay.node_tree.nodes.get("Principled BSDF")
    cb.inputs["Base Color"].default_value, cb.inputs["Roughness"].default_value = (0.7, 0.7, 0.7, 1), 0.9
    normal = _sprite_emission("pass_normal", _normal_build)
    sc.render.film_transparent = True
    sc.render.resolution_percentage = 100
    sc.view_settings.look = "None"
    ims = sc.render.image_settings
    ims.file_format, ims.color_mode, ims.color_depth = "PNG", "RGBA", "8"

    def setup(name):
        shade = name == "shadow"
        # Raw for normals: Standard writes them through sRGB, and an engine then lights every slope wrong
        sc.view_settings.view_transform = "Raw" if name == "normal" else "Standard"
        cw, ch = shadow_canvas if shade else (w, h)
        cx, cy = shadow_px if shade else px
        m = max(cw, ch)
        cd.ortho_scale = m / ppm
        cd.shift_x, cd.shift_y = -(cx - cw / 2) / m, (cy - ch / 2) / m
        sc.render.resolution_x, sc.render.resolution_y = cw * k, ch * k
        floor.hide_render = not shade
        for o in body:
            o.visible_camera = not shade
        sl.energy, sl.angle = float(p.get("sun_energy", 3.2)), math.radians(1 if shade else 25)
        bg.inputs["Strength"].default_value = 0.0 if shade else float(p.get("ambient", 0.9))
        vl.material_override = {"clay": clay, "normal": normal}.get(name)
        if name == "id":
            sc.render.engine = "BLENDER_WORKBENCH"
            sh = sc.display.shading
            sh.light, sh.color_type = "FLAT", "OBJECT"
            sh.show_object_outline = sh.show_cavity = sh.show_shadows = sh.show_specular_highlight = False
            sc.display.render_aa = "OFF"
            return
        sc.render.engine = "CYCLES"
        sc.cycles.device = "GPU" if p.get("gpu") else "CPU"
        sc.cycles.samples = {"normal": 4, "shadow": 8}.get(name, int(p.get("samples", 32)))
        sc.cycles.use_denoising = name in ("beauty", "clay")

    labels = [direction_name(f) for f in facings]
    files = 0
    for name in names:
        if name not in ("beauty", "clay", "normal", "id", "shadow"):
            raise ValueError("unknown pass %s (beauty, clay, normal, id, shadow)" % name)
        setup(name)
        for i in range(frames):
            phase(i / steps)
            for label, t in zip(labels, turns):
                spin.rotation_euler = (0.0, 0.0, t)
                path = os.path.join(out, "%s_%s_%03d.png" % (name, label, i))
                sc.render.filepath = path
                bpy.ops.render.render(write_still=True)
                if not os.path.isfile(path):
                    raise RuntimeError("render wrote nothing: %s" % path)
                files += 1
    enc = lambda c: int(round(255 * (12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055)))
    meta = {"format": "polywright-directions/1", "source": os.path.basename(p["file"]), "files": "{pass}_{direction}_{frame:03d}.png",
            "passes": names, "canvas_px": [w, h], "render_scale": k, "pivot_px": px, "px_per_m": round(ppm, 4),
            "elevation_deg": p["elevation_deg"], "sun_dir": [round(v, 4) for v in sun],
            "directions": [{"name": n, "facing_deg": round(f, 3)} for n, f in zip(labels, facings)],
            "pivot_m": [round(float(v), 6) for v in pivot], "turn_deg": [round(math.degrees(t), 4) for t in turns],
            "frames": frames, "parts": {n: [enc(c) for c in v] for n, v in ids.items()}}
    if "shadow" in names:
        meta["shadow"] = {"canvas_px": shadow_canvas, "pivot_px": shadow_px}
    with open(os.path.join(out, "directions.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1)
    return {"out": out, "files": files, "directions": labels, "frames": frames, "canvas_px": [w, h], "pivot_px": px,
            "px_per_m": meta["px_per_m"], "shadow": meta.get("shadow"), "parts": list(ids), "clipped": clipped,
            "clip": p.get("clip"), "clips": clips}


def direction_name(deg):
    """N, NNE, NE ... for the sixteen compass facings, else dDDD (degrees clockwise from north)."""
    pts = "N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW".split()
    i = deg / 22.5
    if abs(i - round(i)) < 1e-6:
        return pts[int(round(i)) % 16]
    return "d%05.1f" % deg


def camfile_set(cam, cf, k):
    """Put a camera on frame k (0-based) of a camera file from pw.py (camplan, crowd or duel); the last frame holds."""
    f = cf["frames"][min(k, len(cf["frames"]) - 1)]
    m = f["m"]
    cam.matrix_world = Matrix([m[0:4], m[4:8], m[8:12], m[12:16]])
    cam.data.lens, cam.data.sensor_width, cam.data.sensor_fit = f["lens"], cf.get("sensor_mm", 36.0), "HORIZONTAL"
    bpy.context.view_layer.update()
    return cam.matrix_world.translation.copy()


def _open_room(p):
    if p.get("blend"):
        bpy.ops.wm.open_mainfile(filepath=p["blend"])
    return bpy.context.scene


def act_camtrack(p):
    """Feet (bottom centre of the world bounding box) and height of named objects per shot frame, for pw.py camplan."""
    sc = _open_room(p)
    n, fps, f0 = int(p["frames"]), float(p["fps"]), sc.frame_start
    paths, heights = {}, {}
    for name in p["objects"]:
        if bpy.data.objects.get(name) is None:
            raise ValueError("no object %r in %s" % (name, p.get("blend")))
    for i in range(n):
        sc.frame_set(f0 + i)
        dg = bpy.context.evaluated_depsgraph_get()
        for name in p["objects"]:
            o = bpy.data.objects[name].evaluated_get(dg)
            c = [o.matrix_world @ Vector(v) for v in o.bound_box]
            lo, hi = min(v.z for v in c), max(v.z for v in c)
            paths.setdefault(name, []).append([i / fps, [sum(v.x for v in c) / 8, sum(v.y for v in c) / 8, lo]])
            heights.setdefault(name, hi - lo)
    return {"paths": paths, "heights": heights, "frame_start": f0}


def act_camplan(p):
    """Keyframe a camera from pw.py camplan frames into the room (or an empty scene), save OUT/camplan.blend, and
    check Blender's projection of the subject points against the planner's."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = _open_room(p)
    if not p.get("blend"):  # Blender's own cube, light and camera stand where the subjects do
        for o in list(sc.objects):
            bpy.data.objects.remove(o)
    W, H = p["size"]
    cam = bpy.data.objects.new("pw_camplan", bpy.data.cameras.new("pw_camplan"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.fps = round(p["fps"])
    sc.render.fps_base = round(p["fps"]) / p["fps"]             # 23.976 is 24 over 1.001
    f0 = sc.frame_start if p.get("blend") else 1
    sc.frame_start, sc.frame_end = f0, f0 + len(p["frames"]) - 1
    cf = {"sensor_mm": p["sensor_mm"], "frames": [{"m": f["matrix_world"], "lens": f["lens_mm"]} for f in p["frames"]]}
    prev = None
    for i in range(len(p["frames"])):
        camfile_set(cam, cf, i)
        if prev is not None:
            e = cam.rotation_euler.copy()
            e.make_compatible(prev)
            cam.rotation_euler = e
        prev = cam.rotation_euler.copy()
        for path in ("location", "rotation_euler"):
            cam.keyframe_insert(path, frame=f0 + i)
        cam.data.keyframe_insert("lens", frame=f0 + i)
        if "focus_m" in p["frames"][i]:
            dof = cam.data.dof
            dof.use_dof, dof.aperture_fstop, dof.focus_distance = True, p["frames"][i]["f_stop"], p["frames"][i]["focus_m"]
            dof.keyframe_insert("focus_distance", frame=f0 + i)
    worst = 0.0
    for i, pts in enumerate(p.get("checks", [])):
        sc.frame_set(f0 + i)
        for q, uv in pts:
            v = world_to_camera_view(sc, cam, Vector(q))
            worst = max(worst, abs(v.x - uv[0]), abs(v.y - uv[1]))
    path = os.path.join(p["out"], "camplan.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path)
    return {"blend": path, "camera": cam.name, "frame_start": f0, "frame_end": sc.frame_end,
            "max_uv_diff": round(worst, 5)}


# -- review extras and the light version (after an r/ClaudeGameDev
# routine for generated meshes, 2026-11; written fresh from the description)

def add_mannequin(lo, hi, height):
    """A grey human-height stand-in (cylinder body, sphere head) beside the model's -X side, feet on its floor."""
    r = height * 0.12
    x = lo[0] - r * 3
    y = (lo[1] + hi[1]) / 2
    body_h = height * 0.86
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=body_h, location=(x, y, lo[2] + body_h / 2))
    body = bpy.context.active_object
    bpy.ops.mesh.primitive_uv_sphere_add(radius=height * 0.07, location=(x, y, lo[2] + height - height * 0.07))
    head = bpy.context.active_object
    for o in (body, head):
        o.name = "pw_mannequin"
    return [body, head]


def snap_points(objs, points):
    """Raycast markers along their direction (default down) onto the surface; misses cast back, then nearest."""
    from mathutils.bvhtree import BVHTree
    T = world_tris(objs)
    bvh = BVHTree.FromPolygons([tuple(v) for v in T.reshape(-1, 3)], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(T))])
    out = []
    for pt in points:
        o = Vector(pt["at"])
        d = Vector(pt.get("dir", (0, 0, -1))).normalized()
        hit = bvh.ray_cast(o, d)
        how = "ray"
        if hit[0] is None:
            hit, how = bvh.ray_cast(o, -d), "ray_back"
        if hit[0] is None:
            hit, how = bvh.find_nearest(o), "nearest"
        loc, nrm, _, dist = hit
        out.append({"name": pt.get("name", "p%d" % len(out)), "at": [round(v, 5) for v in loc],
                    "normal": [round(v, 4) for v in nrm], "moved": round(dist, 5), "how": how})
    return out


def act_snap(p):
    return {"points": snap_points(load(p["file"]), p["points"])}


def _bake(img, kind, high, low, extrusion, margin, **kw):
    nt = low.active_material.node_tree
    nt.nodes.active = next(n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image == img)
    bpy.ops.object.select_all(action="DESELECT")
    for h in high:
        h.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    t = time.time()
    bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=extrusion, margin=margin, **kw)
    return round(time.time() - t, 1)


def _metal_swap(objs):
    """Metallic has no bake pass: route each source material's Metallic into an emission shader for an EMIT bake."""
    swaps = []
    for o in objs:
        for slot in o.material_slots:
            mm = slot.material
            if not mm or not mm.use_nodes or any(s[0] is mm for s in swaps):
                continue
            b = next((n for n in mm.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            outn = next((n for n in mm.node_tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
            if not b or not outn:
                continue
            old = [l.from_socket for l in outn.inputs["Surface"].links]
            em = mm.node_tree.nodes.new("ShaderNodeEmission")
            src = b.inputs["Metallic"]
            if src.links:
                mm.node_tree.links.new(src.links[0].from_socket, em.inputs["Color"])
            else:
                v = src.default_value
                em.inputs["Color"].default_value = (v, v, v, 1)
            mm.node_tree.links.new(em.outputs[0], outn.inputs["Surface"])
            swaps.append((mm, em, outn, old))
    return swaps


def act_light(p):
    """Remesh, decimate, shrinkwrap and Smart UV a copy; bake base colour, normal and ORM from the source."""
    t0 = time.time()
    high = load(p["file"])
    if not high:
        raise ValueError("no mesh objects")
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(p.get("samples", 16))
    lo, hi = bounds(high)
    diag = (Vector(hi) - Vector(lo)).length
    src_tris = len(world_tris(high))
    select_only(high, high[0])
    bpy.ops.object.duplicate()
    dup = list(bpy.context.selected_objects)
    select_only(dup, dup[0])
    if len(dup) > 1:
        bpy.ops.object.join()
    low = bpy.context.active_object
    low.name = "light"
    voxel = float(p.get("voxel") or diag / int(p.get("voxel_div", 200)))
    m = low.modifiers.new("pw_remesh", "REMESH")
    m.mode, m.voxel_size = "VOXEL", voxel
    apply_modifier(low, m)
    t_remesh = round(time.time() - t0, 1)
    tris = decimate_to(low, int(p.get("tris", 20000)))
    select_only(high, high[0])
    bpy.ops.object.duplicate()
    if len(high) > 1:
        bpy.ops.object.join()
    tgt = bpy.context.active_object
    tgt.hide_render = True
    sw = low.modifiers.new("pw_shrink", "SHRINKWRAP")
    sw.wrap_method, sw.target = "NEAREST_SURFACEPOINT", tgt
    apply_modifier(low, sw)
    bpy.data.objects.remove(tgt, do_unlink=True)
    for poly in low.data.polygons:
        poly.use_smooth = True
    size = int(p.get("size", 4096))
    smart_uv(low, 2 * max(1.0, size / 2048.0) / size)
    low.data.materials.clear()
    mat = bpy.data.materials.new("light")
    low.data.materials.append(mat)
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    out = p["out"]
    os.makedirs(out, exist_ok=True)
    imgs = {}
    for key, cs in (("basecolor", "sRGB"), ("normal", "Non-Color"), ("ao", "Non-Color"), ("rough", "Non-Color"), ("metal", "Non-Color")):
        img = bpy.data.images.new("light_" + key, size, size, alpha=False)
        img.colorspace_settings.name = cs
        nt.nodes.new("ShaderNodeTexImage").image = img
        imgs[key] = img
    ext = float(p.get("extrusion") or diag * 0.01)
    margin = int(p.get("margin", 8))
    times = {"remesh": t_remesh}
    times["basecolor"] = _bake(imgs["basecolor"], "DIFFUSE", high, low, ext, margin, pass_filter={"COLOR"})
    times["normal"] = _bake(imgs["normal"], "NORMAL", high, low, ext, margin, normal_space="TANGENT")
    times["roughness"] = _bake(imgs["rough"], "ROUGHNESS", high, low, ext, margin)
    if not p.get("no_ao"):
        times["ao"] = _bake(imgs["ao"], "AO", high, low, ext, margin)
    swaps = _metal_swap(high)
    times["metallic"] = _bake(imgs["metal"], "EMIT", high, low, ext, margin)
    for mm, em, outn, old in swaps:
        mm.node_tree.nodes.remove(em)
        for s in old:
            mm.node_tree.links.new(s, outn.inputs["Surface"])
    n = size * size * 4
    ch = {}
    for k in ("ao", "rough", "metal"):
        a = np.empty(n, dtype=np.float32)
        imgs[k].pixels.foreach_get(a)
        ch[k] = a.reshape(-1, 4)[:, 0]
    orm = bpy.data.images.new("light_orm", size, size, alpha=False)
    orm.colorspace_settings.name = "Non-Color"
    o4 = np.ones((size * size, 4), dtype=np.float32)
    o4[:, 0] = 1.0 if p.get("no_ao") else ch["ao"]
    o4[:, 1], o4[:, 2] = ch["rough"], ch["metal"]
    orm.pixels.foreach_set(o4.reshape(-1))
    files = {}
    for k, img in (("basecolor", imgs["basecolor"]), ("normal", imgs["normal"]), ("orm", orm)):
        img.filepath_raw = os.path.join(out, "light_%s.png" % k)
        img.file_format = "PNG"
        img.save()
        files[k] = img.filepath_raw
    for k in ("ao", "rough", "metal"):
        for nd in [nd for nd in nt.nodes if nd.type == "TEX_IMAGE" and nd.image == imgs[k]]:
            nt.nodes.remove(nd)
    tb = next(nd for nd in nt.nodes if nd.type == "TEX_IMAGE" and nd.image == imgs["basecolor"])
    nt.links.new(tb.outputs["Color"], bsdf.inputs["Base Color"])
    to = nt.nodes.new("ShaderNodeTexImage")
    to.image = orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(to.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
    tn = next(nd for nd in nt.nodes if nd.type == "TEX_IMAGE" and nd.image == imgs["normal"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    glb = os.path.join(out, "light.glb")
    select_only([low], low)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True)
    return {"glb": glb, "bytes": os.path.getsize(glb), "source_tris": int(src_tris), "light_tris": int(tris),
            "voxel": round(voxel, 6), "atlas_px": size, "maps": files, "seconds_by_step": times,
            "total_seconds": round(time.time() - t0, 1)}


def bleed_paint(path, out):
    """Cut a painting's flat background off and grow the colours outward, so a projection that lands a pixel past the
    outline finds paint there. The background is what is transparent, or near the colour of the picture's corners."""
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    corners = px[[0, 0, -1, -1], [0, -1, 0, -1]]
    bad = px[..., 3] < 0.5
    if corners[:, 3].min() >= 0.5:
        bad |= np.linalg.norm(px[..., :3] - np.median(corners[:, :3], 0), axis=2) < 0.35
    if bad.all():
        raise ValueError("nothing but background in %s" % path)

    def near(m):  # the mask grown by one pixel
        g = m.copy()
        g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]
        return g
    for _ in range(2):  # the outermost pixels are mixed with the background
        bad = near(bad)
    todo = bad
    for _ in range(w + h):  # steps run along rows and columns: a far corner is this many away
        if not todo.any():
            break
        total, count = np.zeros((h, w, 3), np.float32), np.zeros((h, w), np.float32)
        for a, b in (((slice(1, None), slice(None)), (slice(None, -1), slice(None))), ((slice(None, -1), slice(None)), (slice(1, None), slice(None))),
                     ((slice(None), slice(1, None)), (slice(None), slice(None, -1))), ((slice(None), slice(None, -1)), (slice(None), slice(1, None)))):
            ok = ~todo[b]
            total[a] += px[b][..., :3] * ok[..., None]
            count[a] += ok
        new = todo & (count > 0)
        px[new, :3] = total[new] / count[new][:, None]
        todo = todo & ~new
    px[..., 3] = 1.0
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw, im.file_format = out, "PNG"
    im.save()
    im.colorspace_settings.name = "sRGB"
    return im


def act_project(p):
    """Put paintings of a model back onto it, so every pose carries the same paint.

    Each painting is a repainted `directions` render of one pose. The camera is orthographic and known, so a vertex's
    place in the picture is an affine map: the UVs are exact, not fitted. The paint is written as emission, with its
    own light in it, and `directions` renders it back unchanged. A lamp gets a second, unlit picture and blends by the
    keyframed emission strength of the material it had."""
    load(p["file"])
    sc = bpy.context.scene
    with open(os.path.join(p["renders"], "directions.json"), encoding="utf-8") as fh:
        D = json.load(fh)
    if len(D["directions"]) != 1:
        raise ValueError("the renders have %d facings; a painting is projected from one" % len(D["directions"]))
    (w, h), (px, py), ppm = D["canvas_px"], D["pivot_px"], D["px_per_m"]
    e, turn, piv = math.radians(D["elevation_deg"]), math.radians(D["turn_deg"][0]), np.array(D["pivot_m"])
    os.makedirs(os.path.dirname(p["out"]) or ".", exist_ok=True)
    stem = os.path.splitext(p["out"])[0]
    pictures = {}

    def picture(path):
        if path not in pictures:
            pictures[path] = bleed_paint(path, "%s_paint%d.png" % (stem, len(pictures)))
        return pictures[path]

    def place(ob, frame, name):
        sc.frame_set(frame)
        bpy.context.view_layer.update()
        q = world_coords(ob, ob.data) - piv
        x = q[:, 0] * math.cos(turn) - q[:, 1] * math.sin(turn)
        y = (q[:, 0] * math.sin(turn) + q[:, 1] * math.cos(turn)) * math.sin(e) + q[:, 2] * math.cos(e)
        li = np.empty(len(ob.data.loops), np.int64)
        ob.data.loops.foreach_get("vertex_index", li)
        uv = np.stack([(px + x * ppm) / w, 1 - (py - y * ppm) / h], 1)[li].astype(np.float32)
        ob.data.uv_layers.new(name=name).data.foreach_set("uv", uv.ravel())

    def texture(nt, uv_name, path):
        u, t = nt.nodes.new("ShaderNodeUVMap"), nt.nodes.new("ShaderNodeTexImage")
        u.uv_map, t.image, t.extension = uv_name, picture(path), "EXTEND"
        nt.links.new(u.outputs["UV"], t.inputs["Vector"])
        return t.outputs["Color"]

    def strengths(m):
        out = []
        for f in range(sc.frame_start, sc.frame_end + 1):
            sc.frame_set(f)
            me = m.evaluated_get(bpy.context.evaluated_depsgraph_get())
            b = next(n for n in me.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            out.append(b.inputs["Emission Strength"].default_value)
        lo, hi = min(out), max(out)
        return [(v - lo) / (hi - lo) if hi > lo else 1.0 for v in out]

    made, counts, lamps = {}, {}, {}
    seen = {}
    for ob in mesh_objects():
        if ob.data.users > 1:
            ob.data = ob.data.copy()  # a shared mesh cannot hold two places in the picture
        layer = next((v for v in p["layers"] if any(ob.name.startswith(q) for q in v["prefixes"])), None) or \
            next((v for v in p["layers"] if not v["prefixes"]), None)
        if layer is None:
            raise ValueError("%s matches no --layer; give one layer without prefixes" % ob.name)
        old = ob.data.materials[0] if ob.data.materials else None
        glow = next((g for g in p["glows"] if ob.name.startswith(g["prefix"])), None) if old else None
        key = (layer["frame"], layer["image"], old.name if glow else None, glow["image"] if glow else None)
        if key not in made:
            m = bpy.data.materials.new("paint_%d%s" % (layer["frame"], "_" + old.name if glow else ""))
            if not m.node_tree:
                m.use_nodes = True
            nt = m.node_tree
            nt.nodes.clear()
            em, op = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(em.outputs[0], op.inputs["Surface"])
            col = texture(nt, "pw_paint", layer["image"])
            if glow:
                if old.name not in seen:
                    seen[old.name] = strengths(old)
                mix = nt.nodes.new("ShaderNodeMix")
                mix.data_type = "RGBA"
                fac = mix.inputs[0]
                nt.links.new(texture(nt, "pw_unlit", glow["image"]), mix.inputs[6])
                nt.links.new(col, mix.inputs[7])
                for f, v in enumerate(seen[old.name], sc.frame_start):
                    fac.default_value = v
                    fac.keyframe_insert("default_value", frame=f)
                col = mix.outputs[2]
                lamps[old.name] = lamps.get(old.name, 0)
            nt.links.new(col, em.inputs["Color"])
            made[key] = m
        place(ob, layer["frame"], "pw_paint")
        if glow:
            place(ob, glow["frame"], "pw_unlit")
            lamps[old.name] += 1
        ob.data.materials.clear()
        ob.data.materials.append(made[key])
        for poly in ob.data.polygons:
            poly.material_index = 0
        counts[str(layer["frame"])] = counts.get(str(layer["frame"]), 0) + 1
    sc.frame_set(sc.frame_end)
    bpy.ops.wm.save_as_mainfile(filepath=p["out"])
    return {"out": p["out"], "painted": counts, "lamps": lamps, "pictures": len(pictures)}


ACTIONS = {"inspect": act_inspect, "encode": act_encode, "render": act_render, "match": act_match, "worldmask": act_worldmask, "convert": act_convert,
           "printable": act_printable, "union": act_union, "crowd": act_crowd, "duel": act_duel, "turnaround": act_turnaround,
           "mark": act_mark, "lineup": act_lineup, "sprite": act_sprite, "directions": act_directions, "project": act_project,
           "camtrack": act_camtrack, "camplan": act_camplan,
           "light": act_light, "snap": act_snap}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    action, params_path, result_path = argv[:3]
    params = json.load(open(params_path, encoding="utf-8"))
    t0 = time.time()
    try:
        res = ACTIONS[action](params)
        res["ok"] = True
    except Exception as e:  # report, never hang: pw.py reads the result file
        import traceback
        res = {"ok": False, "error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc()[-1500:]}
    res["action"] = action
    res["blender"] = bpy.app.version_string
    res["seconds"] = round(time.time() - t0, 2)
    with open(result_path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)


if __name__ == "__main__":
    main()
