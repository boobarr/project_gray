"""Audit a verified walk offline and save isolated hand repair proposals."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from bake import LIMITS, VALIDATOR, context_for
from bible import record, run
from build import compile_all, digest, encoded
from definition import DIRECTIONS, ROOT, read_json, require
from guides import CACHE, atomic, png, sha
from hand_props import check_references, held_items, inspect, reference_issues, repair, usable
from score_trial import sheet, walk_checks
from turnaround import make_plan
from workstation import Workstation

SOURCES = ("hand_props.py", "audit_props.py", "attachments/HandProps.cs",
           "attachments/probe.ps1", "attachments/stencils.json")


def technical_checks(bundle, plan, design, sprites, patches, heights, temp):
    identity = temp / "identity.json"
    atomic(identity, encoded(read_json(design)["identity"]))
    candidate = {**sprites, **{key: temp / (key + ".png") for key in patches}}
    changed = {candidate[key] for key in patches}
    checks = {}
    for job in plan["jobs"]:
        key = job["id"]
        if not key.startswith("walk_"):
            continue
        ctx = context_for(bundle, job, candidate)
        if key not in patches and changed.isdisjoint(ctx.prior):
            continue
        # These cutouts have already been matted. Re-matting would change
        # pixels outside the mask. Recheck every phase that uses a new prior.
        report = temp / (key + ".json")
        result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                 VALIDATOR, "-InputPaths", candidate[key], "-ReportPath", report,
                                 "-GuideHeight", str(heights[key]), "-Bible", identity, *LIMITS,
                                 *ctx.arguments()], capture_output=True, timeout=60)
        require(report.exists(), result.stderr.decode(errors="replace")[-1200:])
        data = read_json(report)
        require(result.returncode == 0 and data["pass"], f"Pose rejected {key}: {data['failures']}")
        checks[key] = {"pose": ctx.role, "pass": True, "inputs": ctx.inputs()}
    loops = walk_checks(candidate, identity, temp, context_for(bundle))
    require(len(loops) == len(DIRECTIONS) and all(row["pass"] for row in loops.values()),
            f"Repaired loop rejected: {loops}")
    return {"phases": checks, "loops": loops}


def publish(folder, report, temp, verify):
    for key, change in report["patches"].items():
        for suffix, field in ((".png", "png"), (".mask.png", "mask")):
            file = folder / (key + suffix)
            if not file.exists():
                require(not verify, f"Missing repair output {file}")
                atomic(file, (temp / file.name).read_bytes())
            require(png(file) == change[field], f"Changed repair output {file}")
    return record(folder, "audit.json", report, verify)


def audit(bundle, policy, *, verify=False, references=False):
    path, ok = run(bundle, Workstation(0, offline=True), verify=True, walks=not references, policy=policy)
    require(ok, f"Incomplete trial {path}")
    book = path if references else path.parents[2] / "bible.json"
    base = read_json(book)
    name = base["character"]
    plan = make_plan(bundle)
    directory = CACHE / "guides" / base["guides"]
    points = read_json(directory / "landmarks.json")
    heights = read_json(directory / "heights.json")
    sprites = {key: book.parent / (key + ".png") for key in base["frames"]}
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        temp = Path(tmp)
        if references:
            check_references(plan, sprites, points, heights, policy, temp)
            print(f"{name}: {policy} hand reference check passed")
            return
        walks = read_json(path)
        sprites.update({key: path.parent / (key + ".png") for key in walks["frames"]})
        originals = {**base["frames"], **walks["frames"]}
        inputs = {"character": name, "policy": policy, "bible": sha(book), "walks": sha(path),
                  "pipeline": {p: hashlib.sha256((ROOT / p).read_text(encoding="utf-8").encode()).hexdigest()
                               for p in SOURCES}}
        results, jobs = inspect(plan, sprites, points, heights, temp)
        patches = repair(plan, results, jobs, sprites["a_front"], temp)
        checks = technical_checks(bundle, plan, CACHE / "designs" / name / base["source"] / "design.json",
                                  sprites, patches, heights, temp) if patches else {"loops": walks["loops"]}
        require(originals == {key: png(file) for key, file in sprites.items()}, "Original sprite changed")
        unresolved = [key for key in sorted(walks["frames"])
                      if not usable(patches[key]["after"] if key in patches else results[key])]
        report = {"inputs": inputs, "items": held_items(plan), "originals": originals, "before": results,
                  "blocked_references": reference_issues(plan, results, policy), "patches": patches,
                  "checks": checks, "unresolved_walk_frames": unresolved, "state": "EXPERIMENT_ONLY"}
        folder = CACHE / "attachments" / name / digest(inputs)
        receipt = publish(folder, report, temp, verify)
        print(f"{policy}: {len(patches)} proposed repairs, {len(unresolved)} walk frames unresolved. {receipt}")
        return receipt, sprites


def comparison(name, audits):
    rows, titles = [], []
    for receipt, sprites in audits:
        report = read_json(receipt)
        for key, patch in report["patches"].items():
            x, y = patch["at"]
            size = 150
            crop = [max(0, min(512 - size, x - size // 2)), max(0, min(512 - size, y - 40)), size]
            source = str(sprites[key])
            result = str(receipt.parent / (key + ".png"))
            mask = str(receipt.parent / (key + ".mask.png"))
            policy = report["inputs"]["policy"]
            titles.append(f"{policy.title()}   /   {key[5:]}   /   {patch['item']}")
            rows.append([{"file": source, "label": "Original"},
                         {"file": source, "label": "Detail before", "crop": crop},
                         {"file": mask, "label": f"{patch['changed']:,} changed pixels", "crop": crop},
                         {"file": result, "label": "Detail after", "crop": crop},
                         {"file": result, "label": "Proposed edit"}])
    if rows:
        directory = CACHE / "attachments" / name / "reviews" / digest([sha(path) for path, _ in audits])
        sheet(directory / "repairs.json", f"{name.title()}    /    Held object repairs", titles, rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("character")
    parser.add_argument("--policy", choices=["combined", "turnaround", "both"], default="combined")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--references", action="store_true", help="Preflight a character bible before walking")
    mode.add_argument("--verify", action="store_true", help="Rebuild and compare proposals offline")
    parser.add_argument("--sheets", action="store_true")
    args = parser.parse_args()
    try:
        require(not args.references or not args.sheets and args.policy != "both", "Preflight one policy at a time")
        bundle = {b["profile"]["id"]: b for b in compile_all()}[args.character]
        policies = ("combined", "turnaround") if args.policy == "both" else (args.policy,)
        audits = [audit(bundle, p, verify=args.verify, references=args.references) for p in policies]
        if args.sheets:
            comparison(args.character, audits)
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Hand audit stopped: {error}")
    finally:
        print("New submissions: 0")


if __name__ == "__main__":
    main()
