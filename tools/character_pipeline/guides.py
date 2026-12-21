"""Produce the 3D pose guides for a compiled art plan with the pinned Godot binary."""

import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile

from build import digest, encoded
from definition import ROOT, read_json, require

TOOLS = ROOT.parent
STUDIO = ROOT / "studio"
CACHE = TOOLS / "out" / "bakes"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
        stream.write(data)
    Path(stream.name).replace(path)


def png(path):
    data = path.read_bytes()
    require(data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + struct.pack(">II", 512, 512))
            and data.endswith(b"IEND\xaeB\x60\x82"), f"Not a complete 512x512 PNG: {path}")
    return hashlib.sha256(data).hexdigest()


def guide_request(plan):
    request = {
        "godot": (TOOLS / "GODOT_VERSION").read_text().strip(),
        "studio": {name: sha(STUDIO / name) for name in ("project.godot", "render.gd")},
        "camera": plan["camera"], "rig": plan["rig"], "poses": plan["poses"],
        "jobs": [{k: job[k] for k in ("id", "pose", "yaw", "elevation")} for job in plan["jobs"]],
    }
    if "fittings" in plan:
        request["studio"]["fittings.gd"] = sha(STUDIO / "fittings.gd")
        request["fittings"] = plan["fittings"]
    return request


def guide_receipt(request, paths, directory):
    record = {"request": digest(request), "files": {k: png(v) for k, v in paths.items()},
              "heights": sha(directory / "heights.json")}
    if "fittings" in request:
        path = directory / "landmarks.json"
        points = read_json(path)
        expected = {"head", "left_hand", "right_hand", "left_boot", "right_boot",
                    *request["fittings"]["items"]}
        require(points.keys() == paths.keys(), "Missing guide landmarks")
        for key, row in points.items():
            require(row.keys() == expected and all(len(p) == 2 and all(0 < v < 512 for v in p)
                                                   for p in row.values()), f"Invalid landmarks for {key}")
        record["landmarks"] = sha(path)
    return record


def render_guides(plan, cache=CACHE, *, verify=False):
    request = guide_request(plan)
    directory = cache / "guides" / digest(request)
    paths = {j["id"]: directory / (j["id"] + ".png") for j in request["jobs"]}
    receipt = directory / "guides.json"
    if not receipt.exists():
        require(not verify, "No completed guide set for this plan")
        version = request["godot"]
        engine = TOOLS / "godot" / f"Godot_v{version}_win64_console.exe"
        require(engine.is_file() and (engine.parent / "_sc_").is_file(),
                "Missing isolated engine or _sc_ marker. Run tools/setup_godot.ps1")
        directory.mkdir(parents=True, exist_ok=True)
        spec = directory / "request.json"
        atomic(spec, encoded(request))
        # Short stable path for Godot's deeply nested Windows shader cache.
        data = cache / "studio_data"
        data.mkdir(exist_ok=True)
        proc = subprocess.run(
            [engine, "--path", STUDIO, "--script", "res://render.gd", "--", spec, directory],
            env={**os.environ, "APPDATA": str(data)}, capture_output=True, timeout=90)
        log = proc.stdout + proc.stderr
        atomic(directory / "godot.log", log)
        require(proc.returncode == 0 and b"ERROR:" not in log
                and log.count(b"GUIDE_OK ") == len(paths), log.decode(errors="replace")[-2200:])
        files = {name: png(path) for name, path in paths.items()}
        require(len(set(files.values())) == len(paths), "Duplicate pose guides")
        atomic(receipt, encoded(guide_receipt(request, paths, directory)))
    saved = read_json(receipt)
    require(saved == guide_receipt(request, paths, directory)
            and read_json(directory / "request.json") == request,
            f"Guide set no longer matches its receipt: {directory}")
    print(f"Verified {len(paths)} guides: {directory}", flush=True)
    return paths
