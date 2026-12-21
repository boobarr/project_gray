"""Per-garment and accessory depth channels on the existing fitted poses."""

from collections import Counter
from pathlib import Path
import subprocess
import tempfile

from build import digest, encoded
from definition import DIRECTIONS, PHASES, ROOT, read_json, require
from guides import CACHE, png, sha
from turnaround import VIEWS
from visibility.worker import HERE, geometry_table, shader_source

BASE = {"body": "e4ae8c", "left_hand": "ffd678", "right_hand": "83d3ff",
        "top": "8761c5", "pants": "4477aa", "skirt": "4477aa", "boots": "49546c",
        "hair": "129c8c", "belt": "9b5b37"}
# Keep held-object colors consistent with the original five-layer pass.
SLOT_COLORS = {"left_hand": "ee7730", "right_hand": "17b096", "right_temple": "ed395e",
               "forehead": "faf3d0", "left_chest": "ffa1ba", "shirt": "ffcd39",
               "neck": "ef4d4d", "waist": "fff2ba", "right_hip": "e88433",
               "elbows": "ff9095", "belt_front": "ffcf37", "chest": "f0f6ff"}
EXTRAS = ("ff8391", "cced67", "cf8efc", "42e1ce", "ffa13c", "fffdf8")


def layout(plan):
    spec = plan["fittings"]
    names = ["body", "left_hand", "right_hand", "top", plan["rig"]["garment_shell"], "boots"]
    if spec["hair"] != "plain":
        names.append("hair")
    if "belt_front" in spec["items"].values():
        names.append("belt")
    palette = {k: BASE[k] for k in names}
    for item, slot in sorted(spec["items"].items()):
        color = SLOT_COLORS.get(slot)
        if not color or color in palette.values():
            color = next(c for c in EXTRAS if c not in palette.values())
        palette[item] = color
    require(len(palette) <= 17 and len(set(palette.values())) == len(palette), "Invalid wardrobe palette")
    return palette


def validate(geometry, plan):
    labels = layout(plan)
    marks = {"head", "left_boot", "right_boot", "left_hand", "right_hand", *plan["fittings"]["items"]}
    require(set(geometry) == {j["id"] for j in plan["jobs"]}, "Incomplete wardrobe pose list")
    inventory = None
    for key, pose in geometry.items():
        require(pose["marks"].keys() == marks, f"Incomplete wardrobe landmarks in {key}")
        shapes = pose["shapes"]
        counts = Counter((s["part"], s["kind"]) for s in shapes)
        require({s["part"] for s in shapes} == labels.keys(), f"Layer inventory mismatch in {key}")
        require(inventory is None or inventory == counts, f"Parts changed in {key}")
        inventory = counts
        for mark, xy in pose["marks"].items():
            layer = {"head": "body", "left_boot": "boots", "right_boot": "boots"}.get(mark, mark)
            require(len(xy) == 2 and any(s["part"] == layer and all(abs(a-b) <= .501 for a, b in zip(xy, s["center"][:2]))
                        for s in shapes), f"Misregistered {mark} in {key}")


def shared_surfaces(geometry):
    # Two legal selections can use exactly the same proxy, e.g. a scarf
    # and collar. Equal depth has no meaningful winner on that surface.
    conflicts = set()
    for pose in geometry.values():
        groups = {}
        for shape in pose["shapes"]:
            key = (shape["kind"], shape["half_height"], shape["slope"],
                   *(tuple(shape[p]) for p in ("center", "u", "v", "d")))
            groups.setdefault(key, set()).add(shape["part"])
        conflicts.update(tuple(sorted(group)) for group in groups.values() if len(group) > 1)
    return [list(group) for group in sorted(conflicts)]


