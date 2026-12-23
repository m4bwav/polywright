# Research: polywright-generate

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Imagined 3D models: open and hosted image-to-3D and text-to-3D generators, code and procedural modelling, AI texturing, licences. Tier `fast`. Last refresh 2026-12-22; next due per `evergreen.json`.

## Current understanding

- Best open local route: TRELLIS.2 (MIT) and Pixal3D (MIT) through ComfyUI's native nodes since 2026-08-22; their weights are separate downloads (seven files in the template).
- Hunyuan3D-2 single and multi-view shape runs on a 16 GB card (100 s at 30 steps, tested 2026-10-11); its licence excludes the EU, UK and South Korea; 2.5 and 3.x are hosted only.
- Raw generator output is dense, lumpy, soft-edged, often non-manifold and without UVs: never game- or print-ready as is.
- A refine step exists since December 2026: Direct3D-V3 (MIT, core nodes) puts finer surface on a mesh you have, after a picture. Not run here yet.
- Hosted: Meshy and Tripo publish a price per job; Meshy, Tripo and Rodin each brought a new top model between October and December 2026.
- Code (bpy, build123d, CadQuery, OpenSCAD) beats diffusion for anything with dimensions; benchmarks show traceback feedback fixes crashes, not shape.

## Open questions

- TRELLIS.2 and Pixal3D at the template's other resolutions on 16 GB (only the template defaults were run)
- Direct3D-V3 on a 16 GB card: time, memory, how much a clay picture gains over the photo, and whether TRELLIS.2 needs it at all
- BiRefNet lite against U2-Net as the cut-out before a mesh job (both named in `pw.py gen` for their licence, not compared)
- `pw.py gen --turbo` sends 8 steps at cfg 5 without a guidance node; ComfyUI's documentation and its turbo template use other values: compare on one picture
- CSM, Sloyd, Spline, 3D AI Studio and Luma Genie were not researched.
- Add-on parts (R-20261207-1): the route's image, mesh and fit steps have not been run here end to end, and `pw.py critique` has no interior-line term for the piece gate.

## Search plan

Lists first (a search only finds names it is given, L-006):

- Hugging Face, task image-to-3d, by likes, trending and newest; Comfy-Org's newest repositories
- ComfyUI release notes, and the `3d_*` files of Comfy-Org/workflow_templates
- changelogs: docs.meshy.ai/en/api/changelog, developers.tripo3d.ai/en/docs/changelog.md and /en/pricing, docs.hyper3d.ai/en/get-started/changelog.md
- GitHub releases: build123d, CadQuery, OpenSCAD, manifold, StableGen, rembg; npm forma-3d

Subject:

- github.com/microsoft/TRELLIS.2, TencentARC/Pixal3D, Tencent-Hunyuan releases and licences
- 3D Arena and other generator rankings

Tooling:

- every documented command of `pw.py gen` against the stand-in server of `tests/test_comfy_queue.py`, with the newest templates

Practice:

- HN Algolia `image to 3d`, r/aigamedev and r/comfyui RSS

Testing:

- Hi3DEval, GPTEval3D and new benchmarks on arXiv

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

### R-20261222-1 · 2026-12-22 · Direct3D-V3: an open model that refines a mesh you have
- summary: takes a coarse mesh and its front picture, returns the same shape with finer surface and no texture. MIT, SIGGRAPH Asia 2026; weights 2026-11-19, all three stages retrained as 1.1 on 2026-12-11. ComfyUI core has it since 0.48.0; 1.1 and views from above and below need 0.49.0. By its card a clay or normal-map picture gives more detail than a photo. Two user reports: plain backs, and worse than Pixal3D on complex objects. Not run here. The keyword search of 2026-12-18 had missed it (L-006).
- track: subject
- sources: https://huggingface.co/wushuang98/Direct3D-V3-1.1 ; https://huggingface.co/Comfy-Org/Direct3D-V3 ; https://arxiv.org/abs/2611.26511 ; https://github.com/Comfy-Org/ComfyUI/pull/18144 ; https://github.com/DreamTechAI/Direct3D-V3/issues/6 and /7
- magnitude: 0.5
- applied: C-20261222-1

