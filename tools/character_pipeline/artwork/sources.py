"""Bind an artwork comparison to a verified walk, book and wardrobe replay."""

import zipfile

from bible import run
from build import digest, encoded
from definition import ROOT, read_json, require
from guides import CACHE, atomic, png, sha
from visibility import wardrobe
from visibility_pass import replay
from workstation import Workstation

TRIAL = ROOT / "trials/artwork-01"
WARDROBE = ROOT / "trials/wardrobe-01"


def layers(plan, archive, temp):
    report = replay(plan, archive, wardrobe.layout(plan))
    with zipfile.ZipFile(archive) as src:
        geometry = temp / "geometry.json"
        atomic(geometry, src.read("geometry.json"))
        poses = read_json(geometry)
        require(digest(poses) == report["geometry"], "Changed geometry")
        masks = {}
        for key, entry in report["renders"].items():
            path = temp / "owners" / (key + ".png")
            atomic(path, src.read(key + "/ownership.png"))
            require(png(path) == entry["files"]["ownership"], "Changed ownership")
            masks[key] = path
    return report, poses, masks


def cached(bundle, policy, retakes=None):
    walk, ready = run(bundle, Workstation(0, offline=True), verify=True, walks=True, policy=policy, retakes=retakes)
    require(ready, f"Incomplete walk {walk}")
    book = walk.parents[2] / "bible.json"
    base, steps = read_json(book), read_json(walk)
    name = base["character"]
    design = CACHE / "designs" / name / base["source"] / "design.json"
    require(sha(design) == base["manifest"] and sha(book) == steps["bible"], "Changed walk inputs")
    sprites = {k: path.parent / (k + ".png") for path, record in ((book, base), (walk, steps))
               for k in record["frames"]}
    inputs = {"character": name, "policy": steps["policy"], "plan": base["plan"], "guides": base["guides"],
              "bible": sha(book), "walks": sha(walk), "identity": read_json(design)["identity"],
              "originals": {**base["frames"], **steps["frames"]}}
    return inputs, sprites


def validate(inputs, sprites, name, policy, plan, report):
    require(inputs["character"] == name and inputs["policy"] == policy and inputs["plan"] == digest(plan)
            and inputs["guides"] == report["guides"], "Incompatible artwork and guides")
    require(set(sprites) == set(report["frames"]) | {"iso_front", "iso_rear"}
            and {k: png(path) for k, path in sprites.items()} == inputs["originals"], "Changed source art")


def existing():
    # Share the existing hand trial cutouts by content, never by frame order.
    directory = ROOT / "attachments/fixtures"
    return {checksum: directory / (k + ".png")
            for k, checksum in read_json(directory / "expected.json")["files"].items()}


def pack(inputs, sprites, temp):
    path = temp / "artwork.zip"
    known = existing()
    with zipfile.ZipFile(path, "x") as dst:
        dst.writestr(zipfile.ZipInfo("inputs.json"), encoded(inputs))
        for key, checksum in sorted(inputs["originals"].items()):
            if checksum not in known:
                dst.writestr(zipfile.ZipInfo(key + ".png"), sprites[key].read_bytes())
    target = CACHE / "replays" / (sha(path) + ".zip")
    if not target.exists():
        atomic(target, path.read_bytes())
    require(sha(target) == target.stem, "Changed artwork archive")
    return target


def unpack(archive, keys, temp):
    known = existing()
    sprites = {}
    with zipfile.ZipFile(archive) as src:
        require(src.getinfo("inputs.json").file_size < 100_000, "Oversized inputs")
        path = temp / "inputs.json"
        atomic(path, src.read("inputs.json"))
        inputs = read_json(path)
        expected = ["inputs.json"]
        for key in [*keys, "iso_front", "iso_rear"]:
            reuse = known.get(inputs["originals"][key])
            if reuse:
                sprites[key] = reuse
                continue
            file = key + ".png"
            expected.append(file)
            require(src.getinfo(file).file_size < 2_000_000, "Oversized sprite")
            sprites[key] = temp / "sprites" / file
            atomic(sprites[key], src.read(file))
        require(sorted(src.namelist()) == sorted(expected), "Unexpected artwork archive members")
    return inputs, sprites
