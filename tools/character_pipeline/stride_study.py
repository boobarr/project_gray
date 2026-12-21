"""Score a frozen belt prediction on one archived passing step without a worker."""

import argparse
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from artwork.measure import scan
from artwork.review import MINIMUM, PURSE
from asset_library import belt, hip, studio
from bible import record
from build import compile_all, digest, encoded
from definition import read_json, require
from guides import CACHE, atomic, png, sha
from turnaround import make_plan


def score(prediction, mark):
    require(mark["prediction"] == digest(prediction) and mark["frame"] == belt.STEP
            and mark["sprite"] == prediction["inputs"][belt.STEP], "Wrong reference point or prediction")
    target = mark["point"]
    require(len(target) == 2 and all(type(n) is int and 0 <= n < 512 for n in target), "Invalid mark")
    result = {}
    for key in ("fixed", "predicted"):
        x, y = prediction[key]
        distance = math.dist((x, y), target)
        result[key] = {"delta": [x - target[0], y - target[1]], "error_px": round(distance, 4),
                       "within_tolerance": distance <= prediction["tolerance_px"]}
    return result


def fit(spec, rig, step, prediction, temp):
    # Reuse the standing projection at the same camera, translating the loop
    # by integral pixels. No reference mark or correction is used for placement.
    views, receipt = hip.replay(spec, rig, temp, hip.TRIAL)
    require(receipt["files"] == {k: png(v) for k, v in views.items()}, "Changed studio pictures")
    plate = read_json(studio.HERE / "ivo_passing.json")
    require(plate["frame"] == belt.STEP and plate["sprite"] == png(step) == prediction["inputs"][belt.STEP],
            "Wrong cleanup trace")
    require(set(plate) == {"window", "restore", "frame", "sprite"}, "Unexpected placement data in cleanup")
    standing = read_json(hip.TRIAL / "study.json")
    base = standing["views"][belt.STANDING]
    original = base["socket"]
    require(original == prediction["fixed"] and standing["inputs"]["rig"] == digest(rig)
            and standing["inputs"]["renders"] == receipt, "Changed baseline")
    # Keep the camera, rotation and size of the standing projection fixed.
    tasks = {}
    for key in ("fixed", "predicted"):
        socket = prediction[key]
        center = [round(c + p - q, 5) for c, p, q in zip(base["center"], socket, original, strict=True)]
        tasks[key] = {"source": str(step), "part": str(views[belt.STANDING]), "folder": str(temp / key),
                      "size": rig["pixels_per_unit"] * spec["span"], "center": center, "socket": socket,
                      "window": plate["window"], "restore": plate["restore"]}
    rows = hip.composite(tasks, temp)
    for key in tasks:
        rows[key]["center"] = tasks[key]["center"]
    return rows, {"cleanup": digest(plate), "part": receipt["files"][belt.STANDING],
                  "standing": sha(hip.TRIAL / "study.json")}


def clearance(step, folder):
    prior = read_json(hip.artwork.TRIAL / "ivo-combined.json")["frames"][belt.STEP]["polished_buckle"]
    command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
               studio.HERE / "clearance.ps1", folder, step, *map(str, prior["box"])]
    run = subprocess.run(command, capture_output=True, text=True, timeout=30)
    require(run.returncode == 0, run.stderr[-1000:])
    audit = json.loads(run.stdout)
    rows = audit["rows"]
    require(rows, "No forearm samples")
    arm = {"scanned": len(rows), "first_y": rows[0]["y"], "last_y": rows[-1]["y"],
           "min_gap": min(rows, key=lambda r: r["clear"]), "changes": audit["changes"],
           "closest": min(rows, key=lambda r: r["pouch"] - r["arm"])}
    return arm, dict(audit["buckle"], box=prior["box"])


def evidence(step, temp):
    # This time the annotated pose, the artwork and the depth masks all
    # describe exactly the same walk frame.
    bundle = next(b for b in compile_all() if b["profile"]["id"] == "ivo")
    archive = hip.artwork.WARDROBE / "ivo.zip"
    require(sha(archive) == read_json(hip.artwork.WARDROBE / "archives.json")["ivo"], "Changed depth archive")
    report, geometry, masks = hip.artwork.layers(make_plan(bundle), archive, temp)
    stages = {"original": step, "body": temp / "predicted/body.png", "fit": temp / "predicted/fit.png"}
    frame = belt.STEP
    # Batch all three readings with identical wardrobe search windows.
    measured = scan(bundle["profile"]["appearance"],
                    dict(report, frames=dict.fromkeys(stages, report["frames"][frame])),
                    dict.fromkeys(stages, geometry[frame]), stages, dict.fromkeys(stages, masks[frame]), temp)
    return {k: {side: value["samples"][PURSE][side]["pixels"] for side in ("west", "east")}
            for k, value in measured.items()}


