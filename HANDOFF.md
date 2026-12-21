# Project Gray: Handoff

## Start here for the next session

The current work is the offline [character pipeline](tools/character_pipeline/README.md). Brent's priority is repeatable character creation with consistent, removable props and clothing. The [creator design](docs/character-creation.md) covers the sin and virtue pairs. The dated project notes farther down describe earlier milestones. The playable island still uses the placeholder villager.

**Last verified result.** Commit `343226b` froze the first belt prediction before scoring. Commit `2e3b8ba` added the [comparison](tools/character_pipeline/trials/stride-01/README.md) and checks. All 113 pipeline tests passed twice in a clean copy. The study replay matched the archived measurements, layers and sheet byte for byte. It used existing images. No walk or asset received production approval.

**Proposed next experiment, awaiting Brent's go.** Use the three remaining front poses in Ivo's archived combined walk. Keep the original [belt detector](tools/character_pipeline/asset_library/belt.py) and `stride-01` frozen. Run the following steps offline.

1. Run the baseline check below. Adapt the input selection for `walk_front_f1_contact_L`, `walk_front_f3_contact_R` and `walk_front_f4_passing_R`. Avoid opening the combined walk sheet or target crops yet.
2. Save all three predictions or explicit detection failures, input hashes and the four-pixel radial tolerance in one local checkpoint. Keep coordinates hidden until all three visual estimates have been recorded on the original images.
3. Report each error against the visual estimate and the fixed standing point (232, 270). Include failed detections in the total. Score before cleanup or corrections. Check buckle visibility and arm coverage separately. A crossing needs a foreground mask because the first pose's clearance check assumes a visible gap.
4. Save the new evidence separately. Replay from a clean copy and report the results before starting another milestone. No new GPU renders are expected for this test.

