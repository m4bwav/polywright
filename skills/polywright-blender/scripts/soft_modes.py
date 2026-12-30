"""Bake an expensive soft-body simulation down to a few shape keys and springs a game can run every frame.
harvestwright: 1yx6z6k https://www.reddit.com/r/TopologyAI/comments/1yx6z6k/nextgen_body_physics_on_a_realtime_performance/ tier - 2026-12-30 (idea from the post, written fresh)

blender -b scene.blend --python soft_modes.py -- bake --object Tail --base Rig [--bone tail_01] --out clip.npz [--start N --end N]
python soft_modes.py fit clip1.npz clip2.npz --out rig.npz [--modes 8]
python soft_modes.py check rig.npz heldout.npz            error left, against the part held stiff (1.0 = no better than stiff)
python soft_modes.py json rig.npz --out rig.json          the springs, for the engine script (references/soft-modes.md)
blender -b scene.blend --python soft_modes.py -- shapes rig.npz --object Tail --out tail.glb     one shape key per mode on that
  mesh (a .blend name saves a copy instead); without --object, on a bare copy of the simulated mesh

A clip .npz holds `verts` (frames, vertices, 3) in world space, `base` (frames, 4, 4) the bone or object the soft part
hangs on (rotation and position, no scale), `fps`, and for `shapes` `faces` (n, 3). Gravity is -z unless `gravity` (3,) says otherwise.
Any simulator will do: only the vertices are read. soft_sim.py beside this file is one (bake the part without physics, then
run it on the clip); Blender's own soft body fits badly (about half the swing left wrong even on its training clips),
because its Goal gives every vertex its own spring. The first frame of the first clip must stand still and upright.

How it works: take the bone's motion out of every frame and keep the main shapes of what is left (principal components).
Each shape gets one damped spring, pushed by what the bone feels: gravity in its own frame, and each change of its
velocity and turning speed as a kick, so a landing keeps its timing. The first two shapes also bend the others by their
squares (a tail that swings gets shorter); squares stop growing at the largest swing seen in training.

Error left, against a finite-element simulation: 18 to 32 % for a walk and a hard landing on three shapes, where a jiggle
bone with the best weights and its own gain on each axis left 28 % to more than all of it.
Not for: touching things (nothing here knows about contact), or turning fast against the part's own swing. Turning at 0.4 of
the slowest spring (in rad/s) was fine (24 %), at 0.7 and above it left 65 to 78 %; `check` says so in `past_training`.
"""
import argparse
import json
import os
import re
import sys
import zipfile

import numpy as np

G = 9.81
CHANNELS = ["push_x", "push_y", "push_z", "turn_x", "turn_y", "turn_z"]


def drive(base, fps, gravity=(0, 0, -G)):
    """(steady, kick), each (frames, 6), in the bone's frame, from this pose and the two before it, as an engine can."""
    R, p = base[:, :3, :3], base[:, :3, 3]
    pp, RR = np.concatenate([p[:1], p[:1], p]), np.concatenate([R[:1], R[:1], R])
    dv = (pp[2:] - 2 * pp[1:-1] + pp[:-2]) * fps
    rel = np.einsum("tji,tjk->tik", RR[:-1], RR[1:])  # the turn from one frame to the next, in the bone's frame
    w = np.stack([rel[:, 2, 1] - rel[:, 1, 2], rel[:, 0, 2] - rel[:, 2, 0], rel[:, 1, 0] - rel[:, 0, 1]], 1) * fps / 2
    steady, kick = np.zeros((len(p), 6)), np.zeros((len(p), 6))
    steady[:, :3] = np.einsum("tji,j->ti", R, np.asarray(gravity, float))
    kick[:, :3] = -np.einsum("tji,tj->ti", RR[1:-1], dv)
    kick[:, 3:] = w[1:] - w[:-1]
    return np.stack([steady, kick]), np.linalg.norm(w[1:], axis=1)


