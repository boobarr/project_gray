"""Execute one pose at a time on the project's Windows graphics workstation."""

import os
from pathlib import Path
import time
import urllib.parse
import uuid

from build import digest, encoded
from definition import read_json, require
from guides import atomic, png
from workstation import Workstation

HERE = Path(__file__).resolve().parent
IMAGES = ("ownership", "body_depth", "prop_depth", "cutaway")
LAYERS = ("body", "left_hand", "right_hand", "left_prop", "right_prop")
PRIMITIVES = ("SphereMesh", "CapsuleMesh", "CylinderMesh")


def shader_source(name):
    source = (HERE / name).read_text(encoding="utf-8")
    common = (HERE / "intersections.glsl").read_text(encoding="utf-8").rstrip()
    return source.replace("/* INTERSECTIONS */", common)


def geometry_table(shapes, layers):
    rows = []
    for item in shapes:
        for name, extra in (("center", layers.index(item["part"])), ("u", PRIMITIVES.index(item["kind"])),
                            ("v", item["half_height"]), ("d", item["slope"])):
            row = [float(x) for x in [*item[name], extra]]
            require(len(row) == 4 and all(abs(x) < 10000 for x in row), "Invalid projection")
            rows.append("vec4(" + ",".join(map(str, row)) + ")")
    return ",\n    ".join(rows)


def graph_for(shapes):
    shader = shader_source("layers.glsl").replace("/* GEOMETRY */", geometry_table(shapes, LAYERS))
    graph = {
        "1": {"class_type": "EmptyImage", "inputs": {"width": 512, "height": 512, "batch_size": 1, "color": 0}},
        "2": {"class_type": "GLSLShader", "inputs": {"fragment_shader": shader, "size_mode": "from_input",
                                                     "images.image0": ["1", 0]}},
    }
    for i in range(len(IMAGES)):
        graph[str(3+i)] = {"class_type": "PreviewImage", "inputs": {"images": ["2", i]}}
    return graph


def check_endpoint(url, backup):
    parsed = urllib.parse.urlsplit(url)
    hosts = ("localhost", "127.0.0.1", "::1") if backup else ("192.168.88.4",)
    require(parsed.hostname in hosts and parsed.scheme in ("http", "https") and not parsed.username
            and not parsed.password and not parsed.query and not parsed.fragment,
            "Expected The Beast at 192.168.88.4 or an explicitly configured loopback backup")


def status(ws, backup):
    check_endpoint(ws.base, backup)
    stats = ws.request("/system_stats")
    device = stats["devices"][0]
    require(stats["system"]["os"] in ("win32", "nt") and device["type"] == "cuda"
            and (backup or "RTX 5080" in device["name"]), "Unexpected workstation OS or GPU")
    info = {"host": "laptop" if backup else "beast", "os": stats["system"]["os"],
            "device": device["name"], "comfyui": stats["system"]["comfyui_version"]}
    busy = ws.request("/prompt")["exec_info"]["queue_remaining"] > 0 or device["vram_free"] < 128 * 1024**2
    return info, busy


class Busy(ValueError):
    """No available queue. No submission was attempted."""


def select_worker():
    primary = Workstation(1)
    info, busy = status(primary, False)
    if not busy:
        return primary, info
    url = os.environ.get("PGRAY_BACKUP_URL")
    if not url:
        raise Busy("The Beast is busy. No laptop backup configured. Rerun to resume.")
    backup = Workstation(1)
    backup.base = url.rstrip("/")
    info, busy = status(backup, True)
    if busy:
        raise Busy("Both graphics workers are busy. Rerun to resume.")
    return backup, info


def available_worker(wait):
    end = time.monotonic() + wait
    while True:
        try:
            return select_worker()
        except Busy:
            remaining = end - time.monotonic()
            if remaining <= 0:
                raise
            print("Graphics queue busy. Waiting for a free slot.", flush=True)
            time.sleep(min(15, remaining))


def execute(directory, shapes, budget):
    return run_graph(directory, graph_for(shapes), budget)


def run_graph(directory, graph, budget, images=IMAGES, wait=0, *, scheduler=None):
    path = directory / "queue.json"
    receipt = directory / "images.json"
    if receipt.exists():
        return verify_images(directory, graph, images)
    directory.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        require(budget[0] > 0, "Visibility submission limit reached. Rerun to resume.")
        ws, info = (scheduler or available_worker)(wait)
        print(f"Rendering {directory.name} on {info['host']} / {info['device']}", flush=True)
        ticket = {"graph": digest(graph), "client_id": uuid.uuid4().hex, "worker": info}
        # submit creates an exclusive ticket before sending. Never re-submit
        # an uncertain request or route it to the second machine.
        ticket["prompt_id"] = ws.submit(path, graph, ticket)
        budget[0] -= 1
        atomic(path, encoded(ticket))
    ticket = read_json(path)
    require(ticket["graph"] == digest(graph) and ticket.get("prompt_id"), f"Inspect queue ticket {path}")
    hashes = fetch(directory, ticket, images)
    atomic(receipt, encoded({"graph": ticket["graph"], "worker": ticket["worker"], "files": hashes}))
    return verify_images(directory, graph, images)


def fetch(directory, ticket, images):
    backup = ticket["worker"]["host"] == "laptop"
    ws = Workstation(0)
    if backup:
        ws.base = os.environ.get("PGRAY_BACKUP_URL", "").rstrip("/")
    require(status(ws, backup)[0] == ticket["worker"], "Worker changed while fetching job")
    job_id = str(uuid.UUID(ticket["prompt_id"]))
    for _ in range(90):
        entry = ws.request("/history/" + job_id).get(job_id)
        if entry:
            break
        time.sleep(.5)
    else:
        raise TimeoutError(f"Render still pending on {ticket['worker']['host']}. Resume later.")
    if entry["status"]["status_str"] != "success":
        errors = [d.get("exception_message", "")[:1000] for k, d in entry["status"]["messages"]
                  if k == "execution_error"]
        raise ValueError(f"Remote graphics job failed: {errors}")
    hashes = {}
    for i, name in enumerate(images):
        image, = entry["outputs"][str(i+3)]["images"]
        query = urllib.parse.urlencode({k: image[k] for k in ("filename", "subfolder", "type")})
        dest = directory / (name + ".png")
        data = ws.request("/view?" + query)
        if dest.exists():
            require(dest.read_bytes() == data, "Interrupted output changed")
        else:
            atomic(dest, data)
        hashes[name] = png(dest)
    return hashes


def verify_images(directory, graph, images=IMAGES):
    record = read_json(directory / "images.json")
    require(len(set(record["files"].values())) == len(images), "Duplicate graphics outputs")
    require(record["graph"] == digest(graph) and record["files"] == {
        name: png(directory / (name + ".png")) for name in images}, f"Changed layer output {directory}")
    return record
