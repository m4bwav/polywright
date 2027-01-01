# Photogrammetry and scanning

Back to [SKILL.md](../SKILL.md). Source: polywright research note `2026-10-11-reality-capture.md` sections 1, 3
and 6 (seen 2026-10-11). Flags marked "prior knowledge" were not re-run this session: run `--help` first.

## Engines

| Engine | Version (2026-10) | Licence | OS | Scriptable |
|---|---|---|---|---|
| RealityScan (formerly RealityCapture, Epic) | 2.2 (2026-06-24) | free under USD 1M revenue; USD 1,250/seat/year above | Windows; Linux CLI under bundled Wine | yes: `-headless`, `.rscmd` files |
| COLMAP | 4.2 | BSD | Windows, macOS arm64, Linux | yes: CLI and pycolmap; GLOMAP is built in as the global mapper |
| OpenMVS | 2.4 | AGPL (prior knowledge) | all | yes: dense, mesh, refine, texture |
| Agisoft Metashape | 2.3 | Standard USD 179, Professional USD 3,499 | Windows, macOS, Linux | Python and headless need Professional (per comparison tables) |
| Meshroom (AliceVision) | 2025.x | MPL | Windows, Linux | node graph, CLI |
| Phone apps (Polycam, KIRI, Scaniverse) | current | freemium | iOS, Android | no; export OBJ/GLB/PLY |

## Commands

RealityScan (Windows):

    RealityScan.exe -headless -newScene -addFolder "<images>" -align -calculateNormalModel -simplify 500000 \
        -calculateTexture -exportModel "Model 1" "<out>/model.obj" -save "<out>/scan.rsproj" -quit

COLMAP + OpenMVS (any OS; prior knowledge for exact flags):

    colmap automatic_reconstructor --workspace_path ws --image_path images --mapper GLOBAL
    colmap image_undistorter --image_path images --input_path ws/sparse/0 --output_path ws/dense
    InterfaceCOLMAP -i ws/dense -o scene.mvs
    DensifyPointCloud scene.mvs
    ReconstructMesh scene_dense.mvs
    RefineMesh scene_dense_mesh.mvs
    TextureMesh scene_dense_mesh_refine.mvs

COLMAP 4.x renamed option groups (`--FeatureExtraction.use_gpu`, `--FeatureMatching.*`, `--SiftMatching.*`);
learned features exist (`ALIKED_N16ROT` with the `ALIKED_LIGHTGLUE` matcher). On Windows the CUDA build ships
no CUDA runtime: the cuBLAS, cudart, cuDNN, cuFFT and cuRAND DLLs must sit next to `colmap.exe` (they can be
copied from the `nvidia-*-cu12` pip wheels). Leave `max_num_matches` at its default; very high values make the
SIFT matcher fail to start. (Learned on a Windows 11 machine, 2026-09.)

## Capture

- Exposure, focus and white balance locked; f/8 to f/11; ISO low; sharp beats many.
- 60 to 80% overlap; circles at two or three heights; move the camera, never pivot in place.
- Turntable: a sharp background wins the matching. Blur it, or let COLMAP drop what stands still (next section).
- Shiny or dark: cross-polarised light (polariser on the lights and the lens), or matte spray (where allowed).
- Scale: a scale bar or two coded targets at a measured distance; check a second distance afterwards.
- Outdoors: overcast is best; no wind for plants; no people walking through.

## From a video, and small things on a turntable

`scripts/scanprep.py` of this skill (standard library; ffmpeg, COLMAP) picks the frames and finds a turntable's cameras:

    python scanprep.py frames scan.mp4 --out images --window 12
    colmap feature_extractor --database_path scan.db --image_path images --ImageReader.single_camera 1 --ImageReader.camera_model SIMPLE_RADIAL
    colmap exhaustive_matcher --database_path scan.db --TwoViewGeometry.filter_stationary_matches 1
    python scanprep.py turn scan.mp4
    python scanprep.py turntable scan.db --images images --turn 480 --out model

When you walk round the object, leave out the filter and the last two lines and run `colmap mapper` as usual.
On Windows start COLMAP through its `COLMAP.bat`: `bin\colmap.exe` alone can wait behind a hidden dialog.

