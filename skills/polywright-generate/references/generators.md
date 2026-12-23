# Generators (December 2026)

Back to [SKILL.md](../SKILL.md).
<!-- harvestwright: tripo-api-routes https://github.com/Tripo-Developer/ComfyUI-Tripo tier - 2026-12-01 -->
Source: polywright research note `2026-10-11-generative-3d.md` (seen
2026-10-11; VRAM figures are the projects' own unless marked; "fits 16 GB" is a judgement, not a test, except
where it says tested); Pixal3D multi-view, Hunyuan3D 2.1, Direct3D-V3, Idol and the hosted table read 2026-12-22.
Re-check versions and licences at each refresh: this table ages fastest.

## Open weights

| Model | Input | Output | Licence | VRAM | ComfyUI | Best for |
|---|---|---|---|---|---|---|
| TRELLIS.2 4B (Microsoft, 2025-12) | 1 image | GLB with PBR (base colour, roughness, metallic, opacity), textures to 4096 | MIT | 24 GB stated; the INT8 template ran on 16 GB (tested) | native since 2026-08-22 (with remesh, decimate, UV, bake nodes) | best open all-rounder |
| Pixal3D (Tencent ARC, 2026-05) | 1 image; or four views with `pixal3d_multiview_int8_convrot` (template `3d_pixal3d_multi_views`: one 6336 x 2688 sheet, cut at x = 0 front, 1652 left, 3182 back, 4728 right) | GLB with PBR | MIT | low-VRAM mode | native since 2026-08-22 | faithful to the input |
| Hunyuan3D 2.0 / 2mv / turbo | 1 image or 4 views | shape | Tencent community | about 6 GB shape | native | multi-view shape; **tested** on a 16 GB card: 100 s at 30 steps |
| Hunyuan3D 2.1 | 1 image | shape plus PBR paint | Tencent community | 10 GB shape, 21 GB paint | shape native (`hunyuan_3d_v2.1`), paint community wrappers | shape plus texture on 24 GB+ |
| Hunyuan3D-Omni | image plus points, voxels, skeleton or box | shape | Tencent community | about 10 GB | not found | following a blockout or pose |
| TripoSG 1.5B | 1 image | untextured GLB | MIT | 8 GB | community | clean shape on small GPUs |
| Direct3D-S2 | 1 image | shape, sparse SDF to 1024 | MIT (mirror) | 10 GB at 512 | community | fine geometric detail |
| Step1X-3D | 1 image | watertight shape plus texture | Apache 2.0 | 27 to 29 GB | not found | Apache licence on big GPUs |
| PartCrafter | 1 image | several part meshes | MIT | 8 GB | not found | objects in parts |
| SF3D / SPAR3D (Stability) | 1 image | UV-unwrapped textured mesh in about a second | Stability community (free under USD 1M) | 6 to 7 GB | community | quick drafts |
| SAM 3D Objects (Meta) | photo plus mask | splat PLY | SAM licence | not stated | not checked | objects in cluttered real photos |
| Idol (speridlabs, 2026-10) | 1 image | splat PLY + camera, up to 1M Gaussians | Apache-2.0, its FLUX.2 VAE too; DINOv3 encoder (Meta) | 7.2 GB | on TripoSplat's core nodes; files at Comfy-Org/Idol | ahead of TripoSplat in its own benchmark; untested here |
| TripoSplat (VAST, 2026) | 1 image | splat PLY, up to 262k Gaussians (the quality knob) | MIT code and weights | 6 GB (tested) | core nodes; export the template first (below) | fully open image-to-splat; 61 s cold; its SplatToMesh GLB is lumpy (1.5M tris), keep the splat |
| SkinTokens / TokenRig (VAST, 2026) | GLB mesh | rigged GLB (skeleton plus skin) in one step; `--use_skeleton` skins your own skeleton | MIT | 4 GB used (tested); runs without flash-attn on Windows if an SDPA shim stands in and the LLM uses `sdpa`; pin diffusers 0.35.2, transformers <5 | no node | local auto-rig, about 100 s; Xbot re-rig passed `inspect --skin` (52 joints, 4 max, 0 faults) |
| UniRig (VAST, SIGGRAPH 2025) | OBJ/FBX/GLB/VRM | skeleton, then skin, merged to GLB; `--seed` rerolls the skeleton | MIT | not stated | 0-star wrapper only | older route; flash-attn install often fails on Windows |
| DetailGen3D (VAST) | coarse mesh plus its image | same shape, sharper geometric detail | MIT | 4.2 GB (tested); pin diffusers 0.32.2 | community node, unaudited | tested on the TRELLIS.2 fountain, 268 s: watertight and crisper ledges, but carved relief smoothed, texture and scale lost; not a default |
| Direct3D-V3 (2026-11; 1.1 2026-12) | coarse mesh plus its front picture, more views optional | same shape, finer surface, no texture | MIT; DINOv3 encoder (Meta) | not stated | native since 0.48.0 | surface detail on a mesh you have: [refine-a-mesh.md](refine-a-mesh.md); untested here |
| HoloPart + GeoSAM2 (VAST) | mesh plus a per-face part mask (GeoSAM2: one click on a render makes the mask) | each part as a closed solid, hidden faces filled | MIT / Apache 2.0 | not stated | no node | split a generated mesh into printable or moving parts; Linux, untested here |
| AniGen (VAST, SIGGRAPH 2026) | 1 image | rigged GLB plus skeleton | code MIT, bundled CUBVH non-commercial | 18 GB+ | no node | out of reach on 16 GB; not for games that may be sold |

