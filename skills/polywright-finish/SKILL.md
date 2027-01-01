---
name: polywright-finish
description: "Use whenever a mesh must be made ready for a game engine, the web or AR: is it game-ready, too many polygons, LODs, retopology, UVs, baking, PBR and normal-map conventions, collision, rigging, and axis, unit and format export for Roblox, Unity, Unreal, Godot, three.js (meshopt, KTX2), USDZ and video blockouts. Use on 'is this game-ready', 'make this work in Roblox/Unity', 'optimise for the web', 'reduce polygons', 'add LODs', 'retopologise', 'bake normals', 'imports sideways or tiny', 'flip the normal map'. Printing is polywright-print. Also 'refresh polywright-finish'."
---

# polywright-finish
<!-- harvestwright: tripo-sdk https://github.com/Tripo-Developer/tripo-python-sdk tier - 2026-12-01 (rig spec targets) -->

A mesh is finished when it passes its target's check, looks right in a render, and imports at the right size and
orientation. Back to the hub: [../polywright/SKILL.md](../polywright/SKILL.md). Engine details:
[references/engines.md](references/engines.md). Making and finishing for one engine, step by step:
[references/roblox.md](references/roblox.md), [references/unity.md](references/unity.md), [references/web-threejs.md](references/web-threejs.md).
Meshes that bend, shade and texture well: [references/topology.md](references/topology.md).

## Step 1: measure, then decide

`pw.py inspect <file>` and `pw.py check <file> --target <t> --real-size-m X`. The failures say what to do:
too many triangles, no UVs, too many materials, wrong size, open edges, and for game, web and AR targets flipped
or stacked faces and uneven UV density (`inspect --topology`; flipped faces: `convert --fix-winding`). Render
before and after every destructive step (`pw.py render`); for an engine target add `--cull --mannequin 1.78`
(back faces culled as engines do, so holes and flipped faces show as background, and a 1.78 m figure for scale).
Hardpoints (mounts, sockets) read off a render: `pw.py snap FILE --points pts.json` raycasts them onto the surface.

## Step 2: scale, orientation, pivot

- Real size in metres: `pw.py convert in out --size-m X --ground --center` (longest side to X; use a known
  dimension for odd shapes). A door is 2.0 to 2.1 m, a chair seat 0.45 m, a table 0.75 m, a person 1.7 to 1.8 m.
- Pivot at the bottom centre for props, at the hinge for doors, the axle for wheels, the grip for weapons.
  A wheel, gear or other round part that turns: `pw.py check FILE.glb --spin` measures the pivot against the rim
  centre and the rim's ovality (a pivot off centre hops once a turn, an oval rim wobbles twice; R-20261208-1).
- Axes: Blender +Z up and the front faces -Y; glTF +Y up and the front faces +Z; Unreal +Z up in centimetres;
  Unity +Y up left-handed; Roblox +Y up, 1 stud = 0.28 m. Test an export with a 1 m cube and a facing arrow
  when in doubt.

## Step 3: geometry for the target

| Need | Do |
|---|---|
| Fewer triangles, static prop | `pw.py convert --max-tris N --drop-interior --clean-first --verify` (welds UV-seam splits and drops dust before collapsing, then checks open edges, parts, budget and Chamfer; exit 1 means no weld distance passed, raise N); LODs with `pw.py lods --clean-first --verify` (about half per level) |
| Fewer triangles, mesh that bends | not decimation: merge loops where nothing bends, keep the loops around joints ([references/topology.md](references/topology.md)) |
| Clean quads for deformation or sculpting | voxel remesh first (closes it), then QuadriFlow (recipe in polywright-blender), Instant Meshes (desktop, or the untested pip wheel instant-meshes-brush for headless runs), Quad Remesher (paid), or a hosted quad remesh; characters: by hand |
| Hidden shells inside a generated mesh (`pw.py inspect --interior` counts them) | drop them before rigging, baking or printing: `pw.py convert --drop-interior` keeps UVs and skin weights |
| Generated mesh (dense, lumpy, soft edges) | static prop: decimate and re-bake; hero or animated: retopology and re-bake; or regenerate with better references |
| Generated prop, one batchable light version | `pw.py light FILE --out DIR --tris N --size 4096`: voxel remesh, decimate, shrinkwrap back, Smart UV, bake base colour, normal and ORM into one atlas, GLB (699k to 20k tris, 66 s of bakes on CPU) |
| Many parts that should be one | `--join`; for a solid, `pw.py union` |
| Collision | a box, capsule or convex hull per part; Unreal UCX_ prefix; Roblox CollisionFidelity Box or Hull; never the render mesh for moving objects |

## Step 4: UVs and textures

- UVs: `pw.py convert --uv` (Smart UV Project) for props; a second non-overlapping set for baked lightmaps
  (recipe); `inspect --topology` counts shared UV area (`uv_overlap`, near 0 before any bake); consistent texel density across a kit; trim sheets and atlases to cut materials and draw calls.
