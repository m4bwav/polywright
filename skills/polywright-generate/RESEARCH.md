# Research: polywright-generate

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Imagined 3D models: open and hosted image-to-3D and text-to-3D generators, code and procedural modelling, AI texturing, licences. Tier `fast`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- Best open local route: TRELLIS.2 (MIT) and Pixal3D (MIT) through ComfyUI's native nodes since 2026-08-22; their weights are separate downloads (seven files in the template).
- Hunyuan3D-2 single and multi-view shape runs on a 16 GB card (100 s at 30 steps, tested 2026-10-11); its licence excludes the EU, UK and South Korea; 2.5 and 3.x are hosted only.
- Raw generator output is dense, lumpy, soft-edged, often non-manifold and without UVs: never game- or print-ready as is.
- Code (bpy, build123d, CadQuery, OpenSCAD) beats diffusion for anything with dimensions; benchmarks show traceback feedback fixes crashes, not shape.

## Open questions

- TRELLIS.2 and Pixal3D at the template's other resolutions on 16 GB (only the template defaults were run)
- Tripo per-task API prices
- CSM, Sloyd, Spline, 3D AI Studio and Luma Genie were not researched.

## Search plan

Subject:

- github.com/microsoft/TRELLIS.2, TencentARC/Pixal3D, Tencent-Hunyuan releases and licences
- 3D Arena and other generator rankings

Tooling:

- ComfyUI release notes and templates (3d_*)
- Meshy, Tripo, Rodin API docs and pricing

Practice:

- HN Algolia `image to 3d`, r/aigamedev and r/comfyui RSS

Testing:

- Hi3DEval, GPTEval3D and new benchmarks on arXiv

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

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
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)

### R-20261115-1 · 2026-11-15 · Quiet check
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)
