# Changelog: polywright-generate

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.

### C-20261217-1 · 2026-12-17 · DINOv3 licence on the TRELLIS.2/Pixal3D template; 2026-12 rerun (1.2.2)
- because: L-004; harvest of Comfy-Org/Pixal3D
- files: references/generators.md (rerun table, new section Licences of the files a template loads), SKILL.md Licences line, LEARNINGS.md L-004.

### C-20261213-2 · 2026-12-13 · Mechanical limbs: housing and rod split, origins at joints (1.2.0)
- because: user request (technique harvest patch-wandering-house)
- files: references/code-modeling.md, new section Mechanical limbs that move.

### C-20261213-1 · 2026-12-13 · Vehicles with doors: the model is only the skin, door openings sized from shared constants (1.1.1)
- because: user request (lessons from the moving trains in gm_penn_modern 0.7.0)
- files: references/code-modeling.md, new section Vehicles with doors.

Older entries: ai-docs/archive/ in the repository (not installed).

### C-20261207-1 · 2026-12-07 · Add-on parts for a model that exists
- because: R-20261207-1
- files: SKILL.md Step 1 table (one row); new references/add-on-parts.md. One mesh per piece from a picture of the real base, with `pw.py critique --renders` as the gate on each piece picture before a mesh job.

### C-20261204-1 · 2026-12-04 · forma CLI route, solid-modelling habits
- because: user request (forma harvest)
- files: SKILL.md route table and Step 3.

### C-20261201-3 · 2026-12-01 · VAST GPU tests: TripoSplat, SkinTokens, DetailGen3D
- because: user request (owed GPU tests, RTX 5060 Ti 16 GB)
- files: references/generators.md rows. Measured VRAM, time and results replace 'untested'.

### C-20261201-2 · 2026-12-01 · Rodin default mode, Hunyuan 3.6
- because: R-20261201-2
- files: references/generators.md Rodin and Hunyuan rows.
