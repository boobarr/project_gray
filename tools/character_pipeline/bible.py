"""Build and replay character turnaround and fitted walk experiments on a verified design."""

import argparse
import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile

from bake import FrameContext, assemble, assess, candidates, context_for
from bible_review import boards
from build import compile_all, digest, encoded
from definition import DIRECTIONS, PHASES, ROOT, read_json, require
from guides import CACHE, atomic, png, render_guides, sha
from hand_props import check_references
from score_trial import sheet, walk_checks
from turnaround import VIEWS, make_plan, reference_keys
from workstation import Workstation


def baseline(bundle, *, standing=True):
    # The base design must verify offline before the first new submission.
    with contextlib.redirect_stdout(io.StringIO()):
        guides = render_guides(bundle["art_plan"], verify=True)
        return assemble(bundle, guides, CACHE, Workstation(0, offline=True), verify=True, standing=standing)


def record(folder, name, document, verify):
    path = folder / name
    if path.exists():
        require(path.read_bytes() == encoded(document), f"Changed record {path}")
    else:
        require(not verify, f"Missing record {path}")
        atomic(path, encoded(document))
    return path


def context(bundle, job, sprites):
    if job["pose"] != "a_pose":
        return context_for(bundle, job, sprites)
    role = {"a_back": "Rear", "a_right": "ProfileRight", "a_left": "ProfileLeft"}.get(job["id"])
    held = context_for(bundle).held
    return FrameContext(held, role, sprites["iso_front"]) if role else FrameContext(held)


def frame_info(report):
    frames = report["frames"]
    return frames[0] if isinstance(frames, list) else frames


def view_identity(data, key):
    # Compare projected stature at the same camera angle. The isometric
    # view shortens the silhouette relative to a low turntable camera.
    reference = {"a_front": "front", "a_back": "back", "a_left": "side", "a_right": "side"}[key]
    row = data["attempts"][reference][-1]
    receipt = read_json(CACHE / "checks" / row["evaluation"] / "result.json")
    require(digest(receipt["record"]) == row["result_sha256"], "Changed source frame metrics")
    height = frame_info(receipt["record"]["report"])["bbox"][3]
    return {**data["identity"], "pixel_ground_truth": {"canonical_bbox_height_px": height}}


def projection_failures(key, points, frame, plan):
    if key in ("a_front", "a_back"):
        span = abs(points["left_hand"][0] - points["right_hand"][0])
        if frame["bbox"][2] < 0.90 * span:
            return ["A-pose too narrow for projected hands"]
    elif key in ("a_left", "a_right"):
        # Side projection of the boot ellipsoid in studio/render.gd. A broad
        # boot on a short villager occupies more of their height than on Ivo.
        rig = plan["rig"]
        pixels = plan["render"]["width"] / plan["camera"]["size"]
        shoe = 2 * rig["leg_r"] * 1.15 * 1.45 * pixels
        if frame["boot_span_px"] > shoe * 1.5:
            return ["Profile feet do not overlap by half a boot"]
        depth = max(rig["head_r"], rig["belly_rz"], rig.get("skirt_bot_r", 0))
        # The spoon extends forward from the grip and the basket behind it.
        # Ignore neither object when estimating the profile's width.
        items = plan["fittings"]["items"]
        extra = 0.22 if "oversized_wooden_spoon" in items else 0.0
        if "woven_gift_basket" in items:
            extra += min(0.19, max(0.115, rig["leg_len"] * 0.22))
        if frame["bbox"][2] > (2 * depth + extra) * pixels + shoe:
            return ["Profile wider than torso and boot allowance"]
        if frame["head_delta"] > 0.5:
            return ["Profile hair or face differs from design"]
    return []


def select(bundle, plan, job, ws, guide, height, points, identity, validator, sources, sprites, verify,
           policy="combined"):
    key = job["id"]
    refs = reference_keys(job, policy)
    paths = [sources[k] for k in refs]
    checks = context(bundle, job, sprites)
    attempts = []
    for take in candidates(job):
        raw = ws.render(CACHE, plan["render"], take, guide, paths)
        matte, report, checksum = assess(CACHE, raw, height, identity, validator, verify=verify, context=checks)
        failures = list(report["failures"])
        if report["pass"]:
            failures.extend(projection_failures(key, points, frame_info(report), plan))
        attempts.append({"seed": take["seed"], "denoise": take["denoise"], "render": raw.parent.name,
                         "evaluation": matte.parent.name, "result_sha256": checksum,
                         "pass": not failures, "failures": failures})
        status = "PASS" if not failures else str(failures)[:135]
        print(f"{bundle['profile']['id']}/{key} {take['seed']} {take['denoise']} {status}", flush=True)
        if not failures:
            sources[key], sprites[key] = raw, matte
            break
    return {"refs": [{"id": k, "png": png(sources[k])} for k in refs], "attempts": attempts}