Orbit-video splat (r/StableDiffusion 1wothsh): image as first and last frame of MiniMax H3 with an orbit LoRA
(r/StableDiffusion 1wuzyq0), frames to COLMAP and Brush. Pseudo-views, not geometrically consistent: a person
holds, props morph (tested 2026-11-10). Compare with a direct image-to-splat model before relying on it.

Whole scene from one image: MIDI-3D (VAST, Apache 2.0) needs about 30 GB and Mira-Scene's weights carry their own
terms; on 16 GB segment with SAM, run TRELLIS.2 per crop and compose with `pw.py scene` (harvest 2026-11-28).

Avoid in shipped work: SeqTex (no licence, 80 GB), PartPacker (NVIDIA non-commercial), CraftsMan3D (AGPL), Roblox Cube 3D weights (research
RAIL), UltraTex (textures a mesh from one picture on core nodes; weights FLUX non-commercial), FLiTo (Apple, research),
Grog3D and ActionMeshV2 (Meta, non-commercial), anything research-only.

## Superseded and research-only routes

Score-distillation text-to-3D and 4D (threestudio and its catalog: DreamFusion, Magic3D, ProlificDreamer, MVDream,
Zero-1-to-3, 4D-fy; dormant since 2024-12) takes hours per object and is superseded: do not route there. Text to 3D
is text-to-image then image-to-3D; animation is rigging a static mesh (polywright-finish). Video-to-4D research
(V2M4, ActionMesh, Mesh4D, 2025-26) needs its code and licence checked first. Checked 2026-11-28.

## Hosted

