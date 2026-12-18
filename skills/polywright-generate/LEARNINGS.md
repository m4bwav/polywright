# Learnings: polywright-generate

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md. Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first. Trigger and Hypothesis are required.

## Active

### L-004 · 2026-12-17 · An MIT model card does not cover the encoder the workflow loads
- Trigger: harvest of Comfy-Org/Pixal3D: the card says MIT, but its `dino_v3_L_naf_fp32` file is Meta DINOv3 and the TRELLIS.2 branch of the same template loads it too
- Hypothesis: repackaged ComfyUI bundles merge third-party encoders whose licence differs from the headline one
- Rule: read the licence of every file a template loads (CLIP vision, VAEs, background removal), not only the generator's card; record it in Licences
- Evidence: references/generators.md, Licences of the files a template loads; harvest notes technique-harvest comfy-org-pixal3d; bench 2026-12-17 (Pixal3D 148-459 s vs TRELLIS.2 287-744 s)
- Scope: skill

### L-003 · 2026-10-16 · TRELLIS.2 shapes small figures well but smears their painted markings and shifts their colour
- archived 2026-12-01: [ai-docs/archive/learnings-2026-10-all-skills.md](../../ai-docs/archive/learnings-2026-10-all-skills.md)

### L-002 · 2026-10-11 · Run templates as saved; Pixal3D output leans with the camera
- archived 2026-12-01: [ai-docs/archive/learnings-2026-10-all-skills.md](../../ai-docs/archive/learnings-2026-10-all-skills.md)

### L-001 · 2026-10-11 · ComfyUI has the TRELLIS.2 nodes but not their weights
- archived 2026-12-01: [ai-docs/archive/learnings-2026-10-all-skills.md](../../ai-docs/archive/learnings-2026-10-all-skills.md)

