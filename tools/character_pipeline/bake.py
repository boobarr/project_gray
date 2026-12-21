"""Bake a character from its definition. Only --live can submit workstation jobs."""

import argparse
from dataclasses import dataclass
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

from build import compile_all, digest, encoded, save, OUTPUT
from definition import DIRECTIONS, PHASES, ROOT, STANDING, read_json, require
from guides import CACHE, TOOLS, atomic, png, render_guides, sha
from workstation import Workstation

VALIDATOR = TOOLS / "validate_sprites.ps1"
# Identity checks use the new character's actual front and back anchors.
LIMITS = ["-Biped", "-MaxHaloRatio", "0.02", "-MaxBibleHeightDrift", "0.12", "-MaxPaletteDistance", "0.30",
          "-MaxHeightDrift", "0.14", "-MinMotionDelta", "0.05"]


# Only cues intended to put a movable object in the hand can opt into the
# accessory check. All characters still run biped and detached-object checks.
CARRIED = {"woven_gift_basket", "oversized_wooden_spoon", "tiny_measuring_cup"}


@dataclass(frozen=True)
class FrameContext:
    held: bool = False
    role: str = ""
    anchor: Path | None = None
    prior: tuple = ()

    def inputs(self):
        return {"held": self.held, "role": self.role, "anchor": png(self.anchor) if self.anchor else None,
                "prior": [png(frame) for frame in self.prior]}

    def arguments(self):
        args = ["-HeldProps"] if self.held else []
        if self.role:
            args.extend(["-PoseCheck", self.role, "-PoseAnchor", self.anchor])
        if self.prior:
            args.extend(["-PriorPhases", ",".join(str(frame) for frame in self.prior)])
        return args


def context_for(bundle, job=None, sprites=None):
    held = not CARRIED.isdisjoint(bundle["profile"]["soul"].values())
    if job is not None:
        if job["id"] in ("iso_rear", "back"):
            return FrameContext(held, "Rear", sprites["iso_front"])
        if job["id"] == "side":
            return FrameContext(held, "Side", sprites["iso_front"])
        if job["id"].startswith("walk_"):
            side = job["id"].split("_")[1]
            phase = job["pose"]
            prior = tuple(sprites[f"walk_{side}_{p}"] for p in PHASES[:PHASES.index(phase)])
            role = "Contact" if "contact" in phase else "Passing"
            return FrameContext(held, role, sprites[job["anchor"]], prior)
    return FrameContext(held)


def validate(paths, dest, *, height=None, bible=None, loop=False, context=FrameContext()):
    dest.mkdir(parents=True, exist_ok=True)
    report = dest / "validation.json"
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", VALIDATOR,
           "-InputPaths", ",".join(str(p) for p in paths), "-ReportPath", report, *LIMITS, *context.arguments()]
    if loop:
        require(len(paths) == 4, "A walk needs four phases")
        cmd.extend(["-Sequence", "-Loop"])
    else:
        require(height and height > 0, "Missing projected height")
        cmd.extend(["-Matte", "-OutDir", dest, "-GuideHeight", str(height)])
    if bible:
        cmd.extend(["-Bible", bible])
    run = subprocess.run(cmd, capture_output=True, timeout=60)
    if not report.exists():
        message = run.stderr.decode(errors="replace")
        if "Source silhouette touches" in message or "Matting produced empty" in message:
            return {"pass": False, "failures": [message.strip()]}
        raise ValueError("Validator failed without a report: " + message[-1200:])
    result = read_json(report)
    require(run.returncode == (0 if result["pass"] else 1), "Validator status and exit code disagree")
    if result["pass"]:
        if loop:
            require(len(result["frames"]) == len(result["sequence"]["motion_deltas"]) == 4
                    and len(result["sequence"]["opposite_deltas"]) == 2,
                    "Incomplete walk report")
        else:
            png(dest / paths[0].name)
    return result


def identity(*anchors):
    height = round(sum(frame["bbox"][3] for frame in anchors) / len(anchors))
    histograms = [frame["palette_hist_64"] for frame in anchors]
    palette = [sum(values) / len(anchors) for values in zip(*histograms, strict=True)]
    require(len(palette) == 64 and abs(sum(palette) - 1) < 0.005, "Incomplete identity histogram")
    return {"pixel_ground_truth": {"canonical_bbox_height_px": height}, "palette": {"histogram_64": palette}}


def candidates(job):
    # Start with the authored recipe, including explicit frame overrides.
    yield job
    for offset, strength in [(0, 0.68), (37, 0.64), (0, 0.55), (74, 0.55)]:
        if offset or strength != job["denoise"]:
            yield dict(job, seed=(job["seed"] + offset) % (2**53), denoise=strength)


def assess(cache, raw, height, bible, validator_hash, *, verify, context=FrameContext()):
    inputs = {"raw": png(raw), "height": height, "validator": validator_hash,
              "limits": LIMITS, "identity": sha(bible) if bible else None, "context": context.inputs()}
    folder = cache / "checks" / digest(inputs)
    receipt = folder / "result.json"
    sprite = folder / raw.name
    if not receipt.exists():
        require(not verify, f"Missing evaluation for {raw}")
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            result = validate([raw], Path(tmp), height=height, bible=bible, context=context)
            if result["pass"]:
                atomic(sprite, (Path(tmp) / raw.name).read_bytes())
        record = {"inputs": inputs, "report": result, "png": png(sprite) if result["pass"] else None}
        atomic(receipt, encoded({"record": record, "sha256": digest(record)}))
    data = read_json(receipt)
    record = data["record"]
    require(data["sha256"] == digest(record) and record["inputs"] == inputs, f"Damaged receipt {receipt}")
    if record["report"]["pass"]:
        require(record["png"] == png(sprite), f"Damaged matte {sprite}")
    return sprite, record["report"], data["sha256"]


