# Research findings archive: October 2026

Findings moved out of the installed RESEARCH.md files on 2026-11-20 to keep the installed skills folder under its 800 KB budget. Still the record; each RESEARCH.md keeps a one-line pointer per finding.

## polywright

### R-20261030-1 · 2026-10-30 · Quiet check (refresh since 2026-10-11)
- Subject: Blender 5.3 due November 2026 (5.1 March, 5.2 LTS July); no operator change found that affects pw.py. Testing: new agentic Blender benchmarks BlenderWorld (arXiv 2610.23986) and SceneActBench (arXiv 2607.22393) render submissions from several views and grade with binary rubrics, which matches pw.py sheet + judge. Tooling: mcp-printable (PyPI, alpha, Blender and OpenSCAD backends, ships Claude Code skills) noted, not adopted. Practice: nothing new.
- sources: https://arxiv.org/abs/2610.23986, https://arxiv.org/pdf/2607.22393, https://pypi.org/project/mcp-printable/
- magnitude: 0.2 · applied: note only

### R-20261025-1 · 2026-10-25 · Subject: rendering principles for blockout passes and photo textures (round 2 books track)
- Summary: a pass used as a mask is a label image, so filtering (anti-aliasing) and dither make colours that belong to neither side (CGPP 3e §17.5); albedo is a material map separate from lighting, so light baked into a photo has to be divided out (§27.11, §17.4.5 on linear light). Checked on Blender 5.2.1: `scene.display.render_aa` takes OFF, FXAA, 5, 8, 11, 16, 32 (default 8); the remaining off-colour pixels after AA off were +-1 values from `render.dither_intensity`.
- Track: subject
- Sources: Hughes et al., Computer Graphics: Principles and Practice 3e; a probe through `pw.py bpy` on Blender 5.2.1 LTS
- Magnitude: minor
- Applied: C-20261025-2

### R-20261017-1 · 2026-10-17 · Subject: building models and blockouts for film and AI video
- summary: A film needs size, place and camera, not topology. Build from the shot cameras and only what they see; set detail by the largest on-screen size (an LOD ladder per shot size, EWS to ECU); far scenery as plate cards or 2.5D camera projection; kitbash hard-surface sets; splats for scouting and layout, not final pixels (a 2026 feature used them that way). For AI video the blockout is spatial reference and extra detail confuses the model, so passes stay grey. Field tests (crowd 2026-10-13, set 2026-10-15, two fighters 2026-10-16/17) supply the pass rules: one depth range per shot, pose only above about 40 px, face points left out when a head turns away, thick blades in depth only, end states checked through their camera.
- track: subject
- sources: https://thethirdfloorinc.com/?p=76, https://caveacademy.com/wiki/post-production-assets/modelling/model-lods/, https://www.tripo3d.ai/blog/explore/hd-model-hero-asset-requirements-for-film-vfx, https://3dart.it/camera-projection-in-nuke, https://unity.com/blog/games/realizing-rapid-conceptual-design-with-kitbashing, https://radiancefields.com/jurassic-world-rebirth-and-gaussian-splatting, https://flick.art/blog/blender-ai-filmmaking, https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-vcam-virtual-camera-settings
- magnitude: minor (new reference)
- applied: C-20261017-3, C-20261017-4

