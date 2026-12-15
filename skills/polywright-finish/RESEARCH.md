# Research: polywright-finish

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Finishing meshes for targets: scale, pivots, decimation, LODs, retopology, UVs, baking, PBR, normal maps, collision, rigging, per-engine export. Tier `moderate`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- Roblox: at most 20,000 triangles per mesh, 4 bone influences, OpenGL normals only, 1 stud = 0.28 m (create.roblox.com, 2026-10-11). Accessories at most 4,000 triangles; textures upload to 4096 px with a 1024 px budget ceiling (R-20261017-2).
- Unreal Nanite takes dense opaque and masked meshes (UE 5.8 docs); not translucent or morph targets.
- Axes: Blender +Z up front -Y; glTF +Y up front +Z; Unreal +Z cm; Unity +Y left-handed.
- Normal maps OpenGL for Blender, Unity, Godot, glTF, three.js, Roblox; DirectX for Unreal (one secondary source disputes Unity).
- Retopology of AI meshes: QuadriFlow often refuses them; voxel remesh first; Quad Remesher is the common paid choice.

## Open questions
- Does TriFlow or LATO.2 beat voxel remesh + QuadriFlow on a generated prop (faces, Hausdorff, bake quality)? Does instant-meshes-brush match the desktop exe on the same input (faces, time)?

- Unity normal-map convention: test it in an import

## Search plan

Subject:

- create.roblox.com/docs/art/modeling/specifications
- Epic Nanite docs; Unity glTFast releases
- Khronos 3D Commerce guidelines

Tooling:

- gltf-transform, gltfpack, UniRig, Quad Remesher releases

Practice:

- Polycount and r/gamedev on AI mesh cleanup

Testing:

- pw.py check targets.json against importer behaviour

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

### R-20261214-1 · 2026-12-14 · Rig: SOMA-X twist joints, joint pruning and LOD chain (NVlabs/SOMA-X, Apache-2.0)
- Source: https://github.com/NVlabs/SOMA-X (v0.3, docs/data_assets.md, docs/procedural_control_format.md, model card; arXiv 2603.16858). One canonical human rig (110-joint template, 77 posed joints plus Root) and mesh that six body models map onto by a precomputed barycentric wrap, so one animation and retarget pipeline serves all of them. Native units centimetres, +Y up, +Z forward.
- Twist: 32 procedural twist helpers (four per upper arm, forearm, thigh and shin, both sides) are evaluated from the hand and foot twist (swing-twist extraction about the bone axis), never keyed; the public 78-joint rig is derived by pruning them and adding each pruned joint's skin weights to its nearest kept parent.
- Measured here on the template's low-LOD skin (4,505 vertices, 107 skin joints, up to 8 influences, 196 vertices over 4 by `inspect --skin`): `pw.py skin-fix` (new) passes `inspect --skin`, posed error at most 0.024% of body height; with `--drop Twist` 75 joints and 0 unweighted vertices, while zeroing the twist weights left 574 vertices unweighted. Driving the dropped helpers from the wrist (70 degrees) shows what the drop costs: up to 1.54% of height.
- LODs: mid 18,056 vertices, low 4,505 as a strict index subset, extra-low 612 not a subset (barycentric transfer); skeleton fitting uses the low mesh because the extra-low is too sparse at the limbs.
- Animation files: its USD example authors sparse keys at 24 time codes per second; consumers must sample the playback range, not treat keys as evenly spaced frames.
- magnitude: minor

### R-20261208-1 · 2026-12-08 · Practice: generated round parts come out of round; check before rigging (r/TopologyAI post 1ydut24)
- A 3D modeller's field report of a driveable buggy built part by part with an agent (post and 142 comments read): the generated tyre was slightly oval and carried a second shell inside, so the tyre and rim were rebuilt from profiles with the surface detail baked to a texture, about 48,000 to 4,800 triangles by the author's count. Claims, unverified: no mesh, no numbers for the ovality. `pw.py inspect --interior` already counts the shell; nothing measured roundness or the pivot of a part that turns.
- Measured here (synthetic tyres, radius 0.39 m, axle along X): `pw.py inspect` shows a 3% oval lying along an axis as a 2.96% difference between the two box sizes across the axle, and the same oval turned 45 degrees as 0.00%. `pw.py check FILE.glb --spin` reads 2.96% for both, 0.00% for a round tyre of 200, 48 or 12 sides, and a pivot 2% of the radius off centre as 2.00%. Held-out tyre (20 lugs, 2% oval at 30 degrees, pivot 1.5% of the bare rim off centre): box difference 0.99%, check 1.98% oval at 30 degrees and 1.43% of the lugged radius off centre. The 1% default is the facet error of a wheel of about 22 sides (1 - cos(180/n degrees)), not a published limit.
- magnitude: minor

### Findings to 2026-12-01
- archived 2026-12-05: [ai-docs/archive/research-findings-all-skills-to-2026-12-01.md](../../ai-docs/archive/research-findings-all-skills-to-2026-12-01.md)
