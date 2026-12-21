# Wardrobe visibility across 36 poses

**A visible belt can have a completely hidden buckle.** Ivo's fitted belt shows through all four rear walk steps, but the buckle and pendant have zero exposed pixels in those same views. Nell's heart patch and buttons disappear from behind while her rose stays partly visible. Those are different expectations for the same pose.

This is an offline art review tool. Each sheet pairs the existing turnaround art with color-coded mannequin surfaces, followed by the four A-poses and eight walk phases as a table. Each percentage is the share of that layer's projected pixels nearest to the camera. The measurements apply to the guide. The generated art still needs its own review.

| Character | Independent layers | What to check | Replay |
| --- | ---: | --- | --- |
| [Nell](nell.png) | 13 | The rose is on the right temple. The back view exposes about 32% of the modeled rose and none of the mask. Check the rose's side and the number of flowers in the art. | [Nell archive](nell.zip) |
| [Ivo](ivo.png) | 12 | Rear walk coverage of the belt ranges from 25% to 31%. The purse ranges from 23% to 84%. Check for an extra pouch in the rear reference. | [Ivo archive](ivo.zip) |
| [Mara](mara.png) | 9 | The modeled daisy chain shows only 11% to 23% during the walk. The scarf remains over 60% visible. Review the two details independently. | [Mara archive](mara.zip) |

![Nell's A-pose reference images and expected visibility by pose](nell.png)

## What the pass preserves

- The [data exporter](../../studio/export_wardrobe.gd) uses the original rig, adds one fitting at a time and records the new shapes. Both sleeves, the pieces of the scarf and all 13 hair shapes for Mara stay with their respective selections. The strap and front buckle have their own labels. The checker rejects a missing part, pose or landmark.
- All 36 exports matched the prior landmark and height records. Nell's two hands and two props have exactly the same projected and exposed pixel counts in all 12 views as in the [original grip pass](../visibility-01/README.md). No art was overwritten or approved.
- The Windows RTX 5080 workstation rendered 36 poses and returned 240 diagnostic PNGs. The first front pose was reused. The run recovered from a timeout after submitting Mara's fourth front step by using its existing ticket. There were no laptop GPU renders, diffusion jobs, paid calls or game changes.
- The [offline tests](../../test_wardrobe.py) recheck the [archive hashes](archives.json), layer assignments, visibility counts and depth order. A separate data-only Godot check exercises the geometry of all 28 catalog selections. GPU evidence covers the three characters above.

## Using the masks

Each archive contains `geometry.json`, `visibility.json` and a folder per pose. Find the surface in `visibility.json` under `layers`. Its `plane` and `channel` identify the depth byte in a `depth_N.png`. A value above zero marks every projected pixel of that layer. Its `color` in `ownership.png` marks only the exposed pixels. Subtract the exposed mask to isolate what is behind other surfaces. The `occluded_by` counts identify those surfaces.

The nearest depth comes from the channel named in `composite`. A nonzero byte decodes to `2 × (value − 128)` projected pixels toward the camera relative to the target. The [shader](../../visibility/wardrobe.glsl) resolves the front surface before quantizing depth. Stripes in `cutaway.png` reveal covered fittings. The raw depth channels preserve every layer when several overlap.

The top uses the mannequin's torso and upper arms. Pants use the leg shapes. A skirt uses its own flared shell. Boots and hands stay separate. These are surface groups on a fitted guide. They cannot reconstruct the body under a garment or distinguish a shirt from overalls on the same surface. A hair description with no matching shape has no hair layer. Exact duplicate fitting geometry is reported as shared because its depth alone cannot establish which item is in front.

![Ivo's belt and buckle measured independently](ivo.png)

![Mara's hair, top, skirt, waist chain and scarf](mara.png)

## Reproduce offline

From a fresh checkout, run `python -B tools/character_pipeline/test_wardrobe.py`. This replays the three archives without a GPU, Godot or the original render cache. For a single character, run the following command from the repository root.

```powershell
python -B tools/character_pipeline/visibility_pass.py nell --wardrobe --verify tools/character_pipeline/trials/wardrobe-01/nell.zip
```

See [the authoring steps](../../README.md#check-hair-clothing-and-accessories) to run a new character, regenerate sheets or check catalog coverage.