### R-20261013-1 · 2026-10-13 · Subject: Crowds and battles: Blender blockout drives the video model
- summary: No open video model holds more than about 4 distinct identities; practitioners build battles from layers and cuts (House of David season 2: under 200 extras, AI crowds and Unreal bases composited). The local route that scales is a 3D crowd blockout rendered to control passes (depth first, pose for the front ranks) for Wan VACE (`WanVaceToVideo`) or Wan 2.2 Fun Control: 4n+1 frames, sides divisible by 16, 81 frames at 16 fps. Paid Blender crowd add-ons (Procedural Crowds, iCrowds) document no scripting API, so plain bpy wins for an agent. Coarse proxies beat detailed ones as driving references (smixs visual-skills, idea only). Depth convention for VACE is unstated anywhere; Depth Anything outputs inverse depth, so pw.py writes that.
- track: subject
- sources: docs.comfy.org (wan-vace-to-video node, wan2-2-fun-control, checked 2026-10-13); github.com/ali-vilab/VACE; runcomfy.com Blender to ComfyUI AI Renderer 2.0; superhivemarket.com procedural-crowds (2026-10-13); vp-land.com House of David season 2 (2025-10-16); seedance.tv/blog/comfyui-crowd-video-workflow (2026-09-13); github.com/smixs/visual-skills; full note in cinewright ai-docs/research/2026-10-13-battle-crowd-compositing.md
- magnitude: minor (new capability, no change to existing claims)
- applied: C-20261013-1

