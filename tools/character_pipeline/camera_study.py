"""Evaluate camera-matched accessory references without generating character frames."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from asset_library import camera, camera_report, studio
from definition import require
from guides import CACHE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Allow missing jobs on The Beast")
    mode.add_argument("--trial", action="store_const", const=camera_report.TRIAL, help="Replay saved evidence")
    mode.add_argument("--replay", dest="trial", type=Path, help="Verify a local study export offline")
    parser.add_argument("--wait", type=int, default=0, help="Seconds to wait for a queue slot per job")
    parser.add_argument("--limit", type=int, default=2, help="Limit new workstation jobs, up to four")
    parser.add_argument("--poses", action="store_true", help="Prepare the two sets of studio views only")
    parser.add_argument("--sheet", action="store_true", help="Build the rear comparison and two detailed sheets")
    parser.add_argument("--pack", action="store_true", help="Archive fresh evidence for offline replay")
    args = parser.parse_args()
    require(0 <= args.limit <= camera.LIMIT and args.wait >= 0, "Invalid camera study budget")
    require(not args.poses or not (args.trial or args.sheet or args.pack), "Poses are a separate first step")
    require(not (args.pack and args.trial), "Replay is already archived")
    budget = [args.limit] if args.live else None
    CACHE.parent.mkdir(exist_ok=True, parents=True)
    specs = studio.catalog()
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        items = []
        for name in camera.ASSETS:
            spec = specs[name]
            temp = Path(tmp) / name
            if args.trial:
                items.append(camera_report.replay(spec, temp, args.trial))
                continue
            files = camera.setup(spec, temp)
            angles = camera.camera_angles(spec)
            workers = {"studio": camera.poses(spec, angles, files, budget, args.wait)}
            if not args.poses:
                workers["model"] = camera.render_pairs(spec, angles, files, budget, args.wait)
                items.append((files, camera_report.audit(spec, angles, files, workers, temp)))
        if items:
            camera_report.publish(items, Path(tmp), args.sheet, args.pack, args.trial)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        print(f"Camera study stopped: {error}", file=sys.stderr)
        sys.exit(1)
