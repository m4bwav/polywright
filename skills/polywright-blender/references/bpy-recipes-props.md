# bpy recipes: props from a description (Blender 5.2)

A prop someone describes in words, built with plain bmesh. Back to [SKILL.md](../SKILL.md); also
[bpy-recipes.md](bpy-recipes.md). Every block is run by `tests/test_recipes.py` in Blender 5.2.1; it builds its
own geometry, writes to `PW_OUT` and prints `[pw] ok ...` when it works. Run it with `pw.py bpy recipe.py`.

## A designed prop from a written description: lathe, sweep, mirror

For a prop someone describes in words (a weapon, a staff, a lamp): turned parts by revolving a profile, bent
parts by sweeping a tapering circle along a curve, paired parts by building one and mirroring its mesh data.
Plain bmesh, so it is exact and exports to glTF as it is. Proven on a 2.5 m spear with an S-curved central
prong and two mirror-image crescent blades (polywright LEARNINGS of polywright-blender, L-003).

```python
# recipe: prop-from-description
import bpy, bmesh, math, os
from mathutils import Vector as V, Matrix
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def material(name, rgb, metallic, rough):          # 5.x materials have a node tree already: no use_nodes
    m = bpy.data.materials.new(name)
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Metallic"].default_value, p.inputs["Roughness"].default_value = metallic, rough
    return m

def finish(name, bm, mat):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for f in me.polygons: f.use_smooth = True
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); me.materials.append(mat)
    return ob

def lathe(name, profile, mat, segs=48):            # profile: (x, radius) pairs; revolved about +X
    bm = bmesh.new()
    rings = [[bm.verts.new((x, r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs)))
              for i in range(segs)] for x, r in profile]
    for a, b in zip(rings, rings[1:]):
        for i in range(segs):
            bm.faces.new((a[i], a[(i + 1) % segs], b[(i + 1) % segs], b[i]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    return finish(name, bm, mat)

def bezier(p0, p1, p2, p3, n):
    return [(1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3
            for t in (i / n for i in range(n + 1))]

def sweep(name, path, radii, mat, segs=24):        # tube along a polyline, parallel-transport frames: no twist
    bm = bmesh.new(); n = len(path)
    tang = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
    nrm = V((0, 1, 0)); rings = []                 # any vector not parallel to the first tangent
    for p, t, r in zip(path, tang, radii):
        nrm = (nrm - nrm.dot(t) * t).normalized(); b = t.cross(nrm)
        rings.append([bm.verts.new(p + r * (math.cos(2 * math.pi * k / segs) * nrm + math.sin(2 * math.pi * k / segs) * b))
                      for k in range(segs)])
    for a, c in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], c[(k + 1) % segs], c[k]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    return finish(name, bm, mat), tang[-1]

black, gold = material("black", (0.02, 0.02, 0.02), 0.85, 0.55), material("gold", (1.0, 0.7, 0.28), 1.0, 0.22)
lathe("shaft", [(-1.8, 0.018), (0.0, 0.018)], black)                          # adapt: your turned parts
lathe("grip", [(-0.9, 0.019), (-0.6, 0.019)], gold)
path = bezier(V((0, 0, 0)), V((0.15, 0, 0)), V((0.08, 0, 0.18)), V((0.2, 0, 0.24)), 30)      + bezier(V((0.2, 0, 0.24)), V((0.28, 0, 0.3)), V((0.35, 0, 0.12)), V((0.5, 0, 0.11)), 30)[1:]   # an S
prong, end_dir = sweep("prong", path, [0.018 - 0.01 * i / (len(path) - 1) for i in range(len(path))], black)
blade, _ = sweep("blade_l", bezier(V((0.02, 0.01, 0)), V((-0.04, 0.12, 0)), V((0.1, 0.2, 0)), V((0.3, 0.12, 0)), 30),
                 [0.012] * 31, black)
blade.data.transform(Matrix.Rotation(math.radians(-30), 4, "X"))              # tilt (anhedral) before mirroring
twin = blade.copy(); twin.data = blade.data.copy(); twin.name = "blade_r"; sc.collection.objects.link(twin)
twin.data.transform(Matrix.Diagonal((1, -1, 1, 1))); twin.data.flip_normals()   # mirror the data, then fix normals
assert twin.data.vertices[5].co.y == -blade.data.vertices[5].co.y
out = os.path.join(os.environ.get("PW_OUT", bpy.app.tempdir), "prop.glb")
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB")
print("[pw] ok prop parts", sorted(o.name for o in sc.objects), "tip direction", tuple(round(v, 2) for v in end_dir))
```