| Service | Notes (2026-12) |
|---|---|
| Meshy (`meshy-7.5` since 2026-12-04) | credits: mesh 20, textured 30, 8K textures 35, ultra geometry +5, low-poly +10; remesh 5, UV 5, rig 5, rig check 1, printability check free; multi-colour; free tier outputs CC BY 4.0 (third party). API v2: v1 stops 2027-03-15, `meshy-7` 2026-12-31, `meshy-6` 2027-01-28 |
| Tripo (API v3) | generate: H3.5 `v3.5-20261108` (their pick for detail), Smart Mesh `P1-20260311`, `P2-20260801`; texture `v3.5-20260815` (`delight`, PBR); retopology v4.0 to 20,000 triangles or 25,000 quads, Smart UV, segmentation, convert (GLTF, FBX, USDZ, OBJ, STL, 3MF; `pivot_to_center_bottom`; `scale_mode` and `scale_value` set the real size). Outputs live 7 days: download at once, a later step on the old `task_id` is refused. Rig trap: the API's default `v1.0-20240301` is biped only; ask for `v3.0-20260909` (all bodies; humanoid presets) or `v2.5-20260210` (animals); spec mixamo or actorcore on any version, unity, unreal or vrm on v2.5/v3.0; at most 5 retargets per task. API prices in USD per job: H3.5 0.30, H3.1 0.20, P1 0.40, P2 1.00, texture +0.10, HD texture +0.10 more, retopology 0.35 (quads 0.40), UV 0.20, segmentation 0.40, rig 0.25, retarget 0.10, convert 0.05 to 0.10 |
| Rodin Gen-2.5 (Hyper3D) | very dense raw, quad and low-poly; up to 5 images; send `tier` with every job (`Gen-2.5-Max` since December). `geometry_instruct_mode` defaults to creative; `faithful` follows the image, but the docs now call it experimental and not for production. 0.5 credit (tier Extreme-High +0.5, extreme-high texture +2), USD 1.50 a credit bought directly |
| Hunyuan 3D 3.x (3.6 since 2026-11, hy-3d-3.6) | hosted only (Tencent, partner nodes, resellers about 0.23 to 0.38 USD per model, third party); up to 8 views; Smart Topology |
| Kaedim | artist-checked meshes; studio pricing |

Paid submits: send a client idempotency key with each; on a timeout with no task id, look the task up by that key before paying again, and stop if the lookup finds nothing (a miss proves neither no task nor no charge). Checked 2026-12-01.

## Which first

| Job | First | Then |
|---|---|---|
| Hard-surface prop | code; TRELLIS.2 then remesh for detailed ones | Rodin or Tripo quad output |
| Stylised character | reference sheet, Hunyuan3D-2mv shape, texture, rig (SkinTokens local, Tripo, AccuRIG), then `pw.py inspect --skin` | Tripo or Meshy end to end |
| Organic creature or statue | TRELLIS.2 or Pixal3D | Hunyuan 3.1 hosted |
| Building or modular kit | code | Hunyuan3D-Omni with a box or blockout |
| Printable figurine | TRELLIS.2 or Hunyuan, then `pw.py printable` | a print site's built-in generator |
| Functional printed part | build123d, CadQuery or OpenSCAD | none |
| Finer surface on a mesh you have | Direct3D-V3 ([refine-a-mesh.md](refine-a-mesh.md)) | generate again with a better picture |
| Roblox prop | any, then decimate under 20k triangles; Roblox's own in-Studio generator knows the limits | |

## Running on ComfyUI

- Hunyuan3D-2 is built into `pw.py gen`: checkpoints `hunyuan3d-dit-v2(.-turbo|-mv|-mv-turbo).safetensors`, also
  under the `_fp16` names of ComfyUI's templates, in `models/checkpoints`. Graph: ImageOnlyCheckpointLoader, CLIPVisionEncode per view, Hunyuan3Dv2Conditioning
  (or MultiView), EmptyLatentHunyuan3Dv2 (resolution 3072), KSampler (euler, normal, cfg 5), VAEDecodeHunyuan3D
  (octree 256), VoxelToMesh (surface net, threshold 0.6), SaveGLB.
- TRELLIS.2 and Pixal3D: ComfyUI's template `3d_pixal3d_trellis2_image_to_model` uses `trellis_2_int8_convrot`,
  the shape and texture VAEs, `dino_v3_L_naf_fp32` (CLIP vision), `moge_2_vitl_normal_fp16` and `birefnet`
  (template read 2026-10-11; 14.5 GB in all, downloaded from Comfy-Org on Hugging Face). Pass the template file itself
  to `pw.py gen --workflow`: editor-format workflows are converted with the host's node definitions (previews whose
  image feeds other nodes are kept; widgets a template predates get the host's defaults). The template's switch
  (node 316, PrimitiveBoolean) picks Pixal3D when false (the default) and TRELLIS.2 when true.
