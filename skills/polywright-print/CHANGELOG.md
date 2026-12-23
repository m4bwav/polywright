# Changelog: polywright-print

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.

Entries 2026-10-11 to 2026-11-09: [ai-docs/archive/polywright-print-changelog-2026-10-11-to-2026-11-09.md](../../ai-docs/archive/polywright-print-changelog-2026-10-11-to-2026-11-09.md).

Older entries: ai-docs/archive/ in the repository (not installed).

### C-20261223-1 · 2026-12-23 · printable keeps the height asked for (1.3.1)
- because: measured on a 10 x 10 x 28 mm post: `--size-mm 28 --size-axis height` gave 27.4 mm, with `--base-cut-mm 2` 26.0 mm; both give 28.0 now
- files: polywright scripts/pw_bpy.py (`act_printable`), scripts/pw.py (help of `--size-mm` and `--base-cut-mm`), SKILL.md Step 2, tests/test_pw.py
- The base cut is added before scaling when the size asked for is the height, or the longest side stands upright. Width and depth grow with it (10.0 to 10.2 mm on the post).

### C-20261204-1 · 2026-12-04 · contacts in the check step
- because: user request (forma harvest)
- files: SKILL.md Step 4.
