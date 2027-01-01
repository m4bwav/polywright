# Changelog: polywright-capture

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.

### C-20270101-1 · 2027-01-01 · turntable refuses models that rest on too few matches

because: L-008.
files: scripts/scanprep.py (SETTLED, FREE, OPEN), references/photogrammetry.md (From a video), LEARNINGS.md, tests/test_scanprep.py (repository root). A picture needs 30 matches, 80 before free cameras replace the steady turn; steady and free cameras may lie 2 degrees apart. The reference now says what `ok: true` is worth and to compare the focal length with the lens. Triggers unchanged, evals not rerun.

### C-20261231-1 · 2026-12-31 · from a video: sharp frames, and a turntable's cameras

because: an article on small-object scans (barradeau.com, 2026-07-15; method only, written fresh); this skill said to mask a turntable's background and had no way to pick frames or to help a mapper that fails. L-006, L-007.
files: scripts/scanprep.py (new), references/photogrammetry.md (Capture, From a video), SKILL.md (Objects from photos), LEARNINGS.md, tests/test_scanprep.py (repository root). The advice to mask the background is replaced by COLMAP's own filter for matches that stand still, which did the same work in the test scenes. The article's search over camera circles was built first and dropped: it returned mirrored models. Bundle adjustment held to one steady turn replaced it. Triggers unchanged, evals not re-run.

### C-20261129-1 · 2026-11-29 · untagged building heights from type and footprint

because: harvestwright louis-e-arnis (measured MAE drop on three cities).
files: SKILL.md (Outputs, scene.glb line). Says that untagged buildings are guessed from type and footprint area, as pw.py 0.6.24 now does.

Older entries: ai-docs/archive/ in the repository (not installed).
