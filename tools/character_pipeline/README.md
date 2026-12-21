# Character pipeline

Each villager has one JSON definition. The offline compiler turns it into a profile, a list of art jobs and an example decision. The asset tools can then generate and check a candidate set of 13 transparent sprites. Nothing here changes the island or trains a model.

The [first blind production trial](trials/blind-01/README.md) covers Mara, Ivo and Nell. Keep their original definitions unchanged when reproducing the baseline. The report includes blocked jobs, visual failures, the limited follow-up and offline replay instructions.

The [regression report](quality/README.md) compares the same characters after hardening. It includes the before and after images, remaining art defects and steps to reproduce the results. The normal offline check now verifies 41 real workstation inputs by hash and tests their cutouts, held props, view direction, clothing and motion.

The [turnaround trial](trials/turnaround-01/README.md) compares walks with and without a four-view A-pose reference. Nell also has a separate comparison using just the matching A-pose.

The [held object trial](trials/attachments-01/README.md) adds 22 registered cutouts and three proposed repairs to the offline regression suite. It shows the original art, exact change masks, hand details and unresolved frames.

The [artwork comparison](trials/artwork-01/README.md) uses the [wardrobe layers](trials/wardrobe-01/README.md) to check the saved sprites. It covers four walks, catches conflicting reference details and isolates two possible repairs to Nell's rose.

