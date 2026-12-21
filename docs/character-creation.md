# Creating a villager in Project Gray

**Make a person, then recognize them by what they do.** The test for the creator is whether you want to make another villager even when the island already has everything it needs.

Imagine a huge, muscular man with a tiny moustache. He is charitable, proud, desperate for admiration and terrified of chickens. He gives his lunch to a hungry neighbor, waits for applause and gets no reaction. Then a chicken wanders over and he runs screaming.

The player chose every ingredient of that moment. The island supplied the hungry neighbor, the indifferent audience and the chicken. That's the kind of surprise we're aiming for.

**Design status, December 21, 2026.** This page describes the proposed player experience. An [offline trial](#offline-trial) demonstrates a single decision. The playable island still uses a placeholder villager.

## What the player chooses

The creator has five dimensions. Sins and virtues are one of them, under **Soul**.

| Player choice | What the player shapes | How it shows up |
| --- | --- | --- |
| **Body and appearance** | Height, build, proportions, face, hair, clothing and distinctive physical details | A silhouette you can recognize from the island camera. A giant with a tiny moustache can be as timid as anyone else. |
| **Soul** | Strengths and flaws, chosen from opposing sins and virtues | Traits make particular reactions possible. Each trait also offers a choice of visible details. |
| **Mannerisms** | How the villager walks, stands, greets, laughs, cries, celebrates and shows anger | A familiar way of moving and reacting. In the trial, a big wave or a quiet nod can influence how someone gives a gift. |
| **Desires** | What the villager wants most from life | The trial offers admiration, belonging, comfort or independence. Two people can do the same kind thing for different reasons. |
| **Attachments** | What the villager loves, fears, obsesses over or refuses to tolerate | An apple, a chicken, thunder, flowers or a crowd can make the same situation feel different to different villagers. |

The proposed division of control is that **the player designs how the villager expresses themselves, and the simulation decides when and toward whom they act**. You might choose how someone seeks recognition. You don't have to write a scene for every neighbor they might meet.

## How visuals and behavior connect

A trait can influence both appearance and behavior. The player chooses a visual expression of that trait. For example, Charity can make offering food possible and can be expressed with a spare food pouch or a woven gift basket. Switching between the pouch and the basket keeps Charity intact.

A gesture can carry information too. A big wave is visible, and the greeting is also one of the facts used to rank reactions in the apple example. Walk style shapes movement. The current example makes no decision from a villager's build, hair, clothes, walk or choice of accessory.

The art goal is to let players choose proportions, hairstyle, garment, material, color and accessories independently. A player should be able to move or remove a specific accessory without rebuilding the person. The art pipeline tests that idea with [separate wardrobe layers](../tools/character_pipeline/trials/wardrobe-01/README.md) and [Ivo's removable belt pouch](../tools/character_pipeline/trials/pouch-01/README.md). Whether all trait details stay legible from above is still an open visual question.

## Creator playground

Before releasing a villager, put them on a small clay pedestal and let the player try things with a giant hand.

- Poke them, offer an apple, then take it away.
- Bring in something they fear. Try the same situation after changing an attachment.
- Ask them to walk, pick them up and turn them over.
- Switch between a close-up and the island camera. Can you recognize the same stance and gesture at both scales?

The proposed payoff is recognition. When a chicken approaches later on the island, the player should recognize the reaction they discovered on the pedestal. The pedestal and those live interactions are still proposals.

## What the creator has to prove

### A test to try

Give two villagers **Charity and Pride** and the same ability to feed someone. Let the player choose how each seeks recognition.

- One wears a huge hat, takes long strides and stands on a rock to present the first apple to a crowd.
- The other shuffles up, leaves an apple on a doorstep and peeks around a tree to see whether the recipient noticed.

Now drop a second apple onto the island. Let the villagers decide whom to help. Can the player tell them apart without a nameplate, anticipate what each will do and enjoy seeing a familiar gesture in a new situation? Would they want to make a third person even if the island already had enough food?

## Offline trial

The [character definitions](../tools/character_pipeline/README.md#author-a-character) currently support body and appearance, traits with visible details, a walk and greeting, one desire, and lists of loves and fears. The offline example asks what happens when a villager with an apple sees a hungry neighbor.

| | [Bram](../tools/character_pipeline/characters/bram.json) | [Tilda](../tools/character_pipeline/characters/tilda.json) |
| --- | --- | --- |
| Soul | Charity and Pride | Charity and Pride |
| Visible details | Spare food pouch and polished buckle | Woven gift basket and embroidered trim |
| Mannerisms | Heavy stomp and big wave | Lanky stride and quiet nod |
| Desire | Admiration | Belonging |
| Attachments | Loves apples and fears chickens | Loves chickens and fears thunder |
| Selected response | Presents the apple to a crowd | Leaves the gift and peeks back |

The [response rules](../tools/character_pipeline/choices.json) first check which actions are available. Both characters qualify for both ways of giving the gift. Bram's desire for admiration and big wave favor the public presentation. Tilda's desire to belong and quiet nod favor the private gift. Love of apples can also favor saving the apple, and fear of apples makes stepping back possible. The [offline compiler](../tools/character_pipeline/build.py) ranks the available responses by matching facts and uses the designer's order to break ties.

**Possible later experiment.** A locally trained model could interpret unusual combinations by ranking the same shortlist of permitted reactions. The game would accept only a listed action and keep the authored ordering as a fallback. Compare it with the existing rules on the same characters before deciding whether training is worthwhile. The current example uses authored rules.

## Soul choices

The seven pairs and visible details below are the trial's [editable examples](../tools/character_pipeline/choices.json). Each selected trait contributes a detail to the art prompts. Some earlier character art predates these choices.

| Sin | Example details | Virtue | Example details |
| --- | --- | --- | --- |
| Pride | Polished buckle or embroidered trim | Humility | Plain wooden buttons or hand-sewn hem |
| Greed | Overstuffed coin purse or heavy key ring | Charity | Spare food pouch or woven gift basket |
| Wrath | Knotted red scarf or dented brass cuffs | Patience | Smooth worry beads or hourglass pendant |
| Envy | Mirror brooch or mismatched fancy earrings | Kindness | Daisy chain or heart-shaped patch |
| Gluttony | Crumb-covered collar or oversized wooden spoon | Temperance | Tiny measuring cup or tied water flask |
| Sloth | Sleep mask on the forehead or padded neck roll | Diligence | Rolled work sleeves or tool apron |
| Lust | Rose in the hair or ribbon of love letters | Chastity | Silver lily pin or white cord bracelet |

## Working interpretation

A pair may be left untouched. Choosing one side rules out its opposite. Every chosen virtue requires a sin, so the smallest valid selection is one virtue and one sin from different pairs.

The trial uses equal counts at release and lets players experiment while editing. This gives 392 unordered selections before cosmetic choices.

| Virtues | Sins | Untouched pairs | Distinct selections |
| --- | --- | --- | --- |
| 1 | 1 | 5 | 42 |
| 2 | 2 | 3 | 210 |
| 3 | 3 | 1 | 140 |

Two design decisions remain open. Can the player take extra sins without another virtue? Does this pairing rule replace the earlier [point budget](../HANDOFF.md#2-game-concept) or coexist with it?
