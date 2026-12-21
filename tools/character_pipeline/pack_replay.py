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


def dependencies(bundle):
    """Verify first, then include only the files referenced by this set."""
    name = bundle["profile"]["id"]
    guides = render_guides(bundle["art_plan"], verify=True)
    manifest = assemble(bundle, guides, CACHE, Workstation(0, offline=True), verify=True)
    data = read_json(manifest)
    yield ROOT / "characters" / f"{name}.json"
    yield from guides.values()
    for file in ("request.json", "guides.json", "heights.json"):
        yield guides["iso_front"].parent / file
    yield manifest
    for file in data["files"]:
        yield manifest.parent / file
    for row in data["attempts"].values():
        for attempt in row:
            render = CACHE / "renders" / attempt["render"]
            for file in ("graph.json", "queue.json", "raw.png"):
                yield render / file
            check = CACHE / "checks" / attempt["evaluation"]
            yield check / "result.json"
            if attempt["pass"]:
                yield check / "raw.png"


def payload(path):
    if path.name == "queue.json":
        ticket = read_json(path)
        return encoded({k: ticket[k] for k in ("graph", "sha256", "prompt_id")})
    return path.read_bytes()


def write_zip(target, paths, names):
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
    with zipfile.ZipFile(target, "x") as archive:
        # Fix timestamps and order so a re-export on this machine is stable.
        def add(name, data):
            archive.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)

        add("README.md", instructions.encode())
        for path in sorted(paths):
            add(path.relative_to(TOOLS.parent).as_posix(), payload(path))


def pack(names):
    names = sorted(set(names))
    bundles = {b["profile"]["id"]: b for b in compile_all()}
    require(names and set(names) <= bundles.keys(), "Unknown or missing character ID")
    paths = {TOOLS / name for name in ("GODOT_VERSION", "golden_prompts.json", "validate_sprites.ps1")}
    paths.update(ROOT / name for name in (
        "bake.py", "build.py", "choices.json", "definition.py", "guides.py", "poses.json",
        "review.py", "score_trial.py", "sheet.ps1", "studio/project.godot", "studio/render.gd",
        "test_replay.py", "workstation.py"))
    for name in names:
        paths.update(dependencies(bundles[name]))

    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        target = Path(tmp) / "replay.zip"
        write_zip(target, paths, names)
        # Verify the actual archive contents without access to the original cache.
        extracted = Path(tmp) / "fresh"
        with zipfile.ZipFile(target) as archive:
            archive.extractall(extracted)
        subprocess.run([sys.executable, "-B", "tools/character_pipeline/bake.py", *names, "--verify"],
                       cwd=extracted, check=True, timeout=90 * len(names))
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
    try:
        print(pack(parser.parse_args().characters))
    except (ValueError, OSError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        sys.exit(f"Replay export stopped: {error}")