def spring(u, hz, zeta, h):
    """Exact step of y'' = w^2 (steady - y) - 2 zeta w y', each kick added to y' as w^2 kick at the start of its frame.
    u: (2, frames, channels); hz and zeta: any shape S. Returns (frames,) + S + (channels,)."""
    hz, zeta = np.asarray(hz, float)[..., None], np.asarray(zeta, float)[..., None]
    w = 2 * np.pi * hz
    s, wd = zeta * w, w * np.sqrt(1 - zeta ** 2)
    e, c, n = np.exp(-s * h), np.cos(wd * h), np.sin(wd * h) / wd
    y = np.zeros(hz.shape[:-1] + (u.shape[2],)) + u[0, 0]
    v, out = np.zeros_like(y), np.empty((u.shape[1],) + y.shape)
    for t in range(u.shape[1]):
        v = v + w * w * u[1, t]
        d = y - u[0, t]
        y, v = u[0, t] + e * (d * c + (v + s * d) * n), e * (v * c - (s * v + w * w * d) * n)
        out[t] = y
    return out


def unpack(path, need, what):
    try:
        with np.load(path, allow_pickle=False) as f:
            z = {k: f[k] for k in f.files}
    except (zipfile.BadZipFile, EOFError, AttributeError, TypeError, ValueError) as ex:
        raise ValueError(f"{path}: not a readable .npz ({ex})") from None
    miss = [k for k in need if k not in z]
    if miss:
        raise ValueError(f"{path}: not a {what}, no {', '.join(miss)} in it")
    return z


def read_rig(path):
    return unpack(path, ("rest", "shapes", "hz", "zeta", "push", "square", "u0", "gravity"), "rig from `fit`")


def read_clip(path):
    """A clip, checked: every number finite, the base a plain rotation and position."""
    z = unpack(path, ("verts", "base", "fps"), "clip")
    if z["fps"].size != 1:
        raise ValueError(f"{path}: fps must be one number")
    V, B, fps = z["verts"].astype(float), z["base"].astype(float), float(z["fps"].reshape(()))
    if V.ndim != 3 or V.shape[2] != 3 or V.shape[1] < 4 or B.shape != (len(V), 4, 4):
        raise ValueError(f"{path}: verts must be (frames, 4 or more vertices, 3) and base (frames, 4, 4); got {V.shape} and {B.shape}")
    if len(V) < 10 or not (np.isfinite(B).all() and np.isfinite(fps) and fps > 0):
        raise ValueError(f"{path}: needs 10 frames or more, a finite base and fps above 0")
    if not np.isfinite(V).all():
        raise ValueError(f"{path}: the simulation blew up (not a number from frame {int((~np.isfinite(V).all((1, 2))).argmax())} of the clip on): "
                         "raise its steps or lower its stiffness")
    R = B[:, :3, :3]
    if np.abs(np.einsum("tji,tjk->tik", R, R) - np.eye(3)).max() > 1e-3 or (np.linalg.det(R) < 0).any():
        raise ValueError(f"{path}: base holds scale, shear or mirroring; give rotation and position only")
    g = z["gravity"].astype(float) if "gravity" in z else np.array([0, 0, -G])
    F = z["faces"] if "faces" in z else np.zeros((0, 3), int)
    if g.shape != (3,) or not np.isfinite(g).all():
        raise ValueError(f"{path}: gravity must be 3 finite numbers")
    if F.ndim != 2 or F.shape[1] != 3 or (F.size and (F.min() < 0 or F.max() >= V.shape[1])):
        raise ValueError(f"{path}: faces must be (n, 3) vertex numbers")
    if "pin" in z and z["pin"].shape != (V.shape[1],):
        raise ValueError(f"{path}: pin must have one number per vertex")
    z.update(verts=V, base=B, fps=fps, gravity=g, faces=F)
    return z


def load(path):
    z = read_clip(path)
    V, B, R, fps = z["verts"], z["base"], z["base"][:, :3, :3], z["fps"]
    loc = np.einsum("tji,tvj->tvi", R, V - B[:, None, :3, 3])
    u, turn = drive(B, fps, z["gravity"])
    return dict(loc=loc, u=u, turn=float(turn.max()), fps=fps,
                faces=z["faces"], gravity=z["gravity"], to_object=z.get("to_object", np.eye(3)))


