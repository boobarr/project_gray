# One removable coin pouch for Ivo

The original front isometric painted a pouch on each hip. The fitted version has **one on Ivo's right hip**. It sits on screen left in front and screen right from behind. Remove the pouch and contact shadow to recover the clean body layer, including the belt and buckle.

![Six views of the same chestnut pouch on Ivo](standing.png)

[Before and after at the waist](fitting.png) · [Arm, body and palm coverage](occlusion.png) · [Layer archive](layers.zip) · [Measurements](study.json)

## What changed

The inputs are the [standing cutouts from Ivo's retake review](../references-01/ivo-retake-turnaround.json), including the replacement back, and [coin_pouch_001 revision 1](../assets-01/README.md). The camera study established that a matching angle helped the silhouette. For this fitting The Beast rendered the same colored clay sculpt directly at six angles in one job. No model regenerated Ivo or interpreted the accessory.

I marked a mounting point on the belt in each 512 px cutout. The [registration file](../../asset_library/ivo_hip.json) also records foreground contours and the edges of the old pouches. The compositor rebuilds the hidden waist from neighboring cloth and belt pixels. The reconstructed areas are estimates. Look closely at the trouser edge and belt on the empty body before reusing that layer.

![Original, reconstructed body, projected accessory and fitted result at the same scale](fitting.png)

The sculpt faces 56 degrees toward Ivo's right from straight ahead. I used 28 pixels per model unit and a 72 px frontal belt width. The compositor projects the opening of the rear loop onto each belt point. It uses the projection of the same 3D point even where the loop is hidden. The camera angles below are relative to the pouch.

| Standing view | Yaw / elevation | Belt point (x, y) | Contact pixels | Visible / projected | Visible share | What covers the rest |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Front | 56° / 12° | 222, 254 | 42 | 1,444 / 1,444 | 100% | — |
| Right side | −34° / 12° | 251, 240 | 49 | 1,149 / 1,615 | 71.1% | Forearm |
| Back | −124° / 12° | 288, 257 | 49 | 975 / 1,398 | 69.7% | Body |
| Left side | 146° / 12° | 254, 242 | 18 | 68 / 1,567 | 4.3% | Body |
| Front angle | 24° / 25° | 232, 270 | 49 | 1,631 / 1,631 | 100% | — |
| Rear angle | −92° / 25° | 280, 281 | 38 | 771 / 1,132 | 68.1% | Forearm |

Coverage counts projected pixels with alpha at least 128. Contact counts the intersection of the projected pouch and leather-colored body pixels in a 7 × 7 square around the mount. The minimum is 12. This checks alignment in the image. Physical threading, collision and motion remain untested.

## Independent checks

- **Side and count.** The existing [wardrobe projections](../wardrobe-01/README.md) supply search windows independently of the fitting contours. Each front and rear isometric is sampled in four phase windows at its angle. The four windows all sample the same standing picture. The front angle's unwanted side dropped from 371–501 leather pixels to 2–28. The intended side retained 578–767. All four agree at the existing 150-pixel threshold. The back and rear angle also pass on the correct side. Profile windows are ambiguous, so the profiles use coverage checks.
- **Leather.** I compared the studio render and the complete projected pouch at each angle using the [component inspector](../../asset_library/Component.cs) in `studio` mode over the full frame, with base color `#683C32`. The median hue error was 1° in each projection. Resizing changed each median RGB channel by at most one level out of 255. Lighting still varies by angle. The front isometric reads lighter (`#673F34`) than the rear (`#533129`). The saved hashes preserve those exact samples on replay.
- **Wearer.** Across the six cutouts, zero pixels changed outside the waist windows or inside the protected arm and hand traces. That includes the face, hair and pendant. All six exported layer stacks reproduced the saved results pixel for pixel.
- **Hands.** The standing forearms cover 466 pixels in the right profile and 361 at the rear angle. None of the palms cross the pouch in these poses. To test that case separately, I shifted the right palm 15 pixels right and 45 up over the loose pouch. It covered 781 pouch pixels with zero changed palm pixels. Neither diagnostic image enters a fitted sprite.

![Measured coverage and a separate synthetic palm crossing](occlusion.png)

## Reuse and replay

[Download the 44 PNG layers and manifest](layers.zip) or [the six studio renders and receipt](pouch-views.zip). Both archives have [recorded hashes](archives.json). Each view has its own directory. All layers share the full 512 × 512 coordinate system.

| File | Use |
| --- | --- |
| `body.png` | Ivo without the accessory or its contact shadow |
| `projected.png` | The whole projected pouch before coverage |
| `pouch.png` | The accessory prepared for its position in the layer stack |
| `shadow.png` | Removable contact shading, including a small edge correction in the left profile |
| `fit.png` | Reassembled result |
| `coverage.png` | Green for visible, orange for behind the arm, blue for behind the body |
| `changes.png` | All pixels differing between the original cutout and the fitted result |

Composite from bottom to top in the manifest's `order`. Use body, shadow, pouch in five views. In the left profile use pouch, body, shadow so the body covers the far hip and its partially transparent edges. The two extra files under `a_right` are `palm.png` and `palm_check.png`.

Run from the project root on Windows.

```powershell
python -B tools/character_pipeline/pouch_study.py --trial --sheet
```

The [pipeline guide](../../README.md#fit-a-pouch-to-ivo) covers local exports and studio runs. Replay checks the original inputs, reconstructs the fitting, repeats the artwork measurements and compares both rebuilt archives. It keeps the original character and asset reviews unchanged.

**Decision pending.** This is a standing study. The sockets and contours belong to these six pictures. The next useful test is a single archived mid-stride pose, with the belt point predicted from landmarks before any hand correction. Measure the error and inspect the forearm before extending this to a walk cycle.
