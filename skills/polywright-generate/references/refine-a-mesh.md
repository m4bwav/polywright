# Refine a rough mesh after a picture

Back to [SKILL.md](../SKILL.md). Generators and their licences: [generators.md](generators.md).

For a mesh whose form is right and whose surface is poor (a generator's coarse result, a sculpt, a blockout) when
you have a picture of its front. Only the shape comes back: UVs, textures, materials and part names are gone.
Wrong proportions or a missing limb are not mended here: generate again.

**Direct3D-V3** (MIT, SIGGRAPH Asia 2026) returns the same shape with finer surface. ComfyUI has its nodes since
0.48.0; the retrained 1.1 files (2026-12-11) and views from above and below need 0.49.0. All of this was read in the
model card, the node code and ComfyUI's template on 2026-12-22, and the command below was checked against a host's
node definitions. No mesh was made here: time, memory on a 16 GB card and quality are unknown.

## Run it

1. **Files**, 6.4 GB, with links in ComfyUI's template `3d_direct3d_v3_refine.json`: three stages
   `direct3d_v3_512`, `_1024` and `_1536_int8_convrot`, the encoder `dino_v3_vit_h_bf16` and the cut-out model
   `birefnet_v2_dis5k_bf16`.
2. **The mesh** stands upright and faces +Z with Y up (glTF): the front view of `pw.py render` must show what the
   picture shows. Level a Pixal3D mesh first (`pw.py convert IN OUT --level`).
3. **The picture** has the mesh's viewpoint, outline and proportions. Detail that is only painted in a colour photo
   is mostly lost; the authors recommend a white clay image or a surface normal map made from it by an image
   model, with every groove and edge kept.
4. The template wants a second picture from above. Without one:

   ```
   pw.py gen --image refs/front_clay.png --workflow 3d_direct3d_v3_refine.json --set 4.model_file=@work/raw.glb \
       --unset 10.top_image --unset 10.top_mask --out work/refined.glb
   ```

   With one (the back at the top of the picture), in place of the two `--unset`: `--set 27.image=@refs/top.png`.
   More faces than the template's 360,000: `--set 21.target_face_count=1000000`. The 1.1 files:
   `--set 7.unet_name=direct3d_v3_1.1_512_int8_convrot.safetensors`, then node 8 for 1024 and node 9 for 1536.
5. **Look**: `pw.py render` before and after, from every side. Users report plain backs from a front picture alone
   and worse results than Pixal3D on complex, dense objects (the project's issues 6 and 7). The node also takes
   left, back and right pictures: wire them in ComfyUI and export the workflow (Workflow > Export (API)).
6. **Colour**: bake it from the old textured mesh (polywright-finish) or texture again (SKILL.md Step 4).

## Licences

The model is MIT; its encoder and BiRefNet v2 are under Meta's DINOv3 License
([what it asks](generators.md#licences-of-the-files-a-template-loads)). The project's own command line makes the
normal map with Qwen-Image-2.1-Turbo, whose licence is for research: `--no-enhance` leaves that out.

DetailGen3D (MIT, tested, in the table of generators.md) does the same job in 4.2 GB but smooths carved relief.
