# Research: polywright-print

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Making models printable: watertight solids, DfAM for FDM and resin, splitting, multi-colour 3MF, terrain and miniatures, slicer CLIs. Tier `moderate`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- Two perimeters at 0.4 mm is about 0.9 mm; 1.2 to 1.6 mm for structure; overhangs to 45 degrees; 0.3 mm clearance for moving parts; chamfer bed edges (Prusa KB, 2026-10-11).
- Voxel remesh after an inward solidify closes any game or generated mesh; a generated 405k-triangle fountain became one watertight 80 mm solid (2026-10-11).
- Bambu Studio CLI re-exported a pw.py 3MF with result.json Success (2026-10-11); stock profiles through --load-settings have failed on Windows before.

## Open questions

- A wall-thickness measurement in pw.py (ray casting) instead of 'look at the render'?
- Bambu Studio CLI slicing with a P1S profile from the command line
- Tolerance coupon results on the owner's printer

## Search plan

Subject:

- Prusa and Bambu knowledge bases on design rules

Tooling:

- Bambu Studio, PrusaSlicer, OrcaSlicer CLI release notes; text-to-cad dfam-check

Practice:

- r/3Dprinting and r/PrintedMinis RSS; MakerWorld AI policy

Testing:

- pw.py printable and union on fixtures; slicer exit codes

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- OrcaSlicer 2.5.0 then 2.5.1 (2026-11-14): plug-ins, parametric CAD, texture mapping, Bambu H2C/A2L; 2.5.1 slicing fixes. CLI/3MF changes unverified. Bambu Studio: nothing past 2.8.4 beta. Track: tooling. Source: https://github.com/OrcaSlicer/OrcaSlicer/releases . m 0.3. applied: none (note).

### R-20261017-2 · 2026-10-17 · Subject: supports and slicing from the modeller's side
- summary: Bambu Studio support defaults, support painting, Cut tool, variable layers and purge; PrusaSlicer organic supports; resin drain holes, hollow walls and tilt; miniature nozzle and layer sizes; what pre-supported means. Details and figures live in the reference written from it (C-20261017-3). Condensed 2026-11-28 for the size budget; full entry in git history before that date.
- track: subject
- sources: wiki.bambulab.com (support-painting, cut-tool, adaptive-layer-height, reduce-wasting-during-filament-change), bambuhub.net, help.prusa3d.com, formlabs.com, wiki.elegoo.com, lychee.co changelog
- magnitude: minor (new reference)
- applied: C-20261017-3

### R-20261017-1 · 2026-10-17 · Tooling: how Blender's 3D-Print Toolbox measures wall thickness
- summary: the Print3D Toolbox extension (1.4.1, GPL-3.0-or-later) checks thickness by casting a ray from six random points on every face backwards along the face normal, up to the minimum thickness, and marks the face (and the face hit) as thin. polywright's check uses the same idea, written fresh for the MIT licence: area-weighted surface points, a BVH tree over all objects, the first exit-facing hit as the local thickness, faces pointing back at the ray stepped over.
- track: tooling
- sources: https://projects.blender.org/extensions/print3d_toolbox (source/lib.py `bmesh_check_thick_object`, source/blender_manifest.toml), read 2026-10-17
- magnitude: minor (new measurement, method of an established tool)
- applied: C-20261017-1

### R-20261011-2 · 2026-10-11 · Testing: Printable fountain and 3MF into Bambu Studio
- summary: printable gave a watertight single part; 3mf passed testzip; Bambu Studio CLI export returned Success.
- track: testing
- sources: local run 2026-10-11
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-1 · 2026-10-11 · Subject: DfAM checklist
- summary: Walls, overhangs, bridges, clearances, holes, text, orientation, splitting, multi-colour, scale models.
- track: subject
- sources: [2026-10-11-craft-and-academics.md](../../ai-docs/research/2026-10-11-craft-and-academics.md)
- magnitude: n/a (initial)
- applied: C-20261011-1
