# Can the standing pouch follow Ivo through a step?

**On this one frame, following the belt put the loop at the visual mark.** Copying the standing point put the pouch 19.2 pixels away, over the lower left of the buckle. Both placements passed the earlier belt contact check.

![Original passing step, fixed placement and predicted placement with waist crops](stride.png)

[Prediction frozen before scoring](prediction.json) · [Visual estimate](mark.json) · [Results](study.json) · [PNG layers and manifest](layers.zip)

## How the comparison was kept separate

1. I selected the first front passing pose, `walk_front_f2_passing_L`, from [Ivo's archived combined walk](../artwork-01/README.md) before inspecting its waist. This is one 512 × 512 cutout at 32° yaw and 25° elevation. It shares a camera with [the standing front angle](../pouch-01/README.md). I set a four-pixel radial tolerance, about a tenth of the projected pouch width.
2. The [detector](../../asset_library/belt.py) samples the original standing and walking artwork. It follows the lower edge of Ivo's green shirt where leather or buckle material appears underneath. The first scan split the standing belt at a shadow. Skipping the first three pixels below the hem restored the continuous seam on the standing reference.
3. Commit `343226b` saved the detector and its first successful prediction before I inspected and marked the walking crop. The coordinates stayed hidden while I estimated the center of the loop on a pixel grid. The mark was six pixels in from the leather edge at x 209 and halfway between the hem near y 253 and the lower belt edge near y 268. I made no position correction.
4. After scoring, I traced the old painted pouches for [a separate cleanup pass](../../asset_library/ivo_passing.json). Both fits use the same reconstructed body and the same colored pouch previously rendered by The Beast. Only the loop position changes. Neither the visual mark nor the cleanup contours feed the detector.

## Measurements

| Check | Reuse standing position | Follow the belt |
| --- | ---: | ---: |
| Loop center (x, y) | 232, 270 | 215, 261 |
| Offset from visual mark (x, y) | +17, +9 | 0, 0 |
| Distance to mark, tolerance 4 px | 19.2354 px | 0 px |
| Leather overlap near loop, minimum 12 | 35 / 49 | 49 / 49 |
| Buckle pixels covered by pouch | 23 / 126 | 0 / 126 |
| Buckle pixels changed, including shadows and edges | 49 / 126 | 0 / 126 |
| Projected pouch area | 1,631 px | 1,631 px |

The standing seam begins at x 227 and spans 67 pixels. The standing loop is five pixels in and nine below the local median seam. The walking seam begins at x 210 and spans 65 pixels. Scale the two offsets by 65/67 and round to the pixel grid. At x 215 the walking seam sits at y 252, which places the loop at y 261. The nearby shirt edge supplies a vertical reference even where a painted pouch hides the lower edge of the belt.

**Contact alone misses a bad fit.** It measures overlap with leather in a 7 × 7 square around the loop. The fixed position cleared that threshold and covered part of the buckle. The separate buckle test checks the 126 pewter pixels in the existing artwork review's buckle region. Coverage uses pouch alpha of at least 128. The changed-pixel count compares the finished cutout with the original, so it also includes the shadow and partially transparent edges.

**The forearm stays clear.** The scan follows the original arm silhouette on the left of the picture across all 49 rows of the predicted pouch. At y 262 the arm ends at x 186 and the pouch starts at x 190, leaving three clear pixels. No sampled arm pixels changed. This pose has no hand crossing.

**Only one pouch remains.** The wardrobe scan uses the depth masks for this exact phase. The original had leather patches of 720 and 301 pixels on the two sides. Cleaning reduced them to 4 and 0. The predicted fit measured 396 on Ivo's right and 0 on the other side, against the existing 150-pixel threshold. No pixels outside the registered waist window changed.

## Replay

Run from the project root on Windows. The first command stops before loading the visual mark, cleanup or results. The second checks the frozen prediction, measures both placements, reconstructs the layers and compares the report and archive before drawing the review sheet.

```powershell
python -B tools/character_pipeline/stride_study.py --predict
python -B tools/character_pipeline/stride_study.py --trial --sheet
```

The archive includes the fixed comparison, seven predicted-view PNGs and the manifest. Composite `body.png`, `shadow.png` and `pouch.png` in that order. They rebuild `fit.png` exactly. `projected.png`, `coverage.png` and `changes.png` are diagnostics. The projected and visible pouch layers match here because the forearm stays clear.

## Limits and next test

The point is a single visual estimate by Codex using the same standing placement convention. Integer agreement does not establish subpixel accuracy or predict the error on another pose. The shirt and leather filters are specific to this outfit. The original art required manual cleanup on both hips. There is no test of swing, rear views, a partly hidden belt or continuity in motion.

The next useful experiment is to freeze predictions for the three remaining front phases together before marking any of them. Keep the same detector and tolerance. Report failures to locate a seam alongside placement errors. Check buckle visibility and real arm crossings separately. This discovery study leaves the original walk, reference approvals and game untouched.