def save_frames(folder, names, sprites, verify):
    hashes = {}
    for key in names:
        if key in sprites:
            path = folder / (key + ".png")
            if not path.exists():
                require(not verify, f"Missing output {path}")
                atomic(path, sprites[key].read_bytes())
            hashes[key] = png(sprites[key])
            require(png(path) == hashes[key], f"Changed output {path}")
    return hashes


def retake_map(values):
    retakes = {}
    for value in values:
        key, _, number = value.partition("=")
        require(key in VIEWS and key not in retakes and number.isascii() and number.isdecimal()
                and 1 <= int(number) <= 9999, "Use a unique A-pose and take number, e.g. a_back=1")
        retakes[key] = int(number)
    return retakes


def retake_job(job, plan, number):
    require(job["id"] in VIEWS and 1 <= number <= 9999, "Invalid retake")
    prompt = job["prompt"]
    if job["id"] in ("a_front", "a_back"):
        for item, slot in plan["fittings"]["items"].items():
            if slot not in ("right_hip", "right_temple", "left_hip", "left_temple"):
                continue
            right = slot.startswith("right") == (job["id"] == "a_back")
            side = "right" if right else "left"
            label = item.replace("_", " ")
            prompt = prompt.replace(label + " at " + slot.replace("_", " "),
                                    f"exactly one {label} at {slot.replace('_', ' ')} on the viewer's {side} only")
    return dict(job, prompt=prompt, seed=(job["seed"] + 1009 * number) % (2**53))


