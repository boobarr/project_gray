"""Review the exact conditioning images for a fitted walk, before rendering a single step."""

import argparse
import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from artwork import sources
from artwork.measure import PROFILES, scan
from artwork.review import MINIMUM, PURSE, ROSE, compare
from bible import record, retake_map, run
from build import compile_all, digest, encoded
from definition import ROOT, read_json, require
from guides import CACHE, atomic, guide_request, png, sha
from hand_props import inspect, reference_issues
from score_trial import sheet
from turnaround import VIEWS, make_plan, reference_keys
from workstation import Workstation

ISO = ("iso_front", "iso_rear")
CONFLICTS = {"missing_signal", "possible_duplicate", "wrong_side", "unexpected_visibility",
             "garment_drift", "hair_drift", "conflicting_art", "inspect_empty_grip"}
RULES = ("reference_review.py", "artwork/Art.cs", "artwork/measure.ps1", "artwork/measure.py",
         "artwork/review.py", "artwork/sources.py", "hand_props.py", "attachments/HandProps.cs",
         "attachments/probe.ps1", "visibility/compare.py", "visibility/Measure.cs",
         "visibility/wardrobe.py", "visibility_pass.py", "workstation.py")


def routes(plan, policy):
    result = {j["id"]: list(reference_keys(j, policy)) for j in plan["jobs"] if j["id"].startswith("walk_")}
    require(len(result) == 8, "Incomplete walk route")
    return result


def book_files(book, plan, name):
    # run() verified all render graphs, validation receipts and cutouts. Resolve
    # the *raw* references from those same attempts, not from the sheet.
    base = read_json(book)
    require(base["character"] == name and base["plan"] == digest(plan)
            and base["state"] == "AWAITING_ART_REVIEW"
            and base["guides"] == digest(guide_request(plan)), "Incompatible reference book")
    design = CACHE / "designs" / name / base["source"] / "design.json"
    require(sha(design) == base["manifest"], "Changed standing design")
    attempts = read_json(design)["attempts"]
    raw, sprites = {}, {}
    for key in (*VIEWS, *ISO):
        take = (base["views"][key]["attempts"] if key in VIEWS else attempts[key])[-1]
        folder = CACHE / "renders" / take["render"]
        raw[key] = folder / "raw.png"
        receipt = read_json(folder / "queue.json")
        require(receipt["graph"] == take["render"] and png(raw[key]) == receipt["sha256"],
                f"Changed raw render {key}")
        sprites[key] = book.parent / (key + ".png")
        require(png(sprites[key]) == base["frames"][key], f"Changed cutout {key}")
    return raw, sprites


def iso_conflicts(samples, keys):
    # No exact depth for standing isometrics. Require positive evidence
    # on both sides in all four search windows at the same camera angle.
    # Do not infer missing details or transfer a stride's visibility.
    result = {}
    for layer in (PURSE, ROSE):
        if len(keys) != 4 or any(layer not in samples[k]["samples"] for k in keys):
            continue
        counts = [[samples[k]["samples"][layer][side]["pixels"] for side in ("west", "east")] for k in keys]
        if all(min(pair) >= MINIMUM[layer] for pair in counts):
            result[layer] = {"status": "possible_duplicate", "side_pixels_by_window": dict(zip(keys, counts))}
    return result


def evidence(bundle, plan, report, geometry, sprites, masks, temp):
    # A book is reviewable before any walk exists. Iso views have no fitted
    # projection, so their details stay on the human checklist.
    views = {k: sprites[k] for k in VIEWS}
    hands, _ = inspect(plan, sprites, {k: v["marks"] for k, v in geometry.items()},
                       {k: v["height"] for k, v in geometry.items()}, temp)
    look = bundle["profile"]["appearance"]
    if digest(look) in PROFILES:
        angles = {j["id"]: (j["yaw"], j["elevation"]) for j in bundle["art_plan"]["jobs"]}
        windows = {key: [j["id"] for j in plan["jobs"] if j["id"].startswith("walk_")
                         and (j["yaw"], j["elevation"]) == angles[key]] for key in ISO}
        probes = {k: sprites[key] for key, keys in windows.items() for k in keys}
        samples = scan(look, report, geometry, {**views, **probes}, masks, temp)
        rows = {k: samples[k] for k in views}
        iso = {key: iso_conflicts(samples, keys) for key, keys in windows.items()}
    else:
        rows = {k: {"samples": {}} for k in VIEWS}
        iso = {}
    return {**compare(rows, report, hands), **iso}, hands


