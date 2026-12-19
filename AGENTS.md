# Project Gray — Workspace Operating Rules

## Hard Gate S1: "As Brent Sees It" Full-Game Playable Sign-Off

Before declaring **any** visible feature, gameplay change, UI flow, stop-motion integration, or bug fix done in Project Gray (anything Brent will see, play, or review):

1. **Load and follow the `full-game-signoff` skill** (`.agents/skills/full-game-signoff/SKILL.md`).
2. **Never validate via loopholes:** No isolated test scenes replacing `main_scene`, no disabled NPCs/AI/HUD/lighting, no `--headless` fake runs, and no frame-0-only screenshots.
3. **Record → Watch → Fix → Verify:**
   - Capture a full playable run of the unmodified production `main_scene` with `tools/record_signoff.ps1`.
   - Watch the stored local video (`recording.ogv` / `.mp4`) AND inspect `filmstrip.png` via `read_file`.
   - Fix any full-assembly issues and re-record until clean.
   - Complete `SIGNOFF.md` and pass `tools/record_signoff.ps1 -VerifySignoff <signoff_dir>` (`exit 0`, hash-locked to current source).
   - Keep the verified recording permanently in `tools/signoffs/` (git-ignored) and link it directly to Brent.

*(Discovery spikes on The Beast, pure docs/Lorebook edits, and non-visual backend CLIs are exempt so exploration stays fast.)*
