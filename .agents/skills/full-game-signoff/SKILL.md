---
name: full-game-signoff
description: >-
  Use before declaring ANY visible feature, gameplay change, UI flow, animation integration,
  or bug fix done in Project Gray (Hard Gate S1: "As Brent Sees It"). Records the real
  unmodified production game being played, watches the recording + high-res filmstrip, fixes
  any full-assembly issues, and verifies a hash-locked local sign-off bundle.
---

# Full-Game Playable Sign-Off ("As Brent Sees It" — Hard Gate S1)

No isolated test scenes, no disabled NPCs, no hidden HUDs, no frame-0-only screenshots, and no stale recordings. Before handing **anything Brent will see, play, or review** over as done, record the real assembled game being played, watch it with your own eyes, fix anything visible only when everything runs together, and lock the local sign-off bundle.

## When This Gate Applies (Aligned With Discovery vs Hardening Gear)

- **MANDATORY (Hard Gate S1):** Any Hardening milestone, Godot scene/gameplay change, Character Creator UI flow, stop-motion animation wired into the island, lighting/shader/terrain pass, or bug fix to visible behavior.
- **Exempt (Discovery / Pure Backend):** Mid-spike prompt tests on The Beast (`tools/beast_bench.ps1 -Mode sheet3`), pure docs/Lorebook updates, or non-visual CLI refactors.

## Procedure

### 1. Choose or Author a Pure-Input Playbook
- Use an existing playbook in `tools/playbooks/` (e.g. `tools/playbooks/smoke_island.json`) or author a feature-specific playbook under `tools/playbooks/<feature>.json`.
- **Rule:** Playbooks ONLY contain pure player inputs (`mouse_move`, `mouse_click`, `mouse_drag`, `mouse_wheel`, `key_tap`, `key_hold`), `snapshot` tags, and `expected_nodes`. NEVER disable systems, skip spawns, or mutate game state.

### 2. Record the Real Production Game
Run the anti-loophole recorder (runs 100% inside the standard sandbox on the local GPU):
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\record_signoff.ps1 `
  -Slug "<short_feature_slug>" `
  -Playbook .\tools\playbooks\<playbook>.json
```
What the CLI enforces automatically (`exit 1` on any failure):
- Always boots `application/run/main_scene` directly from `project.godot` (no scene-swap override exists).
- Verifies `scripts/signoff_driver.gd` stays input-only / read-only and scans `git diff` for bypass markers.
- Captures real GPU video (`recording.mp4` H.264 @ 30 FPS via Godot `--write-movie` + `ffmpeg`, or `.ogv` fallback) and lossless `1280x720` keyframes stitched into `filmstrip.png`.
- Fails `exit 1` on any Godot runtime `ERROR:` / `SCRIPT ERROR:`, wrong loaded scene, missing/hidden expected nodes, blank frames, or frozen viewport.
- Stores the permanent local sign-off bundle in `tools/signoffs/<YYYYMMDD_HHMMSS>_<slug>/` with hash-locked `source_sha256`.

### 3. Watch the Recording & Audit High-Res Frames (NEVER Skip)
1. Call `read_file` directly on **`<signoff_dir>/recording.mp4`** (or `recording.ogv` fallback) to watch the full motion clip.
2. Call `read_file` on **`<signoff_dir>/filmstrip.png`** (inspect full-res sharpness, halos, text, and seams; open individual `frames/*.png` if anything looks suspect).
3. Audit all **6 Full-Assembly Axes**:
   - **Composition & Y/Z-Sorting:** No clipping, floating feet, or wrong overlap across terrain, props, and NPCs.
   - **Motion & Stop-Motion Feel:** Smooth camera/input response, no foot sliding, no frozen frames or harsh pose pops.
   - **Matte & Context Contrast:** Clean alpha edges against live terrain, water, and lighting (zero gray halo bleed).
   - **UI / HUD / Camera / Input:** Inputs actually drive the expected state; UI unclipped and legible.
   - **Living World Completeness:** All expected systems/NPCs/HUD active and visible (zero disabled subsystems).
   - **Clean Runtime Console:** Zero Godot errors or script exceptions in `console.log`.

### 4. Fix → Re-Record Loop
- If you spot **ANY** defect, fix it in the real game, then **re-run `record_signoff.ps1`** to produce a fresh recording. Never patch code after recording and sign off on a stale clip!

### 5. Sign Off & Hash-Verify
1. Edit `<signoff_dir>/SIGNOFF.md`:
   - Fill in real timestamped observations (`00:00`, `00:02`, ...) from watching the video.
   - Check off all 6 Full-Assembly Audit boxes (`[x]`) and log any issues found & fixed.
   - Change `Status: PENDING_REVIEW` → `Status: SIGNED_OFF`.
2. Run the strict anti-stale / anti-rubberstamp verifier (MUST exit `0`):
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\record_signoff.ps1 `
  -VerifySignoff .\tools\signoffs\<run_id>
```
3. Include clickable `file://` links to both the stored local video (`recording.ogv` / `recording.mp4`) and `SIGNOFF.md` in your handoff to Brent.
