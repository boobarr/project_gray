"""Integration test for a local replay archive made with pack_replay.py --bibles.

Use the current checkout's code. From the zip extract only cached guides and
raw renders into a new workspace. Never execute code supplied by a zip.
"""

import argparse
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from definition import ROOT, read_json, require
from guides import CACHE, TOOLS, sha


def rebuild(archive):
    require(archive.stem == sha(archive), "Archive name does not match its contents")
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as temp, zipfile.ZipFile(archive) as source:
        dst = Path(temp)
        cache = dst / "tools/out/bakes"
        roles = {"design.json", "manifest.json", "bible.json", "walks.json", "audit.json"}
        expected = {}
        for name in source.namelist():
            path = PurePosixPath(name)
            if path.parts[:3] != ("tools", "out", "bakes"):
                continue
            if path.name in roles or (path.parts[3] == "attachments" and path.suffix == ".png"):
                expected[path] = source.read(name)
            if (path.parts[3] in ("guides", "renders") and len(path.parts) == 6
                    and path.suffix in (".png", ".json")):
                require(all(part.isascii() and part.replace("_", "").replace(".", "").isalnum()
                            and ".." not in part for part in path.parts), "Unsafe archive path")
                target = dst / path
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(source.read(name))
        books = [p for p in expected if p.name == "bible.json"]
        names = sorted(p.parts[4] for p in books)
        require(names and len(set(names)) == len(names), "Expected one character bible per design")
        pipeline = dst / "tools/character_pipeline"
        shutil.copytree(ROOT, pipeline, ignore=shutil.ignore_patterns("__pycache__", "quality", "trials", "reference"))
        for file in ("GODOT_VERSION", "validate_sprites.ps1", "golden_prompts.json"):
            shutil.copyfile(TOOLS / file, dst / "tools" / file)

        def call(script, *args, reject=None):
            result = subprocess.run([sys.executable, "-B", pipeline / script, *args],
                                    capture_output=True, text=True, cwd=dst, timeout=180 * len(names))
            require("New submissions: 0" in result.stdout, result.stderr)
            if reject:
                require(result.returncode == 1 and reject in result.stderr, "Substitution was not rejected")
            else:
                require(result.returncode == 0, result.stderr + result.stdout[-400:])
            print(script, *args, reject or "OK", flush=True)

        call("bake.py", *names, "--standing", "--cached")
        # Prove the reference path does not depend on the control animations.
        call("bible.py", *names, "--cached", "--walks")
        call("bake.py", *names, "--cached")
        call("bible.py", *names, "--verify", "--walks", "--sheets", "--compare")
        for name in names:
            both = sum(p.name == "walks.json" and p.parts[4] == name for p in expected) > 1
            if both:
                call("bible.py", name, "--cached", "--walks", "--policy", "turnaround", "--sheets", "--compare")
            if any(p.name == "audit.json" and p.parts[4] == name for p in expected):
                call("audit_props.py", name, "--policy", "both" if both else "combined", "--sheets")
        for path, content in expected.items():
            require((dst / path).read_bytes() == content, f"Record differs after rebuild {path}")
        for path in (cache / "bibles").rglob("*.png"):
            original = CACHE / path.relative_to(cache)
            if original.exists():
                require(sha(path) == sha(original), f"Reconstructed PNG differs {path.name}")
        book = dst / books[0]
        name = read_json(book)["character"]
        shutil.copyfile(book.parent / "a_right.png", book.parent / "a_left.png")
        call("bible.py", name, "--verify", "--walks", reject="Changed output")
        print(f"Rebuilt {len(expected)} identical records and repair files and caught a swapped profile offline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    rebuild(parser.parse_args().archive)