- After any bake or export: `pw.py uvpad MODEL` checks the gutter around UV islands (`gutter_filled` under 0.9 warns); `--out padded.glb` dilates island colours `--px` texels out and fills the rest with the island mean. Our `pw.py light` atlas: 77% filled, mip-3 border bleed 3.10 to 2.18; TRELLIS.2 output is already padded (95%, no gain).
- Bake from the dense mesh to the low one: normal, AO, colour (recipe `bake-high-to-low`). Retopology destroys
  UVs, so always re-bake. Drop interior shells (`pw.py convert --drop-interior`) before an AO bake (left in: 84% black).
- Hand-painted look: recipe `handpaint-base` (polywright-blender) bakes gradient, edge and face masks to one albedo; `handpaint-ucupaint` does it through Ucupaint when installed.
- De-light: no gain on TRELLIS.2 (seams worse, 2026-11-10).
- PBR metal-rough: metalness 0 or 1 (mid values only on edges), albedo never pure black or white, metal albedo
  0.5+ linear, dielectric F0 0.04; wet = darker, more saturated albedo and lower roughness; glossy normal-mapped
  assets need rougher far mips or highlights sparkle (RTR 4e §9.5, §9.13). glTF packs ORM in RGB.
- Normal maps: OpenGL (Y+) for Blender, Unity, Godot, glTF, three.js, Roblox; DirectX (Y-) for Unreal. Fix a
  mismatch by inverting green. Textures in powers of two; 1024 to 2048 per material for web and AR.

## Step 5: rig (when it moves)

A-pose input, clean manifold mesh. Local: SkinTokens (MIT, GLB in, rigged GLB out, 14 GB; `--use_skeleton`
skins your own skeleton), successor to UniRig (MIT, VRAM not stated, fragile flash-attn install). Hosted: Tripo (rig v3.0 for bipeds, v2.5 for animals; spec mixamo, unity, unreal or vrm to match the engine's skeleton), Meshy, AccuRIG (cleanest
humanoid weights), Mixamo (humanoid, best retarget docs). A 2026 comparison found Meshy's hip pivot 5 to 15 cm
off (feet slide) and AccuRIG importing once at 0.01 scale: check scale and pivot after rigging. Roblox: at most
4 bone influences per vertex, root at the origin. Run `pw.py inspect FILE.glb --skin` on every auto-rig
output: it counts verts over the influence limit, unweighted verts and weight sums off 1 (no Blender), and its `look` names a bone that drags
a far part along (one leg the other, a hand the hip) and faces that join them; look at that pose, `skin-fix --drop-far Leg` cuts it loose, a robe or cape may be meant (R-20261231-1).
`pw.py skin-fix FILE.glb --out OUT.glb` fixes the first and last (keeps the strongest 4, renormalizes; `--drop
'Twist'` folds helper joints into their nearest kept ancestor, exact while the helpers follow their parent, R-20261214-1); `pw.py check FILE.glb --rig` reports pivot at the feet, clips by role (idle, walk, run, jump, attack), root travel per clip and the speed at which each walk or run has to be moved so the feet hold (R-20261231-2), and `pw.py normalize --height M --origin bottom` fixes size and pivot. A Rigify rig exports far more bones than its deform set (278 of
706 with deform-only on): for games build a deform-only skeleton or use the routes above.

Animation clips: start and end each clip on one of a few shared core poses so clips chain without a blend; a loop's
first frame equals its last; decide root motion or in place per clip and write it down; keep additive clips (aim,
look, lean) as separate actions over a base pose (Gregory, Game Engine Architecture 2e (2014), sec. 11.6).

## Step 6: export and verify

`pw.py convert` writes GLB, FBX, OBJ, USD/USDZ, STL. Per target:

| Target | Export | Then |
|---|---|---|
| game-roblox | FBX, OBJ or GLB per MeshPart, under 20k triangles, one material | `check --target game-roblox`; roblox-agent places it |
| game-unity | GLB (glTFast) or FBX `--fbx-bake-axes` | import test in the project (unity-agent) |
| game-unreal | FBX or GLB; Nanite for dense opaque meshes | scale check on import |
| web-threejs | GLB, then `gltf-transform optimize in.glb out.glb --compress meshopt --texture-compress ktx2 --join-named false` | gltf_validator; page check (threewright) |
| ar-usdz | `convert in.glb out.usdz` | `usdchecker --arkit` when usd-core is installed |
| video-blockout | GLB or .blend at real scale, plus turntables and depth/normal passes (recipes) | hand to the video plugin (cinewright) |
| commerce-gltf | GLB, real size, origin bottom centre, triangles only | `check --target commerce-gltf` |

Smooth by Angle is a Geometry Nodes modifier in Blender 4.1 and later: export with modifiers applied, or the
hard edges come out smoothed over (glTF, FBX and OBJ alike, checked on 5.2.1). Record each output: `pw.py manifest <dir> --add-output out/<file> --target <t> --inspect`.

## Maintenance

Evergreen unit, tier `moderate`. Companions: [RESEARCH.md](RESEARCH.md), [CHANGELOG.md](CHANGELOG.md),
[LEARNINGS.md](LEARNINGS.md), [TESTS.md](TESTS.md) with `evals/evals.json`, [MAINTENANCE.md](MAINTENANCE.md),
state in `evergreen.json`. Read `evergreen.json` at each use; refresh when due.
