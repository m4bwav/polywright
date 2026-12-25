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

### R-20261225-1 · 2026-12-25 · Factorio's sprites: 3D models rendered in layers
- summary: All objects are rendered from 3D models (19). An entity is "rendered in multiple layers, and assembled again in the engine" (146). Shadows are outputs of their own; sprites are cropped to their smallest box with the shift that puts them back; naming, packing and Lua are scripted (194). Tint masks need a grey mask over a grey area (218). Asteroids: about 7,680 frames for smooth rotation were replaced by normal maps and a shader (411). The posts give no camera angle, no number of facings and no rule for downscaling.
- track: practice
- sources: https://www.factorio.com/blog/post/fff-19 ; https://factorio.com/blog/post/fff-146 ; https://direct.factorio.com/blog/post/fff-194 ; https://factorio.com/blog/post/fff-218 ; https://factorio.com/blog/post/fff-411
- magnitude: 0.3
- applied: C-20261225-1

### R-20261218-2 · 2026-12-18 · Refresh check: quiet on routing; new agent benchmarks
- summary: New Blender-agent benchmarks since 2026-12-01: AgentReconArena (arXiv 2612.15179, VLM agents reconstruct 3D in a sandboxed Blender driven over MCP), BlenderFaceBench (2611.36353), BlenderWorld (2610.23986, agents lean on 2D shortcuts). All back the existing claim that shape needs measurements plus visual critique; none changes routing. Blender MCP landscape: mcp-for-blender now ships on PyPI as blender-mcp 2.0.0; more third-party servers (dcc-mcp-blender, blender-studio-mcp, 220+ tools), none adopted. Blender 5.3: no remesh/Solidify/STL export change found; 5.2 LTS stays the target. Tooling: nothing to adopt.
- track: testing, tooling
- sources: https://arxiv.org/abs/2612.15179 ; https://arxiv.org/abs/2610.23986 ; https://pypi.org/project/blender-mcp/
- magnitude: 0.15
- applied: none (note)

### Findings to 2026-12-01
- archived 2026-12-05: [ai-docs/archive/research-findings-all-skills-to-2026-12-01.md](../../ai-docs/archive/research-findings-all-skills-to-2026-12-01.md)

### R-20261217-1 · 2026-12-17 · QUADify: quad-dominant meshes with pixel-level detail from images
- Summary: Differentiable re-meshing gives editable quad meshes plus displacement and materials from posed images. Watch: would replace a retopology step in the capture route.
- Track: subject
- Sources: https://arxiv.org/abs/2612.00535
- Magnitude: minor
- Applied: none (note from the institutions backfill)

### R-20261218-1 · 2026-12-18 · 3D-DefectBench: A Controlled Factorial Study of Vision-Language Model Evaluation Pipelines for Fine-Grained 3D Asset Defects
- Summary: Varying VLM, camera protocol, visual input and prompt schema over 84 judge designs, model choice dominated agreement with human defect labels; a compact six-view RGB render matched denser views and depth/normal channels, but the best of 12 VLMs still trailed trained humans and texture defects were judged worst. For polywright: default VLM mesh QA to six RGB views, ask for named binary defects (holes, texture seams, prompt mismatch), and keep a human look for texture problems.
- Track: subject
- Sources: https://arxiv.org/abs/2607.10826
- Magnitude: minor
- Applied: none (note from the institutions backfill)

### R-20261219-1 · 2026-12-19 · Sprint3D: Accelerating End-to-End 3D Asset Generation through Pipeline Optimization
- Summary: Profiling a public image-to-3D pipeline: most latency is mesh post-processing after the networks, which can be cut heavily without retraining. For polywright: profile and speed up post-processing before chasing faster samplers.
- Track: subject
- Sources: https://arxiv.org/abs/2611.16701
- Magnitude: minor
- Applied: none (note from the institutions backfill)

### R-20261219-2 · 2026-12-19 · SimSure: Towards Behavior Guarantees for Interactive 3D Assets
- Summary: Tests generated assets in physics simulation against a behaviour spec (doors stay shut, cabinet does not tip) and refines failures. For polywright: add a simulation check for interactive assets.
- Track: subject
- Sources: https://arxiv.org/abs/2612.04156
- Magnitude: minor
- Applied: none (note from the institutions backfill)

### R-20261222-1 · 2026-12-22 · GeoMeshy: an edit is checked against the parts it was allowed to touch
- Summary: Rust geometry engine that agents drive with scripts (MIT, 15 stars). Its review loop hashes every named part and compares two builds: a change, addition or removal outside the parts the edit named rejects the candidate; topology growth and triangle loss only warn. polywright compared a model with a reference (`compare`, `critique`) but never with its own last version, so `partdiff` was written, matching points within a tolerance instead of hashing rounded coordinates: on its own 113-part guardian example, moved 3 units away and back in single precision, rounding to 1e-5 called 70 parts changed and the tolerance none. Not taken: its own modelling language, SDF bodies and faces (Blender covers the job), and its silhouette critic (`critique` does more).
- Track: practice
- Sources: https://github.com/LucasLuchetta/GeoMeshy (commit 38ff421)
- Magnitude: minor
- Applied: `pw.py partdiff`, SKILL.md step 4, references/cli.md, polywright-generate references/code-modeling.md
