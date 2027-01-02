# Research: polywright-finish

Findings that back [SKILL.md](SKILL.md). Changes they caused are logged in [CHANGELOG.md](CHANGELOG.md); procedural lessons live in [LEARNINGS.md](LEARNINGS.md); test runs in [TESTS.md](TESTS.md); schedule and state in `evergreen.json`. Protocol: MAINTENANCE.md. The full research notes of the first pass are in the repository's [ai-docs/research](../../ai-docs/research/index.md).

Topic: Finishing meshes for targets: scale, pivots, decimation, LODs, retopology, UVs, baking, PBR, normal maps, collision, rigging, per-engine export. Tier `moderate`. Last refresh 2026-10-11; next due per `evergreen.json`.

## Current understanding

- Roblox: at most 20,000 triangles per mesh, 4 bone influences, OpenGL normals only, 1 stud = 0.28 m (create.roblox.com, 2026-10-11). Accessories at most 4,000 triangles; textures upload to 4096 px with a 1024 px budget ceiling (R-20261017-2).
- Unreal Nanite takes dense opaque and masked meshes (UE 5.8 docs); not translucent or morph targets.
- Axes: Blender +Z up front -Y; glTF +Y up front +Z; Unreal +Z cm; Unity +Y left-handed.
- Normal maps OpenGL for Blender, Unity, Godot, glTF, three.js, Roblox; DirectX for Unreal (one secondary source disputes Unity).
- Retopology of AI meshes: QuadriFlow often refuses them; voxel remesh first; Quad Remesher is the common paid choice.

## Open questions
- Does TriFlow or LATO.2 beat voxel remesh + QuadriFlow on a generated prop (faces, Hausdorff, bake quality)? Does instant-meshes-brush match the desktop exe on the same input (faces, time)?

- Unity normal-map convention: test it in an import

## Search plan

Subject:

- create.roblox.com/docs/art/modeling/specifications
- Epic Nanite docs; Unity glTFast releases
- Khronos 3D Commerce guidelines

Tooling:

- gltf-transform, gltfpack, UniRig, Quad Remesher releases

Practice:

- Polycount and r/gamedev on AI mesh cleanup

Testing:

- pw.py check targets.json against importer behaviour

Best sources: project repositories' releases and READMEs, official docs, dated practitioner posts. Noisy: vendor SEO comparison pages (mark them third party).

## Findings log

### R-20270102-1 · 2027-01-02 · FBX from Blender to Unity, measured (Grey)
- Book: Spencer Grey, *Mind-Melding Unity and Blender for 3D Game Development* (2021), ch. 6, 7 and 13: animated doors came in turned, sideways or away from where they were placed, and his two recipes for it differ. So the trip was measured: 15 small scenes with known world positions (nested, mirrored, unevenly scaled and moving parts, a skinned rig), up to 7 export settings, three ways to import, corners compared at three moments of the clip. Blender 5.2.1, Unity 6000.6.8.
- Blender's Apply Transform misplaces every child of a child, still or moving, by metres in a 2 m model; the exporter corrects the parent's matrix twice. Of 88 public GLB files converted that way 21 came out wrong, with 1,139 of all 1,658 meshes, and none after the repair; 42 of the files were drawn after the repair was written, and showed one more case (parts below a bone). Unity put the 884 meshes of 14 of them where the GLB has them. Files without such a child were exact, moving parts and rigs included, against the exporter's own warning. Blender 3.6 has the same fault.
- Unity's Bake Axis Conversion does not clear the turned root of a Blender file, it turns the model half round (all 14 scenes tried). Exported with Forward Y and Up Z the same switch does clear it (6 of 6), facing -Z.
- NLA Strips and All Actions on, the default: a door with two parts gives four clips, each moving one part. Off: one exact clip.
- One top object that moves becomes the prefab root, and its clip sets place, turn and scale of every copy, whichever of them changes, even when none does over many keys; a channel with one key is dropped. Preserve Hierarchy, an empty above it or Apply Root Motion mend it. With a root scale of 100 root motion went 100 m for 1 m.
- `fbx_facts` against what Unity 6.6 made of 83 FBX files by strangers and 24 of ours: 80 could be read (three are FBX 6.1, which Blender refuses), and turned roots, root scales, split clips and moving roots agree in all but one, a single key that Unity kept. 3ds Max writes the turn as a pre-rotation. Of the 80, 32 had a turned root without a rig, 16 a root scale, 6 a moving root, 1 split clips. Nine scenes in Unity 6.3.10: same results.
- Checked by a second session with its own scripts: 34 more public GLB files (11 of them also in Unity 6.6, 10 exact there, one shows another clip at rest) and 14 scenes made for the check (mirrored, sheared, six levels, bones, shared meshes, 0.1 mm to 10 km): all in place but the parts below a lamp or camera. Those arrive turned in Blender and in Unity with and without the option; undoing the turn of the camera in the file put them right in Blender and not in Unity, so `convert` names them instead. 23 more FBX files of strangers: the facts agree with Unity in all.
- magnitude: moderate (wrong output of `convert --fbx-bake-axes`)