def run(bundle, ws, *, walks=False, verify=False, policy="combined", retakes=None, wardrobe=None):
    retakes = retakes or {}
    live_walk = walks and not ws.offline
    # A live walk may not generate a replacement during preflight. A targeted
    # retake can only submit the requested A-pose(s).
    reader = Workstation(0, offline=True) if live_walk or retakes else ws
    base = baseline(bundle)
    data = read_json(base)
    name = data["character"]
    plan = make_plan(bundle)
    guides = render_guides(plan, verify=True)
    directory = guides["a_front"].parent
    heights = read_json(directory / "heights.json")
    landmarks = read_json(directory / "landmarks.json")
    sources, sprites = {}, {}
    for key in ("iso_front", "iso_rear", "side"):
        sources[key] = CACHE / "renders" / data["attempts"][key][-1]["render"] / "raw.png"
        sprites[key] = base.parent / (key + ".png")
    reference = {"character": name, "source": base.parent.name, "manifest": sha(base),
                 "pipeline": {k: sha(ROOT / k) for k in ("bible.py", "turnaround.py", "guides.py")},
                 "plan": digest(plan), "guides": directory.name, "guide_receipt": sha(directory / "guides.json"),
                 "fittings": plan["fittings"], "validator": data["provenance"]["validator"],
                 "views": {}, "design_inputs": {k: png(p) for k, p in sources.items()}}
    jobs = {job["id"]: job for job in plan["jobs"]}
    if retakes:
        reference["retakes"] = retakes
        for key, number in retakes.items():
            jobs[key] = retake_job(jobs[key], plan, number)
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        identity = Path(tmp) / "identity.json"
        atomic(identity, encoded(data["identity"]))

        def evaluate(key):
            match = identity
            if key in VIEWS:
                match = Path(tmp) / (key + ".json")
                atomic(match, encoded(view_identity(data, key)))
            frozen = key in VIEWS and (live_walk or (retakes and key not in retakes))
            return select(bundle, plan, jobs[key], reader if frozen else ws, guides[key], heights[key],
                          landmarks[key], match, reference["validator"], sources, sprites,
                          verify or (live_walk and key in VIEWS), policy)

        for key in VIEWS:
            reference["views"][key] = evaluate(key)
        ready = all(k in sources for k in VIEWS)
        reference["state"] = "AWAITING_ART_REVIEW" if ready else "INCOMPLETE"
        root = CACHE / "bibles" / name
        folder = (root / "retakes" if retakes else root) / digest(reference)
        reference["frames"] = save_frames(folder, [*VIEWS, "iso_front", "iso_rear"], sprites, verify or live_walk)
        bible = record(folder, "bible.json", reference, verify or live_walk)
        print(f"{reference['state']} {bible}", flush=True)
        if not walks or not ready:
            return bible, ready

        # Check both directions before the first live job, then condition
        # every phase on private copies of the approved bytes.
        if live_walk:
            from reference_review import authorize
            check_references(plan, sprites, landmarks, heights, policy, Path(tmp))
            sources.update(authorize(bundle, bible, policy, wardrobe, Path(tmp)))

        test = {"character": name, "bible": sha(bible), "policy": policy, "walks": {}}
        for side in DIRECTIONS:
            for phase in PHASES:
                key = f"walk_{side}_{phase}"
                test["walks"][key] = evaluate(key)
                if key not in sprites:
                    break
        loops = walk_checks(sprites, identity, Path(tmp), context_for(bundle))
        passed = len(loops) == len(DIRECTIONS) and all(loop["pass"] for loop in loops.values())
        test["state"] = "EXPERIMENT_ONLY" if passed else "INCOMPLETE"
        test["loops"] = loops
        out = folder / "walks" / digest(test)
        test["frames"] = save_frames(out, test["walks"], sprites, verify)
        audit = record(out, "walks.json", test, verify)
        print(f"{test['state']} {audit}", flush=True)
        return audit, passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("characters", nargs="+")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--guides", action="store_true")
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument("--cached", action="store_true", help="Build records offline from completed cached renders")
    parser.add_argument("--walks", action="store_true", help="Also evaluate experimental walks")
    parser.add_argument("--retake", action="append", default=[], metavar="VIEW=N",
                        help="Replace only a named A-pose in a separate book. Repeat for more views.")
    parser.add_argument("--wardrobe", type=Path, help="Matching visibility ZIP for live walk approval")
    parser.add_argument("--policy", choices=("combined", "turnaround"), default="combined",
                        help="Use three views or only the facing-matched A-pose to condition each walk frame")
    parser.add_argument("--sheets", action="store_true", help="Write turnaround, detail and comparison sheets")
    parser.add_argument("--compare", action="store_true", help="Include an existing verified control walk in sheets")
    parser.add_argument("--limit", type=int, default=24, help="Maximum new submissions across all characters")
    args = parser.parse_args()
    if args.live and args.retake and not args.walks:
        from retake_worker import RetakeWorker
        ws = RetakeWorker(args.limit)
    else:
        ws = Workstation(args.limit if args.live else 0, offline=not args.live)
    try:
        catalog = {b["profile"]["id"]: b for b in compile_all()}
        require(args.limit >= 0 and set(args.characters) <= catalog.keys(), "Unknown character or invalid limit")
        require(not (args.guides and (args.walks or args.sheets)), "Guide mode only renders mannequins")
        require(not args.compare or args.sheets and args.walks, "Comparison requires --walks and --sheets")
        require(args.walks or args.policy == "combined", "Choose a reference policy with --walks")
        retakes = retake_map(args.retake)
        require(not retakes or not args.guides, "Retakes reuse the original guides")
        require(not args.wardrobe or (args.live and args.walks), "Use --wardrobe with --live --walks")
        rows, titles = [], []
        complete = True
        for name in dict.fromkeys(args.characters):
            bundle = catalog[name]
            if args.guides:
                render_guides(bundle["art_plan"])
                render_guides(make_plan(bundle))
            else:
                control = baseline(bundle, standing=False).parent if args.compare else None
                path, ok = run(bundle, ws, walks=args.walks, verify=args.verify, policy=args.policy,
                               retakes=retakes, wardrobe=args.wardrobe)
                if args.sheets:
                    titles.append(bundle["profile"]["name"])
                    rows.append(boards(titles[-1], path, control))
                complete &= ok
        if rows:
            images = [[sha(Path(cell["file"])) for cell in row] for row in rows]
            output = CACHE / "bibles" / "reviews" / digest([titles, images])
            sheet(output / "turnarounds.json", "Project Gray   /   Character turnarounds", titles, rows)
        return 0 if complete else 2
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        print(f"Turnaround stopped: {error}", file=sys.stderr)
        return 1
    finally:
        print(f"New submissions: {ws.submitted}")


if __name__ == "__main__":
    sys.exit(main())