### R-20261011-3 · 2026-10-11 · Testing: pw.py proven end to end
- summary: Park (249 buildings, 1 m lidar, watertight 150 mm tile) and fountain (Hunyuan3D-2 in 100 s, Roblox GLB 15k tris passing check, 80 mm watertight print, 3MF accepted by Bambu Studio CLI).
- track: testing
- sources: local runs 2026-10-11; tests/test_pw.py
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-2 · 2026-10-11 · Tooling: Existing agent 3D tools
- summary: Two Blender MCP servers (official Blender Lab 1.0.3, community mcp-for-blender 2.1.9), ShapeWright, text-to-cad, two small meshwright repos; none writes a provenance manifest. Response: polywright is the routing and verification layer and calls them.
- track: tooling
- sources: [2026-10-11-ai-agents-and-3d.md](../../ai-docs/research/2026-10-11-ai-agents-and-3d.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-1 · 2026-10-11 · Subject: Route split and the agent loop
- summary: Code for dimensioned parts, generators for organic shapes; plan, act and critique as separate passes; save numbered .blend files and restart instead of long sessions.
- track: subject
- sources: [2026-10-11-ai-agents-and-3d.md](../../ai-docs/research/2026-10-11-ai-agents-and-3d.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

## polywright-finish

### R-20261017-3 · 2026-10-17 · Subject: making and finishing models for Unity 6.6 (formats, FBX axes, LODs, lightmap UVs, collision, texture sets, Humanoid)
- summary: Unity 6.6 manual (built 2026-10-16): FBX is Unity's import chain; `.blend` imports only with Blender installed. LOD Group from `_LOD0.._LODn` siblings in one FBX. Mesh LOD (import-time, index-buffer LODs, at least 256 triangles, about half per level; not for skinned deformation, static batching draws LOD0). Lightmap UVs go in `Mesh.uv2` ("UV1"): 0-1, no overlaps, margins, proportional. Convex MeshColliders at most 255 triangles. Humanoid needs at least 15 bones; Standard skin weights are 4 bones. URP Lit: smoothness in the Metallic map's alpha by default; HDRP mask map R metallic, G occlusion, B detail mask, A smoothness, sRGB off. glTFast 6.14.1 is the default .gltf/.glb importer; editor import uses its own shaders, not the default Lit, and its shaders read two UV sets. Blender FBX option values are long-standing practice, not re-read this pass; polywright's own FBX exporter writes FBX Units Scale; targets.json game-unity now says so and leaves the choice to a 1 m cube import test.
- track: subject
- sources: https://docs.unity3d.com/Manual/3D-formats.html, https://docs.unity3d.com/6000.2/Documentation/Manual/importing-lod-meshes.html, https://docs.unity3d.com/Manual/lod/mesh-lod-introduction.html, https://docs.unity3d.com/Manual/lod/mesh-lod-generator.html, https://docs.unity3d.com/Manual/LightingGiUvs-GeneratingLightmappingUVs.html, https://docs.unity3d.com/Manual/class-MeshCollider.html, https://docs.unity3d.com/Manual/ConfiguringtheAvatar.html, https://docs.unity3d.com/6000.2/Documentation/Manual/FBXImporter-Rig.html, https://docs.unity3d.com/6000.2/Documentation/Manual/FBXImporter-Model.html, https://docs.unity3d.com/Manual/urp/lit-shader.html, https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.2/manual/Mask-Map-and-Detail-Map.html, https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.14/manual/features.html, https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.14/manual/ImportEditor.html, https://docs.unity3d.com/Packages/com.unity.cloud.gltfast@6.14/manual/index.html
- magnitude: minor (new reference)
- applied: C-20261017-3; ../polywright C-20261017-4

### R-20261017-2 · 2026-10-17 · Subject: Roblox model making and finishing (limits, PBR, scale, rigs, cages)
- summary: Read Roblox's current modelling, texture, PBR, export, Blender, importer, reimport, units, character-body, rigid and layered accessory, Avatar Setup and UGC validation pages plus dated DevForum posts; wrote the artist's route as references/roblox.md. Confirms 20,000 triangles per mesh (Importer decimates above it), 4,000 for rigid and layered accessories, R15 body budgets (10,742 total), five SurfaceAppearance maps including the emissive mask, OpenGL normals, texture uploads to 4096 px with a 1024 px budget ceiling (256 px for rigid accessory non-colour maps, 2048 px for Marketplace layered clothing), 1 stud = 28 cm, Blender FBX settings (FBX Unit Scale, no leaf bones), Importer Scale Unit default Studs. Settles two open points in engines.md: the 4,000-triangle accessory budget is verified, and the texture limit is no longer unverified.
- track: subject
- sources: https://create.roblox.com/docs/art/modeling/specifications.md, https://create.roblox.com/docs/art/modeling/texture-specifications.md, https://create.roblox.com/docs/art/modeling/surface-appearance.md, https://create.roblox.com/docs/art/modeling/export-requirements.md, https://create.roblox.com/docs/art/blender.md, https://create.roblox.com/docs/studio/importer.md, https://create.roblox.com/docs/art/modeling/reimport.md, https://create.roblox.com/docs/physics/units.md, https://create.roblox.com/docs/avatar/character-bodies/specifications.md, https://create.roblox.com/docs/avatar/rigid-accessories/specifications.md, https://create.roblox.com/docs/avatar/layered-accessories/specifications.md, https://create.roblox.com/docs/avatar-setup/auto-setup-requirements.md, https://create.roblox.com/docs/marketplace/validation-system.md, https://create.roblox.com/docs/performance-optimization/improve.md, https://devforum.roblox.com/t/2057539 (3D Importer full release, 2022-11-17: decimates over 20k), https://devforum.roblox.com/t/4859863 (Auto-Reimport beta, 2026-09-08), https://devforum.roblox.com/t/4878198 (Tunable collision, 2026-09-17)
- magnitude: minor (new reference)
- applied: C-20261017-2; ../polywright C-20261017-4

### R-20261017-1 · 2026-10-17 · Subject: making and finishing models for three.js and the web
- summary: Artist-side rules for web GLBs: draw calls, download size and GPU texture memory decide, not triangles; seams and hard edges split vertices; one material per prop and shared kits; keep named parts code needs (gltf-transform 4.5.1 `optimize` defaults to `--join-named true` and `--flatten true`); Blender glTF exporter: AO only through the `glTF Material Output` group's `Occlusion` input, vertex colours exported by default only when used in the material (`Use Vertex Color: Material`), `+Y Up` and `Apply Modifiers` options; KTX2 needs power-of-two or multiple-of-4 sizes, ETC1S for colour, UASTC for normals and ORM; gltfpack 1.3.0 quantization defaults 14/12/8 bits, `-tc`/`-tu` per class, `-tl`, `-kn`, npm build cannot encode textures; KHR_meshopt_compression is a release candidate (three's loader reads it).
- track: subject
- sources: https://github.com/KhronosGroup/glTF-Blender-IO/blob/main/docs/blender_docs/scene_gltf2.rst, https://github.com/KhronosGroup/3D-Formats-Guidelines/blob/main/KTXArtistGuide.md, https://meshoptimizer.org/gltf/, https://gltf-transform.dev/cli, https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_meshopt_compression/README.md, https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html, https://github.com/m4bwav/threewright/blob/main/kb/topics/models-for-the-web.md
- magnitude: minor (new reference)
- applied: C-20261017-1; ../polywright C-20261017-4

### R-20261011-2 · 2026-10-11 · Tooling: Retopology, UV and rigging tools for generated meshes
- summary: Quad Remesher, QuadriFlow, Instant Meshes, hosted quad remesh; UniRig, Tripo, AccuRIG, Mixamo compared (2026-05 test).
- track: tooling
- sources: [2026-10-11-generative-3d.md](../../ai-docs/research/2026-10-11-generative-3d.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-1 · 2026-10-11 · Subject: Engine conventions and budgets
- summary: Axes, units, budgets and per-engine quirks gathered with verification marks.
- track: subject
- sources: [2026-10-11-craft-and-academics.md](../../ai-docs/research/2026-10-11-craft-and-academics.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

## From skills\polywright-blender\RESEARCH.md (archived 2026-11-28)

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

## From skills\polywright-capture\RESEARCH.md (archived 2026-11-28)

### R-20261017-1 · 2026-10-17 · Subject: OSM Simple 3D Buildings (heights, parts, roofs)
- summary: `height` runs from the lowest ground point to the roof top and includes the roof; `min_height` is the clearance under a part and `building:min_level` its levels form; facade height is height minus `roof:height`; `roof:levels` are not counted in `building:levels`; when a building has `building:part` areas its outline is not used for 3D; ridges run along the longest side unless `roof:orientation` says otherwise; `roof:direction` is where the roof's front faces. The page gives no default storey height or roof height (polywright uses 3.2 m and a 30 degree pitch, labelled as its own).
- track: subject
- sources: https://wiki.openstreetmap.org/wiki/Simple_3D_Buildings (last edited 2026-10-15), read 2026-10-17
- magnitude: minor (new feature)
- applied: C-20261017-1

### R-20261011-3 · 2026-10-11 · Testing: pw.py place on a real park
- summary: 249 buildings, 203 with OSM heights, 1 m lidar, 6 s; print tile unioned watertight after two fixes (clipping, block winding).
- track: testing
- sources: local run 2026-10-11
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-2 · 2026-10-11 · Tooling: Capture engines October 2026
- summary: RealityScan 2.2, COLMAP 4.2 with built-in global mapper, OpenMVS 2.4, Postshot, Brush, splat-transform 3.10.
- track: tooling
- sources: [2026-10-11-reality-capture.md](../../ai-docs/research/2026-10-11-reality-capture.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-1 · 2026-10-11 · Subject: Places from open data and the Google tiles ban
- summary: DEM plus OSM is the scalable, licensed route; Google tiles are view-only.
- track: subject
- sources: [2026-10-11-reality-capture.md](../../ai-docs/research/2026-10-11-reality-capture.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

## From skills\polywright-generate\RESEARCH.md (archived 2026-11-28)

### R-20261030-1 · 2026-10-30 · Quiet check (refresh since 2026-10-11)
- Subject: no new open-weights image-to-3D release since StableGen 0.4.0 (R-20261029-1); TRELLIS.2 (MIT) and Pixal3D stay the open picks, Hunyuan3D 3.x hosted-only (open weights stop at 2.1). Testing: 3DCodeBench (Blender 5.0 procedural code, Uni3D scores) noted. Tooling and practice: nothing new.
- sources: https://microsoft.github.io/TRELLIS.2, https://app.cinevva.com/guides/ai-3d-model-generation-timeline-2026 (third party)
- magnitude: 0.1 · applied: note only

### R-20261029-1 · 2026-10-29 · Subject: StableGen 0.4.0
- StableGen 0.4.0 (Blender add-on, ComfyUI backend): prompt to preview gallery to TRELLIS.2 mesh; texturing by projecting Qwen Image 2.1 from 10 cameras (RTX 4080 16 GB in the maker's video) with Marigold V2 PBR maps; new masked edit (regenerate a painted region through the cameras that see it) and SkinTokens auto-rigging with FBX/BVH retargeting; experimental MOSS Image and FIBO 2.0 Edit. Licences per the maker: Qwen Image 2.1 and FIBO 2.0 Edit non-commercial, MOSS Image Apache-2.0. Found in the everscout indie-ai-games scan; not run here.
- Sources: https://www.reddit.com/r/StableDiffusion/comments/1xiolct/qwen_image_21_trellis2_in_blender_from_a_prompt/, https://github.com/sakalond/StableGen
- Applied: SKILL.md Step 4 (StableGen line)

### R-20261011-3 · 2026-10-11 · Testing: Pixal3D through ComfyUI's template on a 16 GB card
- summary: The seven template files (14.5 GB) downloaded from Comfy-Org on Hugging Face; the template ran unmodified through pw.py gen's converter in 331 s on an RTX 5060 Ti 16 GB (ComfyUI 0.38.2), giving a 700k-triangle textured GLB (4096 px PBR, 55 MB, 515 non-manifold edges) that leans by the camera's elevation. The TRELLIS.2 branch (`--set 316.value=true`) ran in 377 s of GPU time: upright, one part, 699k triangles, 4096 px PBR, the best detail of the three models tried; Hunyuan3D-2 took 99 s for shape only.
- track: testing
- sources: local run 2026-10-11; ComfyUI template 3d_pixal3d_trellis2_image_to_model.json
- magnitude: 0.3 ("likely fits 16 GB" is now measured for both; TRELLIS.2 becomes the default local textured route)
- applied: C-20261011-3

### R-20261011-2 · 2026-10-11 · Testing: Hunyuan3D-2 through pw.py gen
- summary: Fountain reference to mesh in 100 s; then a 15k-triangle Roblox GLB and an 80 mm watertight print from it.
- track: testing
- sources: local run 2026-10-11
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-1 · 2026-10-11 · Subject: Generator landscape October 2026
- summary: TRELLIS.2 and Pixal3D native in ComfyUI; Hunyuan 2.x open with a region-limited licence; hosted Meshy, Tripo, Rodin, Hunyuan 3.x.
- track: subject
- sources: [2026-10-11-generative-3d.md](../../ai-docs/research/2026-10-11-generative-3d.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

## From skills\polywright-print\RESEARCH.md (archived 2026-11-28)

### R-20261017-2 · 2026-10-17 · Subject: supports and slicing from the modeller's side
- summary: Bambu Studio support defaults, support painting, Cut tool, variable layers and purge; PrusaSlicer organic supports; resin drain holes, hollow walls and tilt; miniature nozzle and layer sizes; what pre-supported means. Details and figures live in the reference written from it (C-20261017-3). Condensed 2026-11-28 for the size budget; full entry in git history before that date.
- track: subject
- sources: wiki.bambulab.com (support-painting, cut-tool, adaptive-layer-height, reduce-wasting-during-filament-change), bambuhub.net, help.prusa3d.com, formlabs.com, wiki.elegoo.com, lychee.co changelog
- magnitude: minor (new reference)
- applied: C-20261017-3

### R-20261017-1 · 2026-10-17 · Tooling: how Blender's 3D-Print Toolbox measures wall thickness
- summary: the Print3D Toolbox extension (1.4.1, GPL-3.0-or-later) checks thickness by casting a ray from six random points on every face backwards along the face normal, up to the minimum thickness, and marks the face (and the face hit) as thin. polywright's check uses the same idea, written fresh for the MIT licence: area-weighted surface points, a BVH tree over all objects, the first exit-facing hit as the local thickness, faces pointing back at the ray stepped over.
- track: tooling
- sources: https://projects.blender.org/extensions/print3d_toolbox (source/lib.py `bmesh_check_thick_object`, source/blender_manifest.toml), read 2026-10-17
- magnitude: minor (new measurement, method of an established tool)
- applied: C-20261017-1

### R-20261011-2 · 2026-10-11 · Testing: Printable fountain and 3MF into Bambu Studio
- summary: printable gave a watertight single part; 3mf passed testzip; Bambu Studio CLI export returned Success.
- track: testing
- sources: local run 2026-10-11
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-1 · 2026-10-11 · Subject: DfAM checklist
- summary: Walls, overhangs, bridges, clearances, holes, text, orientation, splitting, multi-colour, scale models.
- track: subject
- sources: [2026-10-11-craft-and-academics.md](../../ai-docs/research/2026-10-11-craft-and-academics.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

## From skills\polywright-references\RESEARCH.md (archived 2026-11-28)

### R-20261030-1 · 2026-10-30 · Quiet check (refresh since 2026-10-11)
- Subject: CharacterSheet TripleView/QuadView LoRAs for FLUX.2 Klein 9B and Krea 2 (comfyui-wiki 2026-07-31, workflow JSON, no custom nodes; licence follows the Civitai listing) are an option for front/side/back sheets; known weak on asymmetric designs and accessories. Nothing newer found for October. Tooling, practice, testing: nothing new.
- sources: https://comfyui-wiki.com/en/news/2026-07-31-charactersheet-multiview-loras, https://huggingface.co/Alissonerdx/CharacterSheet
- magnitude: 0.2 · applied: note only

### R-20261017-1 · 2026-10-17 · Subject: what image-to-3D generators need from a picture
- summary: Input rules gathered for the mesh side. ComfyUI's Pixal3D tutorial: BiRefNet removes the background and the workflow crops the subject to a centred canvas; MoGe estimates depth and field of view for pixel-aligned back-projection (front matches the input 1:1); a separate multi-view model (`pixal3d_multiview_int8_convrot`) takes a front/side/back turnaround on one image, which settles generators.md's "multi-view reported 2026-09" (updated there). Hunyuan3D-2mv: front, left, back, right as separate images, front alone allowed, background pre-removed. Meshy docs: at least 512x512, evenly lit (shadows give black patches), near-orthographic or telephoto, front/side/back/3-4 under one light, clutter merges into one mesh; A-pose and T-pose are output options for humanoids. TRELLIS.2 and Hunyuan3D-2 READMEs give no input rules. Thin, transparent and reflective parts remain failure cases (sub-voxel parts smoothed by sparse voxels and the Hunyuan ShapeVAE; flat-colour illustrations come out paper-thin). Tripo's blog favours a three-quarter view (vendor content).
- track: subject
- sources: https://docs.comfy.org/tutorials/3d/pixal3d ; https://docs.comfy.org/tutorials/3d/hunyuan3D-2 ; https://docs.meshy.ai/en/webapp/image-to-3d ; https://github.com/microsoft/TRELLIS.2 ; https://github.com/Tencent-Hunyuan/Hunyuan3D-2 ; https://www.tripo3d.ai/blog/how-to-turn-an-image-into-a-3d-model-with-ai ; https://arxiv.org/pdf/2504.10466 ; https://arxiv.org/pdf/2609.15639 (all read 2026-10-17)
- magnitude: minor (new reference)
- applied: C-20261017-2; ../polywright-generate C-20261017-3

### R-20261011-2 · 2026-10-11 · Practice: Expert reference practice
- summary: Orthographic views on one ground line with a height bar, PureRef boards, reference empties scaled to a known dimension.
- track: practice
- sources: [2026-10-11-craft-and-academics.md](../../ai-docs/research/2026-10-11-craft-and-academics.md)
- magnitude: n/a (initial)
- applied: C-20261011-1

### R-20261011-1 · 2026-10-11 · Subject: Reference rules that decide generator quality
- summary: Plain background, flat light, little perspective, 1024 px, A-pose; check every view against the front.
- track: subject
- sources: [2026-10-11-generative-3d.md](../../ai-docs/research/2026-10-11-generative-3d.md)
- magnitude: n/a (initial)
- applied: C-20261011-1