def verify(rows, arm, buckle, readings):
    for key in ("fixed", "predicted"):
        row = rows[key]
        require(row["outside"] == row["reassembly_errors"] == 0, "Broken layer stack or waist boundary")
        require(row["area"] == row["visible"] >= 500, "Unexpected pouch coverage")
    r = rows["predicted"]
    require(r["loop_contact"] >= 12 and r["belt"] >= r["loop_contact"], "Missed belt")
    require(arm["scanned"] == r["y1"] - r["y0"] and arm["first_y"] == r["y0"]
            and arm["last_y"] == r["y1"] - 1, "Incomplete arm scan")
    require(arm["changes"] == 0 and arm["min_gap"]["clear"] > 0, "Forearm touched")
    require(buckle["fixed"]["pixels"] == buckle["predicted"]["pixels"] >= MINIMUM["polished_buckle"]
            and buckle["predicted"]["covered"] == buckle["predicted"]["changed"] == 0, "Buckle altered")
    minimum = MINIMUM[PURSE]
    require(min(readings["original"].values()) >= minimum and max(readings["body"].values()) < minimum,
            "Missing duplicate or incomplete removal")
    require(readings["fit"]["west"] >= minimum > readings["fit"]["east"], "Wrong or duplicate pouch")


def evaluate(prediction, spec, rig, step, temp, mark):
    measurements = score(prediction, mark)
    rows, inputs = fit(spec, rig, step, prediction, temp)
    folder = temp / "predicted"
    require(png(folder / "body.png") == png(temp / "fixed/body.png"), "Different body between treatments")
    require(png(temp / "fixed/projected.png") ==
            read_json(hip.TRIAL / "study.json")["layers"][belt.STANDING + "/projected.png"],
            "Standing pouch changed")
    arm, buckle = clearance(step, folder)
    readings = evidence(step, temp)
    verify(rows, arm, buckle, readings)
    files = {"predicted/" + k + ".png": folder / (k + ".png") for k in hip.LAYERS}
    files["fixed/fit.png"] = temp / "fixed/fit.png"
    report = {"state": "EXPERIMENT_ONLY", "frame": belt.STEP, "prediction": digest(prediction),
              "mark": mark, "inputs": inputs, "error": measurements, "fittings": rows, "arm": arm,
              "buckle": buckle, "hip_windows": readings, "material_minimum": MINIMUM[PURSE],
              "order": ["body", "shadow", "pouch"], "layers": {k: png(v) for k, v in files.items()}}
    return report, files


def board(folder, prediction, report, step, temp):
    request = temp / "board.json"
    atomic(request, encoded({"assets": [], "folder": str(folder), "prediction": prediction, "report": report,
                             "walking": str(step)}))
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    studio.HERE / "stride_board.ps1", request], check=True, timeout=45)


def publish(prediction, report, files, temp, trial=None):
    if trial:
        require(report == read_json(trial / "study.json"), "Changed stride measurements")
    folder = CACHE / "stride" / digest(report)
    record(folder, "study.json", report, False)
    for name, path in files.items():
        dest = folder / name
        if not dest.exists():
            atomic(dest, path.read_bytes())
        require(png(dest) == report["layers"][name], "Changed local layer " + name)
    checksum = hip.archive(folder / "layers.zip", temp, files, {"prediction": prediction, "study": report})
    if trial:
        require(sha(trial / "layers.zip") == checksum, "Changed stride archive")
    return folder


def run(temp, predict_only, trial, sheet):
    spec, rig, reference, step = belt.inputs(temp)
    prediction = belt.predict(rig, reference, step)
    path = belt.save(prediction)
    if predict_only:
        return path
    record(belt.TRIAL, "prediction.json", prediction, True)
    report, files = evaluate(prediction, spec, rig, step, temp, read_json(belt.TRIAL / "mark.json"))
    folder = publish(prediction, report, files, temp, belt.TRIAL if trial else None)
    if sheet:
        board(folder, prediction, report, step, temp)
    return folder


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--predict", action="store_true", help="Save a prediction without loading the manual mark")
    mode.add_argument("--trial", action="store_true", help="Compare rebuilt evidence to the archived experiment")
    parser.add_argument("--sheet", action="store_true", help="Render a comparison from the verified layers")
    args = parser.parse_args()
    require(not (args.predict and args.sheet), "A comparison requires a scored prediction")
    CACHE.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as work:
        print(run(Path(work), args.predict, args.trial, args.sheet))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        print(f"Stride study stopped: {exc}", file=sys.stderr)
        sys.exit(1)
