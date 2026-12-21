# Character creation with sins and virtues

**Design proposal, December 21, 2026.** Brent restated the pairing rule from a conversation with Neon. The original transcript was unavailable. An [offline authoring trial](../tools/character_pipeline/README.md) now explores this design. The playable game still uses a placeholder villager.

## What the player chooses

- The creator offers seven opposing pairs, each with a deadly sin and a virtue.
- A pair can be left untouched. Taking one side rules out its opposite for that character.
- Every selected virtue requires a sin. The player can finish with just one virtue and one sin, necessarily from different pairs.
- Each selected trait changes a visible attribute of the character.

The earlier [handoff](../HANDOFF.md#2-game-concept) describes a point budget. Whether this proposal replaces it or coexists with it is open. The trait labels in the Bram and Tilda art trials predate this proposal.

## Working interpretation

Assume equal counts of sins and virtues when the player releases the character. This lets players experiment freely while editing. Whether they can take additional sins without another virtue is still open.

| Virtues | Sins | Untouched pairs | Distinct selections |
| --- | --- | --- | --- |
| 1 | 1 | 5 | 42 |
| 2 | 2 | 3 | 210 |
| 3 | 3 | 1 | 140 |

These are 392 unordered trait selections before cosmetic choices. For each row, choose the virtue pairs first, then choose the sin pairs from the remaining pairs. Equal counts always leave at least one pair untouched.

## What the creator has to prove

Brent wants making a person to be satisfying in its own right. If the player picks traits mainly to compensate for gaps in the community, the island has taken over as the main game. Counting combinations won't answer that concern.

### A test to try

Make two villagers with **Charity and Pride**, assuming those come from separate pairs. Give both the same ability to feed others. Let the player shape each silhouette and walk, then choose how each villager seeks recognition. Show an immediate preview from the island camera as well as the close-up.

- One wears a huge hat, takes long strides, and stands on a rock to present the first apple to a crowd.
- The other shuffles up, leaves the apple on a doorstep, then peeks around a tree to see whether the recipient noticed.

Now drop a second apple from the sky during play. Let the villagers decide whom to help. Can the player recognize each one without a nameplate, anticipate what they will do, and enjoy seeing the gesture they designed recur in a new situation? Would they want to make a third person even if the island already had enough food?

One possible division of control is for the player to shape appearance, motion and signature gestures while the simulation chooses when and toward whom to act. Let each trait offer several ways to express its visible effect. Keep unrelated appearance choices independent.

## Offline trial

The trial gives the player five kinds of choices. They shape the body and appearance, choose a soul, specify mannerisms, pick a desire, and give the character attachments. The [sample pairs and visual details](../tools/character_pipeline/choices.json) are provisional. Each chosen trait adds a detail to the art prompts. Whether multiple details read well together at island scale still needs a visual test.

Both examples have Charity and Pride. Bram's big wave and desire for admiration favor presenting the apple to a crowd. Tilda's quiet nod and desire to belong favor leaving it and peeking back. Hair and costume changes have no effect on that decision.

Brent suggested a locally trained model to interpret unexpected combinations. One experiment would give it the same shortlist of eligible responses and ask it to rank them. The game would accept only a listed response and keep the authored ordering as a fallback. Compare those choices against the current rules using the same example characters before deciding whether training is worthwhile.

## Creator playground

Another proposal is to let the player try interactions on a clay pedestal before releasing a villager. Offer or withdraw an apple, pick them up, or introduce something they fear. Reuse the same reactions on the island so players can recognize the person they made. The pedestal, game reactions and model remain future experiments.
