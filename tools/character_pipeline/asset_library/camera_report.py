"""Pin and replay the camera experiment using only new pixels plus assets-01."""

from pathlib import Path
import subprocess
import zipfile

from asset_library import camera, experiment, review, studio
from bible import record
from build import digest, encoded
from definition import ROOT, read_json, require
from guides import CACHE, atomic, png, sha

TRIAL = ROOT / "trials/camera-01"
LABELS = {"walk_front": "Walk front", "walk_rear": "Walk rear", "a_back": "A-pose back",
          "near": "Study A", "far": "Study B"}
REUSED = {"front", *(k + suffix for k in studio.PROBES for suffix in ("_guide", "_front"))}
IMAGES = tuple(view + "_" + key for view in camera.VIEWS for key in ("guide", "camera", *camera.ARMS))
NEW = tuple(k for k in IMAGES if k not in REUSED)


def inputs(spec, angles, files, workers):
    require(files.keys() == {"front", *IMAGES}, "Incomplete comparison")
    hashes = {name: png(path) for name, path in files.items()}
    source = review.TRIAL / (spec["id"] + ".json")
    old = read_json(source)["inputs"]
    studio_graph, _ = camera.studio_graph(spec, angles)
    batch, _, _ = camera.batch(spec, angles, files)
    graphs = {k: digest(graph) for k, graph, _ in camera.requests(spec, angles, files)}
    require(hashes["front"] == old["files"]["front"], "Different front view")
    for k in studio.PROBES:
        require(hashes[k + "_guide"] == old["files"][k] and
                hashes[k + "_front"] == old["files"][k + "_reference"] and
                graphs[k + "_front"] == old["graphs"][k + "_reference"],
                "Changed baseline angle, conditioning or result")
    require(len(set(hashes.values())) == len(files), "Repeated image in the study")
    require(set(workers) == {"studio", "model"} and all(w["host"] == "beast" for w in workers.values()),
            "Unverified camera study worker")
    return {"asset": old["asset"], "files": hashes, "workers": workers,
            "studio": digest(studio_graph), "batch": digest(batch), "branches": graphs,
            "angles": {k: list(v) for k, v in angles.items()}}


def measure(spec, files, temp):
    cases = []
    for view in camera.VIEWS:
        for arm in ("camera", *camera.ARMS):
            key = view + "_" + arm
            cases.append({"key": key, "path": str(files[key]), "guide": str(files[view + "_guide"]),
                          "color": int(spec["palette"]["base"][1:], 16)})
    readings = experiment.metrics(temp, cases)
    pairs = {}
    for view in camera.VIEWS:
        row = {}
        for arm in ("camera", *camera.ARMS):
            obs = readings[view + "_" + arm]
            area = obs["target"] + obs["paint"] - obs["intersection"]
            require(obs["target"] >= experiment.MIN_PIXELS, "Empty pose guide")
            overlap = round(obs["intersection"] / area, 4)
            in_band = (obs["paint"] >= experiment.MIN_PIXELS and overlap >= experiment.IOU_MIN
                       and obs["hue_error"] <= experiment.HUE_MAX)
            row[arm] = {**obs, "iou": overlap, "in_band": in_band}
        ref = row["camera"]
        require(ref["in_band"] and min(ref["left"], ref["top"], 512-ref["right"], 512-ref["bottom"]) >= 4,
                "Invalid or clipped colored reference " + view)
        row["iou_delta"] = round(row["matched"]["iou"] - row["front"]["iou"], 4)
        row["hue_error_delta"] = row["matched"]["hue_error"] - row["front"]["hue_error"]
        pairs[view] = row
    return pairs


def audit(spec, angles, files, workers, temp):
    evidence = inputs(spec, angles, files, workers)
    results = measure(spec, files, temp)
    old = read_json(review.TRIAL / (spec["id"] + ".json"))
    for key in studio.PROBES:
        require(results[key]["front"] == old["pairs"][key]["reference"], "Different baseline measurement")
    return {"id": spec["id"], "inputs": evidence, "pairs": results, "state": "EXPERIMENT_ONLY",
            "thresholds": {"iou_min": experiment.IOU_MIN, "hue_error_max": experiment.HUE_MAX,
                           "pixel_min": experiment.MIN_PIXELS}}


