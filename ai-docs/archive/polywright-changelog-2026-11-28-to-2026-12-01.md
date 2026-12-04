# polywright changelog, 2026-11-28 to 2026-12-01

Moved out of [skills/polywright/CHANGELOG.md](../../skills/polywright/CHANGELOG.md) on 2026-12-03 to keep the installed size under the 800 KB limit.

### C-20261201-2 · 2026-12-01 · render --views auto:N (CoVeR harvest)
- because: harvest hsl-cover; fixed views miss hidden surface
- files: scripts/pw.py, scripts/pw_bpy.py, references/cli.md

### C-20261201-1 · 2026-12-01 · Tripo harvest: normalize, check --rig, Tripo API v3 facts
- because: user request (harvest), generated characters arrived without a size, pivot or clip check
- files: references/cli.md, scripts/pw.py (normalize, check --rig, shorter usage docstring); older LEARNINGS/RESEARCH/CHANGELOG/TESTS text to ai-docs/archive. Triggers unchanged, evals not re-run.

### C-20261128-1 · 2026-11-28 · critique --align world, manifest --verify
- because: user request (harvest of blender-game-skills, MIT, Majid Manzarpour); bbox critique ranked a 10% short box above the exact one
- files: SKILL.md (critique and Record lines; overlaps line shortened), references/cli.md, scripts/pw.py, pw_bpy.py. Triggers unchanged, evals not re-run.