def images(palette):
    # Last channel after the parts is the nearest depth. Pad the RGB triplet.
    return ("ownership", "cutaway", *(f"depth_{i}" for i in range(len(palette)//3 + 1)))


def channel(index):
    return {"plane": f"depth_{index//3}.png", "channel": "RGB"[index%3]}


def channels(palette):
    return {name: {**channel(i), "color": "#" + color} for i, (name, color) in enumerate(palette.items())}


def reference_views(name, plan, report):
    # Only use the current fitted book, never whichever directory is newest.
    matches = []
    for book in (CACHE / "bibles" / name).glob("*/bible.json"):
        record = read_json(book)
        if (record.get("state") != "AWAITING_ART_REVIEW" or record.get("plan") != digest(plan)
                or record.get("guides") != report["guides"]
                or record.get("pipeline", {}).get("bible.py") != sha(ROOT / "bible.py")):
            continue
        views = {key: book.parent / (key + ".png") for key in VIEWS}
        require(all(png(p) == record["frames"][k] for k, p in views.items()), "Changed reference sprite")
        matches.append(views)
    require(len(matches) <= 1, "Multiple matching reference books")
    return matches[0] if matches else {}


def review(directory, name, plan, report):
    views = reference_views(name, plan, report)
    keys = [*VIEWS, *(f"walk_{side}_{phase}" for side in DIRECTIONS for phase in PHASES)]
    pairs = [[str(views.get(k, directory / k / "cutaway.png")), str(directory / k / "ownership.png")]
             for k in VIEWS]
    rows = []
    shared = {label for group in report.get("shared_surfaces", []) for label in group}
    for label, color in layout(plan).items():
        cells = [report["frames"][k][label] for k in keys]
        text = label.replace("_", " ").capitalize().replace("Heart shaped", "Heart-shaped")
        rows.append({"label": text, "color": "#" + color, "cells": cells, "shared": label in shared})
    spec = {"name": name.title(), "pairs": pairs, "has_art": bool(views), "rows": rows,
            "output": str(directory / "wardrobe.png")}
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        path = Path(tmp) / "sheet.json"
        path.write_bytes(encoded(spec))
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        HERE / "wardrobe_sheet.ps1", path], check=True, timeout=30)


def graph(shapes, palette):
    # Four RGB outputs per shader. Evaluate all layers in each group so
    # crossing an RGB or shader boundary never changes which surface wins.
    template = shader_source("wardrobe.glsl")
    template = template.replace("/* GEOMETRY */", geometry_table(shapes, list(palette)))
    colors = ["vec3(" + ",".join(f"{n}." for n in bytes.fromhex(v)) + ")" for v in palette.values()]
    template = template.replace("/* PALETTE */", ",\n    ".join(colors))
    template = template.replace("/* FIRST_ITEM */", str(sum(k in BASE for k in palette)))
    channels = [f"packDepth(z[{i}])" for i in range(len(palette))] + ["packDepth(z[owner])"]
    channels.extend(["0."] * (-len(channels) % 3))
    writes = ["visible", "diagram"]
    writes.extend("vec3(" + ",".join(channels[i:i+3]) + ")" for i in range(0, len(channels), 3))
    nodes = {"1": {"class_type": "EmptyImage",
                   "inputs": {"width": 512, "height": 512, "batch_size": 1, "color": 0}}}
    for offset in range(0, len(writes), 4):
        code, assignments = [], []
        shader_id = str(20 + offset)
        for i, expression in enumerate(writes[offset:offset+4]):
            code.append(f"layout(location={i}) out vec4 fragColor{i};")
            assignments.append(f"fragColor{i} = rgb({expression});")
            nodes[str(3 + offset + i)] = {"class_type": "PreviewImage", "inputs": {"images": [shader_id, i]}}
        shader = template.replace("/* OUTPUTS */", "\n".join(code)).replace("/* WRITE */", "\n    ".join(assignments))
        nodes[shader_id] = {"class_type": "GLSLShader", "inputs": {"fragment_shader": shader,
                           "size_mode": "from_input", "images.image0": ["1", 0]}}
    return nodes
