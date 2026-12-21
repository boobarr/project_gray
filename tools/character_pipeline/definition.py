"""Read and validate Project Gray's offline creator inputs. No engine or model required."""

import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BODY = ("torso_h chest_rx chest_rz belly_rx belly_rz sh_bar_w sh_bar_r neck_h neck_r "
        "head_r leg_len leg_r hip_x arm_len arm_r sh_x")
JOINTS = "l_hip l_knee r_hip r_knee l_sh r_sh l_el r_el lean twist"
PHASES = ("f1_contact_L", "f2_passing_L", "f3_contact_R", "f4_passing_R")
DIRECTIONS = ("front", "rear")
STANDING = ("iso_front", "iso_rear", "front", "side", "back")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"Duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    except ValueError as exc:
        raise ValueError(f"{path.name}: {exc}") from exc


def fields(obj, names, where):
    require(isinstance(obj, dict), f"{where} must be an object")
    expected = set(names.split()) if isinstance(names, str) else set(names)
    require(obj.keys() == expected,
            f"{where}: missing {sorted(expected - obj.keys())}, unknown {sorted(obj.keys() - expected)}")


def versioned(obj, names, where):
    fields(obj, "version " + names, where)
    require(type(obj["version"]) is int and obj["version"] == 1, f"{where}: unsupported version")


def identifiers(values, where, *, empty=False):
    require(isinstance(values, list) and (values or empty), f"{where}: expected a list of IDs")
    for value in values:
        require(isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_]*", value),
                f"{where}: invalid ID {value!r}")
    require(len(values) == len(set(values)), f"{where}: duplicate ID")


def numeric(obj, names, where, low=0, high=math.inf):
    fields(obj, names, where)
    for key, value in obj.items():
        require(type(value) in (int, float) and low < value < high,
                f"{where}.{key} must be a finite number between {low} and {high}")


def validate_choices(choices):
    versioned(choices, "pairs expressions greetings desires attachments apple_responses", "choices")
    pairs = choices["pairs"]
    require(isinstance(pairs, list) and len(pairs) == 7, "Expected seven sin/virtue pairs")
    for pair in pairs:
        require(isinstance(pair, list) and len(pair) == 2, "Each pair needs a sin and a virtue")
    traits = [trait for pair in pairs for trait in pair]
    identifiers(traits, "pairs")
    fields(choices["expressions"], traits, "expressions")
    for trait, options in choices["expressions"].items():
        identifiers(options, trait)
    for group in ("greetings", "desires", "attachments"):
        identifiers(choices[group], group)
    vocabulary = {"trait": traits, "greeting": choices["greetings"], "desire": choices["desires"],
                  "loves": choices["attachments"], "fears": choices["attachments"]}
    features = {f"{key}.{value}" for key, values in vocabulary.items() for value in values}
    rules = choices["apple_responses"]
    require(isinstance(rules, list), "apple_responses must be a list")
    for rule in rules:
        fields(rule, "id requires prefers", "apple_responses")
        required, preferred = rule["requires"], rule["prefers"]
        require(isinstance(required, list) and isinstance(preferred, list), "Expected lists of features")
        terms = required + preferred
        for term in terms:
            require(isinstance(term, str) and term in features, f"Unknown response feature {term!r}")
        require(len(set(terms)) == len(terms), f"Repeated feature in {rule['id']}")
    identifiers([r["id"] for r in rules], "apple_responses")
    require(any(not r["requires"] for r in rules), "An unconditional response is required")


def validate_poses(poses):
    versioned(poses, "camera neutral walks", "poses")
    camera = poses["camera"]
    numeric(camera, "size y island_elevation turntable_elevation", "camera")
    require(max(camera["island_elevation"], camera["turntable_elevation"]) <= 90,
            "Camera elevation exceeds 90 degrees")
    numeric(poses["neutral"], JOINTS, "neutral", -180, 180)
    require(isinstance(poses["walks"], dict), "walks must be an object")
    identifiers(list(poses["walks"]), "walks")
    for name, walk in poses["walks"].items():
        fields(walk, "contact passing", name)
        for phase, pose in walk.items():
            numeric(pose, JOINTS, f"{name}.{phase}", -180, 180)


def validate_soul(soul, choices):
    require(isinstance(soul, dict), "soul must map each chosen trait to a visual expression")
    for trait, cue in soul.items():
        require(trait in choices["expressions"], f"Unknown trait {trait!r}")
        require(cue in choices["expressions"][trait], f"Invalid visual expression {cue!r} for {trait}")
    sins = virtues = 0
    for sin, virtue in choices["pairs"]:
        require(not (sin in soul and virtue in soul), f"Cannot select both {sin} and {virtue}")
        sins += sin in soul
        virtues += virtue in soul
    require(sins == virtues and sins > 0, "Choose equal, nonzero numbers of sins and virtues")


def validate_character(person, choices, poses):
    versioned(person, "id name body appearance soul mannerisms desire attachments art", "character")
    identifiers([person["id"]], "character")
    require(isinstance(person["name"], str) and person["name"].strip(), "Missing name")
    numeric(person["body"], BODY, "body")
    look = person["appearance"]
    require(isinstance(look, dict) and look.get("shell") in ("pants", "skirt"), "Unknown garment shell")
    skirt = look["shell"] == "skirt"
    fields(look, "skin hair face clothes shell" + (" skirt" if skirt else ""), "appearance")
    if skirt:
        numeric(look["skirt"], "skirt_len skirt_top_r skirt_bot_r", "appearance.skirt")
    for key in ("skin", "hair", "face", "clothes"):
        require(isinstance(look[key], str) and look[key].strip(), f"Missing appearance.{key}")
    validate_soul(person["soul"], choices)
    manner = person["mannerisms"]
    fields(manner, "walk greeting", "mannerisms")
    require(isinstance(manner["walk"], str) and manner["walk"] in poses["walks"], "Unknown walk")
    require(manner["greeting"] in choices["greetings"], "Unknown greeting")
    require(person["desire"] in choices["desires"], "Unknown desire")
    fields(person["attachments"], "loves fears", "attachments")
    for key, items in person["attachments"].items():
        identifiers(items, key, empty=True)
        for item in items:
            require(item in choices["attachments"], f"Unknown attachment {item!r}")
    art = person["art"]
    fields(art, "seed overrides", "art")
    require(isinstance(art["overrides"], dict), "art.overrides must be an object")
    jobs = {f"walk_{view}_{phase}" for view in DIRECTIONS for phase in PHASES}
    jobs.update(STANDING)
    for job, override in art["overrides"].items():
        require(job in jobs, f"Unknown pose {job!r}")
        fields(override, "seed denoise", job)
        d = override["denoise"]
        require(type(d) in (int, float) and 0 < d <= 1, f"Invalid denoise for {job}")
    for settings in [art, *art["overrides"].values()]:
        seed = settings["seed"]
        require(type(seed) is int and 0 <= seed < 2**53, "Seed must be an exact nonnegative JSON integer")
