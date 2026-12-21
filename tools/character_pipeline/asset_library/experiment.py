"""Paired model probes on detached assets. Never condition on unapproved villagers."""

import subprocess

from asset_library.studio import HERE, PROBES
from build import compile_all, digest, encoded
from definition import read_json, require
from guides import CACHE, atomic, png
from retake_worker import RetakeWorker
from workstation import Workstation, workflow

ARMS = ("control", "reference")
DENOISE = .61
# Fix acceptance bands before looking at the pair. Review remains manual.
IOU_MIN = .78
HUE_MAX = 15
MIN_PIXELS = 500


def settings():
    recipes = [bundle["art_plan"]["render"] for bundle in compile_all()]
    require(all(r == recipes[0] for r in recipes), "Assets require a common studio recipe")
    return recipes[0]


def jobs(spec):
    for i, (position, (yaw, pitch)) in enumerate(PROBES.items()):
        prompt = (f"pgray_clay, miniature stop motion prop study, {spec['prompt']}, one object only, "
                  f"turned {abs(yaw)} degrees to the {'left' if yaw < 0 else 'right'}, "
                  f"seen from {pitch} degrees above, match the pose guide, centered, soft studio lighting, "
                  "floating against a plain light gray backdrop, product photo, no person, no text")
        # Seed shared across the two arms, independent of any asset revision.
        yield position, {"id": spec["id"] + "_" + position, "prompt": prompt,
                         "seed": int(digest([spec["id"], i])[:11], 16), "denoise": DENOISE}


def manifest(spec, studio, recipe):
    result = {}
    for position, job in jobs(spec):
        guide = "pg_" + studio[position] + ".png"
        for arm in ARMS:
            anchor = ("pg_" + studio["front"] + ".png") if arm == "reference" else None
            result[position + "_" + arm] = digest(workflow(recipe, job, guide, anchor))
    return result


def paired(spec, folder, budget, scheduler=None, wait=0):
    recipe = settings()
    records = manifest(spec, read_json(folder / "images.json")["files"], recipe)
    files = {}
    for position, job in jobs(spec):
        for arm in ARMS:
            key = position + "_" + arm
            ws = Workstation(0, offline=True)
            if budget is not None:
                ws = RetakeWorker(budget[0])
                if scheduler and budget[0] and not (CACHE / "renders" / records[key] / "queue.json").exists():
                    ws, _ = scheduler(wait)
                elif (CACHE / "renders" / records[key] / "queue.json").exists():
                    ws = Workstation(0)
            anchor = folder / "front.png" if arm == "reference" else None
            path = ws.render(CACHE, recipe, job, folder / (position + ".png"), anchor)
            require(path.parent.name == records[key], "Conditioning graph changed")
            if budget is not None:
                budget[0] -= ws.submitted
            print(f"{spec['id']} {key} | {ws.submitted} new | {png(path)[:12]}", flush=True)
            files[key] = path
    return files


def metrics(temp, measurements):
    src = temp / "measure.json"
    atomic(src, encoded(measurements))
    response = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               HERE / "measure.ps1", src], capture_output=True, timeout=60)
    require(response.returncode == 0, response.stderr.decode(errors="replace")[-1300:])
    path = temp / "observed.json"
    atomic(path, response.stdout)
    results = read_json(path)
    require(set(results) == {m["key"] for m in measurements}, "Missing measurements")
    return results


def score(spec, files, temp):
    cases = [{"key": key, "path": str(path), "guide": str(files[key.split("_")[0]]),
              "color": int(spec["palette"]["base"][1:], 16)}
             for key, path in files.items() if key.endswith(("_control", "_reference"))]
    observed = metrics(temp, cases)
    pairs = {}
    for position in PROBES:
        result = {}
        for arm in ARMS:
            obs = observed[position + "_" + arm]
            union = obs["target"] + obs["paint"] - obs["intersection"]
            require(obs["target"] >= MIN_PIXELS, "Empty pose guide")
            iou = round(obs["intersection"] / union, 4)
            hue = obs["hue_error"]
            result[arm] = {**obs, "iou": iou,
                           "in_band": obs["paint"] >= MIN_PIXELS and iou >= IOU_MIN and hue <= HUE_MAX}
        result["iou_delta"] = round(result["reference"]["iou"] - result["control"]["iou"], 4)
        result["hue_error_delta"] = round(result["reference"]["hue_error"] - result["control"]["hue_error"], 1)
        pairs[position] = result
    return pairs
