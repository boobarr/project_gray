"""Build an offline contact sheet or compare explicit walk variants without replacing a set."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from bake import assemble, assess, context_for, validate
from build import compile_all, digest, encoded
from definition import DIRECTIONS, PHASES, ROOT, read_json, require
from guides import CACHE, atomic, render_guides
from workstation import Workstation


def rows_for_set(folder):
    def cell(key):
        return {"file": str(folder / (key + ".png")), "label": key.replace("_", " ").title()}

    yield [cell(k) for k in ("iso_front", "front", "side", "back", "iso_rear")]
    for side in DIRECTIONS:
        yield [cell(f"iso_{side}")] + [cell(f"walk_{side}_{phase}") for phase in PHASES]


def variants(bundle, manifest, guides, keys, takes, ws):
    data = read_json(manifest)
    plan = data["plan"]
    jobs = {j["id"]: j for j in plan["jobs"]}
    sprites = {key: manifest.parent / (key + ".png") for key in jobs}
    heights = read_json(guides["iso_front"].parent / "heights.json")
    valid = {f"walk_{side}_{phase}" for side in DIRECTIONS for phase in PHASES}
    require(set(keys) <= valid, "Only walk frames can be compared")
    require(all(0 <= seed < 2**53 and 0 < strength <= 1 for seed, strength in takes),
            "Invalid seed or denoise")
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        bible = Path(tmp) / "identity.json"
        atomic(bible, encoded(data["identity"]))
        for index, key in enumerate(keys):
            job = jobs[key]
            anchor = data["attempts"][job["anchor"]][-1]["render"]
            main = manifest.parent / (key + ".png")
            row = [{"file": str(main), "label": "Current"}]
            for seed, strength in takes:
                candidate = dict(job, seed=seed, denoise=strength)
                raw = ws.render(CACHE, plan["render"], candidate, guides[key],
                                CACHE / "renders" / anchor / "raw.png")
                sprite, report, _ = assess(CACHE, raw, heights[key], bible, data["provenance"]["validator"],
                                          verify=False, context=context_for(bundle, job, sprites))
                shown = sprite if report["pass"] else raw
                if report["pass"]:
                    side = key.split("_")[1]
                    frames = [manifest.parent / f"walk_{side}_{p}.png" for p in PHASES]
                    frames[frames.index(main)] = sprite
                    report = validate(frames, Path(tmp) / f"{index}-{len(row)}", bible=bible, loop=True,
                                      context=context_for(bundle))
                status = "PASS" if report["pass"] else "REJECT"
                print(f"{key} {seed} {strength} {status} {report['failures']}", flush=True)
                row.append({"file": str(shown), "label": f"{seed} / {strength}   {status}",
                            "failures": report["failures"], "render": raw.parent.name})
            yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("character")
    parser.add_argument("--frame", action="append", default=[], help="Walk job to compare, repeatable")
    parser.add_argument("--take", nargs=2, metavar=("SEED", "DENOISE"), action="append", default=[])
    parser.add_argument("--live", action="store_true", help="Allow one new submission per frame and take")
    args = parser.parse_args()
    require(bool(args.frame) == bool(args.take) and (args.take or not args.live),
            "Provide both --frame and --take for a comparison")
    takes = [(int(seed), float(strength)) for seed, strength in args.take]
    bundles = {b["profile"]["id"]: b for b in compile_all()}
    require(args.character in bundles, "Unknown character ID")
    bundle = bundles[args.character]
    guides = render_guides(bundle["art_plan"], verify=True)
    offline = Workstation(0, offline=True)
    manifest = assemble(bundle, guides, CACHE, offline, verify=True)
    if takes:
        ws = Workstation(len(args.frame) * len(takes)) if args.live else offline
        rows = list(variants(bundle, manifest, guides, args.frame, takes, ws))
        print(f"New submissions: {ws.submitted}")
    else:
        rows = list(rows_for_set(manifest.parent))
    spec = {"name": bundle["profile"]["name"], "rows": rows,
            "titles": args.frame or ["Standing views", "Front walk", "Rear walk"]}
    output = CACHE / "reviews" / args.character / manifest.parent.name
    path = output / ((digest(spec)[:16] if takes else "sheet") + ".json")
    atomic(path, encoded(spec))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    ROOT / "sheet.ps1", path], check=True, timeout=60)
    print(path.with_suffix(".png"))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Review stopped: {error}")
