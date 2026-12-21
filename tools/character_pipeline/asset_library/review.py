"""Content-bound component approval, independent of character and movement sign-off."""

from pathlib import Path
import subprocess
import zipfile

from asset_library.experiment import ARMS, HUE_MAX, IOU_MIN, MIN_PIXELS, manifest, score, settings
from asset_library.fitting import examine
from asset_library.studio import ANGLES, HERE, IMAGES, PROBES, graph
from bible import record
from build import digest, encoded
from definition import ROOT, read_json, require
from guides import CACHE, atomic, png, sha

TRIAL = ROOT / "trials/assets-01"
PAIRS = tuple(f"{position}_{arm}" for position in PROBES for arm in ARMS)
KEYS = (*IMAGES, *PAIRS)
VERSION = ("asset_study.py", "asset_library/studio.py", "asset_library/review.py",
           "asset_library/fitting.py", "asset_library/experiment.py", "asset_library/measure.ps1",
           "asset_library/Component.cs", "asset_library/board.ps1", "artwork/Art.cs")
LABELS = {"hidden": "Low visibility", "check_visibility": "Check visibility",
          "color_drift": "Color drift", "inspect": "Inspect",
          "in_band": "In range", "scale_drift": "Check scale"}


def identity(spec, files):
    # The wearer, fit crop and test prompts are not part of an asset's identity.
    core = {k: v for k, v in spec.items() if k not in ("fit", "prompt")}
    # Only the colored views enter the identity. A new experiment may
    # choose a different angle for its gray target without revoking the art.
    model = graph(spec)
    view_nodes = [model[str(30 + i)] for i in range(1 + len(ANGLES))]
    return {"spec": core, "model": digest([model["1"], *view_nodes]),
            "views": {k: png(files[k]) for k in IMAGES if k not in PROBES}}


def case(spec, files, worker):
    require(set(files) in (set(IMAGES), set(KEYS)), "Incomplete study")
    hashes = {k: png(path) for k, path in files.items()}
    require(len(set(hashes.values())) == len(files), "Duplicate study output")
    return {"asset": digest(identity(spec, files)), "studio": digest(graph(spec)), "files": hashes, "worker": worker,
            "graphs": manifest(spec, hashes, settings()) if set(files) == set(KEYS) else {}, "spec": digest(spec)}


def package(spec, files, worker, temp):
    require(set(files) == set(KEYS), "Cannot archive an incomplete comparison")
    info = case(spec, files, worker)
    archive = temp / "asset.zip"
    with zipfile.ZipFile(archive, "x") as out:
        out.writestr(zipfile.ZipInfo("inputs.json"), encoded(info))
        for key in KEYS:
            out.writestr(zipfile.ZipInfo(key + ".png"), files[key].read_bytes())
    path = CACHE / "replays" / (sha(archive) + ".zip")
    if not path.exists():
        atomic(path, archive.read_bytes())
    require(sha(path) == path.stem, "Changed archive")
    return path


def unpack(spec, archive, temp):
    files = {}
    with zipfile.ZipFile(archive) as src:
        expected = ["inputs.json", *(k + ".png" for k in KEYS)]
        require(sorted(src.namelist()) == sorted(expected), "Unexpected study members")
        for key in expected:
            require(src.getinfo(key).file_size < 2_000_000, "Oversized input")
            atomic(temp / key, src.read(key))
        files = {k: temp / (k + ".png") for k in KEYS}
    row = read_json(temp / "inputs.json")
    require(row == case(spec, files, row["worker"]), "Changed asset, frame or probe recipe")
    return files, row["worker"]


def approve(folder, asset, key, reviewer):
    # A revision may have several drafts, but only one approved fingerprint.
    require(key == digest(asset) == folder.name, "Different asset ID or changed reference")
    require(isinstance(reviewer, str) and reviewer.strip(), "Reviewer required")
    record(folder, "asset.json", asset, True)
    require(all(png(folder / (k + ".png")) == v for k, v in asset["views"].items()), "Changed studio view")
    receipt = {"asset": key, "reviewer": reviewer.strip(), "scope": "COMPONENT_ONLY"}
    data = {"decision": receipt, "checksum": digest(receipt)}
    path = folder.parent / "approved.json"
    try:
        with path.open("xb") as out:
            out.write(encoded(data))
    except FileExistsError:
        record(folder.parent, "approved.json", data, True)
    return path


def approved(folder, asset):
    path = folder.parent / "approved.json"
    require(path.is_file(), "Component has no human approval")
    row = read_json(path)["decision"]
    require(row["asset"] == digest(asset) == folder.name, "Different revision or changed asset")
    record(folder, "asset.json", asset, True)
    require(row["reviewer"].strip() and row["scope"] == "COMPONENT_ONLY", "Invalid approval")
    record(folder.parent, "approved.json", {"decision": row, "checksum": digest(row)}, True)
    require(all(png(folder / (k + ".png")) == v for k, v in asset["views"].items()), "Changed approved view")
    return path