def packet(plan, policy, inputs, frames, hands):
    jobs = routes(plan, policy)
    selected = {key for keys in jobs.values() for key in keys}
    hand_issues = reference_issues(plan, hands, policy)
    views = {}
    for key in (*VIEWS, *ISO):
        items = frames.get(key, {})
        observed = {item: entry["status"] for item, entry in items.items()}
        conflicts = {item: state for item, state in observed.items() if state in CONFLICTS}
        if key in hand_issues:
            conflicts.update({k: v for k, v in hand_issues[key].items() if v != "present"})
        manual = [k for k, v in observed.items() if v not in CONFLICTS | {"consistent", "reference", "occluded"}]
        if key in ISO:
            manual = ["isometric view without exact depth"]
        views[key] = {"selected": key in selected, "conflicts": conflicts,
                      "inspect": sorted(manual), "measurements": items}
    blocked = sorted(k for k in selected if views[k]["conflicts"])
    return {"inputs": inputs, "policy": policy, "routes": jobs, "views": views, "blocked": blocked,
            "state": "BLOCKED" if blocked else "NEEDS_ART_REVIEW"}


def inventory(raw, sprites):
    return {k: {"raw": png(raw[k]), "cutout": png(sprites[k])} for k in (*VIEWS, *ISO)}


def prepare(bundle, book, policy, wardrobe, temp):
    plan = make_plan(bundle)
    name = bundle["profile"]["id"]
    raw, sprites = book_files(book, plan, name)
    if wardrobe is None:
        wardrobe = sources.WARDROBE / (name + ".zip")
        require(wardrobe.exists(), "Provide the fitted wardrobe ZIP with --wardrobe")
        require(sha(wardrobe) == read_json(sources.WARDROBE / "archives.json")[name], "Changed trial layers")
    report, geometry, masks = sources.layers(plan, wardrobe, temp)
    require(read_json(book)["guides"] == report["guides"], "Different guide for wardrobe")
    inputs = {"character": name, "bible": sha(book), "plan": digest(plan), "wardrobe": digest(report),
              "retakes": read_json(book).get("retakes", {}), "images": inventory(raw, sprites),
              "rules": {p: digest((ROOT / p).read_text(encoding="utf-8")) for p in RULES}}
    frames, hands = evidence(bundle, plan, report, geometry, sprites, masks, temp)
    require(inventory(raw, sprites) == inputs["images"], "Artwork changed during review")
    return packet(plan, policy, inputs, frames, hands), raw, sprites


def folder_for(review):
    return CACHE / "reference_reviews" / review["inputs"]["character"] / digest(review)


def decision(review, reviewer, note):
    require(isinstance(reviewer, str) and reviewer.strip(), "Name the person who reviewed the views")
    require(isinstance(note, str), "Invalid review note")
    require(not review["blocked"], "Blocked references need new artwork: " + ", ".join(review["blocked"]))
    return {"review": digest(review), "state": "APPROVED_FOR_CONDITIONING",
            "reviewer": reviewer.strip(), "note": note.strip(),
            "views": sorted(k for k, row in review["views"].items() if row["selected"])}


def approve(review, expected, reviewer, note):
    require(expected == digest(review), "Review ID changed. Inspect the current references.")
    folder = folder_for(review)
    record(folder, "review.json", review, True)
    receipt = decision(review, reviewer, note)
    require(not (folder / "withdrawn.json").exists(), "This approval was withdrawn")
    return record(folder, "approval.json", {"decision": receipt, "checksum": digest(receipt)}, False)


