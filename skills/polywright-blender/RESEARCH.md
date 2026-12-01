# Research: polywright-blender

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Driving Blender 5.x from agents: headless runs, API traps, tested recipes, MCP bridges, other 3D tools per OS. Tier `moderate`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- Blender 5.2 LTS (2026-07-14, supported to July 2028); 5.3 reported for 2026-11-10.
- A Python error inside `blender --background --python` exits 0 unless --python-exit-code is given (verified 2026-10-11).
- 5.x traps: wm.* importers, no Collada, BLENDER_EEVEE, no bgl, renamed Principled sockets, slotted actions, Geometry Nodes inputs through mod.properties.inputs, show_shadows, multilayer EXR through media_type.
- Two MCP servers (official Blender Lab 1.0.3, community mcp-for-blender 2.1.9) both run unsandboxed code on port 9876.
- Ten recipes in references/bpy-recipes.md pass in Blender 5.2.1 (tests/test_recipes.py, 2026-10-11).

## Open questions

- Which official Blender Lab MCP tools have _for_cli variants usable headless?
- Does pw.py's discovery find Blender on macOS (/Applications) and Linux (snap, tarball)?
- Can CI run Blender tests through the bpy wheel on Python 3.13?

## Search plan

Subject:

- blender.org/download/releases/5-3 and later: Python API changes
- developer.blender.org release notes (behind a browser check: use search snippets plus local probes)

Tooling:

- mcp-for-blender and Blender Lab MCP releases
- `path:SKILL.md bpy` on GitHub; skills.sh `blender`

Practice:

- Blender Artists and Blender Stack Exchange on LLM scripts; HN `blender mcp`

Testing:

- tests/test_recipes.py on each new Blender LTS

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

Entries before 2026-11-15: [archive](../../ai-docs/research/archive-polywright-blender-research.md).

### R-20261117-3 · 2026-11-17 · Ucupaint 3.0.2 run headless
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)

### R-20261117-2 · 2026-11-17 · Hand-painted texturing (Craft Reaper Ucupaint guide)
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)

### R-20261117-1 · 2026-11-17 · Previs fact lists and live rig animation
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)

### R-20261115-1 · 2026-11-15 · Blender 5.3 and point releases
- archived 2026-12-01: [ai-docs/archive/research-findings-2026-11-15-to-17.md](../../ai-docs/archive/research-findings-2026-11-15-to-17.md)