def squares(y, lead):
    y = np.clip(y[:, :lead], -1, 1)
    i, j = np.triu_indices(y.shape[1])
    return y[:, i] * y[:, j]


def untangle(us, Q, P, lead, fps, mix_all=False):
    """Principal components mix two swings of like size (an ear bending both ways), and a mix follows no spring. Turn the
    leading pair, and the pairs behind them, to the angle at which single springs leave least. Turning inside these groups
    changes neither what the shapes span nor what the squares can say, so one table of leftovers per grid point serves every angle.
    With mix_all every pair may turn, which three like-sized swings need; the squares are then only nearly right, so `fit` tries both."""
    k = Q.shape[1]
    H, Z = (a.ravel() for a in np.meshgrid(np.geomspace(min(0.4, fps / 10), fps / 2.5, 70), np.geomspace(0.02, 0.9, 9), indexing="ij"))
    sq = squares(Q / np.maximum(np.abs(Q).max(0), 1e-30), lead)
    Y, E = np.concatenate([spring(u, H, Z, 1 / fps) for u in us]), np.empty((len(H), k, k))
    for g in range(len(H)):
        A = np.concatenate([Y[:, g], sq], 1)
        A = A / (np.sqrt((A ** 2).mean(0)) + 1e-12)
        L = Q - A @ np.linalg.solve(A.T @ A + 1e-3 * len(Q) * np.eye(A.shape[1]), A.T @ Q)
        E[g] = L.T @ L
    T, th = np.eye(k), np.radians(np.arange(0, 90, 1.0))
    pairs = [(a, b) for grp in ((range(k),) if mix_all else (range(min(lead, k)), range(lead, k))) for a in grp for b in grp if a < b]
    for _ in range(3):
        for i, j in pairs:
            c, s = np.cos(th), np.sin(th)
            a, b, x = E[:, i, i][:, None], E[:, j, j][:, None], E[:, i, j][:, None]
            cost = (c * c * a + 2 * c * s * x + s * s * b).min(0) + (s * s * a - 2 * c * s * x + c * c * b).min(0)
            m = int(cost.argmin())
            if cost[m] < 0.98 * cost[0]:
                J = np.eye(k)
                J[i, i] = J[j, j] = c[m]
                J[j, i], J[i, j] = s[m], -s[m]
                T, E = T @ J, J.T @ E @ J
    return Q @ T, P @ T


def fit_springs(us, q, lead, fps):
    """For every shape at once: the frequency and damping on a grid with the push and the squares solved exactly, refined four times."""
    T, sq = len(q), squares(q, lead)
    top = fps / 2.5

    def grid(H, Z):
        Y = np.concatenate([spring(u, H, Z, 1 / fps) for u in us])
        A = np.concatenate([Y, np.broadcast_to(sq[:, None], (T, len(H), sq.shape[1]))], 2)
        s = np.sqrt((A ** 2).mean(0)) + 1e-12
        A = A / s
        return A, s, np.einsum("tgi,tgj->gij", A, A, optimize=True) + 1e-3 * T * np.eye(A.shape[2])

    def pick(AsG, H, Z, y):
        A, s, M = AsG
        S = np.linalg.solve(M, np.einsum("tgi,t->gi", A, y)[..., None])[..., 0]
        e = ((np.einsum("tgi,gi->tg", A, S) - y[:, None]) ** 2).sum(0)
        g = int(e.argmin())
        return e[g] / max((y ** 2).sum(), 1e-30), H[g], Z[g], S[g] / s[g]

    H, Z = (a.ravel() for a in np.meshgrid(np.geomspace(min(0.4, top / 4), top, 45), np.geomspace(0.02, 0.9, 12), indexing="ij"))
    first, out = grid(H, Z), []
    for m in range(q.shape[1]):
        best, wide = pick(first, H, Z, q[:, m]), 0.1
        for _ in range(4):
            h2, z2 = (a.ravel() for a in np.meshgrid(best[1] * np.exp(np.linspace(-wide, wide, 7)),
                                                     best[2] * np.exp(np.linspace(-3 * wide, 3 * wide, 5)), indexing="ij"))
            h2, z2 = np.minimum(h2, top), np.clip(z2, 0.005, 0.95)
            best, wide = min(best, pick(grid(h2, z2), h2, z2, q[:, m]), key=lambda b: b[0]), wide / 3
        out.append(best)
    return out


