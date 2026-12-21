"""Measure expected visibility of the fitted mannequin's props and wardrobe."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from build import compile_all, digest, encoded
from definition import read_json, require
from guides import CACHE, STUDIO, TOOLS, atomic, guide_request, render_guides, sha
from hand_props import held_items
from turnaround import make_plan
from visibility.compare import compare, matched_sources, review_sheet
from visibility import wardrobe
from visibility.worker import HERE, IMAGES, LAYERS, graph_for, run_graph, shader_source, verify_images


def binding(plan):
    result = {"body": "head", "left_hand": "left_hand", "right_hand": "right_hand"}
    for item, hand in held_items(plan).items():
        result[hand.replace("_hand", "_prop")] = item
    return result


def validate_geometry(geometry, plan):
    labels = binding(plan)
    require(set(geometry) == {job["id"] for job in plan["jobs"]}, "Incomplete pose list")
    for key, pose in geometry.items():
        for layer, name in labels.items():
            shapes = [s for s in pose["shapes"] if s["part"] == layer]
            x, y = pose["marks"][name]
            require(any(abs(s["center"][0]-x) <= .501 and abs(s["center"][1]-y) <= .501 for s in shapes),
                    f"Geometry differs from projected {name} in {key}")
        require({s["part"] for s in pose["shapes"]} == set(labels), f"Unexpected layer in {key}")


def export_geometry(request, wardrobe_mode):
    version = (TOOLS / "GODOT_VERSION").read_text().strip()
    engine = TOOLS / "godot" / f"Godot_v{version}_win64_console.exe"
    require(engine.is_file() and (engine.parent / "_sc_").is_file(), "Missing isolated geometry exporter")
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        data = Path(tmp) / "geometry.json"
        # The dummy display driver exports transforms only. No framebuffer is read.
        run = subprocess.run([engine, "--headless", "--path", STUDIO, "--log-file", Path(tmp) / "export.log",
                              "--script", "res://export_wardrobe.gd" if wardrobe_mode else "res://export_layers.gd",
                              "--", request, data], capture_output=True, timeout=15)
        log = run.stdout + run.stderr
        require(run.returncode == 0 and b"GEOMETRY_OK" in log and b"ERROR:" not in log,
                log.decode(errors="replace")[-1000:])
        return read_json(data)


def extract(plan, *, wardrobe_mode=False):
    guides = render_guides(plan, verify=True)
    directory = guides["a_front"].parent
    geometry = export_geometry(directory / "request.json", wardrobe_mode)
    if wardrobe_mode:
        wardrobe.validate(geometry, plan)
    else:
        validate_geometry(geometry, plan)
    require({k: p["marks"] for k, p in geometry.items()} == read_json(directory / "landmarks.json")
            and {k: p["height"] for k, p in geometry.items()} == read_json(directory / "heights.json"),
            "Export and fitted guide disagree")
    return geometry


def describe(counts, layers=LAYERS):
    result = {}
    for i, (layer, row) in enumerate(zip(layers, counts, strict=True)):
        require(len(row) == len(layers) and all(n >= 0 for n in row), "Invalid pixel counts")
        total = sum(row)
        if total == 0:
            continue
        fraction = row[i] / total
        result[layer] = {"projected": total, "visible": row[i], "fraction": round(fraction, 5),
                         "occluded_by": {layers[j]: n for j, n in enumerate(row) if i != j and n}}
    return result


def measure(directory, plan, geometry, palette=None):
    labels = binding(plan)
    layers = list(palette) if palette else LAYERS
    colors = [int(c, 16) for c in palette.values()] if palette else []
    requests = []
    for key, pose in geometry.items():
        points = []
        if palette:
            for shape in pose["shapes"]:
                x, y = shape["center"][:2]
                points.extend([layers.index(shape["part"]), round(x), round(y)])
        else:
            for i, layer in enumerate(layers):
                points.extend([i, *pose["marks"].get(labels.get(layer), [-1, -1])])
        requests.append({"key": key, "points": points, "colors": colors, "directory": str(directory / key)})
    CACHE.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        path = Path(tmp) / "request.json"
        path.write_bytes(encoded(requests))
        result = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                                 HERE / "measure.ps1", path], capture_output=True, timeout=30)
        require(result.returncode == 0, result.stderr.decode(errors="replace")[-1200:])
        output = Path(tmp) / "counts.json"
        output.write_bytes(result.stdout)
        counts = read_json(output)
    require(counts.keys() == geometry.keys(), "Missing layer measurements")
    return {key: describe(rows, layers) for key, rows in counts.items()}


def save(path, value, verify):
    if not path.exists():
        require(not verify, f"Missing {path}")
        atomic(path, encoded(value))
    require(path.read_bytes() == encoded(value), f"Changed record {path}")


def process(plan, geometry, folder, *, budget=None, palette=None, wait=0):
    if palette:
        wardrobe.validate(geometry, plan)
    else:
        validate_geometry(geometry, plan)
    verify = budget is None
    save(folder / "geometry.json", geometry, verify)
    images = wardrobe.images(palette) if palette else IMAGES
    records = {}
    for key, pose in geometry.items():
        shapes = pose["shapes"]
        graph = wardrobe.graph(shapes, palette) if palette else graph_for(shapes)
        records[key] = (verify_images(folder / key, graph, images) if verify
                        else run_graph(folder / key, graph, budget, images, wait))
    frames = measure(folder, plan, geometry, palette)
    require(len({v["files"]["ownership"] for v in records.values()}) == len(geometry),
            "Duplicate ownership maps")
    report = {"guides": digest(guide_request(plan)), "geometry": digest(geometry),
              "layers": wardrobe.channels(palette) if palette else binding(plan), "renders": records, "frames": frames}
    if palette:
        report["composite"] = wardrobe.channel(len(palette))
        report["fittings"] = plan["fittings"]
        shared = wardrobe.shared_surfaces(geometry)
        if shared:
            report["shared_surfaces"] = shared
    save(folder / "visibility.json", report, verify)
    return report


def members(plan, palette=None):
    yield "geometry.json"
    yield "visibility.json"
    for job in plan["jobs"]:
        yield job["id"] + "/images.json"
        for name in (wardrobe.images(palette) if palette else IMAGES):
            yield job["id"] + "/" + name + ".png"


def replay(plan, archive, palette=None):
    # No queue tickets, executable code or machine configuration in this format.
    CACHE.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp, zipfile.ZipFile(archive) as src:
        files = list(members(plan, palette))
        require(sorted(src.namelist()) == sorted(files), "Unexpected replay members")
        for name in files:
            require(src.getinfo(name).file_size < 2_000_000, "Oversized replay member")
            atomic(Path(tmp) / name, src.read(name))
        return process(plan, read_json(Path(tmp) / "geometry.json"), Path(tmp), palette=palette)


def package(plan, directory, palette=None):
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        path = Path(tmp) / "layers.zip"
        with zipfile.ZipFile(path, "x") as output:
            for name in members(plan, palette):
                output.writestr(zipfile.ZipInfo(name), (directory / name).read_bytes(),
                                compress_type=zipfile.ZIP_DEFLATED)
        replay(plan, path, palette)
        target = CACHE / "replays" / (sha(path) + ".zip")
        if target.exists():
            require(sha(target) == target.stem, "Changed visibility archive")
        else:
            atomic(target, path.read_bytes())
        return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("character")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="Render missing layers on The Beast")
    mode.add_argument("--verify", type=Path, metavar="DIR_OR_ZIP", help="Recheck all saved layers offline")
    parser.add_argument("--pack", action="store_true", help="Export and verify a portable data-only archive")
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--wait", type=int, default=0, help="Seconds to wait for a free worker per pose")
    parser.add_argument("--wardrobe", action="store_true", help="Separate hair, garments and each fitted item")
    parser.add_argument("--audit", type=Path, action="append", default=[],
                        help="Compare a saved hand audit and its original sprites. Repeat for both policies.")
    parser.add_argument("--sheet", action="store_true", help="Show the registered layers against those sprites")
    args = parser.parse_args()
    try:
        require(0 <= args.limit <= 12, "Expected a limit between 0 and 12")
        require(args.wait >= 0, "Expected a nonnegative queue wait")
        require(not args.wardrobe or not args.audit, "Hand audits use the original five-layer pass")
        require(args.wardrobe or args.audit or not args.sheet, "Use --sheet with --audit or --wardrobe")
        plan = make_plan({b["profile"]["id"]: b for b in compile_all()}[args.character])
        palette = wardrobe.layout(plan) if args.wardrobe else None
        if args.live:
            geometry = extract(plan, wardrobe_mode=args.wardrobe)
            if palette:
                key = digest([guide_request(plan), geometry, palette, shader_source("wardrobe.glsl")])
            else:
                key = digest([guide_request(plan), geometry, shader_source("layers.glsl")])
            directory = CACHE / ("wardrobe" if palette else "visibility") / args.character / key
            budget = [args.limit]
            report = process(plan, geometry, directory, budget=budget, palette=palette, wait=args.wait)
            print(f"Remote submissions: {args.limit-budget[0]}")
        elif args.verify.is_file():
            require(not (args.audit or args.pack or args.sheet), "Compare or export from the original layer directory")
            directory = args.verify
            report = replay(plan, directory, palette)
        else:
            directory = args.verify.resolve()
            geometry = read_json(directory / "geometry.json")
            report = process(plan, geometry, directory, palette=palette)
        comparisons = {}
        for path in args.audit:
            audit = read_json(path)
            policy = audit["inputs"]["policy"]
            require(policy in ("combined", "turnaround") and policy not in comparisons, "Unexpected audit policy")
            comparisons[policy] = matched_sources(args.character, plan, report, audit)
            review = {"audit": digest(audit), "visibility": digest(report), "frames": compare(report, audit)}
            save(directory / f"{policy}-{digest(review)}.json", review, False)
        if args.sheet and palette:
            wardrobe.review(directory, args.character, plan, report)
        elif args.sheet:
            review_sheet(directory, args.character, report, comparisons)
        if args.pack:
            print(package(plan, directory, palette))
        shared = {part for group in report.get("shared_surfaces", []) for part in group}
        if shared:
            print("Overlapping proxies need review:", ", ".join(sorted(shared)))
        for key, row in sorted(report["frames"].items()):
            shown = (set(palette) - {"body", "left_hand", "right_hand"} - shared if palette
                     else {"left_prop", "right_prop"})
            print(key, *(f"{k} {v['fraction']:.1%}" for k, v in row.items() if k in shown))
        print(directory)
    except (ValueError, KeyError, IndexError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        sys.exit(f"Visibility stopped: {error}")


if __name__ == "__main__":
    main()
