"""Make a self-contained, offline replay of selected complete sprite sets."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from bake import assemble
from build import compile_all, encoded
from definition import ROOT, read_json, require
from guides import CACHE, TOOLS, render_guides, sha
from workstation import Workstation


def dependencies(bundle, *, standing=False):
    """Verify first, then include only the files referenced by this set."""
    name = bundle["profile"]["id"]
    guides = render_guides(bundle["art_plan"], verify=True)
    manifest = assemble(bundle, guides, CACHE, Workstation(0, offline=True), verify=True, standing=standing)
    data = read_json(manifest)
    yield ROOT / "characters" / f"{name}.json"
    yield from guides.values()
    for file in ("request.json", "guides.json", "heights.json"):
        yield guides["iso_front"].parent / file
    yield manifest
    for file in data["files"]:
        yield manifest.parent / file
    yield from attempts(data["attempts"].values())


def attempts(rows):
    for row in rows:
        for attempt in row:
            render = CACHE / "renders" / attempt["render"]
            for file in ("graph.json", "queue.json", "raw.png"):
                yield render / file
            check = CACHE / "checks" / attempt["evaluation"]
            yield check / "result.json"
            # A matte can pass hygiene yet fail the projected-pose test.
            if read_json(check / "result.json")["record"]["png"]:
                yield check / "raw.png"


def bible_dependencies(bundle, policy):
    from bible import run
    from turnaround import make_plan

    yield from dependencies(bundle, standing=True)
    path, complete = run(bundle, Workstation(0, offline=True), walks=True, verify=True, policy=policy)
    require(complete, f"Cannot package incomplete walk {path}")
    guides = render_guides(make_plan(bundle), verify=True)
    yield from guides.values()
    for file in ("request.json", "guides.json", "heights.json", "landmarks.json"):
        yield guides["a_front"].parent / file
    for record, rows in ((path, "walks"), (path.parents[2] / "bible.json", "views")):
        data = read_json(record)
        yield record
        for key in data["frames"]:
            yield record.parent / (key + ".png")
        yield from attempts(v["attempts"] for v in data[rows].values())


def payload(path):
    if path.name == "queue.json":
        ticket = read_json(path)
        return encoded({k: ticket[k] for k in ("graph", "sha256", "prompt_id")})
    return path.read_bytes()


def write_zip(target, paths, names, *, bibles=False, alternatives=(), props=()):
    ids = " ".join(names)
    instructions = ("# Offline character replay\n\n"
                    "Extract into a short, empty directory. From there, run these commands "
                    "in Windows PowerShell with Python 3.10+ on PATH.\n\n"
                    "```powershell\n"
                    f"python -B tools/character_pipeline/bake.py {ids} --verify\n"
                    f"python -B tools/character_pipeline/test_replay.py {ids}\n"
                    f"python -B tools/character_pipeline/review.py {names[0]}\n"
                    "```\n\nThe last command builds a review sheet for the first character. "
                    "All three commands work offline. These sets await art review.\n")
    if bibles:
        instructions += ("\nTo replay the fitted guides and compare the turnaround walks offline, run\n\n"
                         "```powershell\n"
                         f"python -B tools/character_pipeline/bible.py {ids} --verify --walks --sheets --compare\n"
                         "```\n")
    if alternatives:
        instructions += ("\nFor the single-reference comparison, run\n\n```powershell\n"
                         f"python -B tools/character_pipeline/bible.py {' '.join(alternatives)} "
                         "--verify --walks --sheets --compare --policy turnaround\n```\n")
    for name in props:
        policy = "both" if name in alternatives else "combined"
        instructions += ("\nTo verify the proposed hand edits and rebuild the comparison sheet, run\n\n"
                         f"```powershell\npython -B tools/character_pipeline/audit_props.py {name} "
                         f"--policy {policy} --verify --sheets\n```\n")
    with zipfile.ZipFile(target, "x") as archive:
        # Fix timestamps and order so a re-export on this machine is stable.
        def add(name, data):
            archive.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)

        add("README.md", instructions.encode())
        for path in sorted(paths):
            add(path.relative_to(TOOLS.parent).as_posix(), payload(path))


def pack(names, *, bibles=False, alternatives=(), props=()):
    names = sorted(set(names))
    bundles = {b["profile"]["id"]: b for b in compile_all()}
    require(names and set(names) <= bundles.keys(), "Unknown or missing character ID")
    alternatives = sorted(set(alternatives))
    require(not alternatives or bibles and set(alternatives) <= set(names),
            "Alternative runs need --bibles and must belong to this export")
    props = sorted(set(props))
    require(not props or bibles and set(props) <= set(names),
            "Hand audits need --bibles and must belong to this export")
    paths = {TOOLS / name for name in ("GODOT_VERSION", "golden_prompts.json", "validate_sprites.ps1")}
    paths.update(ROOT / name for name in (
        "bake.py", "build.py", "choices.json", "definition.py", "guides.py", "poses.json",
        "review.py", "score_trial.py", "sheet.ps1", "studio/project.godot", "studio/render.gd",
        "test_replay.py", "workstation.py"))
    for name in names:
        paths.update(dependencies(bundles[name]))
        if bibles:
            from audit_props import SOURCES, audit
            paths.update(ROOT / p for p in SOURCES)
            paths.update(ROOT / p for p in ("bible.py", "bible_review.py", "turnaround.py",
                                            "fittings.json", "studio/fittings.gd"))
            paths.update(bible_dependencies(bundles[name], "combined"))
            if name in alternatives:
                paths.update(bible_dependencies(bundles[name], "turnaround"))
            if name in props:
                for policy in (("combined", "turnaround") if name in alternatives else ("combined",)):
                    receipt, _ = audit(bundles[name], policy, verify=True)
                    paths.add(receipt)
                    for key in read_json(receipt)["patches"]:
                        for suffix in (".png", ".mask.png"):
                            paths.add(receipt.parent / (key + suffix))

    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        target = Path(tmp) / "replay.zip"
        write_zip(target, paths, names, bibles=bibles, alternatives=alternatives, props=props)
        # Verify the actual archive contents without access to the original cache.
        extracted = Path(tmp) / "fresh"
        with zipfile.ZipFile(target) as archive:
            archive.extractall(extracted)
        subprocess.run([sys.executable, "-B", "tools/character_pipeline/bake.py", *names, "--verify"],
                       cwd=extracted, check=True, timeout=90 * len(names))
        if bibles:
            subprocess.run([sys.executable, "-B", "tools/character_pipeline/bible.py", *names,
                            "--verify", "--walks"], cwd=extracted, check=True, timeout=90 * len(names))
        if alternatives:
            subprocess.run([sys.executable, "-B", "tools/character_pipeline/bible.py", *alternatives,
                            "--verify", "--walks", "--policy", "turnaround"], cwd=extracted,
                           check=True, timeout=90 * len(alternatives))
        for name in props:
            policy = "both" if name in alternatives else "combined"
            subprocess.run([sys.executable, "-B", "tools/character_pipeline/audit_props.py", name,
                            "--policy", policy, "--verify"], cwd=extracted, check=True, timeout=180)
        result = CACHE / "replays" / (sha(target) + ".zip")
        result.parent.mkdir(exist_ok=True)
        if result.exists():
            require(sha(result) == result.stem, f"Damaged existing archive {result}")
        else:
            target.rename(result)
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("characters", nargs="+")
    parser.add_argument("--bibles", action="store_true", help="Also package the turnaround and walk comparison")
    parser.add_argument("--also-turnaround", action="append", default=[], metavar="ID",
                        help="Also include this character's single-reference trial. Repeat for more characters.")
    parser.add_argument("--props", action="append", default=[], metavar="ID",
                        help="Include and verify this character's hand audits for all exported policies.")
    try:
        args = parser.parse_args()
        print(pack(args.characters, bibles=args.bibles, alternatives=args.also_turnaround, props=args.props))
    except (ValueError, OSError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        sys.exit(f"Replay export stopped: {error}")
