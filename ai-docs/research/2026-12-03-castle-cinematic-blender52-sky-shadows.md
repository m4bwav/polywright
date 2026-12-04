# Blender 5.2 sky types and EEVEE shadow cost (castle-cinematic harvest, 2026-12-03)

Source: https://github.com/Leonxlnx/castle-cinematic (MIT), harvest notes in technique-harvest `ai-docs/sources/repo/castle-cinematic.md`. Verdict: note. The film pipeline itself repeats what polywright-blender already has.

Two facts for `skills/polywright-blender/references/bpy-api-traps.md`, parked here because the installed skills folder sits at the 800 KB budget limit (see askwright set leonxlnx-b-2026-12, q1-polywright-budget). Move them into the traps file once the budget has room:

1. Sky texture `sky_type = 'NISHITA'` fails in Blender 5.2; the types are SINGLE_SCATTERING, MULTIPLE_SCATTERING, PREETHAM, HOSEK_WILKIE (checked in 5.2 on 2026-12-03).
2. Big EEVEE scenes: frame time follows shadow maps more than resolution. Set `obj.visible_shadow = False` on far, back-lit or hazy geometry and `light.use_shadow = False` on all but the sun and a few hero lights; many shadowed point lights overflow the shadow pool (source's own measurement: about 3x faster, one frame at 200 s and 10 GB before; not reproduced here).

Not a trap: in 5.2 the mix factor socket displays as "Factor" but `inputs["Fac"]` still resolves, so the existing `inputs["Fac"]` calls keep working.
