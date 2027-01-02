# Changelog: polywright-finish

Changes to [SKILL.md](SKILL.md) and companions, newest first, citing [RESEARCH.md](RESEARCH.md) `R-`, [LEARNINGS.md](LEARNINGS.md) `L-`, [TESTS.md](TESTS.md) `T-`. State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry: `### C-YYYYMMDD-n · date · summary`, `because:`, `files:`, one sentence.

### C-20270102-1 · 2027-01-02 · FBX for Unity: what was measured, and four faults a check finds first
- because: R-20270102-1
- files: references/unity.md (Apply Transform, Bake Animation, a model whose only top object moves). Triggers unchanged, evals not re-run.

### C-20261231-2 · 2026-12-31 · Shared UV area in inspect --topology, ground speed of walks in check --rig (1.2.1)
- because: R-20261231-5 in [polywright-blender](../polywright-blender/RESEARCH.md), R-20261231-2
- files: SKILL.md Step 4 (half a sentence) and Step 5 (half a sentence), references/topology.md (three rows), references/unity.md (the check for UV1). Triggers unchanged, evals not re-run.

### C-20261231-1 · 2026-12-31 · inspect --skin finds what a far-away bone drags along (1.2.0)
- because: R-20261231-1
- files: SKILL.md Step 5 (one sentence: the `look` of `inspect --skin`, and `skin-fix --drop-far`). Triggers unchanged, evals not re-run.

### C-20261208-1 · 2026-12-08 · check --spin for round parts that turn (1.1.0)
- because: R-20261208-1
- files: SKILL.md Step 2 (one line: `pw.py check FILE.glb --spin` for wheels and gears).

### C-20261201-1 · 2026-12-01 · Tripo harvest: normalize, check --rig, Tripo API v3 facts
- because: user request (harvest), R-20261201-1 in polywright-generate; harvest of Tripo's game-asset skill
- files: SKILL.md Step 5 (Tripo rig versions and spec targets; check --rig and normalize). Triggers unchanged, evals not re-run.

### C-20261122-1 · 2026-11-22 · review render flags, snap, light version
- because: user request (harvest post 1y2w5yy, a solo developer's review routine for generated meshes, ideas only, no code published); on a 695,741-triangle generated GLB `light` gave 19,957 triangles with 0 winding mismatches (source 11) and a 4K base colour, normal and ORM atlas in 108 s total; edge wear and cavity dirt were already covered by recipe `edge-wear-mask`
- files: SKILL.md Step 1 and Step 3 route table

Older entries: ai-docs/archive/ in the repository (not installed).
