# Long Cycles prints by seeded batches, checkpoints and regional exposures (five-scenes-in-code harvest, 2026-12-04)

Source: https://github.com/Leonxlnx/five-scenes-in-code (code MIT, prints CC BY 4.0; methods restated here, no code copied), harvest notes kept outside this repository. Verdict: note. Not measured here; a full print runs two hours or more per scene.

Parked here because the installed skills folder sits at the 800 KB budget limit. Candidates for `skills/polywright-blender/references/bpy-recipes-scenes.md` once there is room:

1. Accumulate a print from independent batches. Render the same frame N times at a modest sample count, each with a different `scene.cycles.seed` (the source uses a large prime stride per batch), and keep a running mean of the float light buffer plus the albedo and normal guides in a hidden folder next to the output. A crash or a stop costs one batch, and the loop can run until a time budget (the source: at least two hours of measured render time) instead of a fixed sample count. Denoise only the developed mean, with the averaged guides.
2. Regional exposures. Render extra batches over a crop (border render) where the noise shows, then merge them into the print after registering them on the albedo and normal guides, because border coordinates can round one pixel differently between backends. Feather the crop edge.
3. Thin semitransparent sheets (planetary rings, gauze). Integrate the sheet's optical depth along primary and shadow rays in the shader instead of a stochastic transparent mix, which keeps thin bright-over-bright layers free of speckle. Sample a piecewise optical depth on the mesh rather than in a colour ramp, which has too few stops.
4. Painterly pass over a render: short strokes oriented by the local form, shortened at silhouettes, and a fine brush only where a coherent run of bright pixels exists on both sides, so a single firefly never becomes a painted highlight. The same idea in real time is threewright's anisotropic-kuwahara recipe.
5. Terrain: two drainage scales of erosion that keep ridge divides while widening gullies, then snow settled by slope. fractalwright `terrain --erode` already covers erosion.
