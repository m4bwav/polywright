# Research: polywright-capture

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Real things and places into 3D: OSM and elevation places, photogrammetry, splats, scanners, measurements, scan cleanup. Tier `moderate`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- Places: USGS 3DEP 1 m bare-earth (US) or Copernicus GLO-30 (global DSM) plus OSM features; pw.py place does OSM, USGS or terrarium tiles, land-use colouring, building heights, roads, trees and a print tile (verified on two real parks, 2026-10-11).
- Google Photorealistic 3D Tiles cannot be exported, cached or traced; new EEA-billed projects cannot use them at all since 2025-07-08.
- Photogrammetry: RealityScan 2.2 (free under USD 1M, headless CLI) or COLMAP 4.2 plus OpenMVS; feed-forward VGGT and relatives as a fallback for sparse photos (only VGGT-1B-Commercial is licensed for commercial use).
- Splats show places best but are not meshes; KHR_gaussian_splatting is listed as ratified; splat-transform converts formats and builds collision.

## Open questions

- Does Overture's building height beat OSM where OSM has no height tags?
- Is the 4 km2 default limit right for Overpass load?
- Does pw.py place need NAIP or other open imagery for ground textures?

## Search plan

Subject:

- USGS 3DEP and Copernicus DEM news; Overture releases
- Google Map Tiles API policies page

Tooling:

- RealityScan, COLMAP, OpenMVS, Brush, splat-transform releases
- `path:SKILL.md photogrammetry` and `path:SKILL.md openstreetmap` on GitHub

Practice:

- r/photogrammetry and r/GaussianSplatting RSS
- radiancefields.com news

Testing:

- tests/test_pw.py offline place fixture; a real place run per refresh

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

Entries before 2026-11-15: [archive](../../ai-docs/research/archive-polywright-capture-research.md).

### R-20261218-1 · 2026-12-18 · Refresh check: quiet; AgentReconArena
- summary: No RealityScan release after 2.1.1 (2026-04) or new COLMAP release found since 2026-11-15. Testing: AgentReconArena (arXiv 2612.15179) benchmarks VLM agents on 3D reconstruction inside Blender over MCP; a candidate harness for checking capture-route output, not adopted. Tooling: nothing new.
- track: subject, testing
- sources: https://dev.epicgames.com/documentation/en-us/realityscan/release-notes ; https://github.com/colmap/colmap/releases ; https://arxiv.org/abs/2612.15179
- magnitude: 0.1
- applied: none

### Findings to 2026-12-01
- archived 2026-12-05: [ai-docs/archive/research-findings-all-skills-to-2026-12-01.md](../../ai-docs/archive/research-findings-all-skills-to-2026-12-01.md)
