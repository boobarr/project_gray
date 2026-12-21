"""Build, replay and compare the isolated Project Gray accessory and clothing trial."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from asset_library.studio import IMAGES, catalog, render
from asset_library.serial import serial
from asset_library.experiment import paired
from asset_library.fitting import examine
from asset_library.review import (TRIAL, approve, approved, boards, entry, export, identity,
                                  package, publish, unpack)
from definition import read_json, require
from guides import CACHE, sha


def trial(spec, temp, source=TRIAL):
    archive = source / (spec["id"] + ".zip")
    require(sha(archive) == read_json(source / "archives.json")[archive.name], "Changed study archive")
    return unpack(spec, archive, temp)


def study(spec, args, temp, budget):
    fitting = None
    if args.trial:
        files, worker = trial(spec, temp, args.trial)
    else:
        scheduler = serial if args.serial else None
        folder = render(spec, budget, args.wait, scheduler)
        print(spec["id"], folder, flush=True)
        worker = read_json(folder / "images.json")["worker"]
        files = {k: folder / (k + ".png") for k in IMAGES}
        if args.compare:
            fitting = examine(spec, files, temp)
            files.update(paired(spec, folder, budget, scheduler, args.wait))
    folder, path, report, crops = publish(spec, files, worker, temp, args.verify, fitting=fitting)
    print(spec["id"], folder.name, flush=True)
    print(path)
    item = entry(spec, files, path, report, crops)
    if args.trial:
        require(report == read_json(args.trial / (spec["id"] + ".json")), "Different evidence on replay")
    if args.pack:
        item["archive"] = str(package(spec, files, worker, temp))
        print(item["archive"])
    if args.approve:
        print(approve(folder, identity(spec, files), args.approve, args.reviewer))
    if args.verify_approval:
        print(approved(folder, identity(spec, files)))
    return item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", nargs="*")
    parser.add_argument("--live", action="store_true", help="Allow missing studio jobs on the graphics worker")
    parser.add_argument("--wait", type=int, default=0)
    parser.add_argument("--serial", action="store_true", help="Allow a single waiting job behind active work on The Beast")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--compare", action="store_true", help="Test two new angles with and without the front image")
    replay = parser.add_mutually_exclusive_group()
    replay.add_argument("--trial", action="store_const", const=TRIAL, help="Replay the checked-in study offline")
    replay.add_argument("--replay", dest="trial", type=Path, help="Replay a local study export offline")
    parser.add_argument("--sheet", action="store_true", help="Write review sheets, with or without a comparison")
    parser.add_argument("--pack", action="store_true", help="Archive a completed comparison for offline replay")
    parser.add_argument("--verify", action="store_true", help="Require the local assets and audit to match")
    parser.add_argument("--approve", metavar="DIGEST", help="Record an explicit human component decision")
    parser.add_argument("--reviewer")
    parser.add_argument("--verify-approval", action="store_true", help="Also require a matching component approval")
    args = parser.parse_args()
    try:
        require(0 <= args.limit <= 15 and args.wait >= 0, "Invalid budget")
        budget = [args.limit] if args.live else None
        require(not args.serial or args.live, "--serial requires --live")
        require(not args.trial or not (args.live or args.compare), "--trial is a standalone offline mode")
        require(not args.pack or args.compare, "Use --compare to pack new renders")
        require(not args.verify_approval or args.verify, "Use --verify with --verify-approval")
        require(not args.verify or not (args.live or args.pack), "Verification is offline")
        if args.approve is not None or args.reviewer is not None:
            require(args.approve and args.reviewer and len(args.assets) == 1 and args.verify
                    and not args.verify_approval, "Approval requires one asset, --verify, --approve and --reviewer")
        specs = catalog()
        keys = args.assets or list(specs)
        if args.trial:
            baseline = read_json(args.trial / "archives.json")
            keys = args.assets or [key for key in specs if key + ".zip" in baseline]
            require(keys and all(key + ".zip" in baseline for key in keys)
                    and (args.assets or len(keys) == len(baseline)), "Missing trial asset")
        require(len(keys) == len(set(keys)) and set(keys) <= specs.keys(), "Unknown or repeated asset")
        CACHE.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
            entries = []
            for key in keys:
                temp = Path(tmp) / key
                temp.mkdir()
                entries.append(study(specs[key], args, temp, budget))
            if args.sheet:
                comparison = boards(entries, Path(tmp))
                for item in entries:
                    print(item["sheet"])
                if args.pack:
                    print(export(entries, comparison))
        return 0
    except (KeyError, ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as err:
        print(f"Asset study stopped: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
