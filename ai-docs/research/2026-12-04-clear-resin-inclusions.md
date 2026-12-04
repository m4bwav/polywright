# Clear resin or glass with something inside (koi-pond-keycap harvest, 2026-12-04)

Source: https://github.com/Leonxlnx/koi-pond-keycap (no licence: ideas only, no code taken), harvest notes in technique-harvest `ai-docs/sources/repo/koi-pond-keycap.md`. Verdict: note, parked here because the installed skills folder sits at the 800 KB budget limit. Move it into `skills/polywright-blender/references/bpy-recipes.md` (about 550 bytes) once the budget has room.

Measured in a scratch test (Blender 5.2.1 Cycles, hollow resin box at IOR 1.49, 96 px, 32 samples, caustics off; brightness of the floor seen through the cap):

| setup | floor brightness |
|---|---|
| Glass BSDF | 0.094 |
| Glass, glossy 24 / transmission 12 / max 32 bounces | 0.140 |
| Glass mixed with Transparent on Light Path "Is Shadow Ray" | 0.711 |
| that mix plus the deeper bounces | 0.726 |

Recipe:

1. A cavity's inner wall gets a Glass BSDF with IOR = outside medium over inside medium (resin over water: 1.49 / 1.333 = 1.118), normals pointing into the cavity, and no overlapping volumes.
2. With caustics off, mix every clear material with Transparent BSDF on Is Shadow Ray, or whatever sits inside renders dark.
3. A thin clear lid wants about 24 glossy and 12 transmission bounces, indirect clamp about 6.