def pack(files, report, temp):
    path = temp / "camera.zip"
    with zipfile.ZipFile(path, "x") as archive:
        archive.writestr(zipfile.ZipInfo("inputs.json"), encoded(report["inputs"]))
        for key in NEW:
            require(png(files[key]) == report["inputs"]["files"][key], "Image changed during export")
            archive.writestr(zipfile.ZipInfo(key + ".png"), files[key].read_bytes())
    return path


def unpack(archive, files, temp):
    with zipfile.ZipFile(archive) as src:
        expected = ["inputs.json", *(k + ".png" for k in NEW)]
        require(sorted(src.namelist()) == sorted(expected), "Unexpected camera archive members")
        for key in expected:
            require(src.getinfo(key).file_size < 2_000_000, "Oversized camera archive member")
            atomic(temp / "new" / key, src.read(key))
    files.update({key: temp / "new" / (key + ".png") for key in NEW})
    return read_json(temp / "new/inputs.json")


def replay(spec, temp, source=TRIAL):
    name = spec["id"]
    archive = source / (name + ".zip")
    require(sha(archive) == read_json(source / "archives.json")[archive.name], "Changed camera archive")
    files = camera.setup(spec, temp)
    saved = unpack(archive, files, temp)
    angles = camera.camera_angles(spec)
    require(saved == inputs(spec, angles, files, saved["workers"]), "Changed camera, recipe or image")
    report = audit(spec, angles, files, saved["workers"], temp)
    require(report == read_json(source / (name + ".json")), "Changed camera measurements")
    return files, report


def summary(reports):
    stats = {}
    for group, keys in (("all", camera.VIEWS), ("rear", ("walk_rear", "a_back")),
                        ("walk", ("walk_front", "walk_rear")), ("historical", studio.PROBES)):
        rows = [report["pairs"][k] for report in reports for k in keys]
        result = {"count": len(rows), "overlap_gains": sum(r["iou_delta"] > 0 for r in rows),
                  "hue_gains": sum(r["hue_error_delta"] < 0 for r in rows)}
        for arm in camera.ARMS:
            result[arm] = {k: round(sum(r[arm][k] for r in rows) / len(rows), 5)
                           for k in ("iou", "hue_error")}
            result[arm]["in_band"] = sum(r[arm]["in_band"] for r in rows)
        stats[group] = result
    return stats


def publish(items, temp, sheet, export, source):
    reports = [report for _, report in items]
    folder = CACHE / "camera_reviews" / digest(reports)
    totals = summary(reports)
    if source:
        require(totals == read_json(source / "summary.json"), "Different study totals")
    record(folder, "summary.json", totals, False)
    archives = {}
    for files, report in items:
        name = report["id"]
        record(folder, name + ".json", report, False)
        if export:
            path = pack(files, report, temp / name)
            dest = folder / (name + ".zip")
            if not dest.exists():
                atomic(dest, path.read_bytes())
            require(sha(path) == sha(dest), "Changed local camera archive")
            archives[dest.name] = sha(path)
    if export:
        record(folder, "archives.json", archives, False)
    if sheet:
        boards(folder, items, temp)
    print(totals["all"])
    print(folder)


def boards(folder, items, temp):
    entries = []
    specs = studio.catalog()
    for files, report in items:
        rows = []
        for view in camera.VIEWS:
            data = report["pairs"][view]
            angle, pitch = report["inputs"]["angles"][view]
            rows.append({"key": view, "label": LABELS[view], "angle": f"{angle} deg   /   {pitch} up",
                         "images": [str(files[view + "_" + arm]) for arm in ("guide", "camera", *camera.ARMS)],
                         "scores": [f"{data[a]['iou']:.1%} overlap    /    {data[a]['hue_error']} deg"
                                    for a in camera.ARMS],
                         "delta": f"{100 * data['iou_delta']:+.2f} pts"})
        name = report["id"]
        entries.append({"title": specs[name]["title"], "front": str(files["front"]),
                        "rows": rows, "path": str(folder / (name + ".png"))})
    request = temp / "boards.json"
    atomic(request, encoded({"assets": [], "items": entries, "rear": str(folder / "rear.png")}))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    studio.HERE / "camera_board.ps1", request], check=True, timeout=60)