### R-20261231-2 · 2026-12-31 · Rig: how fast a walk or run clip has to be moved (Villar)
- Book: Oliver Villar, *Learning Blender*, 3rd ed. (ch. 12): on a path, match speed and step length until the feet stop sliding. Engines need the number (playback rate = ground speed over the clip's own speed), and a glTF does not carry it. `pw.py check FILE.glb --rig` now reads it from the clip.
- How: a planted foot moves at one steady speed against the body. Of the speeds of all foot joints while they are within 2% of the height of their lowest point, the one that most agree on is the answer; `steady` is the share that agree. Feet are found by name, else as the joints that come down to the ground.
- Checked against known speeds: 14 walks and runs of the CMU motion library with the hip travel taken out (49 windows of 1.2 s, 0.65 to 2.1 heights a second): off by 3.6% in the middle, 9% at worst, nearly always low, since a foot rolls forward while it stands. Clips with root motion, root taken out: 0, 0, 0 and 8% on a stock library, 1 to 14% on ten clips of an avatar, whose own feet slide by about that much. A second set that nobody had tuned on, 35 files of 22 other subjects (682 windows: styles, limps, turns, sideways, backward, stairs): speed off by 4.5% in the middle, under 7.7% for nine in ten, 19% at worst; with the joint names taken away 4.2%, with one clip 56% off. `steady` under 0.25 did not mark the worse ones there (5.7% in the middle). The soldier of the three.js examples: 1.70 and 4.36 units a second, where that example moves him at 1.8 and 5 by hand.
- On 255 walk and run clips of 100 public files: 249 got a speed, 27 of them with `steady` under 0.25, which the row names (swimming, crawling, four-legged animals, sloppy clips). Under a third of a second for a file.
- magnitude: minor

### R-20261231-1 · 2026-12-31 · Rig: legal weights that drag the wrong limb along (Kelly; Villar; Halac)
- Books: Jaime Kelly, *3D Character Rigging in Blender* (ch. 4 and 5): judge a rig in extreme poses only, and a fault at one joint often comes from a bone elsewhere. Oliver Villar, *Learning Blender*, 3rd ed. (ch. 11): faint wrong shares are common after automatic weights and stay hidden until such a pose. Until now `inspect --skin` passed every rig below, because the weights are few and add up to 1.
- The check needs no render: a turn of 60 degrees moves a vertex by its weight on that joint's branch times its distance to the joint. It counts when the vertex's strongest bone is four or more bones away, and the move is 0.5% of the model or a tenth of that part's own size.
- Measured on 60 different public rigs (glTF and VRM; hand-made, Mixamo and from generators): 43 quiet, 17 named. Looked at in the pose: eight real faults (a Meshy character whose legs pull the other foot by 13.7% of its size, a Tripo boar, an orc and a kobold whose fingers pull the next finger), six robes, capes and hair, one soft body part, and one pack whose feet hang on the root for IK. Planted faults: 10 of 12 found; a weight on the neighbouring bone (thigh to thigh, index to middle knuckle) is two bones away and not seen.
- Checked on a fresh draw of 29 rigs: 22 quiet, 7 named, `ok` and exit code as before on all. Two of the seven were faults (the boar again, an orc whose fingers pull each other); the others were a foot that hangs on the root for IK, two rigs with chest or shoulder helper bones, and two armpit or groin blends of 6 to 15 vertices under 1% of the size. So the hint is worth one look at a pose, not a reroll by itself: small counts under 1% at an armpit are normal.
- Faces that join two far bones: 0 in most hand-made rigs, 224 in the Meshy character, whose hands had grown onto its hips. No weight mends those.
- `skin-fix --drop-far`: the Meshy character went from 1,579 named vertices to 14, the boar from 373 to 0. In a leg turn 72 edges instead of 255 stretch by more than 2% of the model, the worst one further than before (30% for 13%), at the grown-together faces. On a caped mage it made things worse (174 edges for 46), so the bones have to be named.
- Tried and left out: rest-pose rows for knees, elbows, centre line and mirroring (Halac, *A Complete Guide to Character Rigging for Games Using Blender*, ch. 13 and 21): of 28 rigs with readable bone names none was off its mirror by more than 1.4% of height, and 2 of 24 had straight or slightly backward knees, one of them a stock Mixamo rig. Non-uniform scale keys on bones with children (ch. 3): none in 31 files, about 26 of them with clips.
- magnitude: minor

### R-20261214-1 · 2026-12-14 · Rig: SOMA-X twist joints, joint pruning and LOD chain (NVlabs/SOMA-X, Apache-2.0)
- Source: https://github.com/NVlabs/SOMA-X (v0.3, docs/data_assets.md, docs/procedural_control_format.md, model card; arXiv 2603.16858). One canonical human rig (110-joint template, 77 posed joints plus Root) and mesh that six body models map onto by a precomputed barycentric wrap, so one animation and retarget pipeline serves all of them. Native units centimetres, +Y up, +Z forward.
- Twist: 32 procedural twist helpers (four per upper arm, forearm, thigh and shin, both sides) are evaluated from the hand and foot twist (swing-twist extraction about the bone axis), never keyed; the public 78-joint rig is derived by pruning them and adding each pruned joint's skin weights to its nearest kept parent.
- Measured here on the template's low-LOD skin (4,505 vertices, 107 skin joints, up to 8 influences, 196 vertices over 4 by `inspect --skin`): `pw.py skin-fix` (new) passes `inspect --skin`, posed error at most 0.024% of body height; with `--drop Twist` 75 joints and 0 unweighted vertices, while zeroing the twist weights left 574 vertices unweighted. Driving the dropped helpers from the wrist (70 degrees) shows what the drop costs: up to 1.54% of height.
- LODs: mid 18,056 vertices, low 4,505 as a strict index subset, extra-low 612 not a subset (barycentric transfer); skeleton fitting uses the low mesh because the extra-low is too sparse at the limbs.
- Animation files: its USD example authors sparse keys at 24 time codes per second; consumers must sample the playback range, not treat keys as evenly spaced frames.
- magnitude: minor

### R-20261208-1 · 2026-12-08 · Practice: generated round parts come out of round; check before rigging (r/TopologyAI post 1ydut24)
- A 3D modeller's field report of a driveable buggy built part by part with an agent (post and 142 comments read): the generated tyre was slightly oval and carried a second shell inside, so the tyre and rim were rebuilt from profiles with the surface detail baked to a texture, about 48,000 to 4,800 triangles by the author's count. Claims, unverified: no mesh, no numbers for the ovality. `pw.py inspect --interior` already counts the shell; nothing measured roundness or the pivot of a part that turns.
- Measured here (synthetic tyres, radius 0.39 m, axle along X): `pw.py inspect` shows a 3% oval lying along an axis as a 2.96% difference between the two box sizes across the axle, and the same oval turned 45 degrees as 0.00%. `pw.py check FILE.glb --spin` reads 2.96% for both, 0.00% for a round tyre of 200, 48 or 12 sides, and a pivot 2% of the radius off centre as 2.00%. Held-out tyre (20 lugs, 2% oval at 30 degrees, pivot 1.5% of the bare rim off centre): box difference 0.99%, check 1.98% oval at 30 degrees and 1.43% of the lugged radius off centre. The 1% default is the facet error of a wheel of about 22 sides (1 - cos(180/n degrees)), not a published limit.
- magnitude: minor

### Findings to 2026-12-01
- archived 2026-12-05: [ai-docs/archive/research-findings-all-skills-to-2026-12-01.md](../../ai-docs/archive/research-findings-all-skills-to-2026-12-01.md)