def assemble(bundle, guides, cache, workstation, *, verify=False, standing=False):
    name = bundle["profile"]["id"]
    plan = bundle["art_plan"]
    directory = guides["iso_front"].parent
    heights = read_json(directory / "heights.json")
    # Git checks PowerShell files out as CRLF. Treat an LF checkout identically.
    validator_hash = hashlib.sha256(VALIDATOR.read_text(encoding="utf-8").encode()).hexdigest()
    provenance = {"art_sha256": bundle["art_sha256"], "guides": sha(directory / "guides.json"),
                  "validator": validator_hash, "limits": LIMITS,
                  "pipeline": {p: sha(ROOT / p) for p in ("bake.py", "workstation.py")}}
    if standing:
        plan = dict(plan, jobs=[j for j in plan["jobs"] if j["id"] in STANDING])
        require(tuple(j["id"] for j in plan["jobs"]) == STANDING, "Incomplete standing design")
        provenance["stage"] = "standing"
    release = cache / ("designs" if standing else "sets") / name / digest(provenance)
    manifest = release / ("design.json" if standing else "manifest.json")
    if verify:
        require(manifest.is_file(), f"No completed set at {release}")
    attempts = {}
    sources, sprites, metrics = {}, {}, {}
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        temp = Path(tmp)
        bible = None
        for job in plan["jobs"]:
            key = job["id"]
            anchor = sources[job["anchor"]] if job["anchor"] else None
            context = context_for(bundle, job, sprites)
            attempts[key] = []
            for candidate in candidates(job):
                raw = workstation.render(cache, plan["render"], candidate, guides[key], anchor)
                sprite, report, checksum = assess(cache, raw, heights[key], bible, validator_hash,
                                                  verify=verify, context=context)
                attempts[key].append({"seed": candidate["seed"], "denoise": candidate["denoise"],
                                      "render": raw.parent.name, "evaluation": sprite.parent.name,
                                      "result_sha256": checksum, "pass": report["pass"]})
                if not report["pass"]:
                    print(f"REJECT {name}/{key}: {report['failures'][0][:200]}", flush=True)
                    continue
                frame = report["frames"]
                sources[key], sprites[key] = raw, sprite
                metrics[key] = frame[0] if isinstance(frame, list) else frame
                print(f"PASS {name}/{key} {metrics[key]['bbox'][3]}px (guide {heights[key]}px)"
                      f" seed={candidate['seed']} denoise={candidate['denoise']}", flush=True)
                break
            require(key in sprites, f"{name}/{key} exhausted its candidates. Review {sprite.parent}")
            if key == "iso_front":
                # Check the rear anchor before allowing it to influence later frames.
                bible = temp / "identity.json"
                atomic(bible, encoded(identity(metrics["iso_front"])))
            elif key == "iso_rear":
                atomic(bible, encoded(identity(metrics["iso_front"], metrics["iso_rear"])))

        loops = {}
        for side in (() if standing else DIRECTIONS):
            frames = [sprites[f"walk_{side}_{phase}"] for phase in PHASES]
            result = validate(frames, temp / side, bible=bible, loop=True, context=context_for(bundle))
            if not result["pass"]:
                if not verify:
                    atomic(cache / "failures" / name / (digest(provenance) + ".json"),
                           encoded({"provenance": provenance, "attempts": attempts, "side": side, "report": result}))
                raise ValueError(f"{name} {side} loop rejected: {result['failures']}")
            loops[side] = result["sequence"]

        # Only a complete set can be published. The manifest is the last file written.
        files = {k + ".png": png(v) for k, v in sprites.items()}
        state = "AWAITING_DESIGN_REVIEW" if standing else "AWAITING_ART_REVIEW"
        doc = {"state": state, "character": name, "provenance": provenance,
               "attempts": attempts, "files": files, "loops": loops, "identity": read_json(bible),
               "plan": plan}
        if manifest.exists():
            require(read_json(manifest) == doc, f"Manifest mismatch: {manifest}")
            for file, expected in files.items():
                require(png(release / file) == expected, f"Damaged published frame {file}")
        else:
            require(not verify, "Missing completed set")
            for key, source in sprites.items():
                atomic(release / (key + ".png"), source.read_bytes())
            atomic(manifest, encoded(doc))
    print(f"{state} {manifest}", flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("characters", nargs="+", help="Character IDs, for example bram tilda")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--guides", action="store_true", help="Only build the mannequin guides")
    mode.add_argument("--live", action="store_true", help="Render missing images on the project workstation")
    mode.add_argument("--verify", action="store_true", help="Check current outputs offline without rendering")
    mode.add_argument("--cached", action="store_true", help="Rebuild from completed local renders only")
    parser.add_argument("--standing", action="store_true", help="Stop at the five-view design before any walk")
    parser.add_argument("--limit", type=int, default=40, help="Maximum NEW submissions across this run")
    args = parser.parse_args()
    ws = Workstation(args.limit if args.live else 0, offline=not args.live)
    try:
        bundles = {b["profile"]["id"]: b for b in compile_all()}
        require(set(args.characters) <= bundles.keys(), "Unknown character ID")
        require(args.limit >= 0, "Negative submission limit")
        for name in dict.fromkeys(args.characters):
            bundle = bundles[name]
            if not args.verify:
                save(bundle, OUTPUT)
            guides = render_guides(bundle["art_plan"], verify=args.verify or args.cached)
            if not args.guides:
                assemble(bundle, guides, CACHE, ws, verify=args.verify, standing=args.standing)
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        print(f"Bake stopped: {exc}", file=sys.stderr)
        return 1
    finally:
        print(f"New submissions: {ws.submitted}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
