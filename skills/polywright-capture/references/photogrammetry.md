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

`scripts/scanprep.py` of this skill (standard library; ffmpeg, COLMAP) picks the frames and, when the mapper fails, the cameras:

    python scanprep.py frames scan.mp4 --out images --window 12
    colmap feature_extractor --database_path scan.db --image_path images --ImageReader.single_camera 1 --ImageReader.camera_model SIMPLE_RADIAL
    colmap exhaustive_matcher --database_path scan.db --TwoViewGeometry.filter_stationary_matches 1
    colmap mapper --database_path scan.db --image_path images --output_path sparse
    python scanprep.py turn scan.mp4
    python scanprep.py turntable scan.db --images images --turn 480 --out model

- `frames` keeps the sharpest frame of each window, by ffmpeg's `blurdetect`. In six simulated videos with noise the frame it kept was blurred by
  0.29 px on average, the middle frame of the window by 1.53 px, the best frame there was by 0.18 px. Variance of the Laplacian, the usual
  measure, takes noise for detail: 1.63 px, no better than chance. Sharper frames give a sharper texture; they did not help
  COLMAP place more cameras (next points).
- `filter_stationary_matches` is for a camera on a stand with the object turning: the still background matches best of all, and
  without the filter COLMAP finds a camera that never moved. Leave it out when you walk round the object.
- Look at the mapper first. When it places every picture, use its model: it measures the lens too. When it leaves
  pictures out, `turntable` puts all of them on a circle and searches the height angle, direction, aim and focal length
  that fit the matches. It needs a steady turntable, a fixed camera, and the frames of one full turn. `turn`
  finds that number in a video of a little more than one turn (exact in six of six simulated videos); 2 % off turned the cameras by 2 to 3 degrees.
- On 16 rendered turntable videos, 40 pictures each, this many of the 640 cameras stood within 3 degrees of the truth: 345 from every sixth
  frame, 338 from the sharpest, 378 with the filter as well, all 640 with `turntable`. Its cameras were 0.01 to 0.6 degrees off in 14
  of the videos, 1.0 and 2.3 in the other two; in those two the mapper had placed everything and was closer (0.2 and 0.1).
- `ok: false` means that no circle fits clearly. Then the model is wrong: do not go on with it.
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
