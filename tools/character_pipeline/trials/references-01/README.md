# Approving walk references

**Use the matching A-pose for Ivo and Nell.** The original back views showed an extra pouch and an extra flower. Each first retake removed the duplicate. Their other five raw references and five cutouts per character stayed byte-identical. The Beast ran two jobs on its Windows RTX 5080 after its queue cleared. No walk jobs, cloud jobs or laptop GPU work ran.

![Back-view references before and after the retakes](retakes.png)

These are candidate references awaiting human review. Each pair below shows the actual model inputs above the cutouts. Approving a route allows those inputs to condition a walk. It cannot approve the resulting animation for the game.

| Review | Original screening | After back retake 1 | Inspect before approval |
| --- | --- | --- | --- |
| [Ivo, matching A-pose](ivo-retake-turnaround.png) | Two pouches in back | [Ready for review](ivo-retake-turnaround.json) | Pouch shape, belt and rolled sleeves |
| [Ivo, combined](ivo-retake-combined.png) | Two pouches in back and in the front isometric | [Blocked by the front isometric](ivo-retake-combined.json) | The back retake cannot correct the standing design |
| [Nell, matching A-pose](nell-retake-turnaround.png) | Flower on each side in back | [Ready for review](nell-retake-turnaround.json) | The new back flower is red. Her front flower is purple. The front cutout loses part of the smile that is intact in the raw image. Check the basket and boots too. |
| Nell, combined | Back flower and three unreliable grip views | Blocked by the right-facing profile and both isometrics | Projected hands overlap in profile. Both isometrics lack reliable grip coordinates. |
| [Mara, combined](mara-combined.png) or matching A-pose | [Ready for review](mara-combined.json) | No retake needed for screening | Daisy chain, loose belt and scarf across views |

## What stops a live run

- The [reviewer](../../reference_review.py) verifies the book without generating walks. It computes the ordered references for all eight phases. A conflict in a rear view blocks the first front submission. An unselected profile does not block a route that never uses it.
- The [artwork checker](../artwork-01/README.md) measures the four A-poses against their own wardrobe layers. A standing isometric has no exact depth mask. The duplicate check looks for positive evidence on both sides in all four search windows at the same camera angle. It cannot infer that an item is missing from an isometric. Ivo's front isometric has two visible pouches in every window.
- A clean screen leaves a human decision outstanding. A changed raw file, cutout, book, input policy, ordered route, layer report or checker version cannot reuse the decision. Every live run verifies both directions again and copies only the approved raw files into temporary storage for conditioning. Local decision records detect accidental edits and substitutions. They do not authenticate the person typing a name.
- A targeted retake changes the seed of the requested view. For a hip or temple item its prompt specifies the anatomical and projected side. The original book and every other view are retained. Rerunning the same take resumes existing work. These are full view replacements, so other details can change within that view.

## Reproduce offline

From a fresh checkout the following command checks all [ten route and book combinations](expected.json), including withdrawal, stale decisions and refusal before the first live job. It uses the [raw images and replacement cutouts](references.zip), the [previous cutouts](../artwork-01/archives.json) and the [wardrobe archives](../wardrobe-01/archives.json). Test approvals live only in temporary directories.

```powershell
python -B tools/character_pipeline/test_reference_review.py
```

With the verified local cache, regenerate the selected review sheets with these commands. The last command deliberately returns 2 for the conflicting isometric. The CLI never records human approval when generating a sheet.

```powershell
python -B tools/character_pipeline/reference_review.py ivo --policy turnaround --retake a_back=1 --sheet
python -B tools/character_pipeline/reference_review.py nell --policy turnaround --retake a_back=1 --sheet
python -B tools/character_pipeline/reference_review.py mara --policy combined --sheet
python -B tools/character_pipeline/reference_review.py ivo --policy combined --retake a_back=1 --sheet
```

The updated bible code changes the book's source hash. To rebuild records from an older cache, run `bible.py` with `--cached` and the exact original options before `--verify`. We rebuilt all four old walks and compared the saved frame hashes to the original experiments. The old books, hand edits and flower proposals remain separate. See the [full authoring procedure](../../README.md#approve-the-walk-references) for new art, manual decisions and withdrawal.
