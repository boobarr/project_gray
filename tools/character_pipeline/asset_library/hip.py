"""Register one detachable pouch on the six existing standing cutouts of Ivo."""

from copy import deepcopy
import math
import subprocess
import zipfile

from asset_library import camera, fitting, review, studio
from asset_library.serial import serial
from asset_study import trial
from artwork import sources as artwork
from artwork.measure import scan
from artwork.review import MINIMUM, PURSE
from bible import record
from build import compile_all, digest, encoded
from definition import ROOT, read_json, require
from guides import CACHE, atomic, png, sha
from turnaround import make_plan
from visibility.worker import run_graph, verify_images

TRIAL = ROOT / "trials/pouch-01"
ID = "coin_pouch_001"
VIEWS = ("a_front", "a_right", "a_back", "a_left", "iso_front", "iso_rear")
# Pouch-local center of the opening in the back loop in pouch.glsl.
LOOP = (0, .466, -.364)
LAYERS = ("body", "projected", "pouch", "coverage", "shadow", "fit", "changes")
EXTRA = ("palm", "palm_check")


def sources(temp):
    rig = read_json(studio.HERE / "ivo_hip.json")
    spec = studio.catalog()[ID]
    validate(spec, rig)
    images, _ = trial(spec, temp / "part")
    identity = digest(review.identity(spec, images))
    require(identity == rig["identity"], "Different pouch revision")
    # The earlier sheet crops three views. Verify all six original cutouts
    # against the retake review, including both unselected isometrics.
    wearer = deepcopy(spec)
    wearer["fit"]["views"] = [[key] for key in VIEWS]
    cutouts, audit = fitting.fitted(wearer, temp / "wearer")
    require(digest(audit) == rig["review"], "Different standing book")
    return spec, rig, cutouts


def validate(spec, rig):
    mount = spec["mount"]
    require(rig["asset"] == ID and rig["character"] == spec["fit"]["character"] == "ivo"
            and rig["slot"] == mount["slot"] == "right_hip" and mount["count"] == 1,
            "Expected one Ivo right-hip pouch")
    require(set(rig["views"]) == set(VIEWS), "Missing standing view")
    low, high = mount["scale"]
    require(0 < rig["belt_span"] <= 100 and 0 < rig["pixels_per_unit"] <= 36 and
            low <= rig["pixels_per_unit"] * 1.4 / rig["belt_span"] <= high, "Invalid pouch scale")
    require(len(rig["palm_shift"]) == 2 and all(type(d) is int and abs(d) <= 65
            for d in rig["palm_shift"]), "Invalid palm diagnostic")
    for key, v in rig["views"].items():
        left, top, right, bottom = v["window"]
        x, y = v["socket"]
        require(180 <= left < x < right <= 330 and 205 <= top < y < bottom <= 332 and 226 <= y <= 290,
                "Fitting outside waist")
        if key in ("a_front", "iso_front", "a_back", "iso_rear"):
            require((x < 256 if key.endswith("front") else x > 256), "Wrong anatomical side")
        require(bool(v.get("far")) == (key == "a_left"), "Inverted depth order")
        if key in ("a_right", "iso_rear", "iso_front"):
            require(v.get("arm") and v["arm"][0][0] < v.get("wrist", 0) < v["arm"][-1][0],
                    "Missing arm or wrist trace")
        for patch in v.get("restore", []):
            require(patch["side"] in ("west", "east"), "Missing repair direction")
            for row, lo, hi, edge in patch["rows"]:
                require(top <= row < bottom and left <= lo < hi <= right and lo <= edge <= hi,
                        "Unbounded plate repair")
        for rows in [v.get("arm"), v.get("body"), *(p["rows"] for p in v.get("restore", []))]:
            if rows is not None:
                require(len(rows) >= 2 and all(0 <= a[0] < b[0] < 512 for a, b in zip(rows, rows[1:]))
                        and all(0 <= line[1] < line[2] <= 512 for line in rows), "Invalid traced rows")


def angles(spec, rig):
    plan = make_plan({b["profile"]["id"]: b for b in compile_all()}[rig["character"]])
    poses = {j["id"]: (180 if j["yaw"] == 180 else -j["yaw"], j["elevation"])
             for j in plan["jobs"] if j["id"].startswith("a_")}
    walk = camera.camera_angles(spec)
    poses.update(iso_front=walk["walk_front"], iso_rear=walk["walk_rear"])
    require(-90 < rig["outward_yaw"] < 0, "Pouch must face out from the right hip")
    return {k: ((poses[k][0] - rig["outward_yaw"] + 180) % 360 - 180, poses[k][1]) for k in VIEWS}


def graph(spec, rig):
    nodes = {"1": studio.graph(spec)["1"]}
    for i, (key, angle) in enumerate(angles(spec, rig).items()):
        shader = str(30 + i)
        nodes[shader] = studio.graph(dict(spec, hero=angle))["30"]
        nodes[str(3 + i)] = {"class_type": "PreviewImage", "inputs": {"images": [shader, 0]}}
    return nodes


