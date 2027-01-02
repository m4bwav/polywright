# Changelog: polywright-blender

Every change to [SKILL.md](SKILL.md) and its companions, newest first, each with the reason. Reasons cite findings in [RESEARCH.md](RESEARCH.md) (`R-`), lessons in [LEARNINGS.md](LEARNINGS.md) (`L-`), and test runs in [TESTS.md](TESTS.md) (`T-`). State in `evergreen.json`. Protocol: MAINTENANCE.md.

Entry shape: `### C-YYYYMMDD-n · date · one-line summary`, then `because:` (IDs or "user request"), `files:` (file and section), and a sentence on what changed. Cite section headings, not line numbers.

### C-20270102-1 · 2027-01-02 · The FBX recipe names its limit
- because: R-20270102-1 in [polywright-finish](../polywright-finish/RESEARCH.md)
- files: references/bpy-recipes.md (one comment). Triggers unchanged, evals not re-run.

### C-20261231-3 · 2026-12-31 · Smart UV with a margin that does not eat the map
- because: R-20261231-5
- files: references/bpy-recipes.md and bpy-recipes-texture.md (three calls), references/bpy-api-traps.md (one row)

### C-20261231-2 · 2026-12-31 · One element on its own layer, names of the first EEVEE
- because: R-20261231-4 (three books on lighting and animation, each rule measured first)
- files: references/bpy-recipes-scenes.md (new part under the passes recipe), references/bpy-api-traps.md (three rows on EEVEE), references/bpy-recipes-motion.md (offset mode of the Cycles modifier)

### C-20261231-1 · 2026-12-31 · Piles that stay up, cables, parts on curved surfaces
- because: R-20261231-2 and R-20261231-3 (three books, each rule measured first)
- files: references/bpy-recipes-physics.md (recipe `rigidbody-bake` now a pile with plain keys for export; new `cable-sim`), references/bpy-recipes-props.md (new `wrap-detail`), references/bpy-api-traps.md (Bevel clamp, fog step rate, Resample Curve, Simulation Zone, `node_warnings`), references/bpy-recipes-scenes.md (scatter on a slope), SKILL.md step 4 (two mentions)

### C-20261230-1 · 2026-12-30 · Soft parts: simulate once, play back with springs
- because: R-20261230-1 (harvest of a Reddit post on finite elements plus a reduced model in Unity; idea only, code written fresh)
- files: scripts/soft_modes.py, scripts/soft_sim.py, references/soft-modes.md, references/SoftModes.cs (all new), SKILL.md step 4, tests/test_soft_modes.py (repo root)

### C-20261225-3 · 2026-12-25 · Soil that gives way round objects
- because: R-20261225-3 (harvest of Zambrini/squirrel-view-opus-5-6, MIT; idea only, code written fresh)
- files: references/bpy-recipes-props.md "Soil that gives way round objects" (recipe `soil-round-objects`), SKILL.md (props line)

### C-20261225-2 · 2026-12-25 · What an independent check of the three found
- because: R-20261225-2 (own tests of C-20261225-1 on a third scene, with real and simulated faults)
- files: scripts/render_lots.py (a record of what made each frame, `--keep` and `--redo`, a lock, samples outside a range, braces in paths, own names for temporary files, plain error lines), scripts/temporal_clean.py (Depth before Mist, warnings for a short Mist range and a fixed seed), references/bpy-recipes-motion.md "First-person camera" (stride grows with speed), SKILL.md step 4, tests/fake_blender.py (new), tests/test_render_lots.py, tests/test_temporal_clean.py (repo root)

### C-20261225-1 · 2026-12-25 · render_lots.py, temporal_clean.py, first-person camera
- because: R-20261225-1 (harvest of Zambrini/squirrel-view-opus-5-6, MIT; three ideas, code written fresh)
- files: scripts/render_lots.py, scripts/temporal_clean.py (new), references/bpy-recipes-motion.md "First-person camera", SKILL.md step 4, tests/test_render_lots.py, tests/test_temporal_clean.py (repo root)

### C-20261222-1 · 2026-12-22 · Values that start with a minus
- because: measured on Python 3.10 to 3.13: argparse refuses `--origin -0.64,-0.64,0` ("expected one argument"), the documented command of Volumes from numpy, in Blender's Python 3.13; 3.14 reads it
- files: scripts/vdb_from_numpy.py, scripts/toon_light.py (a small parser class), tests/test_pw.py `NegativeValues`

### C-20261212-1 · 2026-12-12 · toon_light.py (5.3 Material Lighting nodes)
- because: R-20261212-1 (harvest rd-blender-lighting-nodes)
- files: scripts/toon_light.py (new), SKILL.md (scenes line), tests/test_toon_light.py (repo root)

### C-20261205-1 · 2026-12-05 · texture recipes split out
- because: user request (size budget)
- files: SKILL.md, references/bpy-recipes-texture.md (new), references/bpy-recipes-motion.md.

### C-20261203-2 · 2026-12-03 · point at pw.py exposure
- because: harvest escapement (MIT)
- files: SKILL.md (previs)

Older entries: ai-docs/archive/ in the repository (not installed).

### C-20261203-1 · 2026-12-03 · Volumes from numpy (OpenVDB)

because: user request (harvest of Leonxlnx/ink-dragon, MIT, written fresh); recipe checked in Blender 5.2.
files: scripts/vdb_from_numpy.py (new); references/bpy-recipes-physics.md, "Volumes from numpy (OpenVDB)"; SKILL.md, physics line.
A numpy density field becomes an OpenVDB fog volume through Blender's bundled openvdb, with a Volume object and an absorption shader.
