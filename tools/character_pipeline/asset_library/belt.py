"""Predict one right-hip loop center from the shirt/belt seam alone.

The prediction step has no access to a scored target, correction or arm trace.
All coordinates are in the original 512 px sprite.
"""

import json
from pathlib import Path
from statistics import median
import subprocess
import tempfile
import zipfile

from artwork import sources
from asset_library import hip
from bible import record
from build import compile_all, digest
from definition import ROOT, read_json, require
from guides import CACHE, atomic, png, sha
from turnaround import make_plan

TRIAL = ROOT / "trials/stride-01"
STANDING = "iso_front"
STEP = "walk_front_f2_passing_L"
RADIUS = 4
LEFT, TOP, WIDTH, HEIGHT = 160, 190, 192, 140


def inputs(temp):
    archive = sources.TRIAL / "ivo-combined.zip"
    require(sha(archive) == read_json(sources.TRIAL / "archives.json")[archive.name], "Changed walk archive")
    plan = make_plan(next(b for b in compile_all() if b["profile"]["id"] == "ivo"))
    job = next(j for j in plan["jobs"] if j["id"] == STEP)
    require(job["pose"] == "f2_passing_L" and job["anchor"] == STANDING
            and (job["yaw"], job["elevation"]) == (32, 25), "Wrong step or camera")
    spec, rig, cutouts = hip.sources(temp)
    with zipfile.ZipFile(archive) as saved:
        info = json.loads(saved.read("inputs.json"))
        require(info["character"] == "ivo" and info["plan"] == digest(plan) and info["policy"] == "combined",
                "Mismatched walk")
        step = temp / (STEP + ".png")
        atomic(step, saved.read(step.name))
    reference = cutouts[STANDING]
    original = info["originals"]
    require(png(reference) == original[STANDING] and png(step) == original[STEP] != original[STANDING],
            "Changed standing or walking sprite")
    return spec, rig, reference, step


def classify(reference, step):
    result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                             "-File", Path(__file__).with_suffix(".ps1"), reference, step],
                            capture_output=True, text=True, timeout=30)
    require(result.returncode == 0, result.stderr[-1000:])
    rows = result.stdout.splitlines()
    require(len(rows) == 2 * HEIGHT and all(len(r) == WIDTH and set(r) <= set(".SLB") for r in rows),
            "Incomplete waist scan")
    return rows[:HEIGHT], rows[HEIGHT:]


def seam(rows):
    # Last supported shirt pixel above a strip of leather or buckle metal.
    # A low-hanging bag or a hand cannot define the bottom of the belt.
    runs = []
    for i in range(WIDTH):
        col = "".join(row[i] for row in rows)
        for j in range(HEIGHT - 13, 7, -1):
            if col[j - 1] != "S" or col[j] == "S" or col[j - 8:j].count("S") < 6:
                continue
            # Skip the dark contact shadow directly under the shirt hem.
            if sum(c in "LB" for c in col[j + 3:j + 13]) < 6:
                continue
            x, y = LEFT + i, TOP + j
            if not runs or x - runs[-1][-1][0] > 5 or abs(y - runs[-1][-1][1]) > 7:
                runs.append([])
            runs[-1].append([x, y])
            break
    valid = [run for run in runs if len(run) >= 32 and run[0][0] < 276 and run[-1][0] > 236]
    require(len(valid) == 1, "Missing or ambiguous belt seam")
    run = valid[0]
    width = run[-1][0] - run[0][0] + 1
    require(36 <= width <= 100 and len(run) >= .7 * width, "Unreliable belt span")
    return {"left": run[0][0], "width": width, "points": run}


def height_at(belt, x):
    values = [y for column, y in belt["points"] if abs(column - x) <= 4]
    require(len(values) >= 4, "Missing belt near mount")
    return median(values)


def transfer(standing, walking, socket):
    x, y = socket
    inset = x - standing["left"]
    drop = y - height_at(standing, x)
    require(0 <= inset < standing["width"] / 3 and 0 < drop <= 18, "Invalid standing registration")
    scale = walking["width"] / standing["width"]
    require(.75 <= scale <= 1.3, "Belt span changed too much")
    u = round(walking["left"] + inset * scale)
    v = round(height_at(walking, u) + drop * scale)
    return [u, v]


def predict(rig, reference, step):
    first, second = classify(reference, step)
    source, target = seam(first), seam(second)
    socket = rig["views"][STANDING]["socket"]
    return {"state": "EXPERIMENT_ONLY", "character": "ivo", "slot": "right_hip",
            "inputs": {STANDING: png(reference), STEP: png(step), "registration": digest(rig)},
            "standing": source, "walking": target, "fixed": socket,
            "predicted": transfer(source, target, socket), "tolerance_px": RADIUS}


def save(prediction):
    folder = CACHE / "stride" / digest(prediction)
    return record(folder, "prediction.json", prediction, False)


if __name__ == "__main__":
    CACHE.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as work:
        _, rig, reference, step = inputs(Path(work))
        print(save(predict(rig, reference, step)))
