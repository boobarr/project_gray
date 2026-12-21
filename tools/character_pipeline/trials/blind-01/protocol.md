# Blind production trial 01

Freeze the definitions and this protocol before looking at any images. Use the production tools from commit `8a7bdef`. This is an off-game workstation trial. Keep the playable project unchanged.

| Order | Definition | Silhouette and gait | Requested soul details |
| --- | --- | --- | --- |
| 1 | Mara | Short, round, skirt, heavy stomp | Red scarf, daisy chain |
| 2 | Ivo | Tall, angular, trousers, lanky stride | Coin purse, hourglass pendant, polished buckle, rolled sleeves |
| 3 | Nell | Medium, overalls, heavy stomp | Sleep mask, oversized spoon, rose, heart patch, wooden buttons, gift basket |

Seeds come from Python `zlib.crc32(("project_gray/blind-01/" + id).encode("ascii"))`. Every initial override map must be empty. Varying body, clothing, gait and detail count together tests feasibility. It cannot isolate the effect of any one choice.

## Baseline

1. Check all definitions. Run the existing `bake.py <id> --live --limit 60` separately in the specified order. Keep the model, guides, thresholds and automatic retry schedule unchanged. The cap accommodates all default candidates. Resume interrupted transport with the same inputs. Preserve logs and hashes. Count a cached render once per attempted recipe.
2. Count requested jobs (13 per person), reached jobs, first-candidate passes, recoveries by automatic retry, exhausted jobs and jobs blocked by earlier failures. Record candidate count, loop results and whether a manifest was produced. A failed run stays in the sample. Do not infer a pass for a missing loop or frame.
3. Finish all three runs before any manual adjustment. Review each available pose in sequence against the definition and anchor. Mark wrong facing, anatomy, identity, garment or prop discontinuity, and apparent repeated or reversed steps. Count a requested detail only if visually recognizable in the isometric front standing view. Record ambiguities separately. Exclude genuinely hidden surfaces when judging continuity. A technical pass alone is insufficient for art acceptance.
4. Count a character as usable without intervention only with a verified complete set, all requested details recognizable, and no required art corrections. Report the number of unique affected jobs as a lower bound for visible rework, with shared anchor or design problems called out separately. Do not project a production yield from three samples.

## Bounded follow-up

Keep baseline inputs and results separate. For a technical failure, allow one diagnostic repair pass of at most four additional candidates per person for the first blocker. Use the next seed offsets +111 and +148, each with denoise 0.64 then 0.55, in that order. Keep the first candidate meeting the failed checks and resume the original schedule for later jobs. Stop at the next blocker. Record the override, extra attempts and remaining failures separately. Do not overwrite baseline definitions, relax checks or retouch art. For visual failures, inventory the required corrections without hand-tuning away the evidence.
