"""Rebuild contact sheets exclusively from verified turnaround and walk records."""

from definition import DIRECTIONS, PHASES, read_json
from guides import CACHE
from score_trial import sheet
from turnaround import VIEWS


def cell(path, label):
    return {"file": str(path), "label": label}


def crop(path, label, center, size):
    xy = [max(0, min(512 - size, c - size // 2)) for c in center]
    return {**cell(path, label), "crop": [*xy, size]}


def candidate(record, key, folder, guide, label):
    if key not in record:
        return cell(guide / (key + ".png"), label + " / blocked guide")
    last = record[key]["attempts"][-1]
    if not last["pass"]:
        return cell(CACHE / "renders" / last["render"] / "raw.png", label + " / rejected raw")
    return cell(folder / (key + ".png"), label)


def boards(name, path, control=None):
    walks = read_json(path) if path.name == "walks.json" else None
    folder = path.parents[2] if walks else path.parent
    book = read_json(folder / "bible.json")
    guides = CACHE / "guides" / book["guides"]
    views = book["views"]
    result = [candidate(views, k, folder, guides, label) for k, label in
              zip(VIEWS, ("Front", "Facing right", "Back", "Facing left"), strict=True)]
    landmarks = read_json(guides / "landmarks.json")["a_front"]
    front = CACHE / "renders" / views["a_front"]["attempts"][-1]["render"] / "raw.png"
    facing = [cell(folder / (k + ".png"), label)
              for k, label in (("iso_front", "Front three-quarter"), ("iso_rear", "Rear three-quarter"))]
    facing.extend([crop(front, "Face / front", landmarks["head"], 176),
                   crop(front, "Costume / front", [256, landmarks["head"][1] + 110], 218)])
    sheet(folder / "turnaround.json", name + "   /   Reference review",
          ["A-pose views", "Mannequin and fitted accessories", "Original isometric views and reference details"],
          [result, [cell(guides / (k + ".png"), c["label"]) for k, c in zip(VIEWS, result)], facing])
    details = []
    for item, slot in book["fittings"]["items"].items():
        size = 158 if slot.endswith("hand") else 118
        center = landmarks[item]
        details.append([crop(guides / "a_front.png", slot.replace("_", " ").title(), center, size),
                        crop(front, "Front / inspect placement", center, size)])
    sheet(folder / "accessories.json", name + "   /   Fittings",
          [k.replace("_", " ").title() for k in book["fittings"]["items"]], details)
    if walks:
        rows, labels = [], []
        for side in DIRECTIONS:
            keys = [f"walk_{side}_{p}" for p in PHASES]
            if control:
                labels.append(side.title() + " walk   /   Original")
                rows.append([cell(control / (k + ".png"), p.replace("_", " ")) for k, p in zip(keys, PHASES)])
            labels.append(side.title() + " walk   /   With turnaround")
            rows.append([candidate(walks["walks"], k, path.parent, guides, p.replace("_", " "))
                         for k, p in zip(keys, PHASES)])
        filename = "comparison.json" if control else "walk-review.json"
        policy = "A-pose only" if walks["policy"] == "turnaround" else "Three references"
        sheet(path.parent / filename, name + "   /   " + policy, labels, rows)
    return result
