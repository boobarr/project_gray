"""Turn measured signals into review decisions. Never grant art approval."""

from statistics import median

from visibility.compare import decision

ROSE = "rose_in_hair"
MASK = "sleep_mask_on_forehead"
PURSE = "overstuffed_coin_purse"
SURFACES = {"hair", "top", "pants", "skirt"}
# Minimum connected area for a strong signal at 512px. A weak signal stays
# undecided. Count a second cluster only if each side independently qualifies.
MINIMUM = {ROSE: 50, PURSE: 150, MASK: 300, "heart_shaped_patch": 110,
           "knotted_red_scarf": 400, "hourglass_pendant": 95, "polished_buckle": 55,
           "belt": 300, "daisy_chain": 18}
PROFILE = {"a_right", "a_left"}


def rect(blob):
    if blob["pixels"]:
        return [blob[k] for k in ("left", "top", "right", "bottom")]


def surface(rows, key, layer, evidence):
    def area(k):
        return rows[k]["samples"][layer]["found"]["pixels"] / rows[k]["height"] ** 2

    value = area(key)
    evidence["area"] = round(value, 5)
    hair = layer == "hair"
    drift = "hair_drift" if hair else "garment_drift"
    if evidence["overlap"] < .10 or value < .002:
        return drift
    if key.startswith("a_"):
        return "reference"
    side = key.split("_")[1]
    anchor = "a_front" if side == "front" else "a_back"
    peers = [area(k) for k in rows if k.startswith("walk_" + side + "_") and k != key]
    baseline = area(anchor)
    if baseline < .002 or len(peers) != 3 or not median(peers):
        return "weak_reference"
    # A-pose proportions change with the camera. The other three strides
    # provide a second baseline without letting a bad frame vote for itself.
    ratio, peer_ratio = value / baseline, value / median(peers)
    evidence.update(anchor=anchor, relative_to_anchor=round(ratio, 3),
                    relative_to_peers=round(peer_ratio, 3))
    if not .48 <= ratio <= 1.9 or not .54 <= peer_ratio <= 1.75:
        return drift
    if hair:
        def width(k):
            b = rows[k]["samples"][layer]["found"]
            return (b["right"] - b["left"]) / rows[k]["height"]
        relative_width = width(key) / width(anchor)
        evidence["relative_width"] = round(relative_width, 3)
        if not .72 <= relative_width <= 1.35 or (peer_ratio < .75 and relative_width < .9):
            return drift
    return "consistent"


def accessory(key, layer, sample, fraction, evidence):
    strong = MINIMUM[layer]
    count = evidence["pixels"]
    if layer in (ROSE, PURSE):
        # Anatomical right changes screen side. A frontal near-profile can
        # move the expected temple across the center of the projected head.
        expected = "east" if key == "a_back" or key.startswith("walk_rear_") else "west"
        opposite = "west" if expected == "east" else "east"
        for side in (expected, opposite):
            cluster = sample[side]
            evidence[side] = {"pixels": cluster["pixels"], "box": rect(cluster)}
        evidence["expected"] = expected
        count = sample[expected]["pixels"]
        other = sample[opposite]["pixels"]
        if other >= strong and count >= strong:
            return "possible_duplicate"
        if other >= strong and fraction >= .6:
            return "wrong_side" if count < strong / 4 else "uncertain"
    if fraction < .6:
        return "partial_view"
    if count >= strong:
        return "consistent"
    return "missing_signal" if count < strong / 8 else "uncertain"


def compare(rows, report, hands):
    shared = {k for group in report.get("shared_surfaces", []) for k in group}
    frames = {}
    for key, row in rows.items():
        layers = report["frames"][key]
        frames[key] = {}
        for layer, stats in layers.items():
            if layer in {"body", "left_hand", "right_hand", "boots"}:
                continue
            fraction = stats["fraction"]
            item = {"visibility": fraction}
            frames[key][layer] = item
            sample = row["samples"].get(layer)
            if sample:
                item.update(projected=rect(sample["projected"]), box=rect(sample["found"]),
                            pixels=sample["found"]["pixels"])
                if stats["visible"]:
                    item["overlap"] = round(sample["overlap"] / stats["visible"], 4)
            if layer in shared:
                status = "shared_surface"
            elif layer in hands[key]["status"]:
                slot = report["fittings"]["items"][layer]
                item["grip"] = layers[slot]["fraction"]
                item["observed"] = hands[key]["status"][layer]
                status = decision(item["observed"], fraction, item["grip"])
            elif fraction < .1:
                status = "occluded"
                if (layer == "polished_buckle" and not stats["visible"] and "belt" not in shared
                        and (key.startswith("walk_rear_") or key == "a_back") and "rear_belt" in row["samples"]):
                    band = row["samples"]["rear_belt"]
                    clasp = band["found"]
                    item["rear_metal"] = {"box": rect(clasp), "pixels": clasp["pixels"], "open_rows": band["openRows"]}
                    if (band["openRows"] >= 4 and clasp["pixels"] >= 48 and clasp["right"] - clasp["left"] >= 10
                            and clasp["bottom"] - clasp["top"] >= 8):
                        status = "unexpected_visibility"
            elif not sample:
                status = "unscored"
            elif layer in SURFACES:
                status = surface(rows, key, layer, item)
            elif key in PROFILE:
                status = "profile_review"
            else:
                status = accessory(key, layer, sample, fraction, item)
            item["status"] = status
    return frames


def targets(frames):
    # Only an absent signal on a fully exposed front temple has a registered
    # donor. Conflicts, profiles and uncertain placements never qualify.
    source = frames["a_front"]
    if (source.get(ROSE, {}).get("status") != "consistent"
            or source.get(MASK, {}).get("status") != "consistent"
            or source["hair"]["status"] != "reference"):
        return {}
    proposals = {}
    for key, items in frames.items():
        if not key.startswith("walk_front_"):
            continue
        rose, mask = items[ROSE], items[MASK]
        if (rose["status"] != "missing_signal" or rose["visibility"] < .9 or rose["pixels"] > 5
                or mask["status"] != "consistent" or mask["visibility"] < .9
                or items["hair"]["status"] != "consistent"):
            continue
        l, t, r, b = mask["box"]
        x, y = l - 10, t + 5
        left, top, right, bottom = rose["projected"]
        if (43 <= r-l <= 60 and 16 <= b-t <= 28
                and left-15 <= x <= right+15 and top-18 <= y <= bottom+18):
            proposals[key] = [x, y]
    return proposals
