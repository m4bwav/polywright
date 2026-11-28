# polywright-print research archive

Entries before 2026-11-01, moved out of the installed skill folder for the size budget on 2026-11-28.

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
