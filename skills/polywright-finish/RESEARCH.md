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

### R-20261201-1 · 2026-12-01 · Tooling: learned remeshers and a scriptable Instant Meshes (harvest of github.com/IgorAherne)
- TriFlow (ECCV 2026, arXiv 2606.20131; fork IgorAherne/triflow): artist-like triangle topology from a mesh's SDF at a set face count and quad ratio. Licence ADPNCL 1.0, non-commercial: personal work only, never assets that may be sold. The fork fits a 12 GB card by freeing the CUDA cache between phases. Candidate when QuadriFlow refuses an AI mesh. Untested.
- LATO.2 (arXiv 2607.10623, MIT code; weights 0x4c48/LATO.2, licence unchecked): mesh in, triangle mesh out at a set vertex count (vertex flow then topology flow). Triangles only, so no use for meshes that deform. Untested; first test via the HF Space on one TRELLIS.2 prop against pw.py light at the same budget.
- instant-meshes-brush (IgorAherne/instant-meshes-py, BSD-3, pip, v0.1.0): Instant Meshes as a numpy-only wheel with a headless Python API, guide strokes (Session.add_stroke), xatlas UVs in the OBJ, glTF/FBX input. Untested; candidate headless quad route next to QuadriFlow.

Entries before 2026-11-15: [archive](../../ai-docs/research/archive-polywright-finish-research.md).

### R-20261128-1 · 2026-11-28 · Tooling: bake lessons from blender-game-skills (MIT, majidmanzarpour)
- Bake HIGH to LOW per part matched by name prefix, so rays do not land on neighbours (teeth, garments); keep transparent shells (corneas, visors, glass) out of the bake, they catch rays; Cycles has no metallic bake type: route metallic through an emission shader and bake emit.
- magnitude: minor

### R-20261115-1 · 2026-11-15 · Quiet check
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)
