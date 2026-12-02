# Changelog: polywright

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `C-YYYYMMDD-n · date · summary`, then `because:`, `files:` and what changed.

### C-20261201-2 · 2026-12-01 · render --views auto:N (CoVeR harvest)
- because: harvest hsl-cover; fixed views miss hidden surface
- files: scripts/pw.py, scripts/pw_bpy.py, references/cli.md

### C-20261201-1 · 2026-12-01 · Tripo harvest: normalize, check --rig, Tripo API v3 facts
- because: user request (harvest), generated characters arrived without a size, pivot or clip check
- files: references/cli.md, scripts/pw.py (normalize, check --rig, shorter usage docstring); older LEARNINGS/RESEARCH/CHANGELOG/TESTS text to ai-docs/archive. Triggers unchanged, evals not re-run.

### C-20261128-1 · 2026-11-28 · critique --align world, manifest --verify
- because: user request (harvest of blender-game-skills, MIT, Majid Manzarpour); bbox critique ranked a 10% short box above the exact one
- files: SKILL.md (critique and Record lines; overlaps line shortened), references/cli.md, scripts/pw.py, pw_bpy.py. Triggers unchanged, evals not re-run.

### C-20261121-1 · 2026-11-21 · routes.md: vinish.dev and more free model libraries
- archived 2026-12-01: [ai-docs/archive/companions-2026-11-02-to-21.md](../../ai-docs/archive/companions-2026-11-02-to-21.md)
