# Character pipeline

The first offline step turns one JSON file per villager into a character profile, a list of planned art jobs and an example decision. It runs locally with Windows PowerShell and Python 3.10+ on PATH, using the Python standard library. It does not train a model, contact The Beast, render images or start the game.

## Run from the repository root

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/character_pipeline/check.ps1 -Write
```

Omit `-Write` to check without publishing. Both modes verify the reference files, run the regression tests and validate every character. A failed check exits nonzero. The tests use a temporary directory under `tools/out/`.

The write step saves one `character.json` per villager under `tools/out/characters/<id>/<sha256>/`. The folder name is the digest of the exact output bytes. Reruns check existing files before reusing them. Changed inputs produce a new version. A damaged file stops the build. Keep previous versions for comparisons.

For the full portability test, run `python -B tools/character_pipeline/test_portability.py`. It copies only the pipeline and golden prompt file to a temporary workspace. A damaged guide and an invalid character must each prevent publication. The test then adds a valid character, compiles twice and compares the output bytes against the originals.

## Author a character

Start with [Bram](characters/bram.json) or [Tilda](characters/tilda.json). They double as regression examples. For a new character, copy one into `characters/` and change the filename, `id` and `name`. Use a lowercase ID that matches the filename stem. Choose a new `art.seed` and start with empty `art.overrides`. Each definition owns the following choices.

| Input | Use |
| --- | --- |
| `body` | Mannequin dimensions in the guide renderer's world units. The values describe individual parts. There is no separate height or head ratio to keep in sync. |
| `appearance` | Skin, hair, face and clothing text for prompts. The shell controls the mannequin garment. A skirt needs its length and two radii. |
| `soul` | Map each chosen trait to a visible detail from [choices.json](choices.json). The trial uses equal numbers of sins and virtues with a minimum of one each. Leave untouched pairs out. |
| `mannerisms` | Select a walk from [poses.json](poses.json) and a greeting from the choices file. Any body can use either walk. |
| `desire` and `attachments` | Select one desire and lists of things the villager loves and fears. Either list can be empty. |
| `art` | Default seed and explicit exceptions by frame ID. The examples retain the three historical walk exceptions, including Tilda's seed 404. |

## Read the results

- `profile` contains the proposed character data for future gameplay. No Godot scene reads it yet.
- `apple_example` gives the candidate responses when a villager with an apple sees a hungry neighbour. The rule table filters by required facts and ranks the remaining responses by total matched facts, breaking ties in file order. The selected response and matching facts are visible for review.
- `art_plan` contains the mannequin, camera, poses and ordered render jobs. Each character gets five standing views followed by four front and four rear walk phases. Anchor IDs always refer to an earlier job. Left-side poses supply mirrored right-side poses. The plan uses [golden model defaults](../golden_prompts.json) with the archived trial's six steps at 512 × 512.
- `art_sha256` covers only the art plan. Changing the greeting or desire can change the example decision while keeping this digest identical. `inputs` records digests of the parsed JSON used by the compiler.

The trial uses dimensions from the last saved guide renderer and a 25° island elevation for both poses and prompts. The cues, pairings and behavior rules are editable design examples. The historical renders predate these choices. Matching old seeds and denoise values does not imply identical pictures.

## Bram and Tilda reference

This folder preserves the December 19 clay experiments from the local `tools/out/bible_proof/` directory. The game still uses a placeholder villager. The old point values are historical examples. See the [current creator proposal](../../docs/character-creation.md).

### Check the saved material

Run this read-only check from the repository root. It works offline without Godot, ComfyUI or the ignored output directory.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/character_pipeline/verify_reference.ps1
```

- [renders.csv](reference/renders.csv) lists the ten standing views and sixteen walk frames. Paths are relative to `reference/`. Seeds, denoise values, step counts and input filenames came from the raw PNGs' embedded ComfyUI prompts. The raw files retain the full graphs. Anchor paths resolve the filenames within each character's folder.
- The [Bram](reference/bibles/heavy_mohawk/character_bible.json) and [Tilda](reference/bibles/tall_braids/character_bible.json) descriptions use relative anchor paths. The 26 matching pose guides are stored alongside the raw art. The original graphs identify inputs by name alone, so the exact historical bytes of the uploaded guides are uncertain.
- `matted_sha256` records the observed output for each walk frame for a later comparison. Generated mattes and previews remain in the original output tree. The offline check verifies the archived files and input links. It does not run generation or assess animation quality.
- [source](reference/source/) holds the six original proof files as inert text. They include hardcoded paths, generation calls and output overwrites. Keep them as historical evidence. The separate [bench](../beast_bench.ps1) and [validator](../validate_sprites.ps1) had local edits when this reference was captured.

### Decisions to retain

Tilda's [third front walk frame](reference/walks/tall_braids_front/raw/f3_contact_R.png) matches candidate 404 byte for byte. Its seed is 404 and its denoise is 0.64. The retry schedule for seed 101 only tries 101, 138, 175 and 212. Preserve an explicit frame choice when rebuilding.

The guide renderer was edited after the saved guides. Its Tilda leg length is 1.22 while the character file says 0.84. Its camera elevation is 25 degrees despite the `iso35` filenames. Keep the saved guides until a single specification can reproduce the intended proportions and camera.

The walk script can continue after failed validation. Future production runs must keep failed candidates separate from accepted frames. The standalone showcase draws its own grass and shadows. Only the production island can establish gameplay sign-off.
