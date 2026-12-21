"""Blind belt transfer, an independent visual target and one archived walk pose."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from asset_library import belt
from definition import read_json
from guides import CACHE, sha
import stride_study as stride


class StrideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.parent.mkdir(exist_ok=True, parents=True)
        tmp = tempfile.TemporaryDirectory(dir=CACHE.parent)
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.trial = belt.TRIAL
        cls.prediction = read_json(cls.trial / "prediction.json")
        with patch("workstation.Workstation.request", side_effect=AssertionError("Unexpected render")), \
                patch.object(stride, "CACHE", cls.work / "cache"), patch.object(belt, "CACHE", cls.work / "cache"):
            cls.folder = stride.run(cls.work, predict_only=False, trial=True, sheet=True)
        cls.report = read_json(cls.folder / "study.json")

    def test_blind_mode_works_without_scored_trial(self):
        with patch.object(belt, "TRIAL", self.work / "absent"), patch.object(belt, "CACHE", self.work / "new"), \
                patch.object(stride, "evaluate", side_effect=AssertionError("Target leak")):
            path = stride.run(self.work / "blind", predict_only=True, trial=False, sheet=False)
        self.assertEqual(read_json(path), self.prediction)
        self.assertEqual(sha(path), self.report["mark"]["prediction"])

    def test_seam_follows_translations_and_rejects_missing_or_ambiguous_evidence(self):
        def example(*starts, drop=0):
            rows = []
            for y in range(belt.TOP, belt.TOP + belt.HEIGHT):
                signal = "S" if 210 <= y < 250 + drop else "L" if 250 + drop <= y < 267 + drop else "."
                rows.append("".join(signal if any(start <= x < start + 36 for start in starts) else "."
                                    for x in range(belt.LEFT, belt.LEFT + belt.WIDTH)))
            return rows

        first = belt.seam(example(227))
        for dx, dy in ((0, 0), (6, -10), (-12, 13)):
            shifted = belt.seam(example(227 + dx, drop=dy))
            self.assertEqual(belt.transfer(first, shifted, [232, 259]), [232 + dx, 259 + dy])
        for rows in (example(), example(209, 254)):
            with self.assertRaisesRegex(ValueError, "Missing or ambiguous"):
                belt.seam(rows)
        with self.assertRaisesRegex(ValueError, "span changed"):
            belt.transfer(first, dict(first, width=72), [232, 259])

    def test_prediction_and_visual_mark_are_distinct_inputs(self):
        mark = self.report["mark"]
        error = self.report["error"]
        self.assertEqual(self.prediction["tolerance_px"], 4)
        self.assertEqual(error["fixed"]["delta"], [17, 9])
        self.assertAlmostEqual(error["fixed"]["error_px"], 19.2354)
        self.assertEqual(error["predicted"]["error_px"], 0)
        for dx, dy, expected in ((0, 4, True), (3, 3, False), (5, 0, False)):
            moved = dict(mark, point=[mark["point"][0] + dx, mark["point"][1] + dy])
            result = stride.score(self.prediction, moved)
            self.assertEqual(result["predicted"]["within_tolerance"], expected)
        for change in ({"frame": belt.STANDING}, {"sprite": "changed"}, {"prediction": "changed"}):
            with self.assertRaisesRegex(ValueError, "Wrong reference"):
                stride.score(self.prediction, dict(mark, **change))

    def test_contact_alone_would_accept_the_wrong_position(self):
        self.assertGreaterEqual(self.report["fittings"]["fixed"]["loop_contact"], 12)
        self.assertFalse(self.report["error"]["fixed"]["within_tolerance"])
        self.assertTrue(self.report["error"]["predicted"]["within_tolerance"])
        self.assertGreater(self.report["buckle"]["fixed"]["covered"], 0)
        self.assertEqual(self.report["buckle"]["predicted"]["changed"], 0)
        self.assertEqual(self.report["arm"]["min_gap"]["clear"], 3)
        self.assertEqual(self.report["arm"]["changes"], 0)
        self.assertEqual(self.report["hip_windows"]["fit"]["east"], 0)

    def test_regressions_are_rejected(self):
        for group, section, field, value in (
                ("arm", None, "changes", 1), ("arm", "min_gap", "clear", 0), ("arm", None, "scanned", 1),
                ("fittings", "predicted", "outside", 1), ("fittings", "predicted", "loop_contact", 0),
                ("fittings", "fixed", "reassembly_errors", 1), ("buckle", "predicted", "changed", 1),
                ("hip_windows", "body", "west", 500), ("hip_windows", "fit", "east", 400)):
            data = deepcopy(self.report)
            row = data[group] if section is None else data[group][section]
            row[field] = value
            with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                stride.verify(data["fittings"], data["arm"], data["buckle"], data["hip_windows"])

    def test_rebuild_artifacts_offline_and_detect_tampering(self):
        self.assertEqual(self.report["state"], "EXPERIMENT_ONLY")
        self.assertEqual(self.report, read_json(self.trial / "study.json"))
        self.assertEqual(sha(self.folder / "layers.zip"), sha(self.trial / "layers.zip"))
        with zipfile.ZipFile(self.folder / "layers.zip") as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {"manifest.json", *self.report["layers"]})
        damaged = self.work / "damaged"
        damaged.mkdir()
        (damaged / "study.json").write_bytes((self.trial / "study.json").read_bytes())
        (damaged / "layers.zip").write_bytes(b"damaged")
        files = {k: self.folder / k for k in self.report["layers"]}
        scratch = self.work / "repacked"
        scratch.mkdir()
        with patch.object(stride, "CACHE", self.work / "cache"), self.assertRaisesRegex(ValueError, "archive"):
            stride.publish(self.prediction, self.report, files, scratch, damaged)

    def test_sheet_repeats_on_this_machine(self):
        first = sha(self.folder / "stride.png")
        stride.board(self.folder, self.prediction, self.report, self.work / (belt.STEP + ".png"), self.work)
        self.assertEqual(sha(self.folder / "stride.png"), first)


if __name__ == "__main__":
    unittest.main(verbosity=2)