def acquire(spec, rig, live, wait):
    request = graph(spec, rig)
    folder = CACHE / "pouch_views" / digest(request)
    if live:
        info = run_graph(folder, request, [1], VIEWS, wait, scheduler=serial)
    else:
        info = verify_images(folder, request, VIEWS)
    require(info["worker"]["host"] == "beast", "Unexpected studio worker")
    print(folder, flush=True)
    return {k: folder / (k + ".png") for k in VIEWS}, info


def placement(spec, rig, cutouts, views, dest):
    validate(spec, rig)
    poses = angles(spec, rig)
    unit = rig["pixels_per_unit"]
    result = {}
    for key, request in rig["views"].items():
        theta, pitch = map(math.radians, poses[key])
        # Project the loop opening, not the center of the bag, onto the
        # measured belt pixel. The original shader uses an orthographic lens.
        dx = LOOP[0] * math.cos(theta) - LOOP[2] * math.sin(theta)
        dy = LOOP[1] * math.cos(pitch) - math.sin(pitch) * (
            LOOP[0] * math.sin(theta) + LOOP[2] * math.cos(theta))
        x, y = request["socket"]
        center = [round(x - unit * dx, 5), round(y + unit * dy, 5)]
        result[key] = dict(request, center=center, source=str(cutouts[key]), part=str(views[key]),
                           folder=str(dest / key), size=unit * spec["span"])
    result["a_right"]["shift"] = rig["palm_shift"]
    return result


def composite(tasks, temp):
    request = temp / "hip.json"
    atomic(request, encoded(tasks))
    run = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                          studio.HERE / "hip.ps1", request], capture_output=True, timeout=60)
    require(run.returncode == 0, run.stderr.decode(errors="replace")[-1800:])
    stats = temp / "results.json"
    atomic(stats, run.stdout)
    return read_json(stats)


def evidence(cutouts, dest, temp):
    # Independently sample both hips using the original wardrobe projections,
    # not the masks used by the compositor. Isometrics use all four windows.
    bundle = {b["profile"]["id"]: b for b in compile_all()}["ivo"]
    plan = make_plan(bundle)
    archive = artwork.WARDROBE / "ivo.zip"
    require(sha(archive) == read_json(artwork.WARDROBE / "archives.json")["ivo"], "Changed depth archive")
    report, geometry, masks = artwork.layers(plan, archive, temp)
    cases = {k: k if k in VIEWS else "iso_" + k.split("_")[1] for k in geometry}
    result = {}
    for stage in ("original", "body", "fit"):
        paths = {k: (cutouts[view] if stage == "original" else dest / view / (stage + ".png"))
                 for k, view in cases.items()}
        measured = scan(bundle["profile"]["appearance"], report, geometry, paths, masks, temp)
        result[stage] = {k: [row["samples"][PURSE][side]["pixels"] for side in ("west", "east")]
                         for k, row in measured.items()}
    return result


def check(rows, readings):
    require(set(rows) == set(VIEWS), "Incomplete fit")
    plan = make_plan({b["profile"]["id"]: b for b in compile_all()}["ivo"])
    jobs = {job["id"] for job in plan["jobs"]}
    require(set(readings) == {"original", "body", "fit"} and
            all(set(samples) == jobs for samples in readings.values()), "Incomplete hip checks")
    for key, row in rows.items():
        require(row["outside"] == row["protected_changes"] == row["reassembly_errors"] == 0,
                f"Changed protected pixels or inconsistent layers in {key}")
        counts = [row[k] for k in ("visible", "behind_arm", "behind_hand", "behind_body")]
        require(row["area"] >= 500 and min(counts) >= 0 and row["area"] == sum(counts), "Invalid coverage")
        require(row["loop_contact"] >= 12 and row["belt"] >= row["loop_contact"], "Missed belt")
        if key == "a_left":
            require(row["behind_body"] / row["area"] > .9, "Far hip exposed")
        else:
            require(row["visible"] / row["area"] > .5, f"Pouch mostly hidden in {key}")
        if key in ("a_right", "iso_rear"):
            require(row["behind_arm"] > 100, "Pouch over arm")
    right = rows["a_right"]
    require(100 < right["palm_occluded"] < right["area"] and right["palm_changes"] == 0, "Failed palm check")
    # Profiles do not give reliable independent left/right material evidence.
    limit = MINIMUM[PURSE]
    for key in readings["fit"]:
        if key in ("a_left", "a_right"):
            continue
        expected = int(key == "a_back" or key.startswith("walk_rear_"))
        fitted = readings["fit"][key]
        require(max(readings["body"][key]) < limit, f"Residual pouch signal in {key}")
        require(fitted[expected] >= limit and fitted[1 - expected] < limit, f"Wrong or duplicate pouch in {key}")
        if key.startswith("walk_front_"):
            require(min(readings["original"][key]) >= limit, "Original duplicate evidence changed")


