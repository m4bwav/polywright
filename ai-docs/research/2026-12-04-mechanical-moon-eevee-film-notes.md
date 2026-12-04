# Music-cut shot keys and EEVEE cost probing (mechanical-moon harvest, 2026-12-04)

Source: https://github.com/Leonxlnx/mechanical-moon (no licence: ideas only, no code taken), harvest notes in technique-harvest `ai-docs/sources/repo/mechanical-moon.md`. Verdict: note. The film pipeline repeats what polywright-blender already has; none of the three ideas below was measured here.

Parked here because the installed skills folder sits at the 800 KB budget limit. Move them into `skills/polywright-blender/references/bpy-recipes-scenes.md` once the budget has room:

1. Cut on the music. Take shot boundaries from the track's hit points (the source cuts about every 1.5 s), convert each time to a frame as `round(t * fps) + 1`, and key every shot as a list of (fraction along the shot, camera position, look-at target, focal length), so retiming the music moves the cuts without touching the camera moves.
2. Probe EEVEE cost before a long render. Time one frame per settings change (shadow jitter off, fast GI off, volume samples 96 to 64, coarser ray-trace resolution, ray tracing off) and keep the cheapest that looks the same.
3. A light shaft that flickers between neighbouring frames: try light shadow jitter off and fast GI off first. This is the source's guess; it never confirms the cause.