def fit(paths, modes=8):
    a = solve(paths, modes)
    if len(a["hz"]) > 2:
        try:
            b = solve(paths, modes, mix_all=True)
        except ValueError:
            return a
        if b["replay"].mean() < 0.9 * a["replay"].mean():
            return b
    return a


def solve(paths, modes, lead=2, drop=0.6, mix_all=False):
    clips = [load(p) for p in paths]
    fps, n = clips[0]["fps"], clips[0]["loc"].shape[1]
    if any(c["fps"] != fps or c["loc"].shape[1] != n or np.abs(c["gravity"] - clips[0]["gravity"]).max() > 1e-6 for c in clips):
        raise ValueError("the clips differ in fps, vertex count or gravity")
    X = np.concatenate([c["loc"] for c in clips])
    rest, u0 = X[0].copy(), clips[0]["u"][0, 0].copy()  # gravity's sag is already in the rest shape
    D, us = (X - rest).reshape(len(X), -1), []
    for c in clips:
        u = c["u"].copy()
        u[0] -= u0
        us.append(u)
    if np.abs(D).max() < 1e-9:
        raise ValueError("nothing moves against the bone in these clips")
    if max(np.abs(c["u"][1]).max() for c in clips) < 1e-6:
        raise ValueError("the bone never moves in these clips, so there is no push to learn from")
    first = clips[0]["loc"][:4]
    if rms(first[3] - first[0]) > 0.05 * rms(D.reshape(X.shape)) and np.abs(clips[0]["u"][1, :4]).max() < 1e-3:
        raise ValueError(f"{paths[0]}: the part is still moving while its bone stands still; start the clip after it has settled")
    lam, W = np.linalg.eigh(D @ D.T)
    order = np.argsort(lam)[::-1][:modes]
    order = order[lam[order] > 1e-10 * lam.max()]
    P = (D.T @ W[:, order]) / np.sqrt(lam[order])
    lead = min(lead, P.shape[1])
    q, P = untangle(us, D @ P, P, lead, fps, mix_all)
    share = (q ** 2).sum(0) / lam[lam > 0].sum()
    peak = np.abs(q).max(0)
    P, q = P * peak, q / peak  # a weight of 1 is the largest swing seen in training
    got = fit_springs(us, q, lead, fps)
    keep = [m for m, g in enumerate(got) if g[0] < drop]
    if not keep or keep[0] > 0:
        raise ValueError(f"the largest shape does not follow a spring (misfit {got[0][0]:.2f} of 1): is `base` the bone the part hangs on, "
                         "and does the first clip start at rest?")
    lead = min(lead, next((m for m in range(len(got)) if m not in keep), len(got)))
    if lead < min(2, q.shape[1]):  # the second leader was dropped: solve again without its squares
        got = fit_springs(us, q, lead, fps)
        keep = [m for m, g in enumerate(got) if g[0] < drop]
    push = np.array([got[m][3][:6] for m in keep])
    U = np.concatenate([u.transpose(1, 0, 2) for u in us])
    rig = dict(rest=rest, faces=clips[0]["faces"], shapes=P.T.reshape(len(order), -1, 3)[keep], hz=np.array([got[m][1] for m in keep]),
                zeta=np.array([got[m][2] for m in keep]), push=push, square=np.array([got[m][3][6:] for m in keep]).reshape(len(keep), -1),
                lead=lead, u0=u0, fps=fps, misfit=np.array([got[m][0] for m in keep]), share=share[keep], gravity=clips[0]["gravity"], to_object=clips[0]["to_object"],
                seen=np.abs(U[:, 1]).max(0),
               swing=np.linalg.norm(D.reshape(X.shape), axis=2).max() / max(np.linalg.norm(np.ptp(rest, 0)), 1e-12))
    rig["replay"] = np.array([rms(c["loc"] - rest - np.tensordot(play(rig, c["u"], fps), rig["shapes"], 1)) / max(rms(c["loc"] - rest), 1e-12) for c in clips])
    return rig


