"""Finite-element simulation of a soft part on a moving bone: the expensive clip that soft_modes.py boils down.
harvestwright: 1yx6z6k https://www.reddit.com/r/TopologyAI/comments/1yx6z6k/nextgen_body_physics_on_a_realtime_performance/ tier - 2026-12-30 (idea from the post, written fresh)

python soft_sim.py clip.npz --out sim.npz [--young 50000] [--cells 12] [--density 1000] [--damping 0.004] [--steps 4]

clip.npz comes from `soft_modes.py bake` of the animated, NOT simulated part, with a vertex group `pin` on the vertices
that stick to the bone. The mesh must be closed. It is filled with a lattice of tetrahedra (corotated linear elastic,
implicit Euler) and the mesh rides in the lattice. Needs scipy, so run it with a normal Python, not inside Blender.
--young is the stiffness in pascal. How far a part swings goes with length squared over stiffness, so there is no value for a
material: start at 5e4 for a squat part of 0.2 m, ten times that for a long thin one, and adjust until `largest_swing_of_size` is 0.1 to 0.4.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

from soft_modes import read_clip

TETS = np.array([(0, 1, 3, 7), (0, 1, 5, 7), (0, 2, 3, 7), (0, 2, 6, 7), (0, 4, 5, 7), (0, 4, 6, 7)])  # corners xyz as bits 4 2 1


def inside(P, V, F):
    """Points inside a closed mesh, by counting the triangles above each."""
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    d = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])
    ok = np.abs(d) > 1e-14
    a, b, c, d = a[ok], b[ok], c[ok], d[ok]
    n = np.zeros(len(P), int)
    for i, p in enumerate(P):
        u = ((p[0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (p[1] - a[:, 1]) * (c[:, 0] - a[:, 0])) / d
        v = ((b[:, 0] - a[:, 0]) * (p[1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (p[0] - a[:, 0])) / d
        hit = (u >= 0) & (v >= 0) & (u + v < 1)
        n[i] = (a[hit, 2] + u[hit] * (b[hit, 2] - a[hit, 2]) + v[hit] * (c[hit, 2] - a[hit, 2]) > p[2]).sum()
    return n % 2 == 1


def lattice(V, F, pin, cells):
    lo, size = V.min(0), np.ptp(V, 0).max() / cells
    lo = lo - size * 1e-3 * np.array([1.0, 1.3, 1.7])
    n = np.ceil((V.max(0) - lo) / size + 1e-6).astype(int)
    cv = np.minimum(((V - lo) / size).astype(int), n - 1)
    allc = np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing="ij"), -1).reshape(-1, 3)
    mid = inside(lo + (allc + [0.5003, 0.4991, 0.5]) * size, V, F)
    used = set(map(tuple, allc[mid])) | set(map(tuple, cv))
    C = np.array(sorted(used))
    corner = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
    key = lambda q: (q[..., 0] * (n[1] + 1) + q[..., 1]) * (n[2] + 1) + q[..., 2]
    ids, idx = np.unique(key(C[:, None] + corner), return_inverse=True)
    idx = idx.reshape(len(C), 8)
    X = np.empty((len(ids), 3))
    X[idx.ravel()] = lo + (C[:, None] + corner).reshape(-1, 3) * size
    tets = idx[:, TETS].reshape(-1, 4)
    where = {tuple(c): i for i, c in enumerate(C)}
    vt, vw = np.empty((len(V), 4), int), np.empty((len(V), 4))
    f = (V - lo) / size - cv
    for i in range(len(V)):
        o = np.argsort(-f[i], kind="stable")
        g = f[i][o]
        path = [0]
        for ax in o:
            path.append(path[-1] + (4, 2, 1)[ax])
        vt[i], vw[i] = idx[where[tuple(cv[i])]][path], [1 - g[0], g[0] - g[1], g[1] - g[2], g[2]]
    fixed = np.zeros(len(X), bool)
    for i in np.flatnonzero(pin):
        fixed[idx[where[tuple(cv[i])]]] = True
    return X, tets, vt, vw, fixed


class Body:
    def __init__(self, X, t, young, nu, density):
        e = X[t[:, 1:]] - X[t[:, :1]]
        t = t.copy()
        neg = np.linalg.det(e) < 0
        t[neg] = t[neg][:, [0, 2, 1, 3]]
        Dm = np.transpose(X[t[:, 1:]] - X[t[:, :1]], (0, 2, 1))
        vol, self.Bm, self.X, self.t = np.linalg.det(Dm) / 6, np.linalg.inv(Dm), X, t
        g = np.concatenate([-self.Bm.sum(1, keepdims=True), self.Bm], 1)
        lam, mu = young * nu / ((1 + nu) * (1 - 2 * nu)), young / (2 * (1 + nu))
        D = np.diag([2 * mu] * 3 + [mu] * 3)
        D[:3, :3] += lam
        B = np.zeros((len(t), 6, 12))
        for a in range(4):
            x, y, z = g[:, a].T
            for row, col, val in ((0, 0, x), (1, 1, y), (2, 2, z), (3, 0, y), (3, 1, x), (4, 1, z), (4, 2, y), (5, 0, z), (5, 2, x)):
                B[:, row, 3 * a + col] = val
        self.Ke = np.einsum("e,eji,jk,ekl->eil", vol, B, D, B, optimize=True)
        self.m = np.zeros(len(X))
        np.add.at(self.m, t.ravel(), np.repeat(vol * density / 4, 4))
        self.dof = (3 * t[:, :, None] + np.arange(3)).reshape(len(t), 12)
        self.I, self.J = np.repeat(self.dof, 12, 1).ravel(), np.tile(self.dof, (1, 12)).ravel()

    def forces(self, x):
        import scipy.sparse as sp
        U, _, Vt = np.linalg.svd(np.transpose(x[self.t[:, 1:]] - x[self.t[:, :1]], (0, 2, 1)) @ self.Bm)
        U[:, :, 2] *= np.sign(np.linalg.det(U @ Vt))[:, None]
        R = U @ Vt
        T = np.zeros((len(R), 12, 12))
        for a in range(0, 12, 3):
            T[:, a:a + 3, a:a + 3] = R
        RK = T @ self.Ke
        K = RK @ np.transpose(T, (0, 2, 1))
        fe = np.einsum("eij,ej->ei", RK, self.X.ravel()[self.dof]) - np.einsum("eij,ej->ei", K, x.ravel()[self.dof])
        f = np.zeros(x.size)
        np.add.at(f, self.dof.ravel(), fe.ravel())
        return sp.csc_matrix((K.ravel(), (self.I, self.J)), shape=(x.size, x.size)), f


def simulate(z, young=5e4, cells=12, density=1000.0, damping=0.004, steps=4, nu=0.45, settle=1.5):
    import scipy.sparse as sp
    import scipy.sparse.linalg as spl
    V, B, fps, g = z["verts"], z["base"], z["fps"], z["gravity"]
    if "pin" not in z or not (z["pin"] > 0.5).any():
        raise ValueError("no pinned vertices: give the part a vertex group `pin` before `bake`")
    if not len(z["faces"]):
        raise ValueError("the clip has no faces")
    e = np.sort(z["faces"][:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), 1)
    n = np.unique(e, axis=0, return_counts=True)[1]
    if (n != 2).any():
        raise ValueError(f"the mesh is not closed: {int((n != 2).sum())} edges do not have exactly two triangles; fill holes and merge doubled vertices")
    R0, p0 = B[0, :3, :3], B[0, :3, 3]
    rest = (V[0] - p0) @ R0
    X, t, vt, vw, fixed = lattice(rest, z["faces"], z["pin"] > 0.5, cells)
    if fixed.all():
        raise ValueError("every lattice cell holds a pinned vertex: raise --cells")
    body = Body(X, t, young, nu, density)
    h, M = 1 / (fps * steps), np.repeat(body.m, 3)
    free = np.flatnonzero(np.repeat(~fixed, 3))
    held = np.repeat(fixed, 3)
    x, v, out = X @ R0.T + p0, np.zeros_like(X), []
    push = np.repeat(body.m, 3) * np.tile(g, len(X))
    n0 = int(settle / h)
    for s in range(-n0, (len(B) - 1) * steps + 1):
        if s >= 0 and s % steps == 0:
            out.append(np.einsum("ij,ijk->ik", vw, x[vt]))
            if s == (len(B) - 1) * steps:
                break
        k, a = divmod(max(s + 1, 0), steps)  # the bone moves in a straight line between frames; its turn is re-squared
        a /= steps
        k1 = min(k + 1, len(B) - 1)
        U, _, W = np.linalg.svd((1 - a) * B[k, :3, :3] + a * B[k1, :3, :3])
        goal = X @ (U @ W).T + (1 - a) * B[k, :3, 3] + a * B[k1, :3, 3]
        K, f = body.forces(x)
        A = (sp.diags(M * (1 + h * (0.5 if s >= -n0 // 4 else 6.0))) + (h * damping + h * h) * K).tocsr()  # settles fast first
        vn = np.where(held, ((goal - x) / h).ravel(), 0.0)
        b = M * v.ravel() + h * (f + push) - A @ vn
        vn[free] = spl.spsolve(A[free][:, free].tocsc(), b[free])
        v = vn.reshape(-1, 3)
        x = x + h * v
        if not np.isfinite(x).all():
            raise ValueError("the simulation blew up: raise --steps")
    return np.array(out), len(t)


def main(argv):
    ap = argparse.ArgumentParser(prog="soft_sim.py")
    ap.add_argument("clip"); ap.add_argument("--out", required=True)
    ap.add_argument("--young", type=float, default=5e4); ap.add_argument("--cells", type=int, default=12, help="along the longest side")
    ap.add_argument("--density", type=float, default=1000.0); ap.add_argument("--damping", type=float, default=0.004)
    ap.add_argument("--steps", type=int, default=4, help="per frame")
    a = ap.parse_args(argv)
    try:
        if not (a.young > 0 and a.density > 0 and a.damping >= 0 and a.steps >= 1 and 2 <= a.cells <= 60):
            raise ValueError("--young and --density must be above 0, --damping 0 or more, --steps 1 or more, --cells 2 to 60")
        z, t0 = read_clip(a.clip), time.time()
        V, n = simulate(z, a.young, a.cells, a.density, a.damping, a.steps)
        swing = V - np.einsum("tij,tvj->tvi", z["base"][:, :3, :3], np.einsum("vj,jk->vk", V[0] - z["base"][0, :3, 3], z["base"][0, :3, :3])[None].repeat(len(V), 0)) - z["base"][:, None, :3, 3]
        z["verts"] = V.astype(np.float32)
        a.out = os.path.abspath(a.out if a.out.lower().endswith(".npz") else a.out + ".npz")
        np.savez_compressed(a.out, **z)
        size = float(np.linalg.norm(np.ptp(V[0], 0)))
        print(json.dumps(dict(ok=True, out=a.out, frames=len(V), tetrahedra=n, ms_per_frame=round((time.time() - t0) * 1000 / len(V), 1),
                              largest_swing_of_size=round(float(np.linalg.norm(swing, axis=2).max()) / size, 3))))
    except ImportError as ex:
        print(json.dumps(dict(ok=False, error=f"{ex}: soft_sim.py needs scipy (pip install scipy)")))
        return 1
    except (ValueError, OSError, KeyError, np.linalg.LinAlgError) as ex:
        print(json.dumps(dict(ok=False, error=str(ex))))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