- Tested 2026-10-11 on an RTX 5060 Ti 16 GB, ComfyUI 0.38.2, one fountain reference, GPU time from ComfyUI's history:

  | Model | Time | Result |
  |---|---|---|
  | TRELLIS.2 (template, `--set 316.value=true`) | 377 s | upright, one part, 699k triangles, 4096 px PBR, 610 non-manifold edges; the sharpest lion head of the three |
  | Pixal3D (template default) | 329 s | 700k triangles, 4096 px PBR, 55 MB, 515 non-manifold edges; in the camera's frame, leaning by the camera's elevation: `pw.py convert --level` stood it up (17.7 degrees, 9 s) |
  | Hunyuan3D-2 (built in) | 99 s | shape only, 405k triangles, 3,048 non-manifold edges |
- Rerun 2026-12-17, ComfyUI 0.48.2, same template and card, four images (robot photo, isometric house, isometric well,
  held-out fountain), wall time per job, peak VRAM from nvidia-smi (desktop included):

  | Image | Pixal3D s / GB | TRELLIS.2 s / GB | Watertight (Pixal3D, TRELLIS.2) |
  |---|---|---|---|
  | robot | 159 / 12.8 | 287 / 14.3 | no (1 non-manifold edge, 2 parts), no (2, 5 parts) |
  | house | 420 / 13.7 | 564 / 14.4 | yes, no (4) |
  | well | 459 / 13.9 | 744 / 15.3 | no (1), yes |
  | fountain (held out) | 148 / 12.8 | 500 / 15.1 | yes, no (1) |

  Both about 700k triangles. Pixal3D: 1.3-3.4x faster and 0.7-2.3 GB less VRAM, its front view the closest to the
  picture, but always tilted by the camera's elevation (level it) and weaker on hidden sides (the house's back
  wall and floor and the well's back came out dark or open). TRELLIS.2: upright, symmetric, cleaner backs; it
  stays the default, Pixal3D for a fast draft or when the front must match the picture. Renders looked at for all
  eight meshes.
- `pw.py gen` checks every node class in the workflow against each host's `/object_info` and uses the first host
  that has them all.
- Four templates keep their nodes in a subgraph, which `pw.py gen` refuses with the reason: Hunyuan3D-2 single image and
  2.1, TripoSplat, Idol. Open one in ComfyUI and pass what Workflow > Export (API) saves; ComfyUI's own CLI prints the
  same graph (`comfy run --workflow FILE --print-prompt`, comfy-cli 1.33; read in its source, not run here).
- `pw.py gen` cuts out the background with rembg when it is installed, with BiRefNet lite (MIT) or U2-Net
  (Apache-2.0). rembg's own default since 2.0.80 is Bria RMBG-2.0, non-commercial without a paid agreement.

## Known output problems

Back and underside are guesses; thin parts melt or fuse; extra or missing limbs on characters; lumpy flat
surfaces; soft edges; textures with baked light. Multi-view input fixes most back-side errors; a repainted
blockout (polywright-references Step 3) fixes view disagreement. What to fix in the picture before a run:
[images-for-3d.md](../../polywright-references/references/images-for-3d.md).

## Licences of the files a template loads

ComfyUI's TRELLIS.2/Pixal3D template feeds both models through `dino_v3_L_naf_fp32`, which is DINOv3 ViT-L under
Meta's DINOv3 License plus the Apache-2.0 NAF upsampler (Comfy-Org/Pixal3D card, licence read 2026-12-17). The
generators themselves are MIT. The DINOv3 License allows commercial use with no revenue or user cap and claims no
outputs, but bars military, weapons and ITAR end uses, and anyone who redistributes the weights or a derivative
must ship the licence text and show "Built with DINOv3". TripoSplat, Idol and Direct3D-V3 load its larger sibling
(`dino_v3_vit_h`), and the `birefnet_v2` cut-out models are under the same licence. A game that ships only the meshes owes nothing by the
text; a product that bundles the pipeline does. Read the licence of every file a workflow loads (encoders, VAEs,
background removal), not only the generator's card.
