# Changelog: polywright

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `C-YYYYMMDD-n · date · summary`, then `because:`, `files:` and what changed.

### C-20261222-1 · 2026-12-22 · `gen` waits for a busy ComfyUI (1.2.3)
- because: L-005 in [polywright-generate](../polywright-generate/LEARNINGS.md)
- files: scripts/pw.py (`comfy_run`, `comfy_upload`, `comfy_fetch`), scripts/comfy_queue.py (new), tests/test_pw.py, tests/test_comfy_queue.py (new). No skill text changed.

### C-20261205-1 · 2026-12-05 · size budget
- because: user request (installed folder red)
- files: SKILL.md, references/pictures-from-models.md (new), MAINTENANCE.md.
### C-20261205-1 · 2026-12-05 · pw.py specs (Visualize harvest, MIT)
- because: harvest viz-verified-spec; `check --real-size-m` tests only the longest side at 10 %
- files: SKILL.md (Step 4 item 0), references/cli.md, scripts/pw.py.

### C-20261204-1 · 2026-12-04 · pw.py contacts and compare
- because: user request (forma harvest)
- files: SKILL.md, references/cli.md (long rows condensed for the size budget), scripts/pw.py.

### C-20261203-1 · 2026-12-03 · exposure gate (escapement harvest, MIT)
- because: harvest escapement
- files: scripts/pw.py, references/cli.md

### C-20261201-2, C-20261201-1, C-20261128-1
- archived 2026-12-03: [ai-docs/archive/polywright-changelog-2026-11-28-to-2026-12-01.md](../../ai-docs/archive/polywright-changelog-2026-11-28-to-2026-12-01.md)

### C-20261121-1 · 2026-11-21 · routes.md: vinish.dev and more free model libraries
- archived 2026-12-01: [ai-docs/archive/companions-2026-11-02-to-21.md](../../ai-docs/archive/companions-2026-11-02-to-21.md)
