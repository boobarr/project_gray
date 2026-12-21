"""Reproduce the bounded second pass for the two technical blockers in trial 01."""

import argparse
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from bake import assemble, assess, identity, validate
from build import compile_all, compile_character, digest, encoded, load_inputs
from definition import PHASES, ROOT, read_json, require
from guides import CACHE, atomic, render_guides
from score_trial import audit, inspect_run, sheet
from workstation import Workstation

FRONT = [f"walk_front_{p}" for p in PHASES]
TAKES = [(111, 0.64), (111, 0.55), (148, 0.64), (148, 0.55)]


def collisions(sequence):
    # Match the six pairs checked by the unchanged four-frame walk validator.
    pairs = [(0, 1), (1, 2), (2, 3), (3, 0), (0, 2), (1, 3)]
    deltas = sequence["motion_deltas"] + sequence["opposite_deltas"]
    return [p for p, d in zip(pairs, deltas, strict=True) if d < 0.05]


def probe(bundle, baseline, images, ws, temp):
    name, plan = baseline["character"], bundle["art_plan"]
    jobs = {job["id"]: job for job in plan["jobs"]}
    guides = render_guides(plan, verify=True)
    heights = read_json(guides["front"].parent / "heights.json")
    attempts = baseline["attempts"]
    refs = []
    for key in ("iso_front", "iso_rear"):
        receipt = CACHE / "checks" / attempts[key][-1]["evaluation"] / "result.json"
        refs.append(read_json(receipt)["record"]["report"]["frames"])
    bible = temp / "identity.json"
    atomic(bible, encoded(identity(*refs)))
    anchor = CACHE / "renders" / attempts["iso_front"][-1]["render"] / "raw.png"
    overrides, trials, cells = {}, [], []
    walk = name == "mara"
    if walk:
        frames = [images[key][0] for key in FRONT]
        bad = collisions(baseline["loops"]["front"]["sequence"])
    for offset, strength in TAKES:
        if walk:
            # Resolve the most collisions first, with ties in phase order.
            index = max(range(4), key=lambda i: sum(i in pair for pair in bad))
            key = FRONT[index]
        else:
            key = "front"
        recipe = {"seed": baseline["seed"] + offset, "denoise": strength}
        raw = ws.render(CACHE, plan["render"], dict(jobs[key], **recipe), guides[key], anchor)
        sprite, report, checksum = assess(CACHE, raw, heights[key], bible, baseline["validator"], verify=ws.offline)
        keep = report["pass"]
        record = dict(recipe, job=key, render=raw.parent.name, evaluation=sprite.parent.name,
                      result_sha256=checksum, failures=report["failures"])
        if walk and keep:
            proposed = frames.copy()
            proposed[index] = sprite
            loop = validate(proposed, temp / str(len(trials)), bible=bible, loop=True)
            record["sequence"] = loop["sequence"]
            record["failures"] = loop["failures"]
            remaining = collisions(loop["sequence"])
            # Every uncorrected pair must be unrelated to this frame. No new
            # errors are allowed, including foot jitter or height violations.
            keep = (len(remaining) == len(loop["failures"]) and
                    all(index not in p and p in bad for p in remaining))
            if keep:
                frames, bad = proposed, remaining
        record["keep"] = keep
        trials.append(record)
        label = f"{key.split('_')[2] if walk else key}  +{offset} / {strength}  {'Keep' if keep else 'Reject'}"
        print(name, label, record["failures"], flush=True)
        cells.append({"label": label, "file": str(sprite if report["pass"] else raw)})
        if keep:
            overrides[key] = recipe
            if not walk or not bad:
                break
    return trials, overrides, cells, (not bad if walk else bool(overrides))


def findings(folder, results, diagnostics):
    """Use only the recorded takes. First column always shows the accepted front anchor."""
    mara, ivo, nell = results

    def photo(run, key, caption, raw=False, take=-1):
        attempt = run["attempts"][key][take]
        require(raw or attempt["pass"], "No transparency result for a failed attempt")
        group, field = ("renders", "render") if raw else ("checks", "evaluation")
        return {"file": str(CACHE / group / attempt[field] / "raw.png"), "label": caption}

    sheet(folder / "findings.json", "Blind production trial", [
        "Mara     /     The passing poses repeat. A retry changes the dress.",
        "Ivo     /     The rear view faces forward. Removing the background cuts into his hair.",
        "Nell     /     The mask disappears. The tool mistakes props for feet.",
    ], [
        [photo(mara, "iso_front", "Standing"),
         photo(mara, FRONT[0], "Contact 1"), photo(mara, FRONT[1], "Passing 2"),
         photo(mara, FRONT[3], "Passing 4"),
         photo(diagnostics["mara"]["resumed"], FRONT[1], "Passing 2 after retry")],
        [photo(ivo, "iso_front", "Standing"),
         {"file": str(CACHE / "guides" / ivo["guides"] / "iso_rear.png"), "label": "Rear guide"},
         photo(ivo, "iso_rear", "Accepted rear view"),
         photo(ivo, "walk_rear_f3_contact_R", "Original walk frame", raw=True),
         photo(ivo, "walk_rear_f3_contact_R", "After background removal")],
        [photo(nell, "iso_front", "Standing"),
         photo(nell, "iso_front", "Before background removal", raw=True),
         photo(nell, "front", "Rejected spoon", raw=True, take=0),
         photo(nell, "front", "Rejected basket", raw=True, take=1),
         photo(diagnostics["nell"]["resumed"], "back", "Rejected back view", raw=True, take=0)],
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Submit missing candidates on The Beast")
    args = parser.parse_args()
    frozen = read_json(HERE / "audit.json")
    bundles = {b["profile"]["id"]: b for b in compile_all()}
    output = CACHE / "trials" / frozen["trial"] / digest(frozen) / "diagnostic"
    diagnostics = {}
    for baseline in frozen["results"]:
        name = baseline["character"]
        bundle = bundles[name]
        actual, images = audit(bundle, frozen["trial"])
        require(actual == baseline, "Baseline drift. Diagnostic stopped.")
        if name not in ("mara", "nell"):
            continue
        ws = Workstation(len(TAKES), offline=not args.live)
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            trials, overrides, cells, cleared = probe(bundle, baseline, images, ws, Path(tmp))
        result = {"trials": trials, "overrides": overrides, "cleared_first_blocker": cleared}
        if cleared:
            # Recompile in memory. Never modify a character definition.
            person = read_json(ROOT / "characters" / (name + ".json"))
            person["art"]["overrides"] = overrides
            changed = compile_character(person, *load_inputs())
            if args.live:
                poses = render_guides(changed["art_plan"], verify=True)
                try:
                    assemble(changed, poses, CACHE, Workstation(60))
                except ValueError as exc:
                    if "exhausted its candidates" not in str(exc) and "loop rejected" not in str(exc):
                        raise
                    print(exc)
            result["resumed"], _ = inspect_run(changed)
        folder = output / name
        diagnostics[name] = result
        atomic(folder / "result.json", encoded(result))
        sheet(folder / "takes.json", name.title() + "   /   Diagnostic", ["Extra candidates"], [cells])
        print(folder / "result.json")
    if all("resumed" in diagnostics[name] for name in ("mara", "nell")):
        findings(output, frozen["results"], diagnostics)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as error:
        sys.exit(f"Diagnostic stopped: {error}")
