"""Exercise the registered standing fit and its replay from a cold cache."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from asset_library import hip
from definition import read_json
from guides import CACHE, sha


class PouchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.parent.mkdir(exist_ok=True, parents=True)
        work = tempfile.TemporaryDirectory(dir=CACHE.parent)
        cls.addClassCleanup(work.cleanup)
        cls.work = Path(work.name)
        with patch("workstation.Workstation.request", side_effect=AssertionError("Unexpected GPU request")), \
                patch.object(hip, "CACHE", cls.work / "cache"):
            cls.spec, cls.rig, cls.cutouts = hip.sources(cls.work)
            cls.parts, cls.receipt = hip.replay(cls.spec, cls.rig, cls.work, hip.TRIAL)
            cls.study = hip.evaluate(cls.spec, cls.rig, cls.cutouts, cls.parts, cls.receipt, cls.work)
            cls.folder = hip.publish(cls.study, cls.cutouts, cls.parts, cls.work, pack=False,
                                     sheet=False, source=hip.TRIAL)

    def test_regenerate_all_layers_and_archives(self):
        self.assertEqual(self.study, read_json(hip.TRIAL / "study.json"))
        self.assertEqual(self.study["state"], "EXPERIMENT_ONLY")
        self.assertEqual(self.study["count"], 1)
        self.assertEqual(self.study["slot"], "right_hip")
        self.assertEqual(len(self.study["layers"]), 6 * 7 + 2)
        for name, digest in read_json(hip.TRIAL / "archives.json").items():
            self.assertEqual(sha(self.folder / name), digest)
            with zipfile.ZipFile(self.folder / name) as archive:
                self.assertIsNone(archive.testzip())
        for name, row in self.study["views"].items():
            order = ["pouch", "body", "shadow"] if name == "a_left" else ["body", "shadow", "pouch"]
            self.assertEqual(row["order"], order)
            self.assertGreater(row["changed"], 0)
            self.assertEqual(row["behind_hand"], 0)
            self.assertEqual(row["reassembly_errors"], 0)
            self.assertEqual(row["protected_changes"], 0)
            self.assertEqual(row["outside"], 0)

    def test_review_boards_repeat(self):
        snapshots = []
        for run in ("one", "two"):
            folder = self.work / run
            folder.mkdir()
            for name, src in hip.layers(self.folder).items():
                hip.atomic(folder / name, src.read_bytes())
            hip.boards(self.study, self.cutouts, folder, folder)
            images = {p.name: sha(p) for p in folder.glob("*.png")}
            self.assertEqual(set(images), {"standing.png", "fitting.png", "occlusion.png"})
            self.assertEqual(len(set(images.values())), 3)
            snapshots.append(images)
        self.assertEqual(*snapshots)

    def test_one_physical_loop_for_six_distinct_cameras(self):
        self.assertEqual(hip.angles(self.spec, self.rig), {
            "a_front": (56, 12), "a_right": (-34, 12), "a_back": (-124, 12), "a_left": (146, 12),
            "iso_front": (24, 25), "iso_rear": (-92, 25)})
        self.assertEqual(len(set(self.receipt["files"].values())), 6)
        for row in self.study["views"].values():
            self.assertGreater(row["center"][1], row["socket"][1])
            self.assertGreaterEqual(row["loop_contact"], 12)
        with self.assertRaisesRegex(ValueError, "Different pouch studio recipe"):
            hip.replay(self.spec, dict(self.rig, outward_yaw=-45), self.work / "angle", hip.TRIAL)
        with self.assertRaisesRegex(ValueError, "Changed pouch view"):
            hip.evaluate(self.spec, self.rig, self.cutouts, dict(self.parts, a_right=self.parts["a_left"]),
                         self.receipt, self.work)

    def test_reject_damaged_source_or_layer_archive(self):
        for name in ("layers.zip", "pouch-views.zip"):
            folder = self.work / ("bad-" + name)
            for key in ("archives.json", "pouch-views.zip", "layers.zip"):
                hip.atomic(folder / key, b"damaged" if key == name else (hip.TRIAL / key).read_bytes())
            with self.assertRaisesRegex(ValueError, "Changed pouch archive"):
                hip.replay(self.spec, self.rig, self.work, folder)

    def test_reject_bad_registration(self):
        for key, values, error in (
                ("iso_front", {"socket": [280, 270]}, "Wrong anatomical side"),
                ("iso_rear", {"far": True}, "Inverted depth"),
                ("a_left", {"far": False}, "Inverted depth"),
                ("a_back", {"window": [0, 0, 512, 512]}, "outside waist"),
                ("a_right", {"arm": []}, "Missing arm")):
            rig = deepcopy(self.rig)
            rig["views"][key].update(values)
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, error):
                hip.validate(self.spec, rig)
        for change in ({"slot": "left_hip"}, {"pixels_per_unit": 2}, {"palm_shift": [15]}):
            with self.assertRaises(ValueError):
                hip.validate(self.spec, dict(self.rig, **change))

    def test_reject_protected_pixel_or_coverage_failures(self):
        for field in ("outside", "protected_changes", "reassembly_errors", "loop_contact",
                      "palm_changes", "palm_occluded", "visible"):
            rows = deepcopy(self.study["views"])
            rows["a_right"][field] = 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                hip.check(rows, self.study["hip_windows"])
        for name, field in (("a_right", "behind_arm"), ("iso_rear", "behind_arm"), ("a_left", "behind_body")):
            rows = deepcopy(self.study["views"])
            rows[name]["visible"] += rows[name][field]
            rows[name][field] = 0
            with self.subTest(name=name), self.assertRaises(ValueError):
                hip.check(rows, self.study["hip_windows"])

    def test_independent_material_evidence_detects_duplicates_and_mirrors(self):
        front = "walk_front_f2_passing_L"
        limit = self.study["material_minimum"]
        for stage, key, values in (("fit", front, [limit, limit]), ("fit", "a_front", [0, 0]),
                                   ("fit", "a_back", [limit, 0]), ("body", front, [0, limit]),
                                   ("original", front, [limit, limit - 1])):
            windows = deepcopy(self.study["hip_windows"])
            windows[stage][key] = values
            with self.subTest(stage=stage, key=key), self.assertRaises(ValueError):
                hip.check(self.study["views"], windows)
        del windows["original"][front]
        with self.assertRaisesRegex(ValueError, "Incomplete hip checks"):
            hip.check(self.study["views"], windows)


if __name__ == "__main__":
    unittest.main(verbosity=2)
