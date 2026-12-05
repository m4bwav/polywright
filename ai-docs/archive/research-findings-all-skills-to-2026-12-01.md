# Research findings archived 2026-12-05, all skills

Moved out of each skill's RESEARCH.md on 2026-12-05 to keep the installed size under the 800 KB limit. Current understanding stays in each RESEARCH.md.

## polywright-blender

### R-20261117-3, -2, -1, R-20261115-1
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

## polywright-capture

### R-20261201-1 · 2026-12-01 · Accelerated Gaussian rasterizer (hsl-dgr-accel)
- Precomputed sort plus a CUDA graph speed colour-only refits on fixed geometry 2-4x (README claim); Inria non-commercial licence, so check gsplat/Brush for equivalents before use. Source: https://github.com/humansensinglab/diff-gaussian-rasterization-accelerated. magnitude 0.

### R-20261117-1 · 2026-11-17 · Blender 5.3 released
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

## polywright-finish

### R-20261201-1 · 2026-12-01 · Tooling: learned remeshers and a scriptable Instant Meshes (harvest of github.com/IgorAherne)
- TriFlow (ECCV 2026, arXiv 2606.20131; fork IgorAherne/triflow): artist-like triangle topology from a mesh's SDF at a set face count and quad ratio. Licence ADPNCL 1.0, non-commercial: personal work only, never assets that may be sold. The fork fits a 12 GB card by freeing the CUDA cache between phases. Candidate when QuadriFlow refuses an AI mesh. Untested.
- LATO.2 (arXiv 2607.10623, MIT code; weights 0x4c48/LATO.2, licence unchecked): mesh in, triangle mesh out at a set vertex count (vertex flow then topology flow). Triangles only, so no use for meshes that deform. Untested; first test via the HF Space on one TRELLIS.2 prop against pw.py light at the same budget.
- instant-meshes-brush (IgorAherne/instant-meshes-py, BSD-3, pip, v0.1.0): Instant Meshes as a numpy-only wheel with a headless Python API, guide strokes (Session.add_stroke), xatlas UVs in the OBJ, glTF/FBX input. Untested; candidate headless quad route next to QuadriFlow.

Entries before 2026-11-15: [archive](../research/archive-polywright-finish-research.md).

### R-20261128-1 · 2026-11-28 · Tooling: bake lessons from blender-game-skills (MIT, majidmanzarpour)
- Bake HIGH to LOW per part matched by name prefix, so rays do not land on neighbours (teeth, garments); keep transparent shells (corneas, visors, glass) out of the bake, they catch rays; Cycles has no metallic bake type: route metallic through an emission shader and bake emit.
- magnitude: minor

### R-20261115-1 · 2026-11-15 · Quiet check
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

## polywright-generate

### R-20261201-3 · 2026-12-01 · Practice: stage-batched generation (Spellcast3D, github.com/IgorAherne/Spellcast3d, AGPL-3.0, ideas only)
- Spellcast3D runs image (Qwen-Image) -> 3D (Pixal3D fork) -> optional 8-view albedo repaint that removes baked lighting -> learned retopo (TriFlow, LATO.2, Instant Meshes) -> projection bake, on 8 GB VRAM. It batches many assets stage by stage so each network loads once per stage (its example: 12 loads down to 3; no timings given).
- Our TRELLIS.2 cold-vs-warm gap (377 s vs 73-190 s) says a `pw.py gen --batch DIR` with one model load is worth a timed test. Not reproduced (about 92 GB of weights).

### R-20261201-2 · 2026-12-01 · Tooling: Rodin Gen-2.5 API and Hunyuan 3D 3.6 (docs.hyper3d.ai changelog Nov 2026; Tencent Hy3D 3.6 via aiwiki.ai, third party)
- Rodin: Generate Low Poly API; geometry_instruct_mode default changed faithful to creative. Hunyuan 3D 3.6 hosted (TokenHub hy-3d-3.6); open weights still stop at 2.1. TRELLIS.2, Pixal3D, Meshy: nothing new. Testing: nothing new.
- magnitude: 0.3 · applied: C-20261201-2

### R-20261201-1 · 2026-12-01 · Tooling: Tripo API v3 (ComfyUI-Tripo CHANGELOG 2.0.x, tripo-python-sdk docs, Tripo-Studio-MCP credit and recovery notes, MIT)
- Model ids, rig version by body type (v1.0 default is biped only), Studio credit estimates and idempotent paid submits; generators.md Tripo row.
- magnitude: minor

### R-20261128-1 · 2026-11-28 · Practice: paid request recovery
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

### R-20261115-1 · 2026-11-15 · Quiet check
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

## polywright-print

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

## polywright-references

### R-20261128-1 · 2026-11-28 · Subject: view-dependent prompting and Perp-Neg (threestudio)
- summary: view words and Perp-Neg need CFG>1 and embedding access; our CFG-1 stills models and image-to-3D gain nothing. Revisit if a CFG>1 base model becomes the route. Notes: technique-harvest ts-view-prompt.
- magnitude: 0 · applied: note only

### R-20261115-1 · 2026-11-15 · Quiet check
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

## polywright

### R-20261201-2 · 2026-12-01 · OmniFabric UV edge healing (tried in uvpad, withdrawn)
<!-- harvestwright: hsl-omnifabric https://github.com/humansensinglab/OmniFabric tier A 2026-12-01 -->
- Idea (Apache-2.0, dilate_uv_panels.py): heal texels within a few px of a UV island edge (nearest safe-interior colour, or un-composite against white) before gutter dilation. Shipped as `uvpad --heal` in 0.6.29/0.6.30, mip-3 border error: builder held-out 67.00 to 4.40; checker A (non-aligned islands) 59.25 to 52.51; checker B (aligned islands, grey background) 27.14 to 53.61, worse; false positives on clean high-frequency edges (1248 texels healed, edge_ring_delta 64.73). Withdrawn in 0.6.32: it only wins when the synthetic wash matches its own assumptions. magnitude 1.

### R-20261201-1, R-20261128-1
- archived 2026-12-03: [ai-docs/archive/research-findings-2026-11-28-to-12-01.md](research-findings-2026-11-28-to-12-01.md)

### R-20261121-1 · 2026-11-21 · Sources: vinish.dev (CC BY 4.0, credit) and free libraries
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

### R-20261120-1 · 2026-11-20 · FilmFlow camera plans (applied: pw.py camplan)
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

### R-20261117-1 · 2026-11-17 · Testing: VibePrevisBench and an asset aggregator
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](research-findings-2026-11-15-to-17.md)
