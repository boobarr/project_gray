"""Audit finished blind bakes offline, including jobs that stopped before publication."""

import argparse
import contextlib
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import zlib

from bake import VALIDATOR, FrameContext, assemble, assess, candidates, context_for, identity, validate
from build import compile_all, digest, encoded
from definition import DIRECTIONS, PHASES, ROOT, read_json, require
from guides import CACHE, atomic, render_guides, sha
from review import rows_for_set
from workstation import Workstation


def blind_seed(trial, name):
    return zlib.crc32(f"project_gray/{trial}/{name}".encode("ascii"))


def counts(attempts):
    return {
        "requested": len(attempts),
        "reached": sum(bool(row) for row in attempts.values()),
        "first_pass": sum(1 for row in attempts.values() if row and row[0]["pass"]),
        "recovered": sum(1 for row in attempts.values() if len(row) > 1 and row[-1]["pass"]),
        "exhausted": sum(1 for row in attempts.values() if row and not row[-1]["pass"]),
        "blocked": sum(not row for row in attempts.values()),
        "candidates": sum(len(row) for row in attempts.values()),
    }


def walk_checks(sprites, bible, temp, context=FrameContext()):
    loops = {}
    for side in DIRECTIONS:
        names = [f"walk_{side}_{phase}" for phase in PHASES]
        if not all(k in sprites for k in names):
            break
        result = validate([sprites[k] for k in names], temp / side, bible=bible, loop=True, context=context)
        loops[side] = {k: result[k] for k in ("pass", "failures", "sequence")}
        if not result["pass"]:
            break
    return loops


def audit(bundle, trial):
    name = bundle["profile"]["id"]
    plan = bundle["art_plan"]
    seed = blind_seed(trial, name)
    require(all(job["seed"] == seed and not job["override"] for job in plan["jobs"]),
            f"{name}: seed mismatch or frame override in blind baseline")
    return inspect_run(bundle)


def inspect_run(bundle):
    name = bundle["profile"]["id"]
    plan = bundle["art_plan"]
    guides = render_guides(plan, verify=True)
    directory = guides["iso_front"].parent
    heights = read_json(directory / "heights.json")
    validator = hashlib.sha256(VALIDATOR.read_text(encoding="utf-8").encode()).hexdigest()
    ws = Workstation(0, offline=True)
    attempts = {j["id"]: [] for j in plan["jobs"]}
    raw_frames, sprites, anchors = {}, {}, []
    images = {k: (path, "Blocked / guide") for k, path in guides.items()}
    loops = {}
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        bible = None
        for job in plan["jobs"]:
            key = job["id"]
            anchor = raw_frames[job["anchor"]] if job["anchor"] else None
            for take in candidates(job):
                raw = ws.render(CACHE, plan["render"], take, guides[key], anchor)
                sprite, report, checksum = assess(CACHE, raw, heights[key], bible, validator, verify=True,
                                                  context=context_for(bundle, job, sprites))
                attempts[key].append({
                    "seed": take["seed"], "denoise": take["denoise"], "render": raw.parent.name,
                    "evaluation": sprite.parent.name, "result_sha256": checksum,
                    "pass": report["pass"], "failures": report["failures"],
                })
                if not report["pass"]:
                    images[key] = (raw, "Rejected / raw")
                    continue
                raw_frames[key], sprites[key] = raw, sprite
                images[key] = (sprite, "Retry" if len(attempts[key]) > 1 else "First")
                if key in ("iso_front", "iso_rear"):
                    frame = report["frames"]
                    anchors.append(frame[0] if isinstance(frame, list) else frame)
                    bible = Path(tmp) / "identity.json"
                    atomic(bible, encoded(identity(*anchors)))
                break
            if key not in sprites:
                break
        if len(sprites) == len(attempts):
            loops = walk_checks(sprites, bible, Path(tmp), context_for(bundle))
    manifest = None
    if len(loops) == len(DIRECTIONS) and all(row["pass"] for row in loops.values()):
        with contextlib.redirect_stdout(io.StringIO()):
            path = assemble(bundle, guides, CACHE, ws, verify=True)
        saved = read_json(path)
        require(saved["attempts"] == {k: [{a: b for a, b in t.items() if a != "failures"} for t in row]
                                      for k, row in attempts.items()}, "Attempt history differs from publication")
        manifest = {"set": path.parent.name, "sha256": sha(path)}
    result = {"character": name, "seed": plan["jobs"][0]["seed"], "art_sha256": bundle["art_sha256"],
              "definition": bundle["inputs"]["character"], "guides": directory.name, "validator": validator,
              "counts": counts(attempts), "attempts": attempts, "loops": loops, "manifest": manifest}
    return result, images


def sheet(path, name, titles, rows):
    spec = {"name": name, "titles": titles, "rows": rows, "contrast": True}
    atomic(path, encoded(spec))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    ROOT / "sheet.ps1", path], check=True, timeout=60)
    print(path.with_suffix(".png"))


def cell(images, key):
    file, status = images[key]
    label = key.replace("walk_", "").replace("_", " ").title()
    return {"file": str(file), "label": f"{label}  /  {status}"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trial", help="Seed namespace, for example blind-01")
    parser.add_argument("characters", nargs="+")
    parser.add_argument("--sheets", action="store_true")
    args = parser.parse_args()
    require(args.trial.isascii() and args.trial.replace("-", "").isalnum(), "Invalid trial name")
    require(len(args.characters) == len(set(args.characters)), "Repeated character")
    bundles = {b["profile"]["id"]: b for b in compile_all()}
    require(set(args.characters) <= bundles.keys(), "Unknown character")
    sheets = {}
    results = []
    for name in args.characters:
        bundle = bundles[name]
        result, images = audit(bundle, args.trial)
        results.append(result)
        print(name, result["counts"], "verified" if result["manifest"] else "stopped")
        sheets[name] = images
    document = {"trial": args.trial, "results": results}
    output = CACHE / "trials" / args.trial / digest(document)
    path = output / "audit.json"
    if path.exists():
        require(path.read_bytes() == encoded(document), "Stored audit has changed")
    else:
        atomic(path, encoded(document))
    if args.sheets:
        overview = []
        titles = []
        for name, images in sheets.items():
            titles.append(bundles[name]["profile"]["name"])
            rows = [[cell(images, Path(c["file"]).stem) for c in row] for row in rows_for_set(Path("."))]
            sheet(output / f"{name}.json", titles[-1] + "   /   " + args.trial,
                  ["Standing views", "Front walk", "Rear walk"], rows)
            overview.append([cell(images, k) for k in ("iso_front", "front", "iso_rear",
                             "walk_front_f1_contact_L", "walk_rear_f3_contact_R")])
        sheet(output / "overview.json", "Blind production trial", titles, overview)
    print(path)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Audit stopped: {error}")