def layers(root):
    return {key + "/" + layer + ".png": root / key / (layer + ".png")
            for key in VIEWS for layer in (LAYERS + EXTRA if key == "a_right" else LAYERS)}


def evaluate(spec, rig, cutouts, views, receipt, temp):
    require(receipt["graph"] == digest(graph(spec, rig)) and receipt["worker"]["host"] == "beast"
            and receipt["files"] == {k: png(views[k]) for k in VIEWS}, "Changed pouch view or camera")
    dest = temp / "composite"
    tasks = placement(spec, rig, cutouts, views, dest)
    measurements = composite(tasks, temp)
    readings = evidence(cutouts, dest, temp)
    check(measurements, readings)
    poses = angles(spec, rig)
    for name, row in measurements.items():
        width = (row["x1"] - row["x0"]) / rig["belt_span"]
        lo, hi = spec["mount"]["scale"]
        require(lo <= width <= hi, "Projected pouch scale out of bounds")
        row.update(width_ratio=round(width, 4), fraction=round(row["visible"]/row["area"], 5),
                   camera=list(poses[name]), center=tasks[name]["center"], socket=rig["views"][name]["socket"],
                   order=["pouch", "body", "shadow"] if name == "a_left" else ["body", "shadow", "pouch"])
    return {"state": "EXPERIMENT_ONLY", "character": "ivo", "slot": rig["slot"], "count": 1,
            "inputs": {"rig": digest(rig), "book_review": rig["review"], "asset": rig["identity"],
                       "originals": {key: png(path) for key, path in cutouts.items()}, "renders": receipt},
            "views": measurements, "hip_windows": readings, "material_minimum": MINIMUM[PURSE],
            "layers": {key: png(path) for key, path in layers(dest).items()}}


def archive(dest, temp, files, metadata):
    path = temp / dest.name
    with zipfile.ZipFile(path, "x") as out:
        out.writestr(zipfile.ZipInfo("manifest.json"), encoded(metadata))
        for key, source in sorted(files.items()):
            out.writestr(zipfile.ZipInfo(key), source.read_bytes())
    if not dest.exists():
        atomic(dest, path.read_bytes())
    require(sha(dest) == sha(path), "Changed export " + dest.name)
    return sha(dest)


def replay(spec, rig, temp, source):
    inventory = read_json(source / "archives.json")
    require(set(inventory) == {"pouch-views.zip", "layers.zip"} and
            all(sha(source / name) == checksum for name, checksum in inventory.items()), "Changed pouch archive")
    path = source / "pouch-views.zip"
    renders = temp / "renders"
    with zipfile.ZipFile(path) as saved:
        keys = ["manifest.json", *(v + ".png" for v in VIEWS)]
        require(sorted(saved.namelist()) == sorted(keys), "Unexpected pouch archive members")
        for key in keys:
            require(saved.getinfo(key).file_size < 2_000_000, "Oversized studio image")
            atomic(renders / key, saved.read(key))
    receipt = read_json(renders / "manifest.json")
    require(receipt["graph"] == digest(graph(spec, rig)), "Different pouch studio recipe")
    return {k: renders / (k + ".png") for k in VIEWS}, receipt


def publish(study, cutouts, views, temp, pack, sheet, source=None):
    if source:
        require(study == read_json(source / "study.json"), "Fitting replay differs from the saved study")
    folder = CACHE / "pouch_fits" / digest(study)
    record(folder, "study.json", study, False)
    for key, path in layers(temp / "composite").items():
        target = folder / key
        if not target.exists():
            atomic(target, path.read_bytes())
        require(png(target) == study["layers"][key], "Changed local layer " + key)
    if pack or source:
        zips = {"pouch-views.zip": archive(folder / "pouch-views.zip", temp,
                                         {k + ".png": v for k, v in views.items()}, study["inputs"]["renders"]),
                "layers.zip": archive(folder / "layers.zip", temp, layers(folder), study)}
        if source:
            require(zips == read_json(source / "archives.json"), "Changed reassembled layer archive")
        record(folder, "archives.json", zips, False)
    if sheet:
        boards(study, cutouts, folder, temp)
    print(folder)
    return folder


def boards(study, cutouts, folder, temp):
    names = {"a_front": "Front", "a_right": "Right side", "a_back": "Back", "a_left": "Left side",
             "iso_front": "Front angle", "iso_rear": "Rear angle"}
    entries = {}
    for view in VIEWS:
        row = study["views"][view]
        entries[view] = {"label": names[view], "original": str(cutouts[view]),
                         "percent": f"{row['fraction']:.1%} visible", "row": row,
                         **{k: str(folder / view / (k + ".png")) for k in LAYERS + EXTRA}}
    job = temp / "sheet.json"
    atomic(job, encoded({"assets": [], "folder": str(folder), "views": entries, "keys": list(VIEWS)}))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    studio.HERE / "hip_board.ps1", job], check=True, timeout=60)
