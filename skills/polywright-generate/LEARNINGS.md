# Learnings: polywright-generate

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md. Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first. Trigger and Hypothesis are required.

## Active

### L-005 · 2026-12-22 · Read a job's status and its place in the queue, not only its outputs
- Trigger: `pw.py gen` polled ComfyUI's `/history` with a plain request in a loop. One poll that a loading server did not answer ended a run of up to an hour, while the job went on, and time behind another program's job used up `--timeout`. Sibling plugins had the same loop with other gaps.
- Hypothesis: such a loop looks finished after the first good run, and every copy learns the busy cases separately
- Rule: queue, wait, upload and download only through `../polywright/scripts/comfy_queue.py`. Its copies in the sibling plugins are kept equal, and so is its test file
- Evidence: tests/test_comfy_queue.py; tried on a real server behind another render: 97 seconds in the queue with a 60 second limit, and the file came back
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-22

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

