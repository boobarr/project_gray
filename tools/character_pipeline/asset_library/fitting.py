"""Pair component views with real registered fittings. Keep trial evidence separate from reusable assets."""

import zipfile

from artwork import sources
from asset_library.experiment import HUE_MAX, metrics
from asset_library.studio import ANGLES
from build import compile_all, digest
from definition import ROOT, read_json, require
from guides import atomic, png, sha
from turnaround import make_plan

REFERENCES = ROOT / "trials/references-01"
MATERIAL = {"rose": "petals", "pouch": "leather", "dress": "cobalt"}


def fitted(spec, temp):
    fit = spec["fit"]
    name, mount = fit["character"], spec["mount"]
    bundle = {b["profile"]["id"]: b for b in compile_all()}[name]
    plan = make_plan(bundle)
    if fit["trait"]:
        require(bundle["profile"]["soul"][fit["trait"]] == mount["layer"]
                and plan["fittings"]["items"][mount["layer"]] == mount["slot"], "Wrong item or socket")
    else:
        require(plan["rig"]["garment_shell"] == mount["layer"] == "skirt" and mount["slot"] == "dress",
                "Wrong garment shell")
    # The retakes replace one back image, leaving the other art untouched.
    book = fit["book"]
    expected = read_json(REFERENCES / "expected.json")
    route = "/".join(book.rsplit("-", 1))
    require(route in expected["outcomes"], "Unknown fitting review")
    audit = read_json(REFERENCES / (book + ".json"))
    inputs = audit["inputs"]
    require(digest(audit) == expected["outcomes"][route]["id"], "Changed fitting review")
    require(inputs["character"] == name and inputs["plan"] == digest(plan), "Fitting character changed")
    keys = read_json(sources.TRIAL / (name + "-combined.json"))["frames"].keys()
    image_archive = sources.TRIAL / (name + "-combined.zip")
    require(sha(image_archive) == read_json(sources.TRIAL / "archives.json")[image_archive.name],
            "Changed artwork archive")
    _, sprites = sources.unpack(image_archive, keys, temp)
    if inputs["retakes"]:
        archive = REFERENCES / "references.zip"
        require(sha(archive) == expected["archive"], "Changed reference fixture")
        with zipfile.ZipFile(archive) as src:
            sprites["a_back"] = temp / "retake.png"
            atomic(sprites["a_back"], src.read(name + "/new-cutout.png"))
    chosen = {k: sprites[k] for k, *_ in fit["views"]}
    for k, path in chosen.items():
        require(png(path) == inputs["images"][k]["cutout"], "Different fitted cutout")
    return chosen, audit


def examine(spec, files, temp):
    sprites, audit = fitted(spec, temp)
    mount = spec["mount"]
    label = mount["layer"]
    color = int(spec["palette"]["base"][1:], 16)
    checks = [{"key": key, "path": str(files[key]), "rect": [0, 0, 512, 512], "mode": "studio", "color": color}
              for key in ("hero", *ANGLES)]
    rows = {}
    for key, path in sprites.items():
        layers = audit["views"][key]["measurements"]
        detail = layers[label]
        row = {"sprite": png(path), "screen": detail["status"]}
        rows[key] = row
        if detail["status"] == "occluded":
            row["projection"] = {k: detail[k] for k in ("projected", "visibility", "overlap") if k in detail}
            # A nearly hidden attachment can still have a large patch of its
            # material elsewhere in the cutout. Preserve both observations.
            if not detail.get("box"):
                row["decision"] = "hidden"
                continue
        if detail["status"] in ("shared_surface", "possible_duplicate", "wrong_side", "missing_signal"):
            row["decision"] = "inspect"
            continue
        region = detail.get(detail.get("expected"), detail).get("box")
        if not region:
            row["decision"] = "inspect"
            continue
        row["sample"] = region
        checks.append({"key": key, "path": str(path), "rect": region,
                       "mode": MATERIAL[spec["model"]], "color": color})
    measurements = metrics(temp, checks)
    for key, row in rows.items():
        if "sample" not in row:
            continue
        layers = audit["views"][key]["measurements"]
        sample = measurements.pop(key)
        if spec["model"] == "dress":
            denominator = sample["stature"]
        else:
            bounds = layers["hair" if spec["model"] == "rose" else "belt"]["box"]
            denominator = bounds[2] - bounds[0]
        require(denominator > 0, "Missing fit reference")
        size = round(max(0, sample["right"] - sample["left"]) / denominator, 3)
        low, high = mount["scale"]
        row.update(width_ratio=size, pixels=sample["paint"], hue_error=sample["hue_error"],
                   median_rgb=sample["median_rgb"])
        if row["screen"] == "occluded":
            row["decision"] = "check_visibility" if sample["paint"] >= 40 else "hidden"
        elif sample["paint"] < 40:
            row["decision"] = "inspect"
        elif sample["hue_error"] > HUE_MAX:
            row["decision"] = "color_drift"
        elif row["screen"] in ("partial_view", "profile_review"):
            row["decision"] = "inspect"
        elif not low <= size <= high:
            row["decision"] = "scale_drift"
        else:
            row["decision"] = "in_band"
    for key, m in measurements.items():
        require(m["paint"] >= 500 and min(m["left"], m["top"], 512-m["right"], 512-m["bottom"]) >= 4,
                f"Empty or clipped {key}")
        require(m["hue_error"] <= HUE_MAX, f"Studio color off target in {key}")
    return {"studio": measurements, "book": audit["inputs"]["bible"], "views": rows}, sprites
