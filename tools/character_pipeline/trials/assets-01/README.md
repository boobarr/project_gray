# How much does an isolated front view help?

**Keep the sheets. Use the front view selectively.** Mean silhouette overlap rose from 86.3% to 88.5% across the six pairs. Mean hue error fell from 7.5° to 5.7°. Five pairs improved on each measure, with four improving on both. Every render cleared the numerical screen, including roses with a prominent loop sticking out above the petals. A human still needs to inspect construction and placement.

These are proposed parts for a clay character, rendered on The Beast. Each part has one shape, a painted surface, a mounting rule and a small set of details that should survive a change of view. The art in the bottom row of each sheet comes from the [earlier character references](../references-01/README.md). Those pictures show where a part would go and where earlier art disagrees with it. They predate these designs.

| Candidate sheet | What should stay fixed | What to inspect on the wearer |
| --- | --- | --- |
| [Nell's temple rose](flower_rose_001.png) · [measurements](flower_rose_001.json) | One dusty rose bloom on the right temple, with a low loop on the band | In front, the rose is 25.3% of hair width and 23° from the base hue. The back is partially visible. The left profile shows a clear flower even though only 6.8% of the proposed mount projects into view. The 152 petal-colored pixels do not overlap that projection. Check the side and band. |
| [Ivo's coin pouch](coin_pouch_001.png) · [measurements](coin_pouch_001.json) | One curved, stitched flap and a broad loop on the right hip | The front and back patches measure 38.2% and 31.2% of belt width. The angled view shows a second pouch. The existing leather has different seams. |
| [Mara's flared dress](dress_flare_001.png) · [measurements](dress_flare_001.json) | A cobalt shell with short sleeves, open neck, narrow hem and a center back seam | Skirt widths are 53.8%, 53.3% and 45.0% of cutout height. The scarf and flowers must remain independently removable. Inspect where the sleeves meet the arms and the hem meets the knees. |

All three items are candidates. The scale bands and swatches are proposed art choices. A passing patch check only covers the visible material and its size. The checker cannot judge the beauty of a fold or whether a different seam looks right.

## What the comparison tests

The studio renders one colored three-quarter view and six orthographic views from the same model. It also produces two unpainted views reserved for pose guides. Each pair uses the same prompt, seed, sampler, clay model settings, denoise of 0.61 and gray target. One arm receives the colored front view as an additional image. Neither receives an image of the wearer. This isolates the effect of supplying one extra view.

[Open all twelve renders at full size](pairs.png)

The first number in each comparison uses text and a gray guide. The second adds the colored front view.

| Item and camera | Silhouette overlap | Hue error | Visual check |
| --- | ---: | ---: | --- |
| Rose, 36° right | 79.00% → 84.65% | 14° → 12° | The spiral is closer to the design. The loop sticks out above it. |
| Rose, 55° left | 86.88% → 85.24% | 13° → 10° | The center fills in and the loop appears beyond the outer petals. Both roses are too pale. |
| Pouch, 36° right | 90.01% → 90.50% | 5° → 2° | The stitches follow the curved lip more closely. Both versions invent a side tab. |
| Pouch, 55° left | 83.87% → 87.81% | 6° → 4° | A usable belt loop replaces a flat strip. The arch returns to the flap. |
| Dress, 36° right | 90.93% → 91.58% | 3° → 4° | The cloth is smoother. The narrow turned hem is hard to see in both versions. |
| Dress, 55° left | 87.37% → 91.13% | 4° → 2° | The turned hem returns and the strong horizontal waist seam disappears. |

![Two matched trials per item](pairs.png)

For the next test, start with the pouch and dress. Compare the front view to a camera-matched view while holding the fitting and seed fixed. Inspect the shape of the belt loop, number of pouches, stitching, hand occlusion and hem. For the rose, separate the mounting loop from the visible petals before another trial. Resolve Nell's profile discrepancy before asking for a walk. Keep the prior character approval gates in place.

## How to read the numbers

Overlap is the area shared by the generated colored pixels and the gray target divided by the area covered by either. The gray target is measured against its flat paper. Generated pixels must have at least 128 alpha and a difference of at least 24 between the highest and lowest RGB channels. A tinted background can inflate the area. Pale highlights can disappear. Hue error is the median circular distance to the base swatch in degrees. This omits brightness and saturation. The audit includes median RGB as a second way to spot drift.

The preselected screen requires at least 500 colored pixels, 78% overlap and a hue error of 15° or less. The sign of a change is more informative here than the pass count. High overlap can coexist with an extra fastener, a lost seam or a visible mounting loop. There is one seed at each of two angles per object. These are detached items. Performance on a moving character remains untested.

## Reproduce the study

Use the [offline commands and review procedure](../../README.md#review-an-accessory-or-garment). The [catalog](../../asset_library/catalog.json) records the draft decisions. [Archive hashes](archives.json) pin the 39 studio and model outputs plus manifests. The earlier [artwork](../artwork-01/README.md) and reference trials provide the nine fitting crops. No walk references, walks or playable assets were approved or replaced.
