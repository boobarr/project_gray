# Character bible and fitted mannequin trial

**The A-pose helped. The most useful references depended on the character.** Mara kept her curls through the first stride. Ivo stopped wearing a buckle on his back. For Nell the cleanest result came from using just the matching front or back A-pose for each step. All three sets still need human art review.

![Turnarounds for Mara, Ivo and Nell](turnarounds.png)

## What we compared

We used the same three character definitions as the [previous regression run](../../quality/README.md). We confirmed that all five standing views used the same raw renders and that the original control sets reproduced all 39 published PNGs byte for byte. The new procedure can also start from the five standing views alone.

Each turnaround has four separately rendered views. The front and back guides hold the arms out 43 degrees from vertical. The two profiles use the same pose seen from opposite sides. We checked the width of the front and back silhouettes against the projected hands and compared the profiles with the character's boot dimensions, head colors and clothing. The profiles have less visible arm separation because the arms overlap in projection. The review sheets expose misplacements that passed these tests.

The first walking experiment used the isometric view, the front or back A-pose and the profile facing the direction of travel. It also added physical guides for the accessories, fitted the head shape and omitted chest-only details from rear prompts. We kept the original seeds, walk joints, camera angles, sampler settings and bounded walk retries. These changes were tested together, so the results cannot isolate the contribution of the A-pose by itself.

For Nell we repeated the same fitted walk experiment with only the matching A-pose as the image reference. The isometric view still served as a validation anchor. This isolates the choice of reference images on one character. We chose the extra test after reviewing the combined result.

## Results

| Review | A-pose candidates for 4 views | Walk candidates for 8 frames | First-try walk passes | Both loops |
| --- | ---: | ---: | ---: | --- |
| [Mara, three references](mara.png) | 5 | 9 vs 12 original | 7 vs 5 | Pass |
| [Ivo, three references](ivo.png) | 4 | 8 vs 8 original | 8 vs 8 | Pass |
| [Nell, three references](nell.png) | 10 | 13 vs 10 original | 4 vs 7 | Pass |
| [Nell, matching A-pose only](nell-a-pose.png) | Reused | 14 vs 10 original | 4 vs 7 | Pass |

In total the three-reference walks used 30 candidates for 24 frames, the same count as the original walks. First-try passes fell from 20 to 19. Creating the reusable turnaround cost another 19 candidates for 12 views. The full investigation used **84 local submissions**, including 21 exploratory candidates outside the retained recipes and 14 for the extra Nell comparison. No cloud GPUs or training were used. Render counts do not measure GPU time, especially when the number of image references changes.

### Visual review

- **Mara** kept the daisy belt and hair more consistently. Her head stayed turned away in the final rear step. Her profile still changes the skirt and daisy pattern, and the belt grows a loose loop in some frames.
- **Ivo** had a visible rear buckle in the second and fourth control steps. None of the four experimental rear frames shows it. He still gains or loses a pouch between views. Some passing poses resemble standing.
- **Nell** has a clear spoon in her anatomical right hand and a basket in her left in the [front A-pose](nell-reference.png). The [projected detail sheet](nell-details.png) compares the requested placements with the raw front image. The basket is missing in the left-facing profile, and the right-facing view shows a misplaced basket. The cutout also loses part of her white smile.
- In the three-reference run Nell's heart patch is present throughout the front walk, but the basket is visible in only two of four front steps. The rear walk puts the basket on the wrong side and sometimes adds a second spoon. With only the matching A-pose, the basket is visible on the requested side in four of four front and three of four rear frames. It is obscured or absent in rear phase 3. Her spoon still doubles in front phase 3 and the rose changes sides.

![Nell's original walk and the matching A-pose experiment](nell-a-pose.png)

The immediate production risk is conflicting references. Inspect each view for the correct hand, occlusion, garment details and face before reusing it. Compare the rendered grip and object with the projected hand on the mannequin. A single accepted picture with an extra spoon can propagate it to many steps. The next experiment should reject or repair that individual attachment before generating the walk. The current checks do not prove object identity, the correct grip or a natural gait.

## Reproduce offline

The [audit](audit.json) records source plan hashes, reference routing, attempt counts, loop measurements and the output IDs. The [local replay archive](../../../out/bakes/replays/dc8419303e52d08e527e956d3d85680391aad316997c6e5cb2491c0e5e51a7ec.zip) contains the selected raw candidates, evaluated images, manifests and source. The archive is ignored by Git. Extract to a short empty path or run from the project with this cache.

```powershell
python -B tools/character_pipeline/bible.py mara ivo nell --verify --walks --sheets --compare
python -B tools/character_pipeline/bible.py nell --verify --walks --sheets --compare --policy turnaround
```

The following command rebuilds the bundle from the project cache and checks a fresh extraction before publishing it.

```powershell
python -B tools/character_pipeline/pack_replay.py mara ivo nell --bibles --also-turnaround nell
```

For a deeper regression check, run the following from the matching source checkout. It copies the current code into a temporary workspace and restores only guides and raw renders from the archive. It builds all three character bibles and their walks before the original control animations exist. It compares the regenerated records byte for byte, checks available PNGs against the originals and substitutes a right profile for a left profile to confirm verification stops. The test never changes the source cache.

```powershell
python -B tools/character_pipeline/test_bible_replay.py tools/out/bakes/replays/dc8419303e52d08e527e956d3d85680391aad316997c6e5cb2491c0e5e51a7ec.zip
```

See the [authoring instructions](../../README.md) for generating a new character. All output here is offline review material. The production scene still uses the original villager.