From the repository root on Windows, run these serially at low priority. The first command checks the baseline before changing validation. The second replays just the completed single-frame comparison. The last exercises a disposable copy after changes.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/character_pipeline/check.ps1
python -B tools/character_pipeline/stride_study.py --trial --sheet
python -B tools/character_pipeline/test_portability.py
```

The existing local edit to `tools/beast_bench.ps1` predates the pipeline work. Preserve it separately. Read [AGENTS.md](AGENTS.md) before any gameplay work.

## Pipeline history

**GPU routing.** Use The Beast first for GPU work. It is the big Windows RTX 5080 workstation at `192.168.88.4:8188`. Leave the Linux machine alone. Brent allows this laptop as a backup when The Beast is busy and work would otherwise stall. Avoid competing local workloads. Keep local checks serial and low priority when practical.

**First passing step.** See the [fixed and predicted placements](tools/character_pipeline/trials/stride-01/stride.png), [measurements](tools/character_pipeline/trials/stride-01/README.md) and [offline replay](tools/character_pipeline/README.md#predict-a-walking-belt-point). The frozen prediction matched one visual estimate at (215, 261). The standing point missed by 19.2 pixels but still passed the contact screen and covered 23 buckle pixels. Keep the separate buckle and arm checks. Removing two painted pouches took manual traces. The next proposed test is to freeze the other three front-phase predictions together before viewing or marking their target crops. Keep the detector and four-pixel tolerance fixed, and count any missing predictions.

**Standing pouch.** Start with the [before and after crops](tools/character_pipeline/trials/pouch-01/fitting.png), [six standing views and coverage](tools/character_pipeline/trials/pouch-01/README.md) and [offline replay](tools/character_pipeline/README.md#fit-a-pouch-to-ivo). One right-hip pouch replaces the painted accessories, including the duplicate in the front isometric. The body, shadow and pouch layers rebuild all six fitted images exactly. Belt points and contours were registered by hand. The arm crossings are real. The palm crossing is a separate test. Keep the original reference decisions and walk gates intact.

**Camera study.** See the [four rear comparisons](tools/character_pipeline/trials/camera-01/rear.png), [all ten pairs](tools/character_pipeline/trials/camera-01/README.md) and [offline commands](tools/character_pipeline/README.md#compare-camera-matched-references). The matched reference improved mean silhouette overlap from 91.0% to 97.6% on detached items. Color barely changed. A front-like bodice remains on the rear dress.

**Component study.** Start with the [rose, pouch and dress sheets](tools/character_pipeline/trials/assets-01/README.md) and [offline replay](tools/character_pipeline/README.md#review-an-accessory-or-garment). The Beast rendered three reusable forms and six paired comparisons. The front image improved mean overlap by 2.1 percentage points using the unrounded results. Inspect the exposed rose loop and the extra pouch tab. A material patch in Nell's left profile disagrees with the projected mount. Keep component decisions separate from character approval. All three parts are candidates.

**Reference approval.** Start with [the two back-view retakes](tools/character_pipeline/trials/references-01/README.md) and the [approval commands](tools/character_pipeline/README.md#approve-the-walk-references). The Beast made one replacement each for Ivo and Nell. Use `--retake a_back=1 --policy turnaround` for their review. The combined route still selects Ivo's two-pouch isometric and Nell's unreliable grip references. Neither retake has human approval. Nell's flower color differs between views and the cutout loses part of her smile. Check Mara's daisies before approving her. No new walks or game changes were made.

**Artwork comparison.** See the [three-character review](tools/character_pipeline/trials/artwork-01/README.md) and [offline commands](tools/character_pipeline/README.md#compare-the-rendered-art). The checker measures 44 cutouts against the 36 registered poses. The original back references contain Nell's doubled rose and Ivo's extra pouch. Mara's fourth front step needs a hair check. Only two missing front flowers qualified for isolated proposals. The proposals passed phase and loop checks and remain separate from the original art and the hand proposals.

**Wardrobe visibility.** See the [three-character comparison](tools/character_pipeline/trials/wardrobe-01/README.md) and [offline replay](tools/character_pipeline/README.md#check-hair-clothing-and-accessories). The Beast rendered 36 fitted poses with independent depth channels for modeled hair, clothing surfaces, hands and each selection. Keep the front buckle separate from the belt. The artwork checker uses these masks to decide where to look for evidence on the sprite.

**Grip visibility.** See the [layer comparison](tools/character_pipeline/trials/visibility-01/README.md) and [replay commands](tools/character_pipeline/README.md#render-visibility-layers). Nell's left grip is entirely hidden in rear phase three. Only 3.3% of the modeled basket is visible there. Keep the spoon under review. The original five-layer pass remains available for comparing the older hand audits.

**Held objects.** Start with [Nell's repair sheet and results](tools/character_pipeline/trials/attachments-01/README.md) and the [offline preflight](tools/character_pipeline/README.md#check-held-objects). For new fitted walks the pipeline screens selected reference images before submitting a walk job. Nell passes with the matching A-pose. Her three-reference setup is blocked. The three saved edits are separate proposals. Preserve both experiments. No game assets changed.

**Character bibles.** See the [turnaround comparison](tools/character_pipeline/trials/turnaround-01/README.md) and [authoring steps](tools/character_pipeline/README.md#build-a-character-bible). The standing stage can run before any walk renders. All three fitted walks and the separate Nell experiment passed technical checks. Keep these trials separate from production art.

**Pipeline hardening.** See the [regression report and replay steps](tools/character_pipeline/quality/README.md). All five local sets now pass the technical checks. The three trial villagers still need art corrections. Keep their recipes and the [original trial](tools/character_pipeline/trials/blind-01/README.md) frozen. Run `powershell -NoProfile -ExecutionPolicy Bypass -File tools/character_pipeline/check.ps1` before changing validation. It now exercises 41 saved workstation inputs offline. The next unresolved issue is keeping the same props, hair, clothing details and gait across poses.

**Update, December 21, 2026.** Start with the [creator design](docs/character-creation.md) and [character pipeline](tools/character_pipeline/README.md). The point budget below is an earlier design. The new CLI builds mannequin guides, renders missing sprites on The Beast, checks the mattes and walk loops, and saves candidate sets for art review. Run `python -B tools/character_pipeline/bake.py bram tilda --verify` to check the current local sets offline. Inspect the review sheets for changes to props, hairstyle and gait. The game still uses its original placeholder. Follow [AGENTS.md](AGENTS.md) for gameplay sign-off.

Status as of 2026-12-19. This file is for whoever picks up this project next, human or AI. Read it all before acting.

---

## 1. Who you're working with, and how

**Brent** is a technical designer with 20 years in AAA game development. He has built the complex design systems behind several large, well-known titles. This is a **commercial game**, built to a professional standard. It is not a prototype for fun or vibe-coded output.

What he expects:

- **Researched answers, not defaults.** For anything about security, credentials, tooling, infrastructure, third-party services or architecture, look up the vendor's official, current route first. Then lay out the options with their tradeoffs before recommending one. An off-the-shelf "just put it in a file" answer is not acceptable. See section 7 for what happened when that rule was broken.
- **No work without an explicit go.** Don't build, generate or spend anything until he approves that specific step, and that includes paid API credits. Approval for one step doesn't carry over to the next.
- **Stop at each milestone.** Finish the approved scope, report back, and wait.
- **Stay inside `C:\projects\project_gray`.** Don't ask for access to other folders. He will deny it, and it annoys him.
- **Never touch his other Godot setup.** His machine has a separate Godot install, customized by another AI for another game project. Nothing we do may use it, change it, or share settings with it (section 4).
- **Secrets:** never read, print or display the contents of any secrets file, not even to check its format. Checking that the file exists and that git ignores it is the only allowed check.
- **Communication:** be direct and senior-level. Lead with the result and back up claims with what you checked.

---

## 2. Game concept

A god game where **the character creator is the core of the game**. Players often put more time into character creators than into the games around them, and this game is built around that.

- **Setting:** an empty island paradise, shown from a god's-eye view. Think *Black & White*, but with an empty island.
- **Core loop:** the player designs **one character at a time** in a character creator and releases each one onto the island.
- **Point budget:** the player has a limited number of points to spend on strengths and weaknesses, so no character is perfect. Each one struggles on their own, which pushes the player to make a second and third character quickly.
- **Emergent personality:** each character's **personality traits grow out of the strengths and weaknesses** the player gave them at birth. Those personalities clash. Characters act selfishly, stupidly, or out of line with a perfect society. The tone is the *Garden of Eden*: you make a couple, and they immediately break the rules and wreck things.
- **Divine intervention, by smiting:** the player can kill a character, but **the survivors see it happen and are affected by it**.
- **Divine intervention, by laws in stone:** the player can write laws for the island. **The more laws there are, the less likely characters are to follow them.** Too few laws is just as bad, because then they follow the one or two they have **far too rigidly**.
- **Talking to them:** the player types into a text box to speak to characters or write laws. The characters are simple creatures, so they **reply only in emojis and emoji chains**.
- **Children:** characters have children who **inherit traits** from their parents.
- **Structure:** open-ended sandbox, in the vein of *SimCity* and *The Sims*. There's no win condition. The player's own goal is a harmonious, stable island that they can show their friends, the way people share their Sims families or their cities.
- **Player goal, in short:** create characters one by one, release them into paradise, and try to stop them dying, killing each other or behaving stupidly.

---

## 3. Decisions made

| Area | Decision |
|---|---|
| Platform | PC only. Browser was considered and rejected in favor of Godot, to leave room to grow. |
| Engine | Godot **4.8-stable**, official standard build (not .NET). This was the latest stable release on 2026-12-19. |
| Engine isolation | Private copy in `tools/godot/`, in self-contained mode (section 4) |
| Language | GDScript |
| View | 2D isometric |
| Renderer | Compatibility (OpenGL 3.3) |
| Art | Placeholder for now. Brent has an art plan and will come back to it. |
| Repo | `boobarr/project_gray` on GitHub, local clone at `C:\projects\project_gray`, work on `main` |

---

## 4. Godot isolation (important)

- The engine lives in `C:\projects\project_gray\tools\godot\`, which git ignores. A `_sc_` marker file next to the executable turns on **self-contained mode**. That makes editor settings, caches, export templates and the game's runtime `user://` data all live in `tools/godot/editor_data/` instead of the shared `%APPDATA%\Godot`. So this project and Brent's other Godot project can't affect each other. I checked after the first import that `editor_data/` was created inside that folder.
- The pinned version is in `tools/GODOT_VERSION`.
- `tools/setup_godot.ps1` reinstalls it. It downloads the pinned release from the official `godotengine/godot` GitHub release, **checks it against the official SHA512-SUMS.txt**, extracts it, and creates `_sc_`.
- Any plugins or addons go inside this repo. Never install them anywhere else.
- To upgrade Godot: change `tools/GODOT_VERSION`, delete `tools/godot/` except `editor_data/` if you want to keep editor settings, run the setup script again, then open the project and let it re-import.

