# How much of Nell’s basket should we see?

**The basket should almost disappear in the third rear step.** The body hides all 799 pixels of the left grip and 2,677 of 2,769 pixels of the basket on the fitted mannequin. Keep the basket behind her. The spoon is a separate question. Its predicted visibility is 83.3%, so the inconclusive spoon check still calls for inspection.

![Solid visible surfaces, striped hidden regions and both sets of original art](review.png)

The orange basket belongs in Nell’s left hand. The teal spoon belongs in her right. Gold and blue mark the corresponding hands. The striped view reveals the projected shape behind nearer surfaces. The art columns use the original cutouts before [the isolated edits](../attachments-01/README.md).

## Evidence from the walk

| Phase | Basket visible | Spoon visible | What this changes |
| --- | ---: | ---: | --- |
| Front 1 | 43.7% | 84.7% | Partial basket coverage is plausible. Review the spoon independently. |
| Front 2 | 90.8% | 84.8% | The empty left grip in the combined walk is a credible omission. |
| Front 3 | 90.6% | 84.2% | A second spoon remains a conflict. |
| Front 4 | 90.9% | 84.5% | The second empty left grip deserves review too. |
| Rear 1 | 90.7% | 85.1% | Expect the basket on Nell’s left. |
| Rear 2 | 79.4% | 84.7% | Expect most of the basket to show. |
| Rear 3 | 3.3% | 83.3% | The far grip is entirely hidden. Avoid drawing the basket over the body. |
| Rear 4 | 90.6% | 85.1% | Expect the basket to reappear. |

The [combined](combined.json) and [matching A-pose](turnaround.json) reports keep the observed status of each item alongside its expected visibility, both before and after the earlier proposed repairs. A wrong hand or duplicate still requires review even if the expected object is hidden. None of the four wrong-hand rear poses in the combined walk is excused. These measurements describe the fitted geometry. The generated character can deviate from it, especially around a swinging spoon.

## How the layers work

The [data exporter](../../studio/export_layers.gd) runs the existing pose builder using the project’s private Godot in data-only mode. It exports sphere, capsule and tapered cylinder parameters and camera transforms. All projected landmarks and heights must match the previously verified guides. There is no game launch or local viewport capture. The [remote shader](../../visibility/layers.glsl) intersects orthographic rays with those analytic shapes at 512 × 512. The original guides use polygon meshes, so silhouette edges can differ slightly. Hair, clothing and the torso share one body layer in this pass.

Each pose has four PNGs. Camera depth increases toward the viewer. Zero marks empty space. Decode a nonzero byte as `2 × (value − 128)` in projected pixels relative to the camera target. The shader resolves overlap at full precision before packing the depths.

| Image | Red | Green | Blue |
| --- | --- | --- | --- |
| `body_depth.png` | Body excluding hands and held items | Left hand | Right hand |
| `prop_depth.png` | Left prop | Right prop | Nearest surface across all five layers |

`ownership.png` records the visible surface at each pixel in flat colors. `cutaway.png` is the striped review view. To recover the full silhouette of a layer, threshold its depth channel above zero. For the exposed portion, use its color in the ownership map. The [checker](../../visibility/Measure.cs) verifies the masks against the maximum depth and the grip and item landmarks. It counts which nearer surfaces hid each object.

The [comparison](../../visibility/compare.py) treats less than 10% coverage of both object and grip as likely occlusion. It marks other appearances below 60% object or 30% grip coverage as partial. These are conservative review thresholds from one character. They never approve an edit, relax a reference check or change a game asset.

## Reproduce offline

The [frozen archive](nell.zip) contains the geometry, all 48 PNGs and their receipts. It omits worker tickets and executable files. From the repository root on Windows, run either command without Godot, network access or a GPU.

```powershell
python -B tools/character_pipeline/visibility_pass.py nell --verify tools/character_pipeline/trials/visibility-01/nell.zip
python -B tools/character_pipeline/test_visibility.py
```

The original run used The Beast’s Windows RTX 5080 for all 12 poses. Three preliminary graphics jobs tested the interface and the rear pose. The first multi-output attempt returned blank secondary images because the [ComfyUI GLSL node](https://github.com/Comfy-Org/ComfyUI/blob/master/comfy_extras/nodes_glsl.py) discovers outputs by their `fragColorN` names. The corrected rear pose and its repeat agreed byte for byte. No diffusion, training, paid cloud jobs or laptop GPU renders were involved. For another run, see [the authoring instructions](../../README.md#render-visibility-layers).
