"""Compile creator data into reviewable JSON. Never starts Godot or a model."""

import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

from definition import (DIRECTIONS, PHASES, ROOT, read_json, require, validate_character,
                        validate_choices, validate_poses)

OUTPUT = ROOT.parent / "out" / "characters"


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def apple_example(person, choices):
    """Design probe: the villager has an apple and sees a hungry neighbour."""
    facts = {f"trait.{trait}" for trait in person["soul"]}
    facts.update((f"desire.{person['desire']}", f"greeting.{person['mannerisms']['greeting']}"))
    for feeling, items in person["attachments"].items():
        facts.update(f"{feeling}.{item}" for item in items)

    candidates = []
    for rule in choices["apple_responses"]:
        if facts.issuperset(rule["requires"]):
            matched = rule["requires"] + [p for p in rule["prefers"] if p in facts]
            candidates.append({"id": rule["id"], "matched": matched})
    # Ties preserve the order chosen by the designer. A future ranker could see
    # these candidates without ever modifying the choices or the character.
    candidates.sort(key=lambda c: len(c["matched"]), reverse=True)
    return {"selected": candidates[0]["id"], "candidates": candidates}


def mirror(pose):
    right = dict(pose)
    for joint in ("hip", "knee", "sh", "el"):
        left_key, right_key = f"l_{joint}", f"r_{joint}"
        right[left_key], right[right_key] = pose[right_key], pose[left_key]
    right["twist"] = -pose["twist"]
    return right


def art_plan(person, poses, models):
    appearance = person["appearance"]
    settings = person["art"]
    rig = {**person["body"], **appearance.get("skirt", {}), "garment_shell": appearance["shell"]}
    camera = poses["camera"]
    walk = poses["walks"][person["mannerisms"]["walk"]]
    half = [walk["contact"], walk["passing"]]
    cycle = dict(zip(PHASES, half + [mirror(pose) for pose in half], strict=True))
    cues = [person["soul"][trait].replace("_", " ") for trait in sorted(person["soul"])]
    # Reinforce the mannequin silhouette in the text conditioning, especially for
    # the first frame where there is no identity image yet.
    shape = []
    if rig["belly_rx"] > rig["torso_h"] * 0.55:
        shape.append("broad round belly and stout build")
    elif rig["chest_rx"] < rig["torso_h"] * 0.32:
        shape.append("very slender narrow build")
    if rig["leg_len"] > rig["torso_h"] * 1.35:
        shape.append("extremely tall with long thin legs and arms")
    elif rig["leg_len"] < rig["torso_h"] * 0.8:
        shape.append("short thick legs")
    views = {
        "iso_front": (32, "front three-quarter"),
        "iso_rear": (148, "rear three-quarter"),
        "front": (0, "front"),
        "side": (90, "right profile"),
        "back": (180, "back"),
    }
    jobs = []

    def add_job(name, view, pose, anchor, denoise):
        yaw, facing = views[view]
        elevation = camera["island_elevation" if view.startswith("iso_") else "turntable_elevation"]
        description = [*shape, appearance["skin"], appearance["hair"], appearance["clothes"], *cues]
        if view not in ("iso_rear", "back"):
            description.append(appearance["face"])
        action = "standing at rest" if pose == "neutral" else "walking mid-stride"
        subject = "exact same adult clay villager as the reference" if anchor else "adult clay villager"
        angle = "elevated isometric" if view.startswith("iso_") else "turnaround"
        prompt = ", ".join(["pgray_clay", f"{angle} {facing} view from {elevation} degrees above",
                            subject, action, *description, "isolated on a seamless light gray background"])
        override = settings["overrides"].get(name, {})
        jobs.append({
            "id": name, "yaw": yaw, "elevation": elevation, "pose": pose, "anchor": anchor,
            "prompt": prompt, "seed": override.get("seed", settings["seed"]),
            "denoise": override.get("denoise", denoise), "override": bool(override),
        })

    for view in views:
        anchor = None if view == "iso_front" else "iso_front"
        denoise = {"iso_front": 0.86, "iso_rear": 0.70, "back": 0.70}.get(view, 0.68)
        add_job(view, view, "neutral", anchor, denoise)
    for direction in DIRECTIONS:
        for phase in PHASES:
            add_job(f"walk_{direction}_{phase}", f"iso_{direction}", phase, f"iso_{direction}", 0.68)

    return {
        "rig": rig, "camera": {"size": camera["size"], "y": camera["y"]},
        "poses": {"neutral": poses["neutral"], **cycle},
        "render": {**models, "steps": 6, "width": 512, "height": 512},
        "jobs": jobs,
    }


def compile_character(person, choices, poses, models):
    validate_character(person, choices, poses)
    art = art_plan(person, poses, models)
    return {
        "version": 1,
        "profile": {key: value for key, value in person.items() if key != "art"},
        "apple_example": apple_example(person, choices),
        "art_plan": art,
        "art_sha256": digest(art),
        "inputs": {key: digest(value) for key, value in (
            ("character", person), ("choices", choices), ("poses", poses), ("models", models))},
    }


def load_inputs():
    choices = read_json(ROOT / "choices.json")
    poses = read_json(ROOT / "poses.json")
    validate_choices(choices)
    validate_poses(poses)
    prompts = read_json(ROOT.parent / "golden_prompts.json")
    require(isinstance(prompts, dict), "Expected a golden prompt object")
    models = prompts.get("defaults")
    require(isinstance(models, dict), "Missing golden prompt defaults")
    for key in ("unet", "clip", "vae", "lora", "sampler"):
        require(isinstance(models.get(key), str) and models[key].strip(), f"Missing model default {key}")
    for key in ("lora_strength", "cfg"):
        value = models.get(key)
        require(type(value) in (int, float) and math.isfinite(value), f"Invalid model default {key}")
    return choices, poses, models


def compile_all():
    shared = load_inputs()
    paths = sorted((ROOT / "characters").glob("*.json"))
    require(paths, "No character definitions found")
    results = []
    for path in paths:
        try:
            person = read_json(path)
            bundle = compile_character(person, *shared)
            require(person["id"] == path.stem, "ID must match filename")
            results.append(bundle)
        except ValueError as exc:
            raise ValueError(f"{path.name}: {exc}") from exc
    return results


def save(bundle, root):
    data = encoded(bundle)
    folder = root / bundle["profile"]["id"] / hashlib.sha256(data).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "character.json"
    if target.exists():
        require(target.read_bytes() == data, f"Stored output differs from its digest at {target}")
        return "reused", target
    # Keep interrupted writes out of the final path.
    with tempfile.NamedTemporaryFile(dir=folder, suffix=".tmp", delete=False) as stream:
        stream.write(data)
    Path(stream.name).replace(target)
    return "wrote", target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Save versioned JSON under tools/out/characters")
    args = parser.parse_args()
    try:
        for bundle in compile_all():
            profile = bundle["profile"]
            pick = bundle["apple_example"]["candidates"][0]
            count = len(bundle["art_plan"]["jobs"])
            print(f"{profile['id']} | {count} planned views/frames | {pick['id']} ({', '.join(pick['matched'])})")
            if args.write:
                status, path = save(bundle, OUTPUT)
                print(f"  {status} {path}")
    except (ValueError, OSError) as exc:
        print(f"Character build failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
