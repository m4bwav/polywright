# Research: polywright

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Routing 3D model work for agents: brief, route choice (find, code, place, capture, generate), the asset contract and manifest, the inspect-render-check loop, pw.py. Tier `fast`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- Agents waste most tokens on live screenshots and long sessions; a headless runner that returns text reports and one contact sheet is the biggest saving (3DHarnessBench, arXiv 2609.06535; MindStudio donut test, 2026-05).
- Choose the route before modelling: find (CC0 libraries, print sites), code (bpy, build123d, OpenSCAD) for anything dimensioned, place (OSM plus elevation) for real sites, capture for real objects, generate for organic one-offs.
- Feeding tracebacks back fixes crashes (0.70 to 0.97 executable in 3DCodeBench, arXiv 2606.01057) but not shape; shape needs measurements and a visual critique against references.
- Stores and print sites require AI disclosure (Fab, Sketchfab, Unity Asset Store, Steam since January 2026, MakerWorld since February 2026); no other agent tool found writes a provenance manifest.
- pw.py verified on Windows 11 with Blender 5.2.1 on 2026-10-11: 20 unit and Blender tests, a real park (place), a generated fountain (gen, convert, printable, check, 3mf).

## Open questions

- Does pw.py's Blender discovery work on macOS and Linux installs (only Windows verified)?
- Should pw.py use the official Blender Lab MCP's docs search when it is installed?
- Is the 50k Unity prop budget in targets.json a sensible default?

## Search plan

Subject:

- Blender release notes (blender.org/download/releases) for operator and API changes
- glTF and Khronos 3D Commerce guideline changes

Tooling:

- `path:SKILL.md blender` and `path:SKILL.md "3d model"` on GitHub; skills.sh search `3d`, `blender`, `cad`
- registry.modelcontextprotocol.io/v0/servers?search=blender and ?search=3d
- ShapeWright, text-to-cad, meshwright repos: releases and READMEs

Practice:

- HN Algolia `blender agent`, `ai 3d model`; r/blender and r/aigamedev RSS (slow, one request a minute)
- store AI-disclosure policy pages (Fab, Sketchfab, Unity, Steam, MakerWorld, Printables)

Testing:

- new agentic 3D benchmarks on arXiv (`blender agent benchmark`, `3D code generation benchmark`)
- this repository's tests/test_pw.py and tests/test_recipes.py

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

Entries before 2026-11-15: [archive](../../ai-docs/research/archive-polywright-research.md).

### R-20261201-2 · 2026-12-01 · OmniFabric UV edge healing (tried in uvpad, withdrawn)
<!-- harvestwright: hsl-omnifabric https://github.com/humansensinglab/OmniFabric tier A 2026-12-01 -->
- Idea (Apache-2.0, dilate_uv_panels.py): heal texels within a few px of a UV island edge (nearest safe-interior colour, or un-composite against white) before gutter dilation. Shipped as `uvpad --heal` in 0.6.29/0.6.30, mip-3 border error: builder held-out 67.00 to 4.40; checker A (non-aligned islands) 59.25 to 52.51; checker B (aligned islands, grey background) 27.14 to 53.61, worse; false positives on clean high-frequency edges (1248 texels healed, edge_ring_delta 64.73). Withdrawn in 0.6.31: it only wins when the synthetic wash matches its own assumptions. magnitude 1.

### R-20261201-1 · 2026-12-01 · Quiet check
- Subject: no Blender or glTF change since R-20261115-1. Tooling: nothing new. Practice: nothing new. Testing: BlenderWorld (arXiv 2610.23986) already noted. magnitude 0.

### R-20261128-1 · 2026-11-28 · Subject: random camera sampling for multi-view (threestudio)
- Fixed named views stay the review default (comparable takes). If polywright ever renders random-view datasets: stratify azimuth per batch, sample elevation area-uniform. Notes: technique-harvest ts-camera-sampling. magnitude 0.

### R-20261121-1 · 2026-11-21 · Sources: vinish.dev (CC BY 4.0, credit) and free libraries
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)

### R-20261120-1 · 2026-11-20 · FilmFlow camera plans (applied: pw.py camplan)
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)

### R-20261117-1 · 2026-11-17 · Testing: VibePrevisBench and an asset aggregator
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)
