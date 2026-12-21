"""Compare verified cutouts to fitted layers offline. Produce review proposals only."""

import argparse
import hashlib
from pathlib import Path
import sys
import tempfile
import zipfile

from artwork import sources
from artwork.measure import run, scan
from artwork.review import compare, targets, ROSE
from audit_props import SOURCES, publish, technical_checks
from bake import VALIDATOR
from bible import retake_map
from build import compile_all, digest, encoded
from definition import ROOT, read_json, require
from guides import CACHE, atomic, png, sha
from hand_props import inspect
from turnaround import make_plan

DONOR = "7b39b3892ffaab00a73429c4eac2e7f73a16610f67cbd7f2d90040347b439040"
FILES = (*SOURCES, "compare_art.py", "artwork/measure.py", "artwork/sources.py", "artwork/review.py",
         "artwork/Art.cs", "artwork/measure.ps1", "artwork/Rose.cs", "artwork/rose.ps1",
         "visibility/compare.py", "visibility_pass.py", "visibility/wardrobe.py", "visibility/Measure.cs")
FLAGS = {"possible_duplicate", "wrong_side", "missing_signal", "hair_drift", "garment_drift",
         "conflicting_art", "unexpected_visibility", "inspect_empty_grip", "inspect_visible_prop"}


def text_sha(path):
    return hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()


def propose(sprites, frames, temp):
    if png(sprites["a_front"]) != DONOR:
        return {}
    jobs = [{"key": k, "x": x, "y": y, "sprite": str(sprites[k]), "donor": str(sprites["a_front"]),
             "result": str(temp / (k + ".png")), "mask": str(temp / (k + ".mask.png"))}
            for k, (x, y) in targets(frames).items()]
    if not jobs:
        return {}
    counts = run("rose.ps1", jobs, temp)
    return {j["key"]: {"item": ROSE, "operation": "place", "donor": DONOR, "at": [j["x"], j["y"]],
                       "changed": counts[j["key"]], "png": png(Path(j["result"])), "mask": png(Path(j["mask"]))}
            for j in jobs if counts[j["key"]]}


def statuses(frames):
    return {k: {label: item["status"] for label, item in layers.items()} for k, layers in frames.items()}


def evaluate(bundle, plan, inputs, sprites, report, geometry, masks, temp):
    points = {k: pose["marks"] for k, pose in geometry.items()}
    heights = {k: pose["height"] for k, pose in geometry.items()}

    def read_art(paths):
        registered = {k: paths[k] for k in geometry}
        hands, _ = inspect(plan, registered, points, heights, temp)
        rows = scan(bundle["profile"]["appearance"], report, geometry, registered, masks, temp)
        return compare(rows, report, hands)

    frames = read_art(sprites)
    patches = propose(sprites, frames, temp)
    checks = {}
    if patches:
        after = read_art({**sprites, **{k: temp / (k + ".png") for k in patches}})
        expected = statuses(frames)
        for key, patch in patches.items():
            expected[key][ROSE] = "consistent"
            patch["after"] = after[key][ROSE]
        require(statuses(after) == expected, "Proposed changes did not isolate the missing flower")
        design = temp / "match.json"
        atomic(design, encoded({"identity": inputs["identity"]}))
        checks = technical_checks(bundle, plan, design, sprites, patches, heights, temp)
    flags = [{"pose": k, "layer": label, "status": item["status"]}
             for k, layers in sorted(frames.items()) for label, item in sorted(layers.items())
             if item["status"] in FLAGS]
    provenance = {**inputs, "identity": digest(inputs["identity"]), "wardrobe": digest(report),
                  "pipeline": {f: text_sha(ROOT / f) for f in FILES}, "validator": text_sha(VALIDATOR)}
    return {"inputs": provenance, "frames": frames, "flags": flags,
            "patches": patches, "checks": checks, "state": "EXPERIMENT_ONLY"}


def audit(bundle, policy, *, trial=False, archive=None, wardrobe=None, pack=False, verify=False, sheet=False,
          retakes=None):
    require(not retakes or not (trial or archive), "Retakes select cached walks only")
    name = bundle["profile"]["id"]
    plan = make_plan(bundle)
    if not wardrobe:
        wardrobe = sources.WARDROBE / (name + ".zip")
        require(sha(wardrobe) == read_json(sources.WARDROBE / "archives.json")[name], "Changed wardrobe trial")
    if trial:
        archive = sources.TRIAL / f"{name}-{policy}.zip"
        require(sha(archive) == read_json(sources.TRIAL / "archives.json")[archive.name], "Changed artwork trial")
    CACHE.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        temp = Path(tmp)
        report, geometry, masks = sources.layers(plan, wardrobe, temp)
        inputs, sprites = (sources.unpack(archive, geometry, temp) if archive
                           else sources.cached(bundle, policy, retakes))
        sources.validate(inputs, sprites, name, policy, plan, report)
        result = evaluate(bundle, plan, inputs, sprites, report, geometry, masks, temp)
        sources.validate(inputs, sprites, name, policy, plan, report)
        folder = CACHE / "artwork" / name / digest(result["inputs"])
        path = publish(folder, result, temp, verify)
        if pack:
            print(sources.pack(inputs, sprites, temp))
        if sheet:
            from artwork.board import board
            board(folder, sprites, result, temp)
        print(f"{name} {policy} | {len(result['flags'])} flags | {len(result['patches'])} proposals | {path}")
        return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("character")
    parser.add_argument("--policy", choices=("combined", "turnaround"), default="combined")
    parser.add_argument("--retake", action="append", default=[], metavar="VIEW=N")
    data = parser.add_mutually_exclusive_group()
    data.add_argument("--trial", action="store_true", help="Use the pinned cutouts from this checkout")
    data.add_argument("--archive", type=Path, help="Replay an artwork ZIP made with --pack")
    parser.add_argument("--wardrobe", type=Path, help="Wardrobe ZIP from visibility_pass.py")
    parser.add_argument("--pack", action="store_true", help="Save the verified inputs for offline replay")
    parser.add_argument("--verify", action="store_true", help="Recompute and compare existing proposals and audit")
    parser.add_argument("--sheet", action="store_true", help="Make a review sheet")
    args = parser.parse_args()
    try:
        bundle = {b["profile"]["id"]: b for b in compile_all()}[args.character]
        audit(bundle, args.policy, trial=args.trial, archive=args.archive, wardrobe=args.wardrobe,
              pack=args.pack, verify=args.verify, sheet=args.sheet, retakes=retake_map(args.retake))
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        print(f"Artwork comparison stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
