"""Conservative hand checks on registered, matted sprites. No network or GPU."""

import json
import math
from pathlib import Path
import subprocess

from build import encoded
from definition import ROOT, read_json, require
from guides import png
from turnaround import reference_keys

ASSETS = ROOT / "attachments"
BASKET = "woven_gift_basket"
SPOON = "oversized_wooden_spoon"
HANDS = ("left_hand", "right_hand")


def held_items(plan):
    return {item: slot for item, slot in plan["fittings"]["items"].items() if slot in HANDS}


def projection(path, key, points, height, plan):
    # Match the bottom of the boot ellipsoid used in studio/render.gd.
    pixels = plan["render"]["width"] / plan["camera"]["size"]
    radius = math.ceil(plan["rig"]["leg_r"] * 1.15 * .72 * pixels)
    floor = max(points["left_boot"][1], points["right_boot"][1]) + radius
    sign = 1 if points["left_hand"][0] > points["right_hand"][0] else -1
    hands = [{"slot": slot, "sign": side, "x": points[slot][0], "y": points[slot][1]}
             for slot, side in zip(HANDS, (sign, -sign))]
    return {"id": key, "path": str(path), "height": height, "floor": floor,
            "head": points["head"][0], "hands": hands}


def probe(requests, temp):
    if not requests:
        return {}
    request = temp / "request.json"
    request.write_bytes(encoded(requests))
    run = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                          ASSETS / "probe.ps1", request], capture_output=True, timeout=90)
    require(run.returncode == 0, run.stderr.decode(errors="replace")[-1400:])
    rows = json.loads(run.stdout)
    require([r["id"] for r in rows] == [r["id"] for r in requests], "Incomplete hand measurements")
    return {r["id"]: r for r in rows}


def near(h, feature, width, top, bottom):
    x, y = h[feature + "X"], h[feature + "Y"]
    return (x >= 0 and abs(h["x"] - x) <= h["height"] * width
            and top * h["height"] <= y - h["y"] <= bottom * h["height"])


def classify(item, hand, other):
    # Thresholds are relative to registered height except texture row counts,
    # which are calibrated for this 512px clay sprite pipeline.
    if item == BASKET:
        if other["texturedRows"] >= 20:
            return "wrong_hand" if hand["texturedRows"] < 4 else "ambiguous"
        if hand["texturedRows"] >= 10 and near(hand, "basket", .25, -.06, .35):
            return "present"
        if (hand["texturedRows"] < 4 and hand["alternateTexture"] < 10
                and hand["highX"] < 0 and hand["lowX"] < 0 and near(hand, "grip", .15, -.1, .1)):
            return "empty_grip"
        return "uncertain"
    if item == SPOON:
        if hand["texturedRows"] >= 20:
            return "ambiguous"
        high = near(hand, "high", .29, -.55, -.06)
        low = near(hand, "low", .24, .06, .4) and hand["stemRows"] >= 6 and hand["bowlTexture"] < 10
        if high and low:
            return "duplicate"
        if high or low:
            return "present"
        return "uncertain"
    return "unsupported"


def classify_frame(items, hands):
    opposite = {"left_hand": "right_hand", "right_hand": "left_hand"}
    return {item: classify(item, hands[slot], hands[opposite[slot]])
            for item, slot in items.items()}


def inspect(plan, sprites, landmarks, heights, temp):
    items = held_items(plan)
    jobs, results = {}, {}
    for key, path in sprites.items():
        points = landmarks.get(key)
        if not items:
            results[key] = {"status": {}}
        elif not points:
            results[key] = {"status": dict.fromkeys(items, "unprojected")}
        elif abs(points["left_hand"][0] - points["right_hand"][0]) < heights[key] * .08:
            results[key] = {"status": dict.fromkeys(items, "overlapping_hands")}
        else:
            jobs[key] = projection(path, key, points, heights[key], plan)
    for key, row in probe(list(jobs.values()), temp).items():
        hands = row["hands"]
        results[key] = {"status": classify_frame(items, hands), "hands": hands}
    return results, jobs


def usable(frame):
    return all(state == "present" for state in frame["status"].values())


def reference_issues(plan, results, policy):
    selected = {key for job in plan["jobs"] if job["id"].startswith("walk_")
                for key in reference_keys(job, policy)}
    return {key: results[key]["status"] for key in sorted(selected) if not usable(results[key])}


def check_references(plan, sprites, landmarks, heights, policy, temp):
    if not held_items(plan):
        return
    results, _ = inspect(plan, sprites, landmarks, heights, temp)
    blocked = reference_issues(plan, results, policy)
    require(not blocked, f"Walk references need hand review under {policy}: {blocked}")


def propose(items, key, frame, front, donor):
    # Limit both operations to the calibrated reference. A replacement
    # drawing needs a fresh stencil and a review of its palette and scale.
    if not key.startswith("walk_front_") or not usable(front) or usable(frame):
        return
    if items != {BASKET: "left_hand", SPOON: "right_hand"} or "hands" not in frame:
        return
    stencil = read_json(ASSETS / "stencils.json").get(png(donor))
    if not stencil or stencil["item"] != BASKET:
        return
    status = frame["status"]
    if status[BASKET] == "empty_grip" and status[SPOON] in ("present", "uncertain"):
        hand = frame["hands"][items[BASKET]]
        return BASKET, {**stencil, "kind": "hang", "donor": str(donor),
                        "x": hand["gripX"], "y": hand["gripY"]}
    if status[SPOON] == "duplicate" and status[BASKET] == "present":
        hand = frame["hands"][items[SPOON]]
        return SPOON, {"kind": "trim", "x": hand["highX"], "y": hand["highY"], "side": hand["side"]}


def repair(plan, results, jobs, donor, temp):
    items = held_items(plan)
    requests, targets = [], {}
    for key, job in jobs.items():
        decision = propose(items, key, results[key], results["a_front"], donor)
        if decision:
            item, action = decision
            targets[key] = item
            requests.append({**job, "action": action, "result": str(temp / (key + ".png")),
                             "mask": str(temp / (key + ".mask.png"))})
    patches = {}
    measured = probe(requests, temp)
    for request in requests:
        key = request["id"]
        item = targets[key]
        row = measured[key]
        after = classify_frame(items, row["hands"])
        require(after == {**results[key]["status"], item: "present"} and row["changed"] > 0,
                f"{key}: repair did not isolate and resolve {item}")
        action = request["action"]
        patches[key] = {"item": item, "operation": action["kind"], "at": [action["x"], action["y"]],
                        "changed": row["changed"], "after": {"status": after, "hands": row["hands"]},
                        "png": png(Path(request["result"])), "mask": png(Path(request["mask"]))}
    return patches
