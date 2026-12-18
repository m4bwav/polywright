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
- Add-on parts (R-20261207-1): the route's image, mesh and fit steps have not been run here end to end, and `pw.py critique` has no interior-line term for the piece gate.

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

### R-20261218-1 · 2026-12-18 · Refresh check: quiet
- summary: No new TRELLIS.2, Pixal3D or Hunyuan3D open-weight release found since 2026-12-01 (TRELLIS.2 training code still unreleased). blendmcp 1.4.x wraps Hunyuan3D generation from inside Blender (point only if asked). Testing: no new generator benchmark beyond those logged. Tooling: nothing to adopt.
- track: subject, tooling
- sources: https://microsoft.github.io/TRELLIS.2 ; https://pypi.org/project/blendmcp/
- magnitude: 0.05
- applied: none

### R-20261207-1 · 2026-12-07 · Practice: add-on parts for an existing model, one mesh per piece (r/ClaudeGameDev post 1yein18)
- A solo developer's field report (post, 37 s clip and 42 comments read): armour for bought modular bases is drawn onto a capture of the real base, split into pieces on plain grey with the original pixels pasted back, each piece picture scored on silhouette, edge and colour before a paid multi-image mesh job per piece, then fitted headless in Blender and reviewed on a sheet of look, bare base, front and rear. Claims, unverified: one-shot generations come out fused; about 80% of headless fits need no redo; the last of the fit is manual; animation comes from a clip library and stays rough. No code or numbers beyond that. Source: https://www.reddit.com/r/ClaudeGameDev/comments/1yein18/my_claude_concept_to_3d_pipeline/
- Measured here (synthetic 512 px piece pictures, `pw.py critique --renders --align width`): a faithful redraw scores 0.030 with 0 of 16 regions over `--pass`; outline, proportion and (at `--color-weight 1`) colour drift fail with 10 to 14 regions over; marks moved inside the same outline pass at 0.021. The existing command covers two of the report's three scores.
- magnitude: minor

### Findings to 2026-12-01
- archived 2026-12-05: [ai-docs/archive/research-findings-all-skills-to-2026-12-01.md](../../ai-docs/archive/research-findings-all-skills-to-2026-12-01.md)