def play(rig, u, fps):
    """Shape weights per frame from the drive alone."""
    u = u.copy()
    u[0] -= rig["u0"]
    y = np.stack([spring(u, a, b, 1 / fps) @ s for a, b, s in zip(rig["hz"], rig["zeta"], rig["push"])], 1)
    return y + squares(y, int(rig["lead"])) @ rig["square"].T


def rms(d):
    return float(np.sqrt((d ** 2).sum(-1).mean()))


def check(rig, path):
    c = load(path)
    if c["loc"].shape[1] != len(rig["rest"]):
        raise ValueError(f"{path}: {c['loc'].shape[1]} vertices, the rig has {len(rig['rest'])}")
    w = play(rig, c["u"], c["fps"])
    d = c["loc"] - rig["rest"]
    stiff = rms(d)
    if stiff < 1e-6 * max(np.linalg.norm(np.ptp(rig["rest"], 0)), 1e-9):
        raise ValueError(f"{path}: nothing moves against the bone")
    left = d - np.tensordot(w, rig["shapes"], 1)
    B = rig["shapes"].reshape(len(rig["shapes"]), -1)
    flat = d.reshape(len(d), -1)
    ideal = flat - flat @ np.linalg.pinv(B) @ B
    over = [f"{n} {a / max(b, 1e-9):.1f}x" for n, a, b in zip(CHANNELS, np.abs(c["u"][1]).max(0), rig["seen"]) if a > 1.25 * b + 1e-6]
    slow = 2 * np.pi * float(rig["hz"][:2].min())
    if c["turn"] > 0.5 * slow:
        over.append(f"turns at {c['turn']:.1f} rad/s, over half the slowest spring ({slow:.1f}): expect it to go wrong there")
    top = float(np.abs(w).max())
    if top > 1.5:
        over.append(f"a shape reaches {top:.1f} times its largest swing in training")
    return dict(clip=os.path.basename(path), error=round(rms(left) / stiff, 3), shapes_alone=round(rms(ideal.reshape(d.shape)) / stiff, 3),
                stiff_mm=round(stiff * 1000, 2), left_mm=round(rms(left) * 1000, 2), largest_weight=round(top, 2),
                past_training=over)


def bake(a):
    import bpy
    sc, dg = bpy.context.scene, bpy.context.evaluated_depsgraph_get()
    ob, base = bpy.data.objects.get(a.object), bpy.data.objects.get(a.base)
    if ob is None or ob.type != "MESH" or base is None or (a.bone and (base.type != "ARMATURE" or a.bone not in base.pose.bones)):
        raise ValueError(f"no such mesh, base object or bone: {a.object}, {a.base}, {a.bone}")
    start, end = a.start if a.start is not None else sc.frame_start, a.end if a.end is not None else sc.frame_end
    arm = ob.find_armature()
    skinned = a.bone and arm == base and not (ob.parent_type == "BONE" and ob.parent == base)
    V, M, F, to_object = [], [], None, None
    for f in range(sc.frame_start, end + 1):  # physics needs every frame in order
        sc.frame_set(f)
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        if len(me.vertices) != len(ob.data.vertices):
            raise ValueError(f"{a.object}: its modifiers change the vertex count ({len(ob.data.vertices)} to {len(me.vertices)}); turn off for the bake, "
                             f"in the viewport, those that add or remove vertices, of: {', '.join(m.name for m in ob.modifiers if m.show_viewport) or 'none listed'}")
        if f >= start:
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            mw = np.array(ev.matrix_world)
            V.append(co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3])
            m = base.evaluated_get(dg).matrix_world
            loc, rot, _ = (m @ base.evaluated_get(dg).pose.bones[a.bone].matrix if a.bone else m).decompose()
            B = np.eye(4)
            B[:3, :3], B[:3, 3] = np.array(rot.to_matrix()), np.array(loc)
            M.append(B)
            if F is None:
                still = B[:3, :3]
                if skinned:  # the skin turns the shape keys with the bone, from its rest pose, whatever the pose of this frame
                    still = np.array((m @ base.data.bones[a.bone].matrix_local).decompose()[1].to_matrix())
                to_object = np.linalg.inv(mw[:3, :3]) @ still
                me.calc_loop_triangles()
                F = np.array([t.vertices[:] for t in me.loop_triangles])
        ev.to_mesh_clear()
    if len({len(v) for v in V}) != 1:
        raise ValueError(f"no frames between {start} and {end}")
    pin, g = np.zeros(len(ob.data.vertices)), ob.vertex_groups.get("pin")
    for v in ob.data.vertices if g else ():
        pin[v.index] = max([e.weight for e in v.groups if e.group == g.index], default=0)
    extra = dict(pin=pin) if g and len(pin) == len(V[0]) else {}
    np.savez_compressed(a.out, **extra, to_object=to_object, verts=np.array(V), base=np.array(M), faces=F, fps=sc.render.fps / sc.render.fps_base, gravity=np.array(sc.gravity))
    return dict(out=a.out, frames=len(V), vertices=len(V[0]), pinned=int((pin > 0.5).sum()) if extra else 0)