Check it from more than a true side view: mirror-image parts sit exactly behind each other there, so a reviewer
sees one wing where there are two. Raise the side camera 10 to 15 degrees for the sheet (L-005).

## Lettering or a panel on a curved surface

Shrinkwrap on the part itself flattens it: raised letters keep a height of 0. This cuts the part into strips and sets
every vertex on the surface below it plus its own height along the smooth normal: 0.0400 of 0.04 kept on a ball, a saddle and
bumps. Without the strips the middle of a long edge sinks to 0.013 (after van den Hemel, *Blender Secrets*, p. 320 to 322, who binds
the part to a shrinkwrapped grid; that gets caught on the far side of a ball). It works straight down, so slopes stretch
the part: a label over the whole width of a can gained 27% in area. For that, bend it with a Curve modifier instead.

```python
# recipe: wrap-detail
import bpy, bmesh, math
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc
def lay_on(part, target, step):
    """Part: scale applied, lying face up with its foot at local z 0, over the target. It is laid on it straight down."""
    assert part.matrix_world.to_3x3().col[2].normalized().z > 0.5, "the part must lie face up"
    bm = bmesh.new(); bm.from_mesh(part.data); there, back = part.matrix_world, part.matrix_world.inverted()
    for axis in (0, 1):                                            # slices: a long edge cannot follow a curve
        lo, hi = (f(v.co[axis] for v in bm.verts) for f in (min, max))
        for k in range(1, math.ceil((hi - lo) / step)):
            at, n = Vector(), Vector(); at[axis], n[axis] = lo + k * step, 1
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=at, plane_no=n)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = target.evaluated_get(bpy.context.evaluated_depsgraph_get()).data  # with its modifiers: Subsurf moves the surface
    co = [target.matrix_world @ v.co for v in me.vertices]
    turn = target.matrix_world.to_3x3().inverted().transposed(); up = [(turn @ v.normal).normalized() for v in me.vertices]
    tree = BVHTree.FromPolygons(co, [p.vertices for p in me.polygons]); top = max(c.z for c in co) + 1
    for v in bm.verts:
        p = there @ v.co; hit, _, face, _ = tree.ray_cast((p.x, p.y, top), (0, 0, -1))
        assert hit, "the part reaches over the edge of the target"
        ids = me.polygons[face].vertices; w = poly_3d_calc([co[i] for i in ids], hit)
        n = sum((up[i] * x for i, x in zip(ids, w)), Vector()).normalized()  # the smooth normal
        if (turn @ me.polygons[face].normal).z < 0: n.negate()     # a target with flipped normals would swallow the part
        v.co = back @ (hit + n * v.co.z)
    bm.to_mesh(part.data); bm.free(); part.data.update()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.2, rotation=(0.5, 0.3, 0)); ball = bpy.context.active_object
bpy.ops.object.text_add(location=(0.1, 0, 2)); bpy.context.active_object.data.body = "AB7"
cu = bpy.context.active_object.data; cu.size, cu.extrude, cu.align_x, cu.align_y = 0.5, 0.02, "CENTER", "CENTER"
bpy.ops.object.convert(target="MESH"); sign = bpy.context.active_object
sign.data.transform(Matrix.Translation((0, 0, 0.02)))                  # foot at 0, top at 0.04
lay_on(sign, ball, 0.03)
high = [(sign.matrix_world @ v.co).length - 1.2 for v in sign.data.vertices]
assert abs(max(high) - 0.04) < 0.003 and min(high) > -0.003, (min(high), max(high))  # letters keep their 0.04
print("[pw] ok lettering %.4f to %.4f over the ball, %d vertices" % (min(high), max(high), len(high)))
```

