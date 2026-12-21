"""Fit one reusable leather pouch on Ivo's original standing cutouts."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from asset_library import hip
from definition import require
from guides import CACHE


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Permit one missing studio request on The Beast")
    mode.add_argument("--trial", action="store_const", const=hip.TRIAL, help="Verify the saved fitting offline")
    mode.add_argument("--replay", dest="trial", type=Path, help="Verify a local export offline")
    parser.add_argument("--wait", type=int, default=0)
    parser.add_argument("--poses", action="store_true", help="Only render the six pouch views")
    parser.add_argument("--sheet", action="store_true", help="Draw standing, detail and occlusion sheets")
    parser.add_argument("--pack", action="store_true", help="Export replayable studio inputs and reusable layers")
    args = parser.parse_args()
    require(args.wait >= 0, "Invalid queue wait")
    require(not args.poses or not (args.trial or args.pack or args.sheet), "Poses are a separate first step")
    require(not (args.trial and args.pack), "Replays are already archived")
    CACHE.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp:
        temp = Path(tmp)
        spec, rig, cutouts = hip.sources(temp)
        if args.trial:
            views, receipt = hip.replay(spec, rig, temp, args.trial)
        else:
            views, receipt = hip.acquire(spec, rig, args.live, args.wait)
        if args.poses:
            return
        study = hip.evaluate(spec, rig, cutouts, views, receipt, temp)
        hip.publish(study, cutouts, views, temp, args.pack, args.sheet, args.trial)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as err:
        print(f"Pouch study stopped: {err}", file=sys.stderr)
        sys.exit(1)
