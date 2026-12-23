# Research: polywright-blender

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Driving Blender 5.x from agents: headless runs, API traps, tested recipes, MCP bridges, other 3D tools per OS. Tier `moderate`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- Blender 5.2 LTS (2026-07-14, supported to July 2028); 5.3 out about 2026-11-11 (Vulkan default on Windows and Linux; no remesh, Solidify or STL export change, R-20261218-1).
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

### R-20261218-1 · 2026-12-18 · Blender 5.3 and MCP bridges
- summary: Blender 5.3 is out (about 2026-11-11): Vulkan is now the default backend on Windows (not ARM) and Linux, plus the new gpu.capabilities.ray_query_support_get(); no change to remesh, Solidify or STL export was found, so 5.2 LTS stays the tested target and the recipes stand. mcp-for-blender is now published on PyPI as blender-mcp 2.0.0 (renamed); dcc-mcp-blender (in-Blender Streamable HTTP) and blender-studio-mcp are new third-party options, none adopted. Practice/testing: BlenderWorld and AgentReconArena benchmarks (see polywright:R-20261218-2).
- track: subject, tooling
- sources: https://developer.blender.org/docs/release_notes/5.3/eevee/ ; https://pypi.org/project/blender-mcp/ ; https://pypi.org/project/dcc-mcp-blender/
- magnitude: 0.2
- applied: none (note; check Vulkan-default against headless background renders when 5.3 is installed)

### R-20261212-1 · 2026-12-12 · Blender 5.3 Material Lighting nodes (EEVEE)
- Summary: 5.3 adds Light Evaluation (inputs Position, Normal, Roughness; outputs Factor, Mask, Direction, Distance; mode DIFFUSE or GLOSSY), Light Info (Color, Power, Position), Shadow Raycast, Light Accumulation (Diffuse, Glossy, Transmission Light and Color, Weight) and a LIGHT type on Attribute and Vector Transform; nodes between them run once per light with no zone to place by hand. Checked headless in 5.3.1: Factor carries the light's falloff (about 1e-3 for a 400 W point light at 2.4 m, 0 to 1 for a sun) and Light Info Color excludes power, so cut bands on dot(Normal, Direction), not on Factor. Known issue from the forum: darkening when mixed with Transparent BSDF. Idea from a Reddit post (one shader, lights change the look); written fresh.
- Sources: https://www.reddit.com/comments/1yhse6o/ ; https://code.blender.org/2026/12/material-lighting-nodes-eevee/ ; https://developer.blender.org/docs/release_notes/5.3/eevee/
- Magnitude: 0.2 (new script; the 5.2 API facts stand)

### Findings to 2026-12-01
- archived 2026-12-05: [ai-docs/archive/research-findings-all-skills-to-2026-12-01.md](../../ai-docs/archive/research-findings-all-skills-to-2026-12-01.md)