The [component study](trials/assets-01/README.md) separates an accessory or garment from the villager wearing it. See [the studio commands](#review-an-accessory-or-garment) to reproduce the sheets and the paired reference test.

## Run from the repository root

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/character_pipeline/check.ps1 -Write
```

Use Windows PowerShell and Python 3.10+ on PATH. Omit `-Write` to check without publishing. Both modes verify the reference files, run the regression tests and validate every character offline. A failed check exits nonzero. Tests use a temporary directory under `tools/out/`.

The write step saves one `character.json` per villager under `tools/out/characters/<id>/<sha256>/`. The folder name is the digest of the exact output bytes. Reruns check existing files before reusing them. Changed inputs produce a new version. A damaged file stops the build. Keep previous versions for comparisons.

For the full portability test, run `python -B tools/character_pipeline/test_portability.py`. It copies the pipeline, validator, engine version and golden prompt file to a temporary workspace. A damaged guide and an invalid character must each prevent publication. The test then adds a valid character, compiles twice and compares the output bytes against the originals.

## Review an accessory or garment

Start with the [three candidate sheets and the paired images](trials/assets-01/README.md). Run these commands from the repository root to rebuild and check the trial on Windows without a model, a graphics worker or an existing cache.

```powershell
python -B tools/character_pipeline/asset_study.py --trial --sheet
python -B tools/character_pipeline/asset_study.py --trial --verify
```

Pass a single ID such as `coin_pouch_001` to focus on one item. The first command checks the archives and graph hashes, measures the images and prints the asset IDs and output paths. It rebuilds a comparison board when all three items are selected. The second command requires matching local views, records and measurements. The regular `check.ps1` also replays the archives from scratch and compares each audit with its saved result.

### Make a new draft

1. Define the asset in [catalog.json](asset_library/catalog.json). Keep the trial entries frozen. Give a new design a stable ID. Record material, base, accent and trim colors, identifying features, attachment side, count, scale reference, permitted movement and defects. Use the wearer's anatomical side.
2. Use one model for all views. The [studio](asset_library/studio.py) rotates an orthographic camera around a single clay form. It outputs a three-quarter view, six orthographic views and two gray pose guides in one job. A new kind of object needs its own form, material sampling and mount rule. Current forms cover one temple ornament, one belt accessory and one dress shell.
3. Select a registered fitting and three crop rectangles. This study uses the frozen [reference reviews](trials/references-01/README.md) and their actual cutouts. A different wearer needs corresponding evidence. Check the whole crop, including any hands, band, belt, scarf or flowers. The measured region can cover only part of the object.
4. Inspect the sheet first. The optional comparison costs four additional jobs per asset. For a new experiment keep the original reports and run a separate comparison. Keep the recipe common across characters.

```powershell
python -B tools/character_pipeline/asset_study.py coin_pouch_001 --live --limit 1 --sheet
python -B tools/character_pipeline/asset_study.py coin_pouch_001 --live --compare --limit 4 --sheet --pack
```

Without `--live`, the studio and comparison read the local render cache only. Use `--trial` for the portable fixtures. For a complete new three-item run the upper bound is 15 jobs. The budget counts new submissions. Matching receipts are reused. Rerun the same command after a timeout to collect the existing result. If a receipt lacks a prompt ID, inspect the workstation queue before taking any action. The CLI refuses to resend an uncertain job.

Use `--live --serial --wait 600` on a shared Beast to wait up to ten minutes for a queue slot per new request. The CLI checks for the Windows RTX 5080 and allows one pending prompt behind a running prompt. It leaves existing work in place. Normal studio rendering uses the established idle-worker policy with the optional configured laptop fallback. The paired model test uses The Beast. The comparison uploads only the gray pose and, for the reference arm, the isolated front view.

With `--compare --pack --sheet`, the last printed path is a self-contained set of comparison files under `tools/out/bakes/asset_library/exports/`. Each entry has a named ZIP, JSON audit and review sheet. A three-item export also includes the comparison board. Save that directory alongside the matching pipeline revision and earlier fitting trials. Replay it on a fresh checkout with the path supplied as `$ExportDir`.

```powershell
python -B tools/character_pipeline/asset_study.py --replay $ExportDir --sheet
python -B tools/character_pipeline/asset_study.py --replay $ExportDir --verify
```

### Record a component decision

The seven colored views, construction notes, palette, attachment contract and form define a reusable asset under `tools/out/bakes/asset_library/<id>/v<revision>/<digest>/`. The wearer, crop, experiment prompt and comparison scores belong to a separate study under `tools/out/bakes/asset_library/studies/<digest>/`. Its audit records the full asset digest. `--pack` prints a content-addressed ZIP under `tools/out/bakes/replays/`. Each archive contains 13 PNGs and a manifest. The earlier character trials supply the fittings.

After a human reviews the seven views and the fitting evidence, use the full asset digest printed by the reviewed command and the reviewer's name. The following example expects both variables to have been supplied by that reviewer.

```powershell
python -B tools/character_pipeline/asset_study.py coin_pouch_001 --trial --verify --approve $AssetDigest --reviewer $Reviewer
python -B tools/character_pipeline/asset_study.py coin_pouch_001 --trial --verify --verify-approval
```

For a local draft, replace `--trial` with the same mode used for its sheet, either `--compare` or no mode flag. Each revision can have only one approved digest. Give changed art a new revision after approval. The decision applies only to the component. It cannot authorize a character reference, a walk or a game release. Trial sheets remain labeled as candidates.

## Compare camera-matched references

The [camera trial](trials/camera-01/README.md) compares a front view with a colored view aligned to the gray guide. It covers the pouch and dress at five angles, including both walk cameras and the back A-pose camera. These are detached item renders. No game, walk generator or character approval is involved.

Rebuild the three comparison sheets and check the saved evidence without contacting a worker.

```powershell
python -B tools/character_pipeline/camera_study.py --trial --sheet
```

The command reads the pinned `assets-01` and `camera-01` archives, reconstructs each request, checks image and graph hashes, then measures all twenty outputs. It fails on changed evidence. The final printed folder under `tools/out/bakes/camera_reviews/` contains the reports and sheets. Omit `--sheet` to check measurements alone.

The regression suite also redraws the three sheets in two independent processes and compares their hashes on the same machine. Font versions can vary between machines. The studio inputs, model outputs and measurements have portable checks.

To repeat acquisition, first check the studio views on The Beast. Inspect the rear loop, seam and hem before requesting model work.

```powershell
python -B tools/character_pipeline/camera_study.py --live --poses --limit 2 --wait 600
python -B tools/character_pipeline/camera_study.py --live --limit 2 --wait 600 --pack --sheet
```

The limit counts new queue entries. Each item uses one studio job with eight views, then one model job with eight outputs. The two original front-conditioned images per item are reused from the first study. The model branches share the loaders. Each branch keeps its own pose, noise, reference conditioning, sampler and output. A second waiter is refused while the queue is busy. A timeout after a confirmed submission is resumable with the same command.

Omit `--live` to use the local render cache. The `--pack` flag archives new pixels alongside their reports. Use `--replay $ExportDir --sheet` to verify a copy with the matching pipeline and original `assets-01` trial. The new archive intentionally omits the images already present there.

## Fit a pouch to Ivo

The [standing study](trials/pouch-01/README.md) uses six registered Ivo cutouts and one reusable chestnut pouch. This Windows command verifies both saved archives, rebuilds the layers, repeats the artwork checks and draws three sheets without a worker or previous local renders.

```powershell
python -B tools/character_pipeline/pouch_study.py --trial --sheet
```

The printed folder under `tools/out/bakes/pouch_fits/` contains the per-view PNGs, report, archives and optional sheets. Use `--replay $ExportDir --sheet` in place of `--trial --sheet` to check an exported folder with the same pipeline and upstream trials. Both modes compare regenerated measurements and archive hashes with the saved results. The regular `check.ps1` starts the fitting in an empty cache and checks that two independent sheet renders agree on this machine.

To reproduce the studio step on The Beast when the render cache is missing, run the first command below. It requests one shader job with six outputs. The second command uses that cache locally and exports the result.

```powershell
python -B tools/character_pipeline/pouch_study.py --live --wait 600 --poses
python -B tools/character_pipeline/pouch_study.py --pack --sheet
```

[The fitting file](asset_library/ivo_hip.json) pins the asset identity and wearer review. Pixel coordinates refer to the six specific 512 px cutouts. Each view supplies a belt point and waist bounds. Optional row spans protect the foreground arm or body and describe where to reconstruct clothing under painted accessories. Recheck these traces for any changed sprite. Keep the clean body, shadow and pouch separate, using each view's layer order in `study.json`. This trial leaves reference selection, approvals, walk jobs and the game unchanged.

## Predict a walking belt point

The [passing-step study](trials/stride-01/README.md) holds out Ivo's first front passing pose and compares a fixed loop position with one inferred from the belt. It runs offline on Windows with the archived cutouts and standing pouch. Run from the repository root.

```powershell
python -B tools/character_pipeline/stride_study.py --predict
python -B tools/character_pipeline/stride_study.py --trial --sheet
```

The first command writes the detected seams and proposed point to a file under `tools/out/bakes/stride/`. It runs without the scored trial or cleanup traces. The second verifies the prediction before reading the visual mark. It rebuilds both placements on the same body, checks the original buckle and forearm, measures both hips and compares the report and layer archive. The printed directory contains the PNGs, archive, report and optional comparison sheet.

For another test, save the prediction and input hashes before marking the original crop. Report missing or ambiguous belts. Measure the distance to the mark before correcting any point. Keep cleanup traces separate from the [belt detector](asset_library/belt.py). The current detector assumes Ivo's green shirt, leather belt and front camera. The clearance check assumes an arm separated from the pouch by a visible gap. Overlapping arms need an independent foreground mask.

## Author a character

Start with [Bram](characters/bram.json) or [Tilda](characters/tilda.json). They double as regression examples. For a new character, copy one into `characters/` and change the filename, `id` and `name`. Use a lowercase ID that matches the filename stem. Choose a new `art.seed` and start with empty `art.overrides`. Each definition owns the following choices.

| Input | Use |
| --- | --- |
| `body` | Mannequin dimensions in the guide renderer's world units. The values describe individual parts. There is no separate height or head ratio to keep in sync. |
| `appearance` | Skin, hair, face and clothing text for prompts. The shell controls the mannequin garment. A skirt needs its length and two radii. |
| `soul` | Map each chosen trait to a visible detail from [choices.json](choices.json). The trial uses equal numbers of sins and virtues with a minimum of one each. Leave untouched pairs out. |
| `mannerisms` | Select a walk from [poses.json](poses.json) and a greeting from the choices file. Any body can use either walk. |
| `desire` and `attachments` | Select one desire and lists of things the villager loves and fears. Either list can be empty. |
| `art` | Default seed and explicit seed and denoise overrides by job ID. Standing views and walk phases both accept overrides. The examples record the choices made during art review. |

## Read the results

- `profile` contains the proposed character data for future gameplay. No Godot scene reads it yet.
- `apple_example` gives the candidate responses when a villager with an apple sees a hungry neighbour. The rule table filters by required facts and ranks the remaining responses by total matched facts, breaking ties in file order. The selected response and matching facts are visible for review.
- `art_plan` contains the mannequin, camera, poses and ordered render jobs. Each character gets five standing views followed by four front and four rear walk phases. Anchor IDs always refer to an earlier job. Left-side poses supply mirrored right-side poses. The plan uses [golden model defaults](../golden_prompts.json) with the archived trial's six steps at 512 × 512.
- `art_sha256` covers only the art plan. Changing the greeting or desire can change the example decision while keeping this digest identical. `inputs` records digests of the parsed JSON used by the compiler.

The trial uses dimensions from the last saved guide renderer and a 25° island elevation for both poses and prompts. The cues, pairings and behavior rules are editable design examples. The historical renders predate these choices. Matching old seeds and denoise values does not imply identical pictures.

## Build a character bible

Use this staged path for a new character. Each command below shows one character to make the submission limit clear. Replace `mara` with the desired ID. Start from the repository root after the offline checks. The two `--live` rendering stages and the optional live walk require the project workstation.

```powershell
python -B tools/character_pipeline/bible.py mara --guides
python -B tools/character_pipeline/bake.py mara --standing --live --limit 16
python -B tools/character_pipeline/bake.py mara --standing --verify
```

The first command uses the project's pinned Godot asset studio to render the normal and fitted guides. The second makes only the five standing pictures. Review them under `tools/out/bakes/designs/<id>/<hash>/`. Check both isometric angles, front, right-facing profile and back. The design record is separate from a completed walk set. If a definition already has cached standing renders, use `--cached` in place of `--live` to build the record offline.

```powershell
python -B tools/character_pipeline/bible.py mara --live --limit 16 --sheets
python -B tools/character_pipeline/bible.py mara --verify --sheets
```

This stage first verifies the standing design. It renders the front, right-facing, back and left-facing A-pose views separately. Look under `tools/out/bakes/bibles/<id>/<hash>/` for `bible.json`, the four cutouts, two isometric views, `turnaround.png` and `accessories.png`. The face and accessory close-ups sample the raw front image at projected guide locations. They make missing details visible for review. They are not object detections. Incomplete books keep their rejection history and block walks. A technically complete book stays `AWAITING_ART_REVIEW`.

The [fittings catalog](fittings.json) maps all 28 visual choices to body locations. Left and right always refer to the character. The mannequin uses simplified shapes and stores the projected hands, boots, head and attachment centers in `guides/<hash>/landmarks.json`. Hair descriptions matching a catalog phrase get a volume proxy. New phrases fall back to the plain skull. Check the guides for clipping, occlusion and incorrect placement. A pocket or a painted detail can share a location with other details.

After changes to the catalog or rig, run `python -B tools/character_pipeline/test_fittings.py` with the isolated Godot studio available. It exercises every attachment on temporary legal character combinations, checks the projected landmarks for all 12 poses and makes no model requests.

### Approve the walk references

Every live fitted walk requires a verified book and a separate human decision on the selected inputs. This review works before the first walk exists. The [trial and review sheets](trials/references-01/README.md) show both blocked and reviewable cases. Start with the policy you intend to use. For a new character run the [wardrobe pass](#check-hair-clothing-and-accessories) first and add `--wardrobe PATH_TO_ZIP` to the review, approval, verification and live walk commands. The three trial characters default to their pinned layer archives.

```powershell
python -B tools/character_pipeline/reference_review.py mara --policy combined --sheet
```

Inspect `selected.png` and `review.json` under the printed `tools/out/bakes/reference_reviews/<id>/<review-id>/` directory. The top row shows the raw images used to generate the walk. The second row shows their cutouts. Check the face, hair, clothing, accessory count and anatomical side across views. Inspect every item listed under `inspect`, including uncalibrated details. A new appearance without a material profile leaves its visible surfaces for manual review. Hand checks still apply.

- `BLOCKED` exits 2. Resolve the listed conflicts before approval. A different policy may omit a conflicting view. Review that policy separately.
- `NEEDS_ART_REVIEW` means the automated screening found no blocking conflict on the selected route. The review command exits 0. The live gate remains closed.
- Only after a human accepts the selected images, record their decision using the full review ID and reviewer name. Run the following commands with those values. Use `--withdraw` with the same ID and reviewer to permanently withdraw that packet. Keep the decision files with the review.

```powershell
python -B tools/character_pipeline/reference_review.py mara --policy combined --approve REVIEW_ID --reviewer "Reviewer name"
python -B tools/character_pipeline/reference_review.py mara --policy combined --verify
```

The approval covers the exact book, raw and cutout hashes, ordered references for all eight phases, policy, fitted layers and measurement rules. A changed input or decision stops reuse. The live command repeats the checks before any walk submission and freezes the approved raw files for the run. A human decision is local project metadata. It does not approve a walk or a game asset.

#### Replace a single A-pose

Use a take number from 1 through 9999. The number determines a new seed. For side-specific temple and hip items, front and back retakes also specify the projected side. Reuse the same number to resume. The unchanged views come from cache. The new book is separate under `bibles/<id>/retakes/<digest>/`. Repeat `--retake VIEW=N` for multiple replacements, including any previous ones you want to retain.

```powershell
python -B tools/character_pipeline/bible.py ivo --live --retake a_back=1 --limit 2
python -B tools/character_pipeline/reference_review.py ivo --policy turnaround --retake a_back=1 --sheet
```

The first command can submit new work. The retake worker checks the Windows RTX 5080 and waits up to three minutes for a free slot before the first upload. It rechecks the queue immediately before submission. Use `--cached` in place of `--live` to rebuild from completed local jobs. Carry the exact retake options through approval, the live walk, offline verification and `compare_art.py`. Omitting them selects the original book. Isometric references come from the standing design. A back retake cannot change an isometric view.

### Compare reference choices

After [reference approval](#approve-the-walk-references), generate a fitted walk experiment. The example assumes an approved combined review for Mara.

```powershell
python -B tools/character_pipeline/bible.py mara --walks --live --limit 24 --sheets
python -B tools/character_pipeline/bible.py mara --walks --verify --sheets
```

- `--policy combined` is the default. Each walk job receives the original isometric view, matching front or back A-pose and a yaw-selected profile in that order. Both current isometric cameras see a villager facing screen right. A left-facing camera selects the other profile.
- `--policy turnaround` conditions each walk render on the matching front or back A-pose alone. It retains the original isometric validation checks. Each policy has a separate record under the bible's `walks/<hash>/` directory.
- `--compare` adds a verified original 13-frame control set to the walk sheet. Use it together with `--walks --sheets`. A new character can generate walks without a control set.
- `--cached` rebuilds validation results and missing records from completed local renders without contacting the workstation. `--verify` requires intact existing outputs and receipts. Both modes require cached guides. A live submission budget covers all requested characters and retries. Rerun after a budget stop to reuse completed work.

The CLI exits 0 on technical completion, 2 for a recorded incomplete turnaround or walk and 1 on an execution error. Each retained walk lists the exact ordered reference hashes, candidates and final loop results. Successful experiments stay `EXPERIMENT_ONLY`. Reference images can disagree about hand placement or fine details. Review both directions before considering game integration.

### Check held objects

For characters carrying an object, run the offline check against a verified bible before requesting a walk. Use the same policy on the subsequent `bible.py --walks` command.

```powershell
python -B tools/character_pipeline/audit_props.py nell --references --policy turnaround
```

`bible.py --live --walks` repeats this check after the turnaround stage, before the first fitted walk job. It stops with exit 1 if a selected view lacks a projected hand, the hands overlap in profile, the item has no detector, or the expected prop lacks clear evidence on the assigned side. The current combined policy uses both unprojected isometric views and an overlapping profile. It will stop for characters carrying items. Try the matching A-pose policy after inspecting those views. All characters also need reference approval. Historical `--cached` and `--verify` runs remain available. The original `bake.py` control pipeline is unchanged.

Once a fitted walk exists, run the audit for that policy. Use `--policy both` only when both experiments exist.

```powershell
python -B tools/character_pipeline/audit_props.py nell --policy both --sheets
python -B tools/character_pipeline/audit_props.py nell --policy both --verify
```

Each audit verifies the sources offline. It reads [the fitting slots](fittings.json), registers the projected hands to the matted sprite, and checks for a woven basket and wooden spoon. The tiny cup remains unsupported. A clear signal means that the shape and placement passed these tests. Inspect grip, depth, material, scale and consistency by eye. Ambiguous hands stay in the report. For a new design, a basket transplant requires an authored polygon, a grip origin in donor pixels and the SHA-256 of that same character's front cutout in [stencils.json](attachments/stencils.json). Both edit operations currently require the calibrated basket and spoon pairing. Review the color and silhouette rules and add regression fixtures before extending them to another design.

Find `audit.json`, the edited candidates and their `.mask.png` files in `tools/out/bakes/attachments/<id>/<hash>/`. Each mask marks every changed pixel in white. The report lists blocked references, measurements, original hashes, subsequent phase checks, loop metrics and unresolved walk frames. `--sheets` creates a comparison under `reviews/` when edits exist. `--verify` regenerates the proposals in scratch space, checks every byte against the saved hashes and compares the report. Exit 0 means the audit completed. Inspect `unresolved_walk_frames` and `blocked_references` separately. No proposal is selected as a reference or written to the game.

Use [the replay steps](trials/attachments-01/README.md#reproduce-offline) to include the proposals in an offline archive or rebuild them from the original renders.

To retain an experiment together with its full control, add `--bibles` to the replay export below. Use `--also-turnaround nell` to include Nell's single-reference comparison. The [trial report](trials/turnaround-01/README.md) includes the offline rebuild test and the exact commands used for the comparison.

### Render visibility layers

Use this separate diagnostic when a missing or misplaced prop could be occluded. [Nell's trial](trials/visibility-01/README.md) explains the channel layout and review thresholds. The frozen replay works on a fresh checkout without the game, Godot or a worker.

```powershell
python -B tools/character_pipeline/visibility_pass.py nell --verify tools/character_pipeline/trials/visibility-01/nell.zip
```

For a new fitted pose set, start with verified guides and the project's isolated Godot. The local data exporter reads the rig, camera and fitted meshes. It checks every projection against the cached guides. The graphics worker receives numeric shape parameters and the shader. No generated sprite, private profile or model is required for the layer render.

```powershell
python -B tools/character_pipeline/visibility_pass.py nell --live --limit 12 --pack
```

The new visibility CLI checks The Beast's address, reported Windows platform and RTX 5080 before each new job. It sends one pose at a time using the local ComfyUI `GLSLShader` node. A nonempty queue or less than 128 MiB of free GPU memory counts as busy for this small workload. If an idle laptop ComfyUI service with the same node is available, set `PGRAY_BACKUP_URL` to its loopback URL to allow fallback only when The Beast is busy. An absent backup leaves the job resumable. A mismatched workstation, failed connection or uncertain submission stops the run. Reuse the same command to resume confirmed jobs. The queue check covers ComfyUI jobs and reported memory. It cannot measure all other GPU activity. This routing applies to the visibility pass. The existing FLUX pipeline still uses its configured workstation.

Each run records geometry, four PNGs per pose, pixel counts and receipts under `tools/out/bakes/visibility/<id>/<hash>/`. The command prints its output folder. `--pack` verifies a new portable archive under `tools/out/bakes/replays/`. Earlier hand audits are optional. To reproduce the comparison with the original local walk cache, run the following command using the printed folder for this trial.

```powershell
python -B tools/character_pipeline/visibility_pass.py nell --verify tools/out/bakes/visibility/nell/2cdec8b912df88d6849a94a0c720607aaa29d4545903c385519af0eb1dcf6e87 --audit tools/character_pipeline/trials/attachments-01/combined.json --audit tools/character_pipeline/trials/attachments-01/turnaround.json --sheet
```

The join checks the source bible, plan, walk, policy and original sprites. It writes separate comparison records and a review sheet. The source audit, original renders and proposed repairs stay intact.

### Check hair, clothing and accessories

Use `--wardrobe` to measure each fitted surface independently. The [wardrobe comparison](trials/wardrobe-01/README.md) includes Nell, Ivo and Mara, the color and depth conventions, and the limitations of the clothing proxies. To recheck all three examples offline or inspect one archive, run the following commands.

```powershell
python -B tools/character_pipeline/test_wardrobe.py
python -B tools/character_pipeline/visibility_pass.py ivo --wardrobe --verify tools/character_pipeline/trials/wardrobe-01/ivo.zip
```

For new work, use the verified fitted guides from the character bible stage. With the project's isolated Godot available, the first command checks the geometry of all 28 selections without a model, GPU render or network request. The second renders missing poses on the configured graphics worker. Replace `nell` with the character ID.

```powershell
python -B tools/character_pipeline/test_fittings.py --wardrobe
python -B tools/character_pipeline/visibility_pass.py nell --wardrobe --live --limit 12 --wait 240 --sheet --pack
```

The worker checks its queue before each pose. `--wait` is the maximum number of seconds to wait for a free worker per pose. The default is zero. This wait applies only to a busy queue or low reported GPU memory. After an interruption, repeat the command to reuse completed poses and fetch jobs with confirmed tickets. An uncertain submission stops for inspection. Keep the earlier `--audit` comparisons on the five-layer pass.

Look in the printed `tools/out/bakes/wardrobe/<id>/<hash>/` folder. The channel index in `visibility.json` identifies each layer's PNG, color channel and visible surface color. Use `--verify <folder> --wardrobe --sheet` with the same character ID to regenerate the chart offline. The sheet pairs each surface map with the current matching A-pose when available. Otherwise it uses a striped cutaway. A shared proxy receives a warning because equal depth cannot resolve its owner. An unmodeled hairstyle has no measured channel. Each percentage describes the projected geometry. Check the sprite separately for drift, substitutions or missing details.

### Compare the rendered art

From a fresh checkout, use the pinned artwork and wardrobe archives. Each command remeasures four A-poses and eight steps. The first run publishes a separate review folder. Repeat with `--verify` to check the stored audit, masks and candidate PNGs against a fresh computation.

```powershell
python -B tools/character_pipeline/compare_art.py nell --trial --sheet
python -B tools/character_pipeline/compare_art.py nell --policy turnaround --trial --sheet
python -B tools/character_pipeline/compare_art.py ivo --trial --sheet
python -B tools/character_pipeline/compare_art.py mara --trial --sheet
python -B tools/character_pipeline/compare_art.py nell --trial --verify
```

For a new walk omit `--trial`. The CLI verifies the cached bible and fitted walk offline. Supply its wardrobe ZIP from the preceding step with `--wardrobe PATH`. Without that option it looks for the pinned wardrobe archive for this character. Use `--pack` to save the verified input cutouts and their metadata under `tools/out/bakes/replays/`. Replay those inputs with `--archive PATH`, the same policy and matching wardrobe ZIP. The archive references any identical [hand fixtures](attachments/fixtures/expected.json) by their SHA-256 hashes.

Look under `tools/out/bakes/artwork/<character>/<digest>/`. The audit records the input hashes, projected visibility, measured regions, decisions and any proposed changes. All rectangles are in 512-pixel sprite coordinates with exclusive right and bottom edges. The sheet highlights one feature per character. Read `frames` for every result, including uncertain and unscored details. `flags` is the shorter list to inspect first. A successful command verifies the computation. Art approval remains a separate decision.

The [material profiles](artwork/measure.py) are keyed by the digest of the authored appearance. A new appearance needs calibration against known examples. Add a rule and regression controls for a new material before using it for repair. Unmeasured accessories stay unscored. The only stencil in this pass accepts the exact front donor from Nell's trial. It runs on copies and never updates reference routing, game art or other candidates.

## Generate a candidate set

Run the offline checks above first. For new mannequin guides, use the [project's pinned Godot install](../../README.md#isolated-godot-install) with its `_sc_` marker and an active desktop. The [studio](studio/render.gd) is an asset generator with no game scene. It renders the actual joints, garment, camera and pose of each job. The projected height comes from the skull and boot geometry. Blank, clipped or duplicate guides stop the run.

```powershell
python -B tools/character_pipeline/bake.py bram tilda --guides
python -B tools/character_pipeline/bake.py bram tilda --live --limit 32
python -B tools/character_pipeline/bake.py bram tilda --verify
python -B tools/character_pipeline/review.py bram
python -B tools/character_pipeline/review.py tilda
```

Only `--live` permits workstation requests. Use the project ComfyUI server with the models named in [golden_prompts.json](../golden_prompts.json). The URL defaults to The Beast and can be set with `PGRAY_BEAST_URL`. The worker receives the visual prompt, image inputs and workflow. There is no cloud fallback. The cap counts new submissions across all requested characters, including retries. It defaults to 40. With `--limit 0` a live run can still fetch a previously submitted job. Use `--verify` for a fully offline check.

- **Rendering.** Each graph references the guide and, when needed, a previously accepted raw identity image. Model filenames, the prompt, seed, sampler settings and image hashes determine reuse. Keep model files fixed under those names. A different workstation or model build can produce different pixels. Keep the raw results to reproduce an exact set.
- **Validation.** The [validator](../validate_sprites.ps1) removes the backdrop, aligns the feet and checks coverage, clipping, residual gray, detached objects, likely extra feet and height within 10% of the guide. A declared spoon, basket or measuring cup allows a separate color and position check at ankle height. The validator compares the rear anchor with the front, then measures height and palette against the average of the two anchors.
- **Pose checks.** Rear views must differ from the front at the head and neck. The side view and walk frames are checked for reversed facing. Each walk frame is compared to its own standing view and earlier phases in that direction. The cache records the anchor, earlier phase hashes and prop setting. A failed candidate gets a bounded sequence of alternate settings before dependent work starts. Exhaustion stops the run.
- **Animation.** Each direction needs four valid frames. Check the foot baseline, height variation and silhouette motion across adjacent frames, including 4 to 1, and opposite phases. A failed loop stops publication. Read its report under `tools/out/bakes/failures/`, change the relevant job override and rerun.
- **Review.** Only a complete set gets a manifest. `--verify` reconstructs the plan from the current definition, checks receipts, hashes and published files, then reruns both loop checks. The contact sheets repeat the anchor beside each walk for comparison. Check the actual gait, facing, hands, costume, hair and trait details yourself. A numerical pass can miss an accessory moving to the other hand or a head turning the wrong way.

### Compare alternatives without replacing any art

For a verified set, try explicit seed and denoise pairs against the other three walk frames. Each `--frame` is tested independently. With `--live`, the maximum new submissions equal the number of frames times the number of takes. Omit it to review cached candidates offline.

```powershell
python -B tools/character_pipeline/review.py bram --frame walk_rear_f3_contact_R --take 79 0.55 --take 42 0.60 --live
```

The sheet shows the current frame first. A failed matte shows the raw input with a rejection label. Record the preferred seed and denoise under `art.overrides` in the character JSON. Run the bake again to check all the changes together. The original references below stay unchanged.

### Resume and inspect

All derived files live under the ignored `tools/out/bakes/` directory. Keep this directory with the working assets. Git contains the recipes, code and historical reference files.

| Folder | Contents |
| --- | --- |
| `guides/<hash>/` | Pose request, PNGs, projected heights, Godot log and guide receipt |
| `renders/<hash>/` | ComfyUI graph, submission receipt and original PNG |
| `checks/<hash>/` | Inputs, validation report and a transparent PNG only on success |
| `sets/<id>/<hash>/` | Thirteen transparent PNGs and a final `manifest.json` with the plan, all attempts, checksums and loop results |
| `reviews/<id>/<hash>/` | `sheet.png` and named comparisons with JSON recording the source paths |
| `replays/<sha256>.zip` | Self-contained offline verification and review for the selected sets |

After a budget stop or connection loss, rerun the same command. Completed work is checked before reuse. A saved prompt ID resumes polling on the original workstation. If `queue.json` has a client ID but no prompt ID, submission may have succeeded. The tool stops to prevent a duplicate. Match that client ID and graph in ComfyUI history or the queue. If found, record its `prompt_id` in the receipt. Only archive the incomplete receipt and retry after establishing that no job was submitted. A damaged completed artifact stops the bake. Restore it from a known copy before resuming.

The state stays `AWAITING_ART_REVIEW`. For any integration on the island, follow the [full-game sign-off](../../AGENTS.md).

Run `python -B tools/character_pipeline/test_replay.py bram tilda` after a bake to test recovery offline. It copies only the required guides, renders and validation receipts into a temporary workspace, rebuilds each set and requires a byte-identical manifest. It also confirms that replacing a published frame or a raw input with another valid PNG stops verification. All substitutions happen in the temporary copy.

### Export a verified replay

Run `python -B tools/character_pipeline/pack_replay.py bram tilda mara ivo nell` to save all five sets. Use a shorter list to export just the characters you need. The command verifies each set, packages the scripts, definitions, guide inputs, raw candidates including retries, receipts and outputs, then verifies a clean extraction before publishing the zip. It omits unrelated cached jobs, workstation connection data from queue receipts, model weights and the engine. The zip includes its own instructions. Keep a copy with the production assets before changing code, inputs or cache contents.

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

The archived walk script could continue after failed validation. The new bake keeps failed candidates separate from accepted frames. The old standalone showcase draws its own grass and shadows. Only the production island can establish gameplay sign-off.
