# View-dependent prompting and Perp-Neg (threestudio)

harvestwright: ts-view-prompt https://github.com/threestudio-project/threestudio tier - 2026-11-28

Moved out of skills/polywright-references/RESEARCH.md to keep the installed skills folder under its 800 KB budget.

## R-20261128-1 · 2026-11-28 · Subject: view-dependent prompting and Perp-Neg (threestudio)
- summary: threestudio's prompt processor appends a view word chosen from the camera (overhead above 60 degrees elevation, front within 45 degrees of azimuth 0, back within 45 degrees of 180, side otherwise), blends front/side/back text embeddings by azimuth, and with Perp-Neg subtracts the other views' embeddings as weighted negatives to fight the Janus problem (a front feature painted on the back). Checked against our route: per-view prompts with one-sided features named already cover the view words; embedding blends and Perp-Neg need classifier-free guidance and embedding access, and our stills models (Z-Image Turbo, FLUX Klein distilled) run at CFG 1 with no negative branch, while image-to-3D takes pictures, not text. Nothing to build now. Revisit only if a CFG>1 base model becomes the reference route: then put the opposite view's words ("front view, face, front marking") in the back view's negative prompt and measure back-view marking leaks.
- track: subject
- sources: https://github.com/threestudio-project/threestudio/blob/main/threestudio/models/prompt_processors/base.py (Apache-2.0); Perp-Neg paper arXiv:2304.04968
- magnitude: 0 · applied: note only (harvestwright ts-view-prompt)

