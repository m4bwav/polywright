# Learnings: polywright-generate

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md. Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first. Trigger and Hypothesis are required.

## Active

### L-007 · 2026-12-22 · Name the model when a library has a default one
- Trigger: `pw.py gen` called rembg without a model name. An update of rembg changed what that loads from an Apache-2.0 model to a non-commercial one, and nothing in the output said so
- Hypothesis: a library's default model is a version nobody wrote down, and its licence can change with it
- Rule: pass the model by name, chosen by licence, and write it into the run's record; re-check the names at a refresh
- Evidence: R-20261222-3; `test_the_cut_out_names_its_model_and_leaves_no_files` in tests/test_pw.py
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-22

### L-006 · 2026-12-22 · Look for new models in lists and changelogs, then search by name
- Trigger: the check of 2026-12-18 searched by keyword and called the month quiet. Model lists, ComfyUI's release notes and the vendors' changelogs then showed an open refiner, new defaults at three hosted services and two wrong rows
- Hypothesis: a search finds what it is asked for, and nobody can ask for a name they do not know
- Rule: start with the lists of the search plan in RESEARCH.md; search only for the names they give
- Evidence: R-20261222-1, R-20261222-4, R-20261222-5
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-22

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
- Evidence: references/generators.md, Licences of the files a template loads; the Comfy-Org/Pixal3D model card; bench 2026-12-17 (Pixal3D 148-459 s vs TRELLIS.2 287-744 s)
- Scope: skill

- L-003 · 2026-10-16 · TRELLIS.2 shapes small figures well but smears their painted markings and shifts their colour: [archived 2026-12-01](../../ai-docs/archive/learnings-2026-10-all-skills.md)
- L-002 · 2026-10-11 · Run templates as saved; Pixal3D output leans with the camera: [archived 2026-12-01](../../ai-docs/archive/learnings-2026-10-all-skills.md)
- L-001 · 2026-10-11 · ComfyUI has the TRELLIS.2 nodes but not their weights: [archived 2026-12-01](../../ai-docs/archive/learnings-2026-10-all-skills.md)
