# Blind character trial 01

**One of three characters passed the full technical check. None was usable without art corrections.** The three designs have distinct silhouettes. The weak points were preserving the character across poses, separating held objects from legs and cutting light details away with the background.

![Original trial frames and separate diagnostic retries](findings.png)

## Baseline

Commit `58d4cad` fixed the [protocol](protocol.md), names, seed formula and definitions before the first render. Each character ran separately on The Beast using the tools from `8a7bdef`. No manual overrides, model changes, training or cloud jobs were used in the baseline. The labels on the linked sheets indicate the frame check only. The failed frame shows its last raw candidate. Gray mannequins mark blocked jobs.

| Sheet | First try | Automatic recovery | Exhausted | Blocked | Renders | Front / rear walk | Verified set |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| [Mara](mara.png) | 12 | 1 | 0 | 0 | 14 | Fail / untested | No |
| [Ivo](ivo.png) | 12 | 1 | 0 | 0 | 14 | Pass / pass | Yes |
| [Nell](nell.png) | 0 | 2 | 1 | 10 | 11 | Untested / untested | No |
| Total | 24 | 4 | 1 | 10 | 39 | | 1 of 3 |

Of 39 requested jobs, 29 ran and 28 passed individually. The 39 renders include **10 automatic retries**. No initial isometric front image passed on the first try. Mara and Ivo exceeded the height tolerance. Nell's first attempt failed height, halo and foot checks. The elapsed times for Mara, Ivo and Nell were 208.7, 35.1 and 100.2 seconds respectively, including network and queue time. Mara waited behind an existing job. These times do not measure GPU throughput.

## Visual review

I judged the accepted front isometric cutouts at source resolution against their requested appearance. The counts describe recognizable motifs. Material, finish and ambiguous objects are noted separately. This does not establish readability on the island.

| Definition | Readable details | Minimum affected jobs among individually accepted frames |
| --- | --- | --- |
| [Mara](../../characters/mara.json) | 2 of 2. The red knotted scarf and daisies around the waist both read. | **3**. Her side view faces left against a right-facing guide. Front phases 1, 2 and 4 each fail against both others, so at least two must change. |
| [Ivo](../../characters/ivo.json) | 3 of 4. The pendant, buckle and rolled sleeves read. The two generic belt pouches do not clearly communicate an overstuffed coin purse. The buckle's finish is uncertain. | **9**. Background removal cuts into his silver hair or beard in both isometric views, side, back, all four front steps and rear step 3. The rear anchor also shows his chest and pendant. Count that frame only once. |
| [Nell](../../characters/nell.json) | 1 of 6. One brown button reads, though its material is unclear. The sleep mask loses most of its area during background removal. The spoon and basket merge into one object. The rose and heart are absent in this view. | **2**. The front anchor has the damage just described and some floor shadow. The rear anchor shows a second basket near the ground. Her separate straight-on front job exhausted all four candidates. |

At least **14 of 28** individual passes need work, before counting the rear loop discovered during follow-up. Several affected poses share a cause. A better cutout process could fix many of Ivo's frames together. No extra leg was visible in the four rejected straight-on views of Nell. All four were rejected solely for a third foot near the spoon or basket. Some also had unrelated visual defects. Ambiguous steps were excluded from the count.

## Separate diagnostic pass

The [diagnostic](diagnose.py) keeps trial inputs unchanged. Its overrides exist only in a separate in-memory definition. For the failed loop it targets the phase involved in the most failed comparisons first, breaking ties by phase order. It keeps a change only if that phase clears all its comparisons without introducing new failures. The full loop must pass before work resumes.

- [Mara](mara-diagnostic.json) required two extra candidates. Seed 1549715669 at 0.64 for front phase 1 and 0.55 for phase 2 cleared the front motion test. Her dress changed into two pieces. Rear phases 2 and 4 then showed 0.18% silhouette change against the 5% minimum. The run stopped. These rear frames were unchanged from the baseline.
- [Nell](nell-diagnostic.json) needed one extra front candidate at seed 3809643685 and 0.64. Her side view passed on resumption. All five back candidates were rejected for a possible third foot. The raw images show two boots and additional objects. Her eight walk jobs stayed blocked.
- Ivo had no technical blocker, so no manual variants were tried.

Three alternate recipes and six subsequent ordinary renders bring the total to **48 local GPU submissions**. Neither diagnostic produced a new complete set. The trial did not measure the labor needed to finish production art. Body, outfit, gait and number of details varied together. These examples cannot tell us how many traits to permit or predict overall production yield.

## Recommended next experiment

Use these same images to test background removal on pale hair and masks and distinguish a held prop from a boot. Keep the existing third-leg regression and add a real two-foot control with props. Compare the requested view with the generated anchor before spending on dependent frames. Then measure how often a pose matches its guide and keeps the outfit. Revisit training after separating generation errors from processing errors.

## Repeat the checks

Use the source at `2db6ad0` or the local `blind-01-replay-2db6ad0.zip` for these historical commands. Newer validators deliberately use separate receipts. See the [regression comparison](../../quality/README.md) to replay the same characters with the updated checks.

The [baseline audit](audit.json) records graph and evaluation IDs, validator and definition hashes, every attempted recipe, rejection reasons and loop results. The original logs and working files are under the ignored `tools/out/bakes/trials/blind-01/`. Run from the repository root with the trial cache present, or from a fresh extraction of the local replay bundle. The following commands are offline.

```powershell
python -B tools/character_pipeline/score_trial.py blind-01 mara ivo nell --sheets
python -B tools/character_pipeline/trials/blind-01/diagnose.py
python -B tools/character_pipeline/test_replay.py ivo
```

The first command checks cached guides, raw inputs, receipts and loop decisions. The second compares all three baselines against the frozen record before replaying the two diagnostic passes. The last rebuilds Ivo's set in a temporary directory and tests both raw and published file substitutions. The filmstrip and full-game recording gate still applies to any future gameplay integration.
