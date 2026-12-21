"""Optional integration test after baking. Replays verified sets using local files only."""

import argparse
from pathlib import Path
import shutil
import tempfile
import unittest

from bake import assemble
from build import compile_all
from definition import read_json
from guides import CACHE, render_guides
from workstation import Workstation


def replay(bundle):
    """Copy only this set's guides and dependencies. Never edit the source cache."""
    ws = Workstation(0, offline=True)
    plan = bundle["art_plan"]
    guides = render_guides(plan, verify=True)
    manifest = assemble(bundle, guides, CACHE, ws, verify=True)
    spec = read_json(manifest)
    check = unittest.TestCase()
    with tempfile.TemporaryDirectory(prefix="replay ", dir=CACHE.parent) as scratch:
        cache = Path(scratch)

        def copy(source):
            target = cache / source.relative_to(CACHE)
            if not target.exists():
                shutil.copytree(source, target)

        copy(guides["iso_front"].parent)
        for attempts in spec["attempts"].values():
            for attempt in attempts:
                copy(CACHE / "renders" / attempt["render"])
                copy(CACHE / "checks" / attempt["evaluation"])
        poses = render_guides(plan, cache, verify=True)

        def verify():
            assemble(bundle, poses, cache, ws, verify=True)

        with check.assertRaisesRegex(ValueError, "No completed set"):
            verify()
        rebuilt = assemble(bundle, poses, cache, ws)
        check.assertEqual(rebuilt.read_bytes(), manifest.read_bytes())
        verify()
        # Substitute other valid PNGs so a header-only check cannot pass.
        frame = rebuilt.parent / "back.png"
        original = frame.read_bytes()
        frame.write_bytes((rebuilt.parent / "side.png").read_bytes())
        with check.assertRaisesRegex(ValueError, "Damaged published frame"):
            verify()
        frame.write_bytes(original)
        key = spec["attempts"]["iso_front"][0]["render"]
        (cache / "renders" / key / "raw.png").write_bytes(original)
        with check.assertRaisesRegex(ValueError, "Damaged cached render"):
            verify()
        check.assertEqual(ws.submitted, 0)
    print(f"REPLAY OK {spec['character']} identical manifest, both substitutions rejected, zero submissions")


if __name__ == "__main__":
    bundles = {b["profile"]["id"]: b for b in compile_all()}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("characters", nargs="+", choices=sorted(bundles))
    for name in dict.fromkeys(parser.parse_args().characters):
        replay(bundles[name])