- `frames` keeps the sharpest frame of each window, by ffmpeg's `blurdetect`. In six simulated videos with noise the frame it kept was blurred by
  0.29 px on average, the middle frame of the window by 1.53 px, the best frame there was by 0.18 px. Variance of the Laplacian, the usual
  measure, takes noise for detail: 1.63 px, no better than chance. Sharper frames give a sharper texture; they did not help
  COLMAP place more cameras (next points).
- `filter_stationary_matches` is for a camera on a stand with the object turning: the still background matches best of all, and
  without the filter COLMAP finds a camera that never moved. Leave it out when you walk round the object.
- For a turntable, `turntable` does the mapper's work. All pictures are one fixed camera and a steady turn, so it starts from six height
  angles in both directions, lets COLMAP's bundle adjustment move the cameras, and puts them back onto one steady turn after every
  round. The true start gains with every round; the mirrored one, which looks right at first for a low camera, falls behind.
- `turn` finds the frames in one turn from a video of a little more than one. It found none in 5 of 30 poor videos: count the frames yourself
  then. A few per cent wrong is put right from the matches when there are plenty (`turn_measured`); with few matches it costs the model.
  Dropped frames and a table that slows down are noticed too (`steady: false`, 80 matches in a picture or more): then every camera is
  fitted by itself.
- Independent checks on rendered turntable videos, right meaning within 3 degrees:
  - 30 videos, hard ones among them (level cameras, long lenses, symmetric objects, dropped frames): 24 accepted after fixes, all right.
    COLMAP's mapper placed every picture rightly in 14.
  - 30 videos with settings drawn blind, most with little contrast, blur and noise: version 1.14.0 accepted 7, and 3 of them were wrong, each with
    fewer than 28 matches in a picture. COLMAP's mapper was right in 2. Since then a picture needs 30 matches.
  - New videos after that change. Careful filming (good contrast, little blur and noise), 30 videos: 17 accepted, all right; 13 refused, 3 of them
    right. Drawn blind, 60 videos: 12 accepted, 2 of them wrong by 4 and 8 degrees; 48 refused, 9 of them right. The mapper was right in 8 of
    the 30 and 8 of the 60.
- `ok: true` is no proof. The 8 degrees came from a well filmed object on a printed checker pattern: a focal length of 1451 pixels instead of
  3600 made up for a wrong height angle, and fitted better than the truth. So compare `focal_px` with the lens (millimetres, 35 mm equivalent, times
  picture width / 36), or give `--focal`, which put that one right. Use random marks on the table, not a pattern that repeats.
- `open_by_deg` is how far the steady cameras lie from freely fitted ones; above 2 the model is refused. 0 means only that freeing them gained
  nothing, not that they are right.
- `ok: false` means that the matches do not settle where the cameras stood. The model may still be right: look at it. An object that looks the
  same from several sides is the usual reason: put marks on the table, and try the other lengths that `turn` lists in `also`. COLMAP's mapper gives no such
  warning. "Too few matches" means what it says: more light and contrast, less blur, more pictures. Pictures that lie on their side are not found either: turn them upright first.
- Tested on rendered objects with simulated shake, focus drift, noise and H.264, not on a real turntable. The article the method
  comes from ([barradeau.com](https://barradeau.com/blog/?p=1405)) used it on a toy microscope; it also found that strong denoising
  removes the detail the matching needs, and that marbles and shiny things on a plain ground failed.

## Failure modes

- Split components: not enough overlap at a corner; add photos, or let COLMAP 4.2 keep components and merge.
- Holes: undersides and occluded parts; plan a base or model it.
- Melted thin parts (railings, leaves): photogrammetry cannot resolve them; model them.
- Baked shadows in the texture: delight (cross-polarised capture, Agisoft De-Lighter, or repaint).

## Scanners

Structured-light handhelds (Revopoint, Creality, Shining 3D Einstar): vendor accuracy 0.02 to 0.1 mm, good for
parts that must fit; verify with calipers. Phone LiDAR (Polycam and others): room-scale, about plus or minus a
centimetre indoors by the vendor's own figure; fine for rooms and furniture blockouts, not for fits.

## After the scan

Crop, scale, orient, decimate a copy, retopologise (QuadriFlow or Instant Meshes for props; Instant Meshes drops
UVs, so bake), unwrap, bake normal, AO and colour from the dense mesh, delight, LODs, export. polywright-finish
covers the steps; polywright-print covers closing a scan for printing.
