# polywright-blender research archive

Entries before 2026-11-15, moved out of the installed skill folder for the size budget on 2026-11-28.

### R-20261011-2 · 2026-10-11 · Tooling: MCP bridges and per-OS tools
- summary: Official and community MCP compared; per-OS table of 30 tools with versions.
- track: tooling
- sources: [2026-10-11-blender-and-tooling.md](../../ai-docs/research/2026-10-11-blender-and-tooling.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-1 · 2026-10-11 · Subject: Blender 5.2 API facts probed locally
- summary: Operator presence, enums, Principled sockets, Geometry Nodes inputs, headless render times.
- track: subject
- sources: [2026-10-11-blender-and-tooling.md](../../ai-docs/research/2026-10-11-blender-and-tooling.md)
- magnitude: n/a (initial)
- applied: C-20261011-1
### R-20261114-1 · 2026-11-14 · Subject: two Blender modelling books, checked on 5.2.1
- summary: Array (Fit Curve) before Curve repeats a unit along a path; the Bevel shader node baked as Emit in Cycles gives an edge mask (needs flat shading); `ShaderNodeTexSky` exists with SINGLE_SCATTERING, MULTIPLE_SCATTERING, PREETHAM, HOSEK_WILKIE and `sun_disc`. The double-light warning (sky sun plus a lamp) and cutter normals before a boolean are book rules, unverified here.
- track: subject
- sources: *Blender 3D Environment Design*; Belec, *Blender: Create Incredible Models*; probe scripts in Blender 5.2.1 LTS, 2026-11-14
- magnitude: minor

### R-20261102-1 · 2026-11-02 · Subject: scripting habits from Acampora, probed on 5.2.1
- summary: Context and selection rules, parenting inverse, channelbag key reads (`anim_utils.action_get_channelbag_for_slot` exists and equals `layers[0].strips[0].channelbag(slot)`), `keyframe_insert` returns a bool, F-modifier and driver-variable enums, `driver.is_simple_expression`, auto-exec off by default, `object.delete(confirm=)`. Book written for Blender 3.3; every API claim re-probed in a running 5.2.1.
- track: subject
- sources: Acampora, *Python Scripting in Blender* (Packt, 2023); probe script run in Blender 5.2.1 LTS, 2026-11-02
- magnitude: minor

Older findings (2026-10): [ai-docs/archive/research-findings-2026-10.md](../../ai-docs/archive/research-findings-2026-10.md).
