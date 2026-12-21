"""Join the observed art to the mannequin. Never promote a hidden item to a pass."""

from build import digest
from definition import read_json, require
from guides import CACHE, png, sha
from score_trial import sheet


def decision(status, prop, hand):
    # These conservative review bands are for triage, not segmentation
    # confidence or a substitute for recognizing the object on the sprite.
    if status in ("duplicate", "wrong_hand", "ambiguous"):
        return "conflicting_art"
    if prop < .10 and hand < .10:
        return "check_occlusion" if status != "present" else "unexpected_visibility"
    if prop < .60 or hand < .30:
        return "partial_view"
    if status == "present":
        return "consistent"
    if status == "empty_grip":
        return "inspect_empty_grip"
    return "inspect_visible_prop"


def compare(report, audit):
    items = audit["items"]
    require(items == {v: k.replace("_prop", "_hand") for k, v in report["layers"].items()
                      if k.endswith("_prop")}, "Different held items")
    rows = {}
    for key, metrics in report["frames"].items():
        rows[key] = {}
        for item, slot in items.items():
            hand = metrics[slot]["fraction"]
            prop = metrics[slot.replace("_hand", "_prop")]["fraction"]
            before = audit["before"][key]["status"][item]
            patch = audit["patches"].get(key)
            observed = patch["after"]["status"][item] if patch else before
            rows[key][item] = {"original": before, "candidate": observed, "hand": hand, "prop": prop,
                               "original_review": decision(before, prop, hand),
                               "candidate_review": decision(observed, prop, hand)}
    return rows


def matched_sources(name, plan, report, audit):
    inputs = audit["inputs"]
    require(inputs["character"] == name, "Character mismatch")
    books = CACHE / "bibles" / name
    book, = [p for p in books.glob("*/bible.json") if sha(p) == inputs["bible"]]
    walk, = [p for p in (book.parent / "walks").glob("*/walks.json") if sha(p) == inputs["walks"]]
    base, steps = read_json(book), read_json(walk)
    require(base["guides"] == report["guides"] and base["plan"] == digest(plan)
            and steps["bible"] == sha(book) and steps["policy"] == inputs["policy"], "Incompatible poses")
    sprites = {k: path.parent / (k + ".png") for path, data in ((book, base), (walk, steps))
               for k in data["frames"]}
    require({k: png(p) for k, p in sprites.items()} == audit["originals"]
            == {**base["frames"], **steps["frames"]}, "Changed source art")
    return sprites


def review_sheet(directory, name, report, comparisons):
    # Show every view where a far grip and its prop are both mostly hidden,
    # plus an unobscured reference and a passing pose as controls.
    keys = ["a_front", "walk_front_f2_passing_L"]
    keys += [key for key, frame in report["frames"].items() if key not in keys and key.startswith("walk_")
             and any(values["fraction"] < .10 and frame[layer.replace("_prop", "_hand")]["fraction"] < .10
                     for layer, values in frame.items() if layer.endswith("_prop"))]
    titles, rows = [], []
    for key in keys:
        stats = report["frames"][key]
        summary = "     ".join(f"{report['layers'][k].replace('_', ' ')}  {v['fraction']:.1%}"
                               for k, v in stats.items() if k.endswith("_prop"))
        titles.append(f"{key.replace('walk_', '').title()}     /     {summary}")
        row = [{"file": str(directory / key / (image + ".png")), "label": label}
               for image, label in (("ownership", "Visible surfaces"), ("cutaway", "Stripes show occlusion"))]
        for policy, sprites in comparisons.items():
            if key.startswith("a_") and len(row) > 2:
                continue
            label = "A-pose reference" if key.startswith("a_") else (
                "Matching A-pose" if policy == "turnaround" else "Combined references")
            row.append({"file": str(sprites[key]), "label": label})
        rows.append(row)
    width = max(map(len, rows))
    for key, row in zip(keys, rows):
        if len(row) < width:
            row.insert(0, {"file": str(CACHE / "guides" / report["guides"] / (key + ".png")),
                           "label": "Fitted guide"})
    sheet(directory / "review.json", f"{name.title()}    /    Grip and prop visibility", titles, rows)
