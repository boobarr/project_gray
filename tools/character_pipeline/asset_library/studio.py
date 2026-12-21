"""Render a view-independent clay model with the same camera for each trial arm."""

import re

from definition import ROOT, fields, read_json, require
from build import digest
from guides import CACHE
from visibility.worker import run_graph, verify_images

HERE = ROOT / "asset_library"
CATALOG = HERE / "catalog.json"
ANGLES = {"front": (0, 0), "right": (90, 0), "back": (180, 0), "left": (-90, 0),
          "top": (0, 90), "bottom": (0, -90)}
PROBES = {"near": (36, 11), "far": (-55, 26)}
IMAGES = ("hero", *ANGLES, *PROBES)


def catalog():
    records = read_json(CATALOG)
    result = {}
    for spec in records:
        fields(spec, "id revision model title family palette material features mount allow reject prompt span hero fit",
               "asset")
        name = spec["id"]
        require(re.fullmatch("[a-z][a-z0-9_]+", name) and name not in result, "Duplicate or invalid asset ID")
        require(type(spec["revision"]) is int and spec["revision"] > 0, "Missing asset revision")
        require(spec["model"] in ("dress", "pouch", "rose"), "Unknown form")
        require(set(spec["palette"]) == {"base", "accent", "trim"}
                and all(re.fullmatch("#[0-9A-F]{6}", c) for c in spec["palette"].values()), "Bad palette")
        for key, length in (("features", 3), ("allow", 2), ("reject", 2)):
            require(isinstance(spec[key], list) and len(spec[key]) == length
                    and all(isinstance(v, str) and v.strip() for v in spec[key]), "Incomplete art notes")
        require(all(isinstance(spec[k], str) and spec[k].strip()
                    for k in ("title", "family", "material", "prompt")), "Missing description")
        require(len(spec["hero"]) == 2 and all(type(a) is int and abs(a) <= 180 for a in spec["hero"])
                and 1.9 <= spec["span"] <= 3, "Invalid camera")
        mount = spec["mount"]
        fields(mount, "slot count relative_to scale layer", "mount")
        fields(spec["fit"], "character book trait detail views", "fitting")
        low, high = mount["scale"]
        expected = {"rose": ("right_temple", "hair width"), "pouch": ("right_hip", "belt width"),
                    "dress": ("dress", "body height")}
        require((mount["slot"], mount["relative_to"]) == expected[spec["model"]]
                and type(mount["count"]) is int and mount["count"] == 1 and 0 < low < high <= 1,
                "Invalid attachment")
        views = spec["fit"]["views"]
        require(len(views) == len({v[0] for v in views}) == 3, "Expected three distinct fitting crops")
        for key, x, y, w in spec["fit"]["views"]:
            require(key in ("a_front", "a_back", "a_left", "a_right", "iso_front", "iso_rear")
                    and all(type(i) is int for i in (x, y, w))
                    and 0 <= min(x, y) and max(x, y) + w <= 512 and w >= 96, "Invalid fitting crop")
        result[name] = spec
    return result


def graph(spec):
    src = (HERE / "studio.glsl").read_text(encoding="utf-8")
    form = (HERE / (spec["model"] + ".glsl")).read_text(encoding="utf-8")
    src = src.replace("/* MODEL */", form)
    for key, color in spec["palette"].items():
        rgb = ",".join(str(float(c)) for c in bytes.fromhex(color[1:]))
        src = src.replace("/* " + key.upper() + " */", "vec3(" + rgb + ")/255.")
    nodes = {"1": {"class_type": "EmptyImage",
                   "inputs": {"width": 512, "height": 512, "batch_size": 1, "color": 0}}}
    for index, (key, angles) in enumerate({"hero": spec["hero"], **ANGLES, **PROBES}.items()):
        code = src.replace("/* GUIDE */", "true" if key in PROBES else "false")
        for token, value in zip(("YAW", "PITCH", "EXTENT"), [*angles, spec["span"]], strict=True):
            code = code.replace("/* " + token + " */", str(float(value)))
        shader = str(30 + index)
        nodes[shader] = {"class_type": "GLSLShader", "inputs": {"fragment_shader": code,
                         "size_mode": "from_input", "images.image0": ["1", 0]}}
        nodes[str(3 + index)] = {"class_type": "PreviewImage", "inputs": {"images": [shader, 0]}}
    return nodes


def render(spec, budget=None, wait=0, scheduler=None):
    request = graph(spec)
    directory = CACHE / "components" / spec["id"] / digest(request)
    if budget is None:
        verify_images(directory, request, IMAGES)
    else:
        run_graph(directory, request, budget, IMAGES, wait, scheduler=scheduler)
    return directory
