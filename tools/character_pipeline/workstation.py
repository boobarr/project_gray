"""One resumable FLUX pose transfer per request. Uses the project's ComfyUI workstation."""

import http.client
import json
import os
import time
import urllib.parse
import urllib.error
import urllib.request
import uuid

from build import digest, encoded
from definition import read_json, require
from guides import atomic, png


def references(value):
    if isinstance(value, (tuple, list)):
        require(1 <= len(value) <= 4 and len(set(value)) == len(value), "Expected 1-4 distinct references")
        return tuple(value)
    return (value,) if value else ()


def workflow(settings, job, pose, anchor):
    # Same ComfyUI nodes as the golden bench. Only the pose and optional identity
    # image are uploaded. The server never receives the character's private profile.
    graph = {}

    def node(key, op, **inputs):
        graph[key] = {"class_type": op, "inputs": inputs}
        return [key, 0]

    model = node("1", "UNETLoader", unet_name=settings["unet"], weight_dtype="default")
    model = node("2", "LoraLoaderModelOnly", model=model, lora_name=settings["lora"],
                 strength_model=settings["lora_strength"])
    clip = node("3", "CLIPLoader", clip_name=settings["clip"], type="flux2")
    vae = node("4", "VAELoader", vae_name=settings["vae"])
    pos = node("5", "CLIPTextEncode", clip=clip, text=job["prompt"])
    neg = node("6", "ConditioningZeroOut", conditioning=pos)
    sigmas = node("8", "Flux2Scheduler", steps=settings["steps"], width=settings["width"], height=settings["height"])
    sampler = node("9", "KSamplerSelect", sampler_name=settings["sampler"])
    noise = node("10", "RandomNoise", noise_seed=job["seed"])
    image = node("70", "LoadImage", image=pose)
    latent = node("71", "VAEEncode", pixels=image, vae=vae)
    if job["denoise"] < 1:
        node("81", "SplitSigmasDenoise", sigmas=sigmas, denoise=job["denoise"])
        sigmas = ["81", 1]
    for index, name in enumerate(references(anchor)):
        start = 20 + 4 * index
        ref = node(str(start), "LoadImage", image=name)
        identity = node(str(start + 1), "VAEEncode", pixels=ref, vae=vae)
        pos = node(str(start + 2), "ReferenceLatent", conditioning=pos, latent=identity)
        neg = node(str(start + 3), "ReferenceLatent", conditioning=neg, latent=identity)
    guide = node("11", "CFGGuider", model=model, positive=pos, negative=neg, cfg=settings["cfg"])
    sample = node("12", "SamplerCustomAdvanced", noise=noise, guider=guide, sampler=sampler,
                  sigmas=sigmas, latent_image=latent)
    decoded = node("13", "VAEDecode", samples=sample, vae=vae)
    node("14", "SaveImage", images=decoded, filename_prefix="pgray_bake_" + digest(graph)[:16])
    return graph


class Workstation:
    def __init__(self, limit, *, offline=False):
        self.offline = offline
        self.base = os.environ.get("PGRAY_BEAST_URL", "http://192.168.88.4:8188").rstrip("/")
        self.remaining = limit
        self.submitted = 0
        self.uploaded = set()
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(self, path, data=None, mime="application/json"):
        require(not self.offline, "Network access disabled while verifying")
        req = urllib.request.Request(self.base + path, data, headers={"Content-Type": mime})
        for attempt in range(4):
            try:
                with self.http.open(req, timeout=10) as response:
                    content = response.read()
                break
            except urllib.error.HTTPError:
                raise
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(1 + attempt)
        return content if path.startswith("/view?") else json.loads(content)

    def upload(self, path, name):
        if name in self.uploaded:
            return
        boundary = uuid.uuid4().hex
        part = (f'--{boundary}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\n'
                'Content-Type: image/png\r\n\r\n').encode()
        body = part + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        reply = self.request("/upload/image", body, f"multipart/form-data; boundary={boundary}")
        require(reply["name"] == name and not reply.get("subfolder"), "Unexpected upload filename")
        self.uploaded.add(name)

    def fetch(self, prompt_id):
        end = time.monotonic() + 240
        while time.monotonic() < end:
            time.sleep(0.45)
            entry = self.request("/history/" + prompt_id).get(prompt_id)
            if entry is None:
                continue
            require(entry["status"]["status_str"] != "error", f"ComfyUI failed prompt {prompt_id}")
            images = entry["outputs"]["14"]["images"]
            require(len(images) == 1, "Expected exactly one image")
            query = urllib.parse.urlencode({k: images[0][k] for k in ("filename", "subfolder", "type")})
            return self.request("/view?" + query)
        raise TimeoutError(f"Prompt {prompt_id} still missing from history. Resume to poll it again.")

    def connect(self):
        require(not self.offline, "Network access disabled while verifying")
        url = urllib.parse.urlsplit(self.base)
        cls = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
        for attempt in range(4):
            connection = cls(url.hostname, url.port, timeout=12)
            try:
                connection.connect()
                return connection
            except OSError:
                connection.close()
                if attempt == 3:
                    raise
                time.sleep(1 + attempt)

    def submit(self, state, graph, ticket):
        # Only a connection failure is safe to retry automatically. Create the
        # receipt exclusively before the first byte of the POST can be sent.
        connection = self.connect()
        try:
            with state.open("xb") as stream:
                stream.write(encoded(ticket))
            path = urllib.parse.urlsplit(self.base).path + "/prompt"
            body = encoded({"prompt": graph, "client_id": ticket["client_id"]})
            connection.request("POST", path, body, {"Content-Type": "application/json"})
            response = connection.getresponse()
            data = response.read()
            require(response.status == 200, f"ComfyUI rejected prompt: HTTP {response.status}")
            return json.loads(data)["prompt_id"]
        finally:
            connection.close()

    def render(self, cache, settings, job, pose, anchor):
        pose_name = "pg_" + png(pose) + ".png"
        anchors = references(anchor)
        names = tuple("pg_" + png(path) + ".png" for path in anchors)
        graph = workflow(settings, job, pose_name, names or None)
        key = digest(graph)
        folder = cache / "renders" / key
        request, state, raw = folder / "graph.json", folder / "queue.json", folder / "raw.png"
        if self.offline:
            require(request.is_file() and state.is_file() and raw.is_file(), f"Incomplete cache {folder}")
        if not request.exists():
            atomic(request, encoded(graph))
        require(read_json(request) == graph, f"Changed render graph at {folder}")
        if state.exists():
            ticket = read_json(state)
            require(ticket["graph"] == key, "Mismatched queue receipt")
            require(ticket.get("prompt_id"), f"Unknown submission status. Check queue receipt {state} before retrying")
        else:
            require(self.remaining > 0, f"Submission budget reached before {job['id']}. Rerun to resume.")
            self.upload(pose, pose_name)
            for path, name in zip(anchors, names, strict=True):
                self.upload(path, name)
            ticket = {"graph": key, "client_id": uuid.uuid4().hex, "server": self.base}
            ticket["prompt_id"] = self.submit(state, graph, ticket)
            atomic(state, encoded(ticket))
            self.remaining -= 1
            self.submitted += 1
        if "sha256" not in ticket:
            require(not self.offline, f"Incomplete queue receipt {state}")
            require(ticket["server"] == self.base, "Resume this prompt on the original workstation")
            data = self.fetch(ticket["prompt_id"])
            atomic(raw, data)
            ticket["sha256"] = png(raw)
            atomic(state, encoded(ticket))
        require(png(raw) == ticket["sha256"], f"Damaged cached render {raw}")
        return raw