def shapes(a):
    import bpy
    rig = read_rig(a.rig)
    if a.object:  # onto the real mesh of the open file, with its UVs, materials and skin
        ob = bpy.data.objects.get(a.object)
        if ob is None or ob.type != "MESH" or len(ob.data.vertices) != len(rig["rest"]):
            raise ValueError(f"{a.object}: not a mesh of this file with the rig's {len(rig['rest'])} vertices")
        if ob.data.shape_keys is None:
            ob.shape_key_add(name="Basis", from_mix=False)
        co = np.empty(len(ob.data.vertices) * 3, np.float32)
        ob.data.shape_keys.reference_key.data.foreach_get("co", co)
        base, move = co.reshape(-1, 3), rig["shapes"] @ rig["to_object"].T
        for k in [k for k in ob.data.shape_keys.key_blocks if re.fullmatch(r"soft_\d+", k.name)]:
            ob.shape_key_remove(k)
    else:
        if not len(rig["faces"]):
            raise ValueError("the clips had no faces, so there is no mesh to write")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        me = bpy.data.meshes.new(a.name)
        me.from_pydata(rig["rest"].tolist(), [], rig["faces"].tolist())
        ob = bpy.data.objects.new(a.name, me)
        bpy.context.collection.objects.link(ob)
        ob.shape_key_add(name="Basis", from_mix=False)
        base, move = rig["rest"], rig["shapes"]
    for m, S in enumerate(move):
        k = ob.shape_key_add(name=f"soft_{m:02d}", from_mix=False)
        k.data.foreach_set("co", (base + S).astype(np.float32).ravel())
        k.slider_min, k.slider_max, k.value = -10, 10, 0
    if a.out.lower().endswith(".blend"):
        bpy.ops.wm.save_as_mainfile(filepath=a.out, copy=True)
    else:
        need = [o for o in (ob, ob.parent, ob.find_armature()) if o]
        bpy.context.view_layer.update()
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in need:  # select_set does nothing, and says nothing, on a hidden object
            o.hide_viewport = False
            if o.name in bpy.context.view_layer.objects:
                o.hide_set(False)
                o.select_set(True)
        bpy.context.view_layer.update()
        lost = [o.name for o in need if o.name not in bpy.context.view_layer.objects or not o.select_get()]
        if lost:
            raise ValueError(f"cannot export {', '.join(lost)}: hidden by a collection or not in this view layer; show it and run again")
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=a.out, export_format="GLB", use_selection=True, export_morph=True, export_morph_normal=True)
    return dict(out=a.out, bytes=os.path.getsize(a.out), vertices=len(rig["rest"]), shape_keys=len(rig["shapes"]))


