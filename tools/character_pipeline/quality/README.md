# Character pipeline regression report

**Three of three trial characters now pass the technical checks. All three still need art corrections.** In the [first trial](../trials/blind-01/README.md), only Ivo produced a complete set. The rerun used the same character definitions, seeds, art plans, pose guides, models and retry sequence. The definition, art and guide hashes match in the [original audit](../trials/blind-01/audit.json) and [new audit](audit.json). No frame overrides were added.

We developed these checks on the failures below. This measures regression recovery. A fresh blind trial is still needed to estimate production yield.

![Ivo's hair and rear view, Nell's mask and spoon, Mara's side view and stride](results.png)

## Rerun on The Beast

| Character and contact sheet | First try | Jobs recovered by retry | Candidates evaluated | New local renders | Front / rear loop |
| --- | ---: | ---: | ---: | ---: | --- |
| [Mara](mara.png) | 8 | 5 | 21 | 7 | Pass / pass |
| [Ivo](ivo.png) | 11 | 2 | 16 | 6 | Pass / pass |
| [Nell](nell.png) | 11 | 2 | 18 | 10 | Pass / pass |
| Total | 30 | 9 | 55 | 23 | 6 of 6 |

The 39 requested frames used 16 retry candidates. The cache supplied 32 of the 55 renders. The other 23 ran locally, including four after the first review exposed reversed poses. No training or cloud jobs ran. Bram and Tilda also passed all 26 frames and four loops using their existing renders. All sets retain `AWAITING_ART_REVIEW`.

## What changed

| Saved failure | Before | Current result |
| --- | --- | --- |
| Nine silver hair patches and one sleep mask, 3 × 3 pixels each | 1 of 90 pixels opaque | 90 of 90 opaque on the same raw inputs |
| Gap beside Nell's spoon | 0 of 50 pixels clear | 50 of 50 clear |
| Nell with two boots and visible held objects | 13 false third-foot alarms | 0 false third-foot alarms. Two detached objects and one halo in those 13 still fail independently |
| Tilda with three boots | Both rejected | Both still rejected even with the prop check enabled |
| Ivo's rear anchor shows his chest | Accepted | First two candidates rejected, third shows his back |
| Mara's left-facing profile and a reversed replacement stride | Slipped through the original and intermediate checks | Both rejected, replacements face right |
| Mara's nearly repeated steps | Stopped at the final front loop | Front and rear phase 4 each retried before publication |

The [validator](../../validate_sprites.ps1) follows smooth changes in the backdrop and floor shadow and checks the wall tint before clearing light pixels. Declaring a basket, spoon or measuring cup enables a test for a lateral shape whose color differs from the boots. Undeclared items still use the strict foot check. Large disconnected pieces fail separately. These tests cannot identify the object or confirm the correct hand.

The bake compares the head and neckline of a rear view against the front. For side views and walk frames it compares head colors against both the regular and mirrored anchor. It checks head and waist colors within each walk direction. A contact pose must differ from standing. Each phase must clear the existing 5% silhouette change threshold against all earlier phases in that direction. The final loop check still tests the wrap, opposite phases, height and foot alignment. Every candidate receipt includes the relevant anchor and prior frame hashes. Changing one of those images forces a fresh decision.

## Art review

- **Mara** turns the right way in profile, but her curls flatten and her face changes on the first stride. The daisies disappear and her head turns in the last rear step. Rear phases 2 and 3 differ by only 5.42% of the combined silhouette.
- **Ivo** keeps his hair and beard, and the rear view reads correctly. His buckle appears on the back in some steps and the number and shape of the pouches vary.
- **Nell** keeps the pale mask. The spoon takes on basket texture in the front view. The basket disappears and reappears, and some poses show an extra spoon. The rose and heart are inconsistent.

An arm or prop can move enough to pass a silhouette test while the feet barely move. The next useful check is to compare foot placement with the guide and track each authored accessory by hand or body location across all 13 views. Keep human review on the actual gait and identity. No sprite was integrated into the island.

## Repeat offline

The historical replay archive below pins the validator and guide renderer used for this report. Later source revisions rebuild the same control images under new provenance hashes. See the [turnaround trial](../trials/turnaround-01/README.md) for the next comparison.

From the repository root, run the first command for the focused checks or the second for the normal build gate. Both work from a clean checkout with Windows PowerShell and Python 3.10+.

```powershell
python -B tools/character_pipeline/test_quality.py
powershell -NoProfile -ExecutionPolicy Bypass -File tools/character_pipeline/check.ps1
```

The [41 raw inputs](raw/) are a selected set of workstation failures and controls. The [hash list](sha256.json) checks for missing, added or changed PNGs. [Sample coordinates](measure.ps1) refer to the registered 512-pixel cutouts. Each light patch needs at least 8 of 9 pixels opaque and the gap needs 45 of 50 clear. The [tests](../test_quality.py) also exercise reversed and repeated poses, a changed dress, an undeclared prop and the two genuine third-boot cases.

With the working cache present, or in an empty directory extracted from the five-character replay zip, run the following commands.

```powershell
python -B tools/character_pipeline/bake.py bram tilda mara ivo nell --verify
python -B tools/character_pipeline/test_replay.py bram tilda mara ivo nell
python -B tools/character_pipeline/score_trial.py blind-01 mara ivo nell --sheets
```

The replay rebuilt all five manifests byte for byte and rejected a swapped raw input and published image for each character. The scorer reproduced this audit and all three review sheets byte for byte in the extracted copy. The trial ID remains `blind-01` to preserve the seed calculation. Separate output hashes keep the original results intact.

To make a new verified archive from the working cache, run `python -B tools/character_pipeline/pack_replay.py bram tilda mara ivo nell`. The [local replay zip](../../out/bakes/replays/e96eae7ce7a7db09be9ca093a2d144f30ce1986a81ba23af73a20602f4aea560.zip) is git-ignored. Its filename is its SHA-256 digest. Repeating the export in reverse order produced the same bytes. The zip contains the five sets and their replay dependencies. The separate regression fixtures live in Git.
