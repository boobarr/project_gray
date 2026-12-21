# Nell’s basket and spoon

**Use the matching front or back A-pose for Nell.** After removing a duplicate spoon, seven of eight frames have evidence of both objects on their assigned sides. In rear phase three, her body hides the far hand. Keep that frame open for review. In the combined experiment, all four rear frames put the basket on the wrong side.

![Nell before and after the three proposed edits, with exact pixel masks and detail views](repairs.png)

## What changed

The two front passing poses in the combined walk had empty grips. Both new baskets come from [Nell’s front A-pose](../../attachments/fixtures/a_front.png). A polygon selects her basket and keeps it behind the existing fingers. Each target grip comes from the notch in the hand silhouette. The poses use the same donor at the same scale. In the single-reference walk, the third front pose had a spoon rising behind the shoulder and another below the hand. The edit follows the exposed upper bowl and stem to the sleeve, preserving the lower spoon. All three changes are proposals for art review.

| Source | Proposed operation | Pixels changed | Remaining concern |
| --- | --- | ---: | --- |
| [Combined, front 2](../../attachments/fixtures/CF2.png) | Hang basket behind left fingers | 2,680 | Check the handle against the moving wrist |
| [Combined, front 4](../../attachments/fixtures/CF4.png) | Hang basket behind left fingers | 2,619 | The right-hand object has a woven bowl |
| [Matching A-pose, front 3](../../attachments/fixtures/TF3.png) | Remove upper spoon | 1,836 | Check the silhouette at the sleeve seam |

Each mask covers the exact decoded RGBA differences. The tools reopen both PNGs, check the direction of every change, enforce a budget of 4% of the squared sprite height, and measure both hands again. They recheck the edited phases and any later poses that reference them, then validate both loops. All four loops passed the existing identity, silhouette and motion checks. All 104 original PNG entries in the control sets, standing designs, bibles and walks matched the previous archive byte for byte. No new rendering jobs ran.

## Where the checks stop

| Walk | Frames with both signals before | After proposals | Frames still requiring inspection |
| --- | ---: | ---: | --- |
| [Three references](combined.json) | 0/8 | 1/8 | Front 1, 3 and 4, all rear phases |
| [Matching A-pose](turnaround.json) | 5/8 | 7/8 | Rear 3 |

Scores measure the detector on its calibration examples. They give no estimate of performance on a new character. They do not certify a convincing grip or gait. Both experiments use the same saved inputs as the [turnaround trial](../turnaround-01/README.md). The only new art is the three isolated edits.

- [Combined front 1](../../attachments/fixtures/CF1.png) shows part of the basket. The checker lacks enough evidence for either object. [Combined front 3](../../attachments/fixtures/CF3.png) has a spoon off the wrist. [Combined rear 1](../../attachments/fixtures/CR1.png) shows why moving the basket between hands could damage other objects.
- [Matching rear 3](../../attachments/fixtures/TR3.png) conceals the left grip. A visible fragment of spoon also falls short of the shape check. Painting a basket here could put it in front of Nell’s body. The next useful test is comparing expected visibility from a depth render of the fitted mannequin with what the sprite actually shows.
- Reference screening happens before any new fitted walk jobs. The combined policy selects an overlapping profile and isometric anchors without hand projections. Screening blocks it for held objects. Both the front and back A-pose pass for Nell. A character without held items can use either policy. The historical trials stay available offline.
- The basket and spoon rules use the registered 512-pixel clay cutouts. They measure woven texture, a finger gap, bowl shape and a narrow handle around the projected hands. Only a known front cutout with an [authored stencil](../../attachments/stencils.json) enables these repairs. Other props, facial details, clothing and hair still need review. Nothing in this trial is promoted to the game.

## Reproduce offline

A fresh checkout can run the six [hand regression tests](../../test_hand_props.py) directly with Windows PowerShell and Python 3.10+. The normal `check.ps1` includes them. The [fixtures](../../attachments/fixtures/expected.json) pin the six views and sixteen walk frames, three output PNGs, three masks and their pixel counts. C and T indicate combined and turnaround. F and R indicate front and rear. The digit is the phase.

```powershell
python -B tools/character_pipeline/test_hand_props.py
```

With the local cache or the extracted [offline archive](../../../out/bakes/replays/e0424541129196169fddc9921fe28de029b5f53bdacaee09670183dbfd33f5c4.zip), use the following commands. Omit `--verify` to generate missing proposals from already verified walks. Use `--references` with `--policy combined` to reproduce the deliberate stop.

```powershell
python -B tools/character_pipeline/audit_props.py nell --references --policy turnaround
python -B tools/character_pipeline/audit_props.py nell --policy both --verify --sheets
```

To rebuild the archive from the project and test recovery, run these from the repository root. The export checks the extracted copy offline. The second command starts from only raw renders, guides and their receipts in a temporary workspace. It compares rebuilt records, masks and candidate PNGs with the archive and checks rejection of a swapped profile. If a re-export prints a different path, use that path for the second command.

```powershell
python -B tools/character_pipeline/pack_replay.py mara ivo nell --bibles --also-turnaround nell --props nell
python -B tools/character_pipeline/test_bible_replay.py tools/out/bakes/replays/e0424541129196169fddc9921fe28de029b5f53bdacaee09670183dbfd33f5c4.zip
```

The ZIP stays local under the ignored replay directory. The two audit records, review sheet, fixtures and source are tracked here. See the [authoring guide](../../README.md#check-held-objects) for new characters.
