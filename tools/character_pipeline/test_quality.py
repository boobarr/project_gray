"""Real workstation failures. Keep frame checks independent of the ignored live cache."""

from pathlib import Path
import subprocess
import tempfile
import unittest

from bake import FrameContext, LIMITS, context_for, validate
from build import compile_all
from definition import PHASES, ROOT, read_json
from guides import CACHE, sha

FIXTURES = ROOT / "quality"
RAW = FIXTURES / "raw"


class QualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.parent.mkdir(exist_ok=True)
        scratch = tempfile.TemporaryDirectory(dir=CACHE.parent)
        cls.addClassCleanup(scratch.cleanup)
        cls.folder = Path(scratch.name)
        hashes = {file.stem: sha(file) for file in RAW.glob("*.png")}
        if hashes != read_json(FIXTURES / "sha256.json"):
            raise ValueError("Quality fixture changed or missing")
        ps = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
        run = subprocess.run([*ps, ROOT.parent / "validate_sprites.ps1", "-InputDir", RAW,
                              "-Matte", "-OutDir", cls.folder, "-HeldProps", *LIMITS],
                             capture_output=True, timeout=60)
        # This batch deliberately includes invalid frames.
        if not (cls.folder / "sprite_validation.json").exists():
            raise ValueError(run.stderr.decode(errors="replace")[-1000:])
        data = read_json(cls.folder / "sprite_validation.json")
        cls.failures = data["failures"]
        cls.frames = {Path(f["file"]).stem: f for f in data["frames"]}
        if hashes.keys() != cls.frames.keys() or run.returncode != 1:
            raise ValueError("Expected a complete batch including the rejection controls")
        readings = subprocess.check_output([*ps, FIXTURES / "measure.ps1", cls.folder],
                                           text=True, timeout=30).splitlines()
        cls.samples = {name: int(n) for name, n in (r.split() for r in readings)}

    def test_hair_and_sleep_mask_survive(self):
        self.assertEqual(len(self.samples), 11)
        for name, opaque in self.samples.items():
            if name != "shadow_gap":
                with self.subTest(name=name):
                    self.assertGreaterEqual(opaque, 8)
                    self.assertLessEqual(self.frames[name]["halo_ratio"], 0.02)

    def test_shadow_gap_is_open(self):
        self.assertGreaterEqual(self.samples["shadow_gap"], 45)

    def test_three_boot_controls_and_two_boot_prop_cases(self):
        bad = {s.split(".png:")[0] for s in self.failures if "third foot" in s}
        self.assertEqual(bad, {f"tilda_bad_walk_front_{p}" for p in PHASES[1::2]})
        # All 13 historical false positives must retain the object. A removed
        # spoon would also silence the foot alarm, but destroy the artwork.
        cases = {"front": 4, "back": 5, "iso_front": 2, "iso_rear": 2}
        held = [f"nell_{view}" + (f"_{i}" if i > 1 else "")
                for view, count in cases.items() for i in range(1, count + 1)]
        for name in held:
            with self.subTest(name=name):
                self.assertGreater(self.frames[name]["held_prop_rows"], 10)
        rejected = {s.split(".png:")[0] for s in self.failures if s.startswith("nell_")}
        self.assertEqual(rejected, {"nell_front_2", "nell_back_3", "nell_iso_front"})
        for name in ("nell_front_2", "nell_back_3"):
            self.assertIn(f"{name}.png: detached foreground object", self.failures)
        self.assertTrue(any(s.startswith("nell_iso_front.png: studio-gray halo") for s in self.failures))

    def test_undeclared_props_do_not_bypass_the_leg_check(self):
        raw = RAW / "nell_front.png"
        report = validate([raw], self.folder / "strict", height=self.frames[raw.stem]["bbox"][3])
        self.assertIn("third foot", str(report["failures"]))

    def test_pose_context_is_directional_and_keys_the_cache(self):
        bundles = {b["profile"]["id"]: b for b in compile_all()}
        self.assertTrue(context_for(bundles["nell"]).held)
        self.assertFalse(context_for(bundles["ivo"]).held)
        bundle = bundles["mara"]
        jobs = bundle["art_plan"]["jobs"]
        files = {job["id"]: self.folder / "mara_iso_rear.png" for job in jobs}
        ctx = context_for(bundle, jobs[-1], files)
        self.assertEqual(ctx.role, "Passing")
        self.assertEqual(len(ctx.prior), 3)
        self.assertEqual(ctx.anchor, files["iso_rear"])
        files["iso_rear"] = self.folder / "bram_iso_rear.png"
        self.assertNotEqual(ctx.inputs(), context_for(bundle, jobs[-1], files).inputs())
        files["iso_rear"] = ctx.anchor
        files["walk_front_f1_contact_L"] = self.folder / "mara_iso_front_2.png"
        self.assertEqual(ctx.inputs(), context_for(bundle, jobs[-1], files).inputs())
        files["walk_rear_f1_contact_L"] = self.folder / "mara_iso_front_2.png"
        self.assertNotEqual(ctx.inputs(), context_for(bundle, jobs[-1], files).inputs())

    def compare(self, name, role, anchor, prior=()):
        context = FrameContext(True, role, self.folder / (anchor + ".png"),
                               tuple(self.folder / (p + ".png") for p in prior))
        return validate([RAW / (name + ".png")], self.folder / name,
                        height=self.frames[name]["bbox"][3], context=context)

    def test_wrong_facing_rear_anchor(self):
        wrong = self.compare("ivo_iso_rear", "Rear", "ivo_iso_front_2")
        self.assertIn("rear view too similar", str(wrong["failures"]))
        for name, front in (("bram", ""), ("tilda", ""), ("mara", "_2")):
            good = self.compare(name + "_iso_rear", "Rear", name + "_iso_front" + front)
            self.assertTrue(good["pass"], good["failures"])

    def test_mirrored_side_and_step(self):
        for name, role in (("mara_side", "Side"), ("mara_reversed_step", "Contact")):
            with self.subTest(name=name):
                result = self.compare(name, role, "mara_iso_front_2")
                self.assertIn("mirrored", str(result["failures"]))
        control = self.compare("bram_side", "Side", "bram_iso_front")
        self.assertTrue(control["pass"], control["failures"])

    def test_same_pose_and_changed_outfit_before_publication(self):
        names = ["mara_walk_front_" + p for p in PHASES]
        anchor = "mara_iso_front_2"
        standing = self.compare(names[0], "Contact", anchor)
        self.assertIn("too similar to standing", str(standing["failures"]))
        frozen = self.compare(names[3], "Passing", anchor, [names[1]])
        self.assertIn("near-duplicate", str(frozen["failures"]))
        changed = self.compare(names[1] + "_1", "Passing", anchor)
        self.assertIn("costume differs", str(changed["failures"]))
        good = self.compare(names[2], "Contact", anchor)
        self.assertTrue(good["pass"], good["failures"])

    def test_repeated_walk_is_still_rejected(self):
        paths = [self.folder / f"mara_walk_front_{phase}.png" for phase in PHASES]
        result = validate(paths, self.folder / "loop", loop=True)
        self.assertFalse(result["pass"])
        self.assertLess(result["sequence"]["opposite_deltas"][1], 0.05)


if __name__ == "__main__":
    unittest.main(verbosity=2)
