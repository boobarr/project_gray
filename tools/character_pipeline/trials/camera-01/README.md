# Does matching the camera preserve a prop or garment?

**Use the matching view for the next fitting test.** Silhouette overlap improved in all ten pairs. The strongest change was Mara's dress at the rear walk angle. The front reference led to a split skirt. The matched reference preserved the continuous hem. Ivo's pouch kept the rectangular belt loop and lost a spurious cross strap.

![Four rear views showing both inputs and both outputs](rear.png)

## Results

The two columns use the same gray guide, prompt, seed, sampler and denoise within each pair. The fixed reference is the colored, straight-on front view from [the original study](../assets-01/README.md). The matched reference is the same clay model photographed at the guide's exact angle. The comparison measures how well the model follows that shape when a colored view of it is available.

| Sample | Pairs | Mean overlap using front | Mean overlap using match |
| --- | ---: | ---: | ---: |
| All cameras | 10 | 90.98% | 97.63% |
| Front and rear walk cameras | 4 | 89.25% | 97.38% |
| Rear walk and back A-pose cameras | 4 | 92.14% | 97.70% |
| Earlier oblique views | 4 | 90.26% | 97.68% |

The walk and rear groups share the rear walk pairs. Mean hue error changed from 2.5° to 2.4°. Two pairs improved, seven tied and one got worse. All twenty images passed the original 78% overlap, 15° hue and 500 colored pixel screen. A pass can still hide a construction mistake. Hue also misses brightness differences, especially on the lighter brown leather.

[All measurements](summary.json) · [Pouch sheet](coin_pouch_001.png) · [Dress sheet](dress_flare_001.png)

### [Ivo's pouch](coin_pouch_001.json)

| Camera | Overlap using front → match | Detail check |
| --- | ---: | --- |
| Walk front | 92.56% → 99.51% | The matched flap follows the low curved line of stitches. The upper loop sits flatter. |
| Walk rear | 92.03% → 98.76% | The extra horizontal strap disappears. The rectangular belt loop returns. |
| A-pose back | 95.73% → 98.66% | A rounded, dangling tab becomes a square-ended loop. |
| Study A | 90.50% → 99.14% | The invented side tab disappears. |
| Study B | 87.81% → 98.78% | The arch of the flap and the low loop are closer to the sculpt. |

### [Mara's dress](dress_flare_001.json)

| Camera | Overlap using front → match | Detail check |
| --- | ---: | --- |
| Walk front | 87.67% → 95.28% | The narrow turned hem returns. |
| Walk rear | 84.74% → 95.98% | The center seam stops at the waist and the hem stays continuous. The upper body still looks front-facing. |
| A-pose back | 96.04% → 97.40% | The neckline is higher and the seam is shorter. The seam remains dark enough to read like an opening. |
| Study A | 91.58% → 96.01% | The skirt regains its edge binding. |
| Study B | 91.13% → 96.77% | The neckline, cuff and angle agree better with the sculpt. Hue error increases from 2° to 3°. |

## What this establishes

These are detached objects at five angles, with one seed per object and angle. The reference and the guide come from the same geometry. This tests pose adherence with precise reference art. It does not establish that a model can infer unseen geometry, keep a pouch on the correct hip, fit a dress to a different body or maintain continuity in motion. No walk frames were generated. The visual observations above are separate from numerical checks and human approval.

Start the next trial with the pouch on Ivo's standing figure. Hold the wearer and grip fixed. Check for a single pouch, the right hip, contact with the belt, hand occlusion, preserved face and a consistent leather value. For the dress, check that the back actually reads as a back and that the scarf and daisies stay independent. Keep Nell's exposed rose loop and profile disagreement open.

## Camera and replay details

The Godot mannequin turns the body around the vertical axis. The studio moves the camera around a fixed part. The studio therefore uses the inverse of the body's turn. The current study assumes the part's front aligns with the body's front. Each of the four walk phases must agree on the camera. The A-pose back uses the equivalent positive 180° view. Study A and B retain the original studio angles.

| View | Studio horizontal angle | Elevation |
| --- | ---: | ---: |
| Walk front | −32° | 25° |
| Walk rear | −148° | 25° |
| A-pose back | 180° | 12° |
| Study A | 36° | 11° |
| Study B | −55° | 26° |

The Beast ran one studio job and one eight-image model job per item. The [two archives](archives.json) hold the 32 new PNGs and their manifests. For each asset, the original trial supplies the fixed front, two gray guides and two previous front-conditioned results. The new trials use the same FLUX recipe and 0.61 denoise. Prompts for the new views describe the features visible from that side. Both arms receive exactly the same prompt.

Run the [offline replay](../../README.md#compare-camera-matched-references) to reproduce the measurements and sheets. The tests expand each batched branch back into the original workflow, compare the two arms and reject swapped results, altered historical inputs or a changed camera.