### R-20261222-2 · 2026-12-22 · What `pw.py gen` really sent for ComfyUI's own templates
- summary: run against the stand-in server with a real host's node definitions. The editor stores the name of a value beside the value in 1,700 nodes of the 751 templates of package 0.1.157: of those 5,062 values the converter lost or misplaced 593 (now 21: there the two copies in the file disagree, and the editor reads the list as well); the Pixal3D multi-view template went out without its four crops. Also: a template with subgraphs was reported as a server that is down, missing nodes were dropped unseen, `--seed` missed `noise_seed`, the record lacked what `--set` was given, a file of another kind was saved under the mesh's name with exit 0, and the temporary folder stayed behind.
- track: practice
- sources: https://github.com/Comfy-Org/ComfyUI_frontend at 1.63.0 (LGraphNode.ts, dynamicWidgets.ts, useBoundingBoxWidget.ts, executionUtil.ts) ; tests/test_pw.py
- magnitude: 0.5
- applied: C-20261222-3

### R-20261222-3 · 2026-12-22 · The background was cut out with a non-commercial model
- summary: rembg loads Bria RMBG-2.0 by default since 2.0.80 (2026-08-17): CC BY-NC 4.0, commercial use by paid agreement. `pw.py gen` named no model, so a current rembg used it. BiRefNet lite is MIT, U2-Net Apache-2.0; their results were not compared.
- track: tooling
- sources: https://github.com/danielgatis/rembg/pull/845 ; https://huggingface.co/briaai/RMBG-2.0 ; https://huggingface.co/ZhengPeng7/BiRefNet_lite ; https://github.com/xuebinqin/U-2-Net
- magnitude: 0.4
- applied: C-20261222-3

### R-20261222-4 · 2026-12-22 · Hosted: Meshy 7.5, Tripo H3.5 with prices, Rodin's `faithful` mode
- summary: Meshy 7.5 is the default since 2026-12-04 at 7.1's price; API v1 stops 2027-03-15. Tripo recommends H3.5 and lists prices in USD (the table's credits were Studio estimates); outputs live 7 days since 2026-12-01. Rodin added `Gen-2.5-Max` and calls `faithful`, which the table told people to pass, experimental and not for production.
- track: tooling
- sources: https://docs.meshy.ai/en/api/changelog ; https://developers.tripo3d.ai/en/pricing ; https://developers.tripo3d.ai/en/docs/changelog.md ; https://docs.hyper3d.ai/en/get-started/changelog.md
- magnitude: 0.35
- applied: C-20261222-2

### R-20261222-5 · 2026-12-22 · Other models and tools; two rows were wrong
- summary: Wrong: Idol runs on TripoSplat's core nodes, and the FLUX.2 VAE it loads is Apache-2.0 (only the gated repository it is fetched from is non-commercial); Hunyuan3D 2.1's shape model is native. New but limited: UltraTex (textures a UV-mapped mesh, core nodes since 0.46.0, FLUX non-commercial weights), FLiTo (Apple, research), Grog3D and ActionMeshV2 (Meta, non-commercial), Hi3D 1.0 (own licence, 96 GB measured), UltraShape (Apache-2.0 refiner on Hunyuan3D 2.1, 2025-12), HairDeck (Apache-2.0, a picture to hair cards, Linux). TRELLIS.2, Pixal3D and Hunyuan3D: no new open weights. Tools: build123d 0.15.0 (breaking, the last before 1.0), OpenSCAD 2026.11 RC1, manifold3d 4.0.0 (raises where 3 gave an empty solid; `pw.py` reads both), forma-3d 0.4.6, StableGen 0.5.0, comfy-cli 1.33.
- track: subject, tooling
- sources: https://huggingface.co/Comfy-Org/Idol ; https://bfl.ai/blog/flux-2 ; https://huggingface.co/Comfy-Org/UltraTex ; https://github.com/build123d/build123d/releases/tag/v0.15.0 ; https://github.com/openscad/openscad/releases ; https://github.com/elalish/manifold/releases ; https://github.com/sakalond/StableGen/releases/tag/v0.5.0 ; https://github.com/Comfy-Org/comfy-cli
- magnitude: 0.3
- applied: C-20261222-2

### R-20261222-6 · 2026-12-22 · Testing and practice: quiet
- summary: arXiv since 2026-11-25: Code-Any-Shape (2612.11712, picture to an editable program, with a benchmark) and BLIP-3D (2612.04855) noted; no leaderboard with the current models. Hacker News: nothing. Reddit was not read (404, then 429).
- track: testing, practice
- sources: https://arxiv.org/abs/2612.11712 ; https://arxiv.org/abs/2612.04855
- magnitude: 0.05
- applied: none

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
