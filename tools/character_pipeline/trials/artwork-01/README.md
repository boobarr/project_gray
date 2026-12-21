# Artwork comparison across 44 cutouts

**The references themselves contain two of the clearest mistakes.** Nell's back A-pose has a flower on each side. Ivo's has a pouch on each hip. Inspect those references before using them to condition more frames. Neither conflict has a safe automatic removal.

The checker compared 12 A-poses and 32 walk frames with [36 fitted poses](../wardrobe-01/README.md). Nell's second walk uses the same A-poses and guide layers. The table below counts each distinct image once when describing a defect. The audit links retain each experiment separately.

| Art review | Observation | Decision | Audit |
| --- | --- | --- | --- |
| [Nell with three references](nell-combined.png) | No rose on front steps 1 and 3 despite full exposure. Two flowers in the back reference. | Two isolated front proposals. Keep the back open. | [Results](nell-combined.json) |
| [Nell with the matching A-pose](nell-turnaround.png) | The flower moves to her left temple in front step 1. | Leave the existing flower in place for review. Moving it would require rebuilding the hair beneath it. | [Results](nell-turnaround.json) |
| [Ivo](ivo-combined.png) | Two leather clusters in the rear reference, all four front steps and rear step 4. Each crop shows two pouches. | Review six images. His rear buckle is correctly hidden in the fitted walk. | [Results](ivo-combined.json) |
| [Mara](mara-combined.png) | Front step 4 has 69% of the median hair area of the other front steps and 80% of the reference width after scaling for height. | Inspect her hair and head angle together. No replacement proposed. | [Results](mara-combined.json) |

![Nell's front and rear temples, donor, masks and two proposals](nell-combined.png)

## How an edit qualifies

1. Start with verified cutouts, the matching guide and the measured frontmost surface for the same pose. Register height and crown position. The fitted silhouette and the clay head differ, so a small item can lie outside the exact projected shape. Use a bounded search around the projection and keep the measured rectangle in the audit.
2. For a flower, check both temples independently. Require a strongly exposed front temple with essentially no petal color, a visible forehead mask at the right scale, and consistent hair. Find the placement from the mask's left edge. A partly hidden flower, a second flower or a wrong-side flower never triggers an insertion.
3. Use the [exact donor](../../attachments/fixtures/a_front.png) and [traced stencil](../../artwork/Rose.cs). Allow only background, teal hair and the narrow matte edge between them. Reject gaps and insufficient hair contact. Reopen the saved PNGs, check every RGBA difference against the mask and compare every inserted pixel to the donor.
4. Repeat the artwork and hand checks. Only the two targeted decisions may change. Rerun every affected phase and both walk loops. Preserve the original hashes. The first proposal changes **295 pixels**, the second **299**. All four front phases and both loops passed. These two candidates remain separate from the [previous hand proposals](../attachments-01/README.md).

The donor is purple. Some existing flowers are red. The checker accepts both colors as flower evidence. The artist still needs to decide which color belongs to Nell. The cutout also shows damage to her smile. Neither issue is addressed by the two insertions.

![Nell's wrong-side flower using only the matching A-pose](nell-turnaround.png)

## Reading the checks

- The [rules](../../artwork/review.py) distinguish missing evidence, conflicts, partial views, occlusion, shared geometry and unsupported selections. The `flags` list also includes hand checks, so it is longer than the table above. A flag is a request for inspection. It does not prove an object is missing.
- Hair, tops and lower garments use material coverage in the projected region and normalized area compared with the facing A-pose and the other three steps. Hair also uses relative width. Color can miss a change of cut or a different hairstyle with the same silhouette. No fitted walk crossed the garment threshold. The detector cannot certify the fit, gait or garment construction.
- Nell's mask and heart patch, Ivo's belt, buckle and pendant, and Mara's scarf and daisies use connected color regions. The rear buckle check looks for a metallic outline with an opening on the belt. A bright patch of leather alone is insufficient. The tests distinguish the two misplaced buckles in the [earlier walk](controls.json) from the four clean fitted steps.
- Mara's waist flowers stay in partial review throughout the walk. The checker cannot count daisies, validate the cord or decide if a loose loop is intentional. Nell's buttons and Ivo's rolled sleeves remain unscored. The [hand checks](../../hand_props.py) still defer Nell's obscured rear basket in step 3 of the matching-view walk.
- These are calibration cases from three designs. The [tests](../../test_artwork.py) also use five older control frames and a deliberately incorrect shirt material. They measure repeatability and known failure modes. Performance on a new design is unknown.

![Ivo's single front pouch and the additional pouches in the walk](ivo-combined.png)

![Mara's hair across the two directions](mara-combined.png)

## Replay

Run the [offline commands](../../README.md#compare-the-rendered-art) to regenerate the sheets and proposals. The [input archives](archives.json) contain the original frame hashes, plan, guide and source IDs and any cutouts missing from the existing hand fixtures. The [control manifest](controls.json) pins the older images separately. No game, GPU, render service or previous output cache is required.

```powershell
python -B tools/character_pipeline/test_artwork.py
```

All output remains experimental. The comparison does not edit the source sprites, approve a reference, submit a job or change the playable game.