def publish(spec, files, worker, temp, verify=False, *, fitting=None):
    asset = identity(spec, files)
    folder = CACHE / "asset_library" / spec["id"] / ("v" + str(spec["revision"])) / digest(asset)
    fit, crops = fitting or examine(spec, files, temp)
    inputs = case(spec, files, worker)
    results = score(spec, files, temp) if inputs["graphs"] else {}
    report = {"id": spec["id"], "inputs": inputs, "fit": fit, "pairs": results,
              "thresholds": {"iou_min": IOU_MIN, "hue_error_max": HUE_MAX, "pixel_min": MIN_PIXELS},
              "pipeline": {k: digest((ROOT / k).read_text(encoding="utf-8")) for k in VERSION},
              "state": "EXPERIMENT_ONLY"}
    for key, checksum in asset["views"].items():
        path = folder / (key + ".png")
        if not path.exists():
            require(not verify, f"Missing studio view {key}")
            atomic(path, files[key].read_bytes())
        require(png(path) == checksum, f"Changed studio view {key}")
    record(folder, "asset.json", asset, verify)
    # Keep both full digests without nesting them in a Windows path. The
    # report already includes the exact reusable asset identity.
    studies = CACHE / "asset_library" / "studies"
    path = record(studies / digest(report), "audit.json", report, verify)
    return folder, path, report, crops


def entry(spec, files, path, report, crops):
    mount = spec["mount"]
    lo, hi = mount["scale"]
    part = mount["slot"].replace("_", " ").capitalize()
    labels = {"a_front": "Front", "a_back": "Back", "a_left": "Left", "a_right": "Right",
              "iso_front": "Iso", "iso_rear": "Iso rear"}
    tiles = []
    for key, x, y, size in spec["fit"]["views"]:
        row = report["fit"]["views"][key]
        state = LABELS[row["decision"]]
        if row["screen"] == "possible_duplicate":
            state = "Check both hips"
        tiles.append({"label": labels[key] + "   /   " + state, "clip": [x, y, size], "path": str(crops[key])})
    pairs = []
    for pos, data in report["pairs"].items():
        angle, pitch = PROBES[pos]
        titles = ["View held fixed", "Gray pose guide"]
        for arm in ARMS:
            row = data[arm]
            titles.append(f"Overlap {row['iou']:.0%}   /   Hue {row['hue_error']} deg")
        pairs.append({"angle": f"{abs(angle)} deg {'left' if angle < 0 else 'right'}   /   {pitch} up",
                      "change": f"Overlap {100*data['iou_delta']:+.1f} pts", "labels": titles,
                      "files": [str(files[k]) for k in ("front", pos, pos + "_control", pos + "_reference")]})
    return {"spec": spec, "files": {k: str(p) for k, p in files.items()}, "sheet": str(path.parent / "sheet.png"),
            "crops": tiles, "pairs": pairs, "fitName": spec["fit"]["character"].title() + "   /   " + spec["fit"]["detail"],
            "attach": f"{part}   /   Width {lo:.0%} to {hi:.0%} of {mount['relative_to']}",
            "code": "Asset   " + report["inputs"]["asset"][:28]}


def boards(entries, temp):
    out = None
    if len(entries) == 3 and all(e["pairs"] for e in entries):
        key = digest([Path(e["sheet"]).parent.name for e in entries])
        out = CACHE / "asset_library" / "comparisons" / key / "pairs.png"
        out.parent.mkdir(exist_ok=True, parents=True)
    request = temp / "boards.json"
    atomic(request, encoded({"assets": entries, "comparison": str(out) if out else None}))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    HERE / "board.ps1", request], check=True, timeout=60)
    if out:
        print(out)
    return out


def export(entries, comparison):
    """Stage a complete review directory without publishing into the source tree."""
    files = {}
    for item in entries:
        name = item["spec"]["id"]
        sheet = Path(item["sheet"])
        files[name + ".zip"] = Path(item["archive"])
        files[name + ".json"] = sheet.with_name("audit.json")
        files[name + ".png"] = sheet
    if comparison:
        files["pairs.png"] = comparison
    hashes = {key: sha(path) for key, path in files.items()}
    folder = CACHE / "asset_library" / "exports" / digest(hashes)
    for key, path in files.items():
        target = folder / key
        if not target.exists():
            atomic(target, path.read_bytes())
        require(sha(target) == hashes[key], "Changed exported file " + key)
    archive_hashes = {key: value for key, value in hashes.items() if key.endswith(".zip")}
    record(folder, "archives.json", archive_hashes, False)
    return folder
