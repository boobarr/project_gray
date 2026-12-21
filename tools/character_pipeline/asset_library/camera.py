"""Compare a single fixed front image with the same form at the camera angle."""

from asset_library import experiment, studio
from asset_library.serial import serial
from asset_study import trial
from build import compile_all, digest
from definition import require
from guides import CACHE, png
from turnaround import make_plan
from visibility.worker import run_graph, verify_images
from workstation import workflow

ASSETS = ("coin_pouch_001", "dress_flare_001")
VIEWS = ("walk_front", "walk_rear", "a_back", *studio.PROBES)
ARMS = ("front", "matched")
# One studio request and one eight-image model request per item.
LIMIT = len(ASSETS) * 2


def camera_angles(spec):
    name = spec["fit"]["character"]
    plan = make_plan({b["profile"]["id"]: b for b in compile_all()}[name])
    angles = {}
    for key in VIEWS:
        if key in studio.PROBES:
            angles[key] = studio.PROBES[key]
            continue
        selected = [job for job in plan["jobs"] if job["id"] == key or job["id"].startswith(key + "_")]
        require(len(selected) == (1 if key == "a_back" else 4), f"Missing poses for {key}")
        coords = {(j["yaw"], j["elevation"]) for j in selected}
        require(len(coords) == 1, f"Ambiguous view for {key}")
        yaw, pitch = coords.pop()
        # Godot rotates the subject by +yaw around Y. In object space the
        # fixed camera sits at -yaw. Use +180 for the symmetric back view.
        angles[key] = (180 if yaw == 180 else -yaw, pitch)
    return angles


def studio_graph(spec, angles):
    # Use the exact form, lens, lighting and pigments from assets-01. Only
    # the pigment override distinguishes each pose guide from its reference.
    nodes = {"1": studio.graph(spec)["1"]}
    names = []
    for view, angle in angles.items():
        template = studio.graph(dict(spec, hero=angle))["30"]
        color = template["inputs"]["fragment_shader"]
        switch = "if(false)pigment=vec3(.61);"
        require(color.count(switch) == 1, "Studio neutral pigment switch changed")
        gray = color.replace(switch, switch.replace("false", "true"))
        for kind, shader in (("camera", color), ("guide", gray)):
            if kind == "guide" and view in studio.PROBES:
                # Those pairs must reuse the original exact PNG, including
                # the metadata used by the workstation's upload cache.
                idx = studio.IMAGES.index(view)
                original = studio.graph(spec)[str(30 + idx)]["inputs"]["fragment_shader"]
                require(original == shader, "Different historical guide geometry")
                continue
            i = len(names)
            name = str(30 + i)
            nodes[name] = {**template, "inputs": {**template["inputs"], "fragment_shader": shader}}
            nodes[str(3 + i)] = {"class_type": "PreviewImage", "inputs": {"images": [name, 0]}}
            names.append(view + "_" + kind)
    return nodes, names


def setup(spec, temp):
    saved, _ = trial(spec, temp)
    files = {"front": saved["front"]}
    for view in studio.PROBES:
        files[view + "_guide"] = saved[view]
        files[view + "_front"] = saved[view + "_reference"]
    return files


def poses(spec, angles, files, budget, wait):
    graph, names = studio_graph(spec, angles)
    folder = CACHE / "camera_studio" / digest(graph)
    if budget is None:
        receipt = verify_images(folder, graph, names)
    else:
        receipt = run_graph(folder, graph, budget, names, wait, scheduler=serial)
    require(receipt["worker"]["host"] == "beast", "Unexpected studio worker")
    files.update({k: folder / (k + ".png") for k in names})
    print(spec["id"], folder, flush=True)
    return receipt["worker"]


def jobs(spec, angles):
    result = dict(experiment.jobs(spec))
    # Avoid telling the model about hardware on the opposite side. The
    # description for a given view remains identical across both arms.
    for view, (yaw, pitch) in angles.items():
        if view in result:
            continue
        facing = {"walk_front": "front three-quarter", "walk_rear": "rear three-quarter",
                  "a_back": "direct back"}[view]
        if spec["model"] == "pouch":
            detail = ("one plump chestnut leather coin pouch with rounded corners, sculpted from soft clay, "
                      + ("a curved stitched front flap" if view == "walk_front" else
                         "a plain leather back with one broad vertical belt loop centered on the back"))
        else:
            detail = ("one cobalt blue short sleeve knee length dress displayed alone, made of matte clay, "
                      "open round neckline, narrow cuffs, flared skirt with a turned hem, no accessories"
                      + ("" if view == "walk_front" else ", one thin center back seam"))
        prompt = (f"pgray_clay, miniature stop motion prop study, {facing} view from {pitch} degrees above, "
                  f"{detail}, one object only, match the pose guide, centered, soft studio lighting, "
                  "floating against a plain light gray backdrop, product photo, no person, no text")
        result[view] = {"id": spec["id"] + "_" + view, "prompt": prompt,
                        "seed": int(digest([spec["id"], view])[:11], 16), "denoise": experiment.DENOISE}
    return result


def requests(spec, angles, files):
    recipe = experiment.settings()
    tasks = jobs(spec, angles)
    for view in VIEWS:
        guide = files[view + "_guide"]
        for arm in ARMS:
            anchor = files["front" if arm == "front" else view + "_camera"]
            job = tasks[view]
            graph = workflow(recipe, job, "pg_" + png(guide) + ".png", "pg_" + png(anchor) + ".png")
            yield view + "_" + arm, graph, (guide, anchor)


def batch(spec, angles, files):
    # One serial queue entry per item. Only the model loaders are shared.
    # Give each branch independent sampler, noise, conditioning and decoder
    # nodes. Keep the original output name and bind each index to its arm.
    result, names, uploads = {}, [], {}
    for key, graph, sources in requests(spec, angles, files):
        if key in {k + "_front" for k in studio.PROBES}:
            continue
        for image in sources:
            uploads["pg_" + png(image) + ".png"] = image
        i = len(names)
        names.append(key)
        mapping = {node: f"v{i}_{node}" for node in graph}
        for node in ("1", "2", "3", "4"):
            mapping[node] = "common_" + node
        mapping["14"] = str(i + 3)
        for node, op in graph.items():
            inputs = {k: [mapping[v[0]], v[1]] if isinstance(v, list) else v
                      for k, v in op["inputs"].items()}
            renamed = {**op, "inputs": inputs}
            dest = mapping[node]
            require(result.setdefault(dest, renamed) == renamed, "Inconsistent shared model")
    return result, names, uploads


def render_pairs(spec, angles, files, budget, wait):
    graph, names, uploads = batch(spec, angles, files)
    folder = CACHE / "camera_pairs" / digest(graph)

    def schedule(seconds):
        worker, info = serial(seconds)
        for name, path in uploads.items():
            worker.upload(path, name)
        return worker, info

    if budget is None:
        receipt = verify_images(folder, graph, names)
    else:
        receipt = run_graph(folder, graph, budget, names, wait, scheduler=schedule)
    files.update({k: folder / (k + ".png") for k in names})
    print(spec["id"], folder, flush=True)
    return receipt["worker"]
