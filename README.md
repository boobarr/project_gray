# Project Gray

A god game built around the character creator. You make characters one at a
time, release them onto an empty island, and try to keep them from dying,
fighting, or doing something stupid.

## Current state

First milestone: a placeholder 2D isometric island with one villager who
wanders around at random. The island shape is new every run.

![Milestone 1](docs/milestone1.png)

- Mouse wheel: zoom
- Right or middle mouse drag: pan

## Character development

- [Sins and virtues creator proposal](docs/character-creation.md)
- [Character authoring, mannequin guides, sprite generation and review](tools/character_pipeline/README.md)
- [Blind production trial with three new characters](tools/character_pipeline/trials/blind-01/README.md)
- [Character pipeline regression results, before and after images, and offline replay](tools/character_pipeline/quality/README.md)
- [A-pose references, mannequin attachments and walk comparisons](tools/character_pipeline/trials/turnaround-01/README.md)
- [Held object checks and three localized repairs on Nell](tools/character_pipeline/trials/attachments-01/README.md)
- [Body, grip and prop visibility on The Beast](tools/character_pipeline/trials/visibility-01/README.md)
- [Hair, clothing and individual accessories across 36 poses](tools/character_pipeline/trials/wardrobe-01/README.md)
- [Artwork checks on 44 cutouts and two proposed rose placements](tools/character_pipeline/trials/artwork-01/README.md)
- [Reference approval and two targeted back-view retakes](tools/character_pipeline/trials/references-01/README.md)
- [Reusable rose, pouch and dress sheets and a six-pair reference test](tools/character_pipeline/trials/assets-01/README.md)
- [Camera-matched pouch and dress study with ten paired comparisons](tools/character_pipeline/trials/camera-01/README.md)
- [One removable pouch on Ivo in six standing views](tools/character_pipeline/trials/pouch-01/README.md)
- [Predicting the pouch position on Ivo's first passing step](tools/character_pipeline/trials/stride-01/README.md)

## Tech

- Engine: Godot **4.8-stable** (official standard build), pinned in `tools/GODOT_VERSION`
- Language: GDScript
- Renderer: Compatibility (OpenGL)

### Isolated Godot install

This project uses its own copy of Godot in `tools/godot/` (git-ignored), not
any other Godot on the machine. It runs in self-contained mode, so its editor
settings live in `tools/godot/editor_data/` and never touch the shared
`%APPDATA%\Godot` folder or other projects. Don't add engine changes or
editor plugins outside this repo.

Set it up once:

```powershell
powershell -ExecutionPolicy Bypass -File tools\setup_godot.ps1
```

Open the editor:

```powershell
tools\godot\Godot_v4.8-stable_win64.exe --path . -e
```

Run the game directly:

```powershell
tools\godot\Godot_v4.8-stable_win64.exe --path .
```

## Layout

- `scenes/main.tscn`: main scene (island, villager, camera)
- `scripts/island.gd`: island generation and drawing
- `scripts/npc.gd`: villager random wandering
- `scripts/camera_controller.gd`: zoom and pan