def as_json(rig):
    r = lambda x: np.round(np.asarray(x, float), 8).tolist()
    return dict(channels=CHANNELS, gravity=r(rig["gravity"]), rest_push=r(rig["u0"]), lead=int(rig["lead"]),
                modes=[dict(name=f"soft_{m:02d}", hz=r(rig["hz"][m]), damping=r(rig["zeta"][m]), push=r(rig["push"][m]), square=r(rig["square"][m]))
                       for m in range(len(rig["hz"]))])


def main(argv):
    ap = argparse.ArgumentParser(prog="soft_modes.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bake"); b.add_argument("--object", required=True); b.add_argument("--base", required=True); b.add_argument("--bone")
    b.add_argument("--out", required=True); b.add_argument("--start", type=int); b.add_argument("--end", type=int)
    f = sub.add_parser("fit"); f.add_argument("clips", nargs="+"); f.add_argument("--out", required=True); f.add_argument("--modes", type=int, default=8)
    c = sub.add_parser("check"); c.add_argument("rig"); c.add_argument("clips", nargs="+")
    j = sub.add_parser("json"); j.add_argument("rig"); j.add_argument("--out", required=True)
    s = sub.add_parser("shapes"); s.add_argument("rig"); s.add_argument("--out", required=True); s.add_argument("--name", default="Soft"); s.add_argument("--object", help="add the shape keys to this mesh of the open .blend")
    a = ap.parse_args(argv)
    if getattr(a, "out", None):
        a.out = os.path.abspath(a.out)
        if a.cmd in ("bake", "fit") and not a.out.lower().endswith(".npz"):
            a.out += ".npz"
    try:
        if a.cmd == "fit":
            if a.modes < 1:
                raise ValueError("--modes must be 1 or more")
            rig = fit(a.clips, a.modes)
            np.savez_compressed(a.out, **rig)
            res = dict(out=a.out, modes=len(rig["hz"]), hz=rig["hz"].round(2).tolist(), damping=rig["zeta"].round(3).tolist(),
                       misfit=rig["misfit"].round(3).tolist(), error_on_training=rig["replay"].round(3).tolist(), share_of_motion=round(float(rig["share"].sum()), 4),
                       largest_swing_of_size=round(float(rig["swing"]), 3))
            notes = []
            if rig["swing"] > 0.6:
                notes.append("the part swings through more than 0.6 of its own size: springs follow a wobble, not a part that falls over; make it stiffer or train gentler")
            if rig["replay"].max() > 0.45:
                notes.append("over 45 % of the training swing is still wrong: this simulation does not move like a few springs")
            weigh = rig["misfit"] * np.where(np.arange(len(rig["hz"])) < 2, 1, np.minimum(rig["share"] / max(rig["share"][:2].min(), 1e-12), 1))
            if weigh.max() > 0.13:
                notes.append(f"shape {int(weigh.argmax())}, a large one, follows its spring badly (misfit {rig['misfit'][weigh.argmax()]:.2f}): expect errors well above error_on_training on new motions")
            res["warnings"] = notes
        elif a.cmd == "check":
            rig = read_rig(a.rig)
            res = dict(clips=[check(rig, p) for p in a.clips])
        elif a.cmd == "json":
            text = json.dumps(as_json(read_rig(a.rig)), indent=1)
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
            res = dict(out=a.out)
        else:
            res = (bake if a.cmd == "bake" else shapes)(a)
    except ImportError as ex:
        print(json.dumps(dict(ok=False, error=f"{ex}: `bake` and `shapes` run inside Blender (blender -b file.blend --python soft_modes.py -- {a.cmd} ...)")))
        return 1
    except (ValueError, OSError, KeyError, np.linalg.LinAlgError) as ex:
        print(json.dumps(dict(ok=False, error=str(ex))))
        return 1
    print(json.dumps(dict(ok=True, **res)))
    return 0


if __name__ == "__main__":
    inside = "bpy" in sys.modules
    code = main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ([] if inside else sys.argv[1:]))
    if code or not inside:
        sys.exit(code)
