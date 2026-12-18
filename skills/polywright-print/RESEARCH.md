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

### R-20261218-1 · 2026-12-18 · Bambu Studio 2.9.1 to 2.9.2.65
- summary: 2.9.1 (2026-11-03) went stable with the 2.8.3/2.8.4 beta features (monotonic sub-top default, conformal infill). 2.9.2 (2026-11-24) adds P3C and H2D mixed nozzle diameters and accepts decimal sparse infill density; 2.9.2.65 (2026-12-08) fixes a slicing crash after AMS filament sync and Windows 11 blocking the signature. Nothing in either notes the CLI. P1 firmware V01.10.00.15 public beta needs bridge firmware 01.09.01.00 first (lead, not confirmed here). Tooling: nothing new.
- track: subject
- sources: https://github.com/bambulab/BambuStudio/releases/tag/v02.09.02.62 ; https://github.com/bambulab/BambuStudio/releases/tag/v02.09.02.65
- magnitude: 0.15
- applied: none

### Findings to 2026-12-01
- archived 2026-12-05: [ai-docs/archive/research-findings-all-skills-to-2026-12-01.md](../../ai-docs/archive/research-findings-all-skills-to-2026-12-01.md)