def verify(review):
    folder = folder_for(review)
    require(not review["blocked"], "Blocked references: " + ", ".join(review["blocked"]))
    require((folder / "review.json").exists(), "No current review. Run reference_review.py with this policy first")
    record(folder, "review.json", review, True)
    require(not (folder / "withdrawn.json").exists(), "This approval was withdrawn")
    path = folder / "approval.json"
    require(path.is_file(), f"Awaiting human approval for {digest(review)}")
    row = read_json(path)["decision"]
    receipt = decision(review, row["reviewer"], row["note"])
    record(folder, "approval.json", {"decision": receipt, "checksum": digest(receipt)}, True)
    return receipt


def authorize(bundle, book, policy, wardrobe, temp):
    review, raw, _ = prepare(bundle, book, policy, wardrobe, temp)
    receipt = verify(review)
    frozen = {}
    for key in receipt["views"]:
        path = temp / "approved" / (key + ".png")
        atomic(path, raw[key].read_bytes())
        require(png(path) == review["inputs"]["images"][key]["raw"], f"Changed conditioning image {key}")
        frozen[key] = path
    print(f"Verified {policy} approval {receipt['review']}", flush=True)
    return frozen


def board(review, raw, sprites, temp):
    keys = [k for k, view in review["views"].items() if view["selected"]]
    rows = []
    for files in (raw, sprites):
        row = []
        for k in keys:
            item = review["views"][k]
            status = "Blocked" if item["conflicts"] else "Inspect"
            tag = {"a_front": "Front", "a_right": "Right-facing", "a_left": "Left-facing", "a_back": "Back",
                   "iso_front": "Isometric front", "iso_rear": "Isometric rear"}[k]
            row.append({"file": str(files[k]), "label": f"{tag}   /   {status}"})
        rows.append(row)
    info = review["inputs"]
    title = info["character"].title() + "   /   " + review["policy"].title()
    with contextlib.redirect_stdout(io.StringIO()):
        sheet(temp / "selected.json", title, ["Model reference images", "Cutouts used by the checker"], rows)
    path = folder_for(review) / "selected.png"
    atomic(path, (temp / "selected.png").read_bytes())
    print(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("character")
    parser.add_argument("--policy", choices=("combined", "turnaround"), default="combined")
    parser.add_argument("--wardrobe", type=Path)
    parser.add_argument("--retake", action="append", default=[], metavar="VIEW=N")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--approve", metavar="REVIEW_ID", help="Record a human decision on every selected image")
    action.add_argument("--withdraw", metavar="REVIEW_ID", help="Permanently withdraw this packet's approval")
    action.add_argument("--verify", action="store_true", help="Check current live eligibility without a job")
    parser.add_argument("--reviewer")
    parser.add_argument("--note", default="")
    parser.add_argument("--sheet", action="store_true")
    args = parser.parse_args()
    try:
        bundle = {b["profile"]["id"]: b for b in compile_all()}[args.character]
        book, ready = run(bundle, Workstation(0, offline=True), verify=True, retakes=retake_map(args.retake))
        require(ready, "Incomplete book")
        with tempfile.TemporaryDirectory(dir=CACHE.parent) as scratch:
            temp = Path(scratch)
            require(not args.verify or not args.sheet, "Generate the review sheet before verifying approval")
            if args.verify:
                authorize(bundle, book, args.policy, args.wardrobe, temp)
                return 0
            review, raw, sprites = prepare(bundle, book, args.policy, args.wardrobe, temp)
            folder = folder_for(review)
            print(record(folder, "review.json", review, bool(args.approve or args.withdraw)))
            print(review["state"], digest(review))
            for k, row in review["views"].items():
                if row["selected"]:
                    print(k, row["conflicts"] or "inspect", ", ".join(row["inspect"]))
            if args.sheet:
                board(review, raw, sprites, temp)
            if args.approve:
                print(approve(review, args.approve, args.reviewer, args.note))
            if args.withdraw:
                require(args.withdraw == digest(review), "Review ID changed")
                verify(review)
                require(args.reviewer and args.reviewer.strip(), "Name the reviewer")
                print(record(folder, "withdrawn.json", {"review": args.withdraw, "reviewer": args.reviewer,
                                                       "note": args.note}, False))
            if (folder / "withdrawn.json").exists():
                print("WITHDRAWN")
                return 2
            if (folder / "approval.json").exists():
                print(verify(review)["state"])
            return 2 if review["blocked"] else 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        print(f"Reference review stopped: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
