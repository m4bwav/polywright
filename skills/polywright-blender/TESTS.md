# Tests: polywright-blender

Test runs for [SKILL.md](SKILL.md). Cases live in `evals/evals.json`. A failure that taught something is a lesson in [LEARNINGS.md](LEARNINGS.md); a fix it caused is logged in [CHANGELOG.md](CHANGELOG.md) with `because: T-...`; research it triggered is in [RESEARCH.md](RESEARCH.md); counts and the failing list are in `evergreen.json` under `tests`. Rules: MAINTENANCE.md (testing section) and the evergreen plugin's `protocol/TESTING.md`.

A test passes on evidence (a tool call in the trace, a file, a marker, a log line), never on the transcript's claim that something was done.

Entry shape: `### T-YYYYMMDD-n · date · harness · env · passed/total`, then one line per failing case (`id · kind · class · what the evidence showed`), then `led to:` (L-, C-, R- ids or none). Newest first. Budget 150 lines.

## Runs

### T-20261114-1 · 2026-11-14 · tests/test_recipes.py · Windows 11, Blender 5.2.1 · 26/26
- New: curve-array, edge-wear-mask (bpy-recipes-motion.md); boolean-fallback now recalcs cutter normals. edge-wear-mask found 0 edge texels smooth-shaded, 1425 of 16384 flat-shaded.

### T-20261102-1 · 2026-11-02 · tests/test_recipes.py · Windows 11, Blender 5.2.1 · 24/24
- New: parent-keep-transform, procedural-motion, drivers (bpy-recipes-motion.md), armature-bind (bpy-recipes-physics.md). armature-bind failed first on a world-versus-mesh-local z assertion, fixed.

Older runs: [ai-docs/archive/tests-runs-before-2026-11-01.md](../../ai-docs/archive/tests-runs-before-2026-11-01.md) (not installed).