---

## 5. Current state of the repo

Branch `main` on GitHub, at `37f4fff`:

| Commit | What |
|---|---|
| `726d3c3` | Access test note. It adds a file that a later commit removes. |
| `b1af30d` | Milestone 1: Godot 4.8 project, placeholder iso island, one villager wandering at random |
| `037281b` | `run.bat` launcher |
| `e95623f` | Ignores `.env`, adds `.env.example` |
| `37f4fff` | Ignores any `*.env` |

**Milestone 1, done:** an island generated fresh each run (a 24×24 grid with radial falloff and FastNoiseLite, making water, sand and grass), drawn as flat-colored diamonds with `_draw()`, so there are no art assets yet. One placeholder villager (a capsule with a head and eyes) waits a random time, picks one of 8 directions, and walks 1 to 4 cells while the ground is dry, with a simple walk bob. The camera zooms with the mouse wheel and pans with a right or middle drag. I tested it headless with no errors, and checked rendered frames to confirm the villager moves and stays on land. A screenshot is at `docs/milestone1.png`.

Layout:

```
project.godot              Godot config (main scene, 1280x720, canvas_items stretch, clear color)
run.bat                    Double-click to run; installs Godot first if missing
scenes/main.tscn           Main scene: Island, NPC, Camera2D
scripts/island.gd          class_name Island: generation, grid_to_world, is_walkable, random_walkable_cell, drawing
scripts/npc.gd             Random wandering villager
scripts/camera_controller.gd  Zoom and pan
scripts/*.gd.uid           Godot UID files (commit them)
tools/GODOT_VERSION        Pinned engine version
tools/setup_godot.ps1      Isolated engine installer, checksum-verified
tools/godot/               (git-ignored) private engine plus editor_data
docs/milestone1.png        Screenshot
.env.example               Template; real secrets files are git-ignored
README.md                  Run instructions
```

