# Learnings: polywright-capture

Procedural lessons for [SKILL.md](SKILL.md). Research findings live in [RESEARCH.md](RESEARCH.md); every change is logged in [CHANGELOG.md](CHANGELOG.md); test runs in [TESTS.md](TESTS.md); state in `evergreen.json`. Format and write-time gate: MAINTENANCE.md. Retired entries go to LEARNINGS-ARCHIVE.md with a reason.

Write an entry the moment a real signal happens: a user correction, the same error twice, a discovered workaround, an environment fact, a stated preference, a failed test or a failure in use. Check existing entries first. Trigger and Hypothesis are required.

## Active

- L-001 · 2026-10-11 · Overpass returns whole ways: clip lines and polygons to the box: [archived 2026-12-01](../../ai-docs/archive/learnings-2026-10-all-skills.md)
- L-002 · 2026-10-11 · A Manifold union silently drops every operand when the base is inside out: [archived 2026-12-01](../../ai-docs/archive/learnings-2026-10-all-skills.md)
- L-003 · 2026-10-11 · Overpass: descriptive user agent, narrow queries, is_in for enclosing areas: [archived 2026-12-01](../../ai-docs/archive/learnings-2026-10-all-skills.md)
- L-004 · 2026-10-11 · Multipolygons need stitching; smaller areas paint last; flatten water: [archived 2026-12-01](../../ai-docs/archive/learnings-2026-10-all-skills.md)
- L-005 · 2026-10-23 · Terrarium heights in a dense old city include the rooftops: smooth and lower them before placing houses: [archived 2026-12-01](../../ai-docs/archive/learnings-2026-10-all-skills.md)

### L-006 · 2026-12-31 · A pose found by counting fitting points can be the mirrored one

Trigger: cameras near table height, or any pose search that scores guesses by the number of triangulated points.
Rule: run bundle adjustment on the best guess of each direction and compare again; judge by what is left after it, never by the first count.
Hypothesis: a small object seen nearly level looks alike under a mirrored turn; only adjusted points show the conflict.
Evidence: two of 25 rendered turntables came out 88 and 90 degrees off with `ok: true`; after adjustment the mirrored start had lost its points or stood behind.

### L-007 · 2026-12-31 · Variance of the Laplacian picks noisy frames

Trigger: choosing the sharpest frame of a video.
Rule: use ffmpeg's `blurdetect` (edge width). The variance of the Laplacian rises with noise and compression as well.
Hypothesis: a second derivative amplifies single-pixel noise more than edges.
Evidence: mean blur of the frame kept 0.29 px against 1.63 px, best possible 0.18 px, six simulated videos.

### L-008 · 2027-01-01 · A rerun on the scenes a fix was made for proves nothing

Trigger: any accept or refuse limit set by looking at test scenes.
Rule: after the last change, test on scenes drawn anew, and let hard ones in. Ask how many observations each free number has before believing a better fit.
Hypothesis: with about 20 matches in a picture, six free numbers per camera follow the noise, so a wrong model fits as well as the true cameras.
Evidence: 25 of 25 right on the scenes used for the fixes; on 30 new ones 3 of 7 accepted were wrong. The true cameras scored no better than the wrong ones there. Two limits set from those scenes then changed no verdict on 90 newer ones (2 wrong of 29 accepted): a limit fitted to known failures need not catch the next kind.
