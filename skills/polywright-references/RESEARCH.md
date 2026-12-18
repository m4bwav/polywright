# Research: polywright-references

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Reference images, multi-view sets, turnarounds, textures and blockouts that 3D models are built from. Tier `fast`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- The input image decides most of an image-to-3D result: one object, centred, plain background, flat light, little perspective, 1024 px; characters in A-pose.
- Multi-angle adapters for image-edit models (Qwen Image Edit Multiple Angles LoRA 2509, 2511, and a Qwen-Image 2.1 v2 adapter of 2026-10-07) keep identity across views better than prompting each view; colour drifts and needs matching.
- Repainting grey renders of a blockout keeps views consistent because only the camera moves.
- A Z-Image Turbo reference prompt produced a usable fountain reference on 2026-10-11 despite a soft cast shadow; background removal (rembg) handled it.

## Open questions

- Which multi-angle adapter gives the most consistent back views for props (not characters)?
- Is there an open delighting model good enough to recommend?

## Search plan

Subject:

- comfyui-wiki.com news for multi-angle and multi-view LoRAs
- Scenario and other turnaround guides

Tooling:

- `path:SKILL.md turnaround` and `path:SKILL.md "reference sheet"` on GitHub
- ComfyUI templates for multi-view generation

Practice:

- r/StableDiffusion and r/comfyui RSS: `turnaround`, `multi view consistent`

Testing:

- image-to-3D quality versus input quality comparisons (vendor tests, arXiv)

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

### R-20261218-1 · 2026-12-18 · Refresh check: quiet
- summary: No new multi-angle adapter since the last pass; Qwen-Image-Edit-2511 Multiple Angles LoRA (fal, 96 camera positions, trained on 3,000+ splat renders) and dx8152's 2509 LoRA (about 152k downloads a month) remain the references. Tooling: nothing new. Testing: nothing new.
- track: subject, tooling
- sources: https://huggingface.co/fal/Qwen-Image-Edit-2511-Multiple-Angles-LoRA ; https://huggingface.co/dx8152/qwen-edit-2509-multiple-angles
- magnitude: 0.05
- applied: none

### R-20261217-1 · 2026-12-17 · Comfy Tatami: PBR maps from a texture photo (measured)
<!-- harvestwright: comfy-org-comfy-tatami https://huggingface.co/Comfy-Org/Comfy-Tatami tier A 2026-12-17 -->
- Source: https://huggingface.co/Comfy-Org/Comfy-Tatami (Apache-2.0, Comfy Org): five LoRAs on Qwen-Image-Edit-2509, fine-tuned from Marigold v2, each using the conditioning and VAE of its base task (albedo, normals, depth log-stage2).
- Measured by a harvest on shaded renders of CC0 materials with known maps (four ambientCG tuning materials, one held-out Poly Haven rock). Held-out: normal error 19.9 deg vs 24.0 for `pw.py texture`, height r 0.46 vs 0.24, AO r 0.61 (pw makes none), roughness r -0.59 vs 0.89. One tuning material (pitted ground) came out with height inverted (r -0.80).
- Changed: SKILL.md step 4.

### Findings to 2026-12-01
- archived 2026-12-05: [ai-docs/archive/research-findings-all-skills-to-2026-12-01.md](../../ai-docs/archive/research-findings-all-skills-to-2026-12-01.md)