Running and testing:

```powershell
# Play
.\run.bat
# Editor
tools\godot\Godot_v4.8-stable_win64.exe --path . -e
# Headless smoke test (look for script errors)
tools\godot\Godot_v4.8-stable_win64_console.exe --headless --path . --quit-after 600
# Capture frames to check the visuals (opens a window for a few seconds)
tools\godot\Godot_v4.8-stable_win64_console.exe --path . --write-movie tools\godot\shots\f.png --fixed-fps 30 --quit-after 150
```

Note: the current island and NPC are throwaway scaffolding drawn directly in code. When real art arrives, expect to move the island to a `TileMapLayer` with an isometric `TileSet`, and the villager to a sprite with Y-sorting.

---

## 6. Open items, waiting on Brent

1. **GitHub default branch.** Because the test branch was pushed first, GitHub made `claude/project-thread-ybhmdi`, the access test branch at `726d3c3`, the repo's default branch. Switch the default to `main` in the repo settings, then delete that branch. This hasn't been done; I'm waiting on Brent's call.
2. **Art style sampling with Scenario.com.** Brent has plenty of Scenario credit. The plan is to generate sample images that capture a candidate art style, then discuss how to bring that style into the game. Nothing has been generated, and he hasn't given the go. Directions proposed but **not approved**: cozy painterly, crisp pixel-art iso, clean flat vector, storybook watercolor. Each sample would show island tiles and a simple villager. Plan: a few small batches, then pick favorites before spending more.
3. **Scenario access route.** Scenario has an **official MCP server**: https://docs.scenario.com/get-started/mcp/mcp (I confirmed the page is live). Using it as a connector means no raw key or secret sits in a file an agent reads, so it's the recommended route. Before choosing, research it properly and give Brent the options with tradeoffs (MCP connector, or the REST API with key and secret from env vars or the Windows Credential Manager).
4. **`scenario.env`** is in the repo root. Git ignores it through `*.env`, and it is not tracked. **Its values were exposed** in a local tool log on 2026-12-19 (section 7). **I've recommended Brent rotate the secret** in Scenario, and delete this file if the MCP route is adopted. Don't open it.

---

## 7. Lessons from this session

- When Brent asked how to hand over his Scenario API key and secret, I answered with a generic "put them in a `.env` file" instead of researching Scenario's official access options first. Scenario offers an MCP server that avoids handling raw secrets at all. That shortcut didn't meet his standard. **For any credential, security or third-party integration question, research first and present options with their tradeoffs.**
- While checking the format of `scenario.env`, I ran a command meant to print only the variable names. The file held two raw values with no names, so both were printed in full to local tool output. They weren't posted in chat or committed. **Never read a secrets file, even partly. Check only that it exists and that git ignores it.**
- Brent was frustrated by having to approve folder access outside the project. **Stay inside the project folder.**
- Brent also found that the project coordinator chat runs at a capped low reasoning effort, and he's moving to a setup where his main conversation runs at a higher effort.