## Soil that gives way round objects

A thin curved thing (leaf, twig, coin, cloth) put on uneven ground with its origin on the surface is part buried;
lowered to its first contact it hangs over the ground on two or three points. This settles each object along the
slope and then shapes the ground instead: up to the parts that rest on it, clear of the rest, with banks at
most 45 degrees on top of the ground's own slope. Measured on three scenes it was not tuned on (twigs, 3 cm leaves, 7 cm leaves on rough ground):
0.63, 0.45 and 0.39 of the underside was in the soil with the origin on the surface, none after; more than 3 mm in the air 0.44, 0.60 and 0.83 of it against 0.68, 0.75 and 0.95 when only lowered. Stones
need only `settle`. Call it once per object, standing upright; it does not keep two objects apart. The ground is a height grid; the lengths suit things of 3 to 8 cm, so scale them all together.
Idea from the Zambrini/squirrel-view-opus-5-6 repository (MIT), forest floor of a close-up shot.

```python
# recipe: soil-round-objects
import bpy, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
D, N, FAR = 0.00125, 241, 1e6            # adapt: grid step and cells a side; lengths below suit things of about 5 cm
def over(A, r, op):                      # op (np.minimum, np.maximum) over a square of 2r + 1 cells
    for ax in (0, 1):
        P = np.pad(A, [(r, r) if a == ax else (0, 0) for a in (0, 1)], "edge")
        A = op.reduce([np.take(P, range(i, i + N), ax) for i in range(2 * r + 1)])
    return A
def blur(A, s):
    r = max(1, int(3 * s / D)); k = np.exp(-0.5 * (np.arange(-r, r + 1) * D / s) ** 2); k /= k.sum()
    for ax in (0, 1):
        P = np.pad(A, [(r, r) if a == ax else (0, 0) for a in (0, 1)], "edge")
        A = sum(w * np.take(P, range(i, i + N), ax) for i, w in enumerate(k))
    return A
def underside(ob):                       # lowest surface of an object in every cell, FAR where there is none
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; V = [ob.matrix_world @ v.co for v in me.vertices]
    T = BVHTree.FromPolygons(V, [p.vertices[:] for p in me.polygons]); U = np.full((N, N), FAR); a = np.array(V)
    lo, hi = (np.clip(np.rint(f(a[:, :2], 0) / D) + N // 2 + e, 0, N - 1).astype(int) for f, e in ((np.min, -1), (np.max, 1)))
    for i in range(lo[0], hi[0] + 1):
        for j in range(lo[1], hi[1] + 1):
            hit = T.ray_cast(Vector(((i - N // 2) * D, (j - N // 2) * D, a[:, 2].min() - D)), Vector((0, 0, 1)))[0]
            if hit: U[i, j] = hit.z
    assert (U < FAR).any(), ob.name + ": covers no point of the grid (off it, or thinner than a cell)"; return U
def settle(ob, G):                       # once per object, z up: lie along the slope, then down to the first contact
    M = ob.matrix_world.copy(); at = M.translation.copy(); M.translation = (0, 0, 0); g = np.gradient(blur(G, max(ob.dimensions) / 3), D)
    i, j = (int(np.clip(round(q / D) + N // 2, 0, N - 1)) for q in at[:2]); up = Vector((-g[0][i, j], -g[1][i, j], 1))
    M = Vector((0, 0, 1)).rotation_difference(up).to_matrix().to_4x4() @ M; M.translation = at
    ob.matrix_world = M; bpy.context.view_layer.update(); U = underside(ob)
    M.translation.z += (G - U)[U < FAR].max(); ob.matrix_world = M; bpy.context.view_layer.update()
def give_way(G, under, cap=0.006, slope=1.0):
    """Soil heights G shaped round objects: up to the parts that rest on it, out of the way elsewhere."""
    low = np.min(under, 0); lift, hold = np.zeros_like(G), np.zeros_like(G)
    for U in under:                      # cells near the lowest part around them carry the object
        rest = (U < FAR) & (U < over(U, 9, np.minimum) + 0.0032); hold += rest; lift[rest] = U[rest] + 0.0011
    h = blur(hold, 0.006); k = np.clip((h - 0.02) / 0.28, 0, 1); k = k * k * (3 - 2 * k)
    out = G + np.clip(blur(lift, 0.006) / np.maximum(h, 1e-9) - blur(G, 0.006), 0, cap) * k
    out = blur(np.minimum(out, over(low, 1, np.minimum) - 0.0003), 0.0015)
    dig = np.minimum(out, over(low, 1, np.minimum) - 0.0003) - G
    for _ in range(36): dig = np.minimum(dig, over(dig, 1, np.minimum) + slope * D)   # banks: `slope` on top of the ground's own
    edge = np.minimum.outer(*[np.minimum(np.arange(N), np.arange(N)[::-1]) * D / 0.02] * 2); return G + dig * np.clip(edge, 0, 1)
bpy.ops.wm.read_factory_settings(use_empty=True)
def mesh(name, V, F):
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.shade_smooth(); ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); return ob
def sheet(n): return [(a * n + b, a * n + n + b, a * n + n + b + 1, a * n + b + 1) for a in range(n - 1) for b in range(n - 1)]
rng = np.random.default_rng(3); ax = (np.arange(N) - N // 2) * D; X, Y = np.meshgrid(ax, ax, indexing="ij")
G = sum(0.0017 * np.sin(rng.uniform(40, 130) * (X * np.cos(t) + Y * np.sin(t)) + p) for t, p in rng.uniform(0, 6.28, (12, 2)))
leaves = []                              # adapt: your objects, each a mesh with its origin inside it
for n in range(9):
    a, b, t = *rng.uniform(-.35, .35, 2), rng.uniform(0, 6.28); u = np.linspace(-1, 1, 25)
    V = [(.0275 * x * (1 - y * y / 2) ** .5, .015 * y * (1 - x * x / 2) ** .5, .0275 * (a * x * x + b * y * y)) for x in u for y in u]
    ob = mesh("leaf%d" % n, V, sheet(25)); ob.rotation_euler.z = t; leaves.append(ob)
    ob.location = (.08 * (n % 3 - 1), .08 * (n // 3 - 1), 0); i, j = (int(round(c / D)) + N // 2 for c in ob.location[:2]); ob.location.z = G[i, j]
bpy.context.view_layer.update()
def sunk(G, under): return np.mean([(U - G < -.0005)[U < FAR].mean() for U in under])
def near(G, under): return np.mean([(abs(U - G) < .001)[U < FAR].mean() for U in under])
before = [underside(o) for o in leaves]
for o in leaves: settle(o, G)
under = [underside(o) for o in leaves]; S = give_way(G, under)
soil = mesh("soil", [(x, y, z) for x, r in zip(ax, S) for y, z in zip(ax, r)], sheet(N))
steep = np.hypot(*np.gradient(S, D)).max()
assert sunk(S, under) == 0 and near(S, under) > 3 * near(G, under) and steep < 2, (sunk(S, under), near(G, under), near(S, under), steep)
print("[pw] ok soil: share of the leaves under it %.2f -> %.2f, within 1 mm of it %.2f -> %.2f lowered -> %.2f, steepest %.2f"
      % (sunk(G, before), sunk(S, under), near(G, before), near(G, under), near(S, under), steep))
```
