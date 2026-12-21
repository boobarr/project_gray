"""Exercise the isolated studio, matched probes, fittings and human approval without a GPU."""

from copy import deepcopy
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from asset_library import experiment, review, studio
from asset_library.serial import SerialWorker
from asset_study import main, trial
from build import digest, encoded
from definition import read_json
from guides import CACHE, atomic, sha
from workstation import workflow


class AssetTests(unittest.TestCase):
    def setUp(self):
        CACHE.parent.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=CACHE.parent)
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        cache = patch.object(review, "CACHE", self.work / "cache")
        cache.start()
        self.addCleanup(cache.stop)
        self.specs = studio.catalog()
        self.rose = self.specs["flower_rose_001"]

    def test_replay_complete_study_offline(self):
        inventory = read_json(review.TRIAL / "archives.json")
        self.assertEqual(set(inventory), {"flower_rose_001.zip", "coin_pouch_001.zip", "dress_flare_001.zip"})
        with patch("workstation.Workstation.request", side_effect=AssertionError("Network in offline replay")):
            for archive in inventory:
                name = Path(archive).stem
                spec = self.specs[name]
                with self.subTest(asset=name):
                    temp = self.work / name
                    files, worker = trial(spec, temp)
                    folder, audit, report, crops = review.publish(spec, files, worker, temp)
                    self.assertEqual(worker["host"], "beast")
                    self.assertEqual(len(crops), 3)
                    self.assertEqual(len(report["fit"]["studio"]), 7)
                    self.assertEqual(set(report["pairs"]), {"near", "far"})
                    self.assertEqual(read_json(audit), report)
                    self.assertEqual(read_json(review.TRIAL / (name + ".json")), report)
                    self.assertEqual(folder.name, report["inputs"]["asset"])
                    baseline = review.case(spec, {k: files[k] for k in studio.IMAGES}, worker)
                    self.assertEqual(baseline["asset"], folder.name)
                    self.assertEqual(baseline["graphs"], {})
                    self.assertFalse((folder.parent / "approved.json").exists())
                    self.assertEqual(sha(review.package(spec, files, worker, temp)), inventory[name + ".zip"])
                    views = report["fit"]["views"]
                    if spec["model"] == "rose":
                        profile = views["a_left"]
                        self.assertEqual(profile["decision"], "check_visibility")
                        self.assertEqual(profile["screen"], "occluded")
                        self.assertLess(profile["projection"]["visibility"], .1)
                        self.assertGreater(profile["pixels"], 100)
                        self.assertEqual(views["a_front"]["decision"], "color_drift")
                    elif spec["model"] == "pouch":
                        self.assertEqual(views["iso_front"]["screen"], "possible_duplicate")
                        self.assertEqual(views["iso_front"]["decision"], "inspect")
                    else:
                        self.assertTrue(all(row["decision"] == "in_band" for row in views.values()))

    def test_only_reference_changes_in_each_pair(self):
        recipe = experiment.settings()
        for spec in self.specs.values():
            for pos, job in experiment.jobs(spec):
                a = workflow(recipe, job, pos, None)
                b = workflow(recipe, job, pos, "front")
                self.assertEqual(set(b) - set(a), {"20", "21", "22", "23"})
                self.assertEqual(b["20"]["inputs"]["image"], "front")
                self.assertEqual(b["22"]["class_type"], "ReferenceLatent")
                self.assertEqual(b["23"]["class_type"], "ReferenceLatent")
                for key in a.keys() - {"11", "14"}:
                    self.assertEqual(a[key], b[key])
                for key in ("cfg", "model"):
                    self.assertEqual(a["11"]["inputs"][key], b["11"]["inputs"][key])

    def test_substitution_or_changed_recipe_invalidates_archive(self):
        src = review.TRIAL / (self.rose["id"] + ".zip")
        changed = dict(self.rose, prompt="changed")
        with self.assertRaisesRegex(ValueError, "Changed asset"):
            review.unpack(changed, src, self.work)
        altered = self.work / "swapped.zip"
        with zipfile.ZipFile(src) as original, zipfile.ZipFile(altered, "x") as out:
            for key in original.namelist():
                other = {"left.png": "right.png", "right.png": "left.png"}.get(key, key)
                out.writestr(key, original.read(other))
        with self.assertRaisesRegex(ValueError, "Changed asset"):
            review.unpack(self.rose, altered, self.work)

    def test_no_incomplete_comparisons_or_silent_repairs(self):
        files, worker = trial(self.rose, self.work)
        del files["near_reference"]
        with self.assertRaisesRegex(ValueError, "Incomplete study"):
            review.case(self.rose, files, worker)
        views = {k: files[k] for k in studio.IMAGES}
        # Exercise the file guard in isolation. The three real measurement
        # passes are covered by the full replay above.
        with patch.object(review, "examine", return_value=({}, {})):
            with self.assertRaisesRegex(ValueError, "Missing studio view"):
                review.publish(self.rose, views, worker, self.work, verify=True)
            folder, path, _, _ = review.publish(self.rose, views, worker, self.work)
            self.assertEqual(path, review.publish(self.rose, views, worker, self.work, verify=True)[1])
            atomic(folder / "left.png", files["right"].read_bytes())
            with self.assertRaisesRegex(ValueError, "Changed studio view"):
                review.publish(self.rose, views, worker, self.work)

    def test_cli_rejects_incompatible_modes_before_contacting_worker(self):
        for args in (["--live", "--trial"], ["--live", "--verify"], ["--trial", "--pack"],
                     ["--verify-approval"], ["--trial", "--approve", "wrong", "--reviewer", "Example"],
                     ["--limit", "16"], ["--serial"], ["unknown"], [self.rose["id"]] * 2):
            with self.subTest(args=args), patch("sys.argv", ["study", *args]), \
                    patch("asset_study.study", side_effect=AssertionError), redirect_stderr(StringIO()):
                self.assertEqual(main(), 1)

    def test_named_export_replays_and_refuses_changed_files(self):
        name = self.rose["id"]
        sample = self.work / "audit.json"
        atomic(sample, (review.TRIAL / (name + ".json")).read_bytes())
        item = {"spec": self.rose, "archive": str(review.TRIAL / (name + ".zip")),
                "sheet": str(review.TRIAL / (name + ".png"))}
        # Use a disposable study directory, including the real review sheet.
        sheet = self.work / "sheet.png"
        atomic(sheet, Path(item["sheet"]).read_bytes())
        item["sheet"] = str(sheet)
        output = review.export([item], None)
        self.assertEqual(review.export([item], None), output)
        files, _ = trial(self.rose, self.work / "inputs", output)
        self.assertEqual(set(files), set(review.KEYS))
        atomic(output / (name + ".zip"), b"damaged")
        with self.assertRaisesRegex(ValueError, "Changed study archive"):
            trial(self.rose, self.work / "inputs", output)
        with self.assertRaisesRegex(ValueError, "Changed exported file"):
            review.export([item], None)

    def test_identity_excludes_character_but_binds_palette_attachment_and_views(self):
        files, _ = trial(self.rose, self.work)
        expected = review.identity(self.rose, files)
        self.assertEqual(review.identity(dict(self.rose, fit={}, prompt="other"), files), expected)
        for field, key, value in (("mount", "slot", "left_temple"), ("palette", "trim", "#454545")):
            changed = deepcopy(self.rose)
            changed[field][key] = value
            self.assertNotEqual(review.identity(changed, files), expected)
        self.assertNotEqual(review.identity(self.rose, dict(files, back=files["top"])), expected)

    def test_explicit_decision_checks_identity_reviewer_and_saved_pixels(self):
        files, _ = trial(self.rose, self.work)
        asset = review.identity(self.rose, files)
        key = digest(asset)
        folder = self.work / "v1" / key
        atomic(folder / "asset.json", encoded(asset))
        for name in asset["views"]:
            atomic(folder / (name + ".png"), files[name].read_bytes())
        with self.assertRaisesRegex(ValueError, "no human approval"):
            review.approved(folder, asset)
        with self.assertRaisesRegex(ValueError, "Reviewer required"):
            review.approve(folder, asset, key, " ")
        with self.assertRaisesRegex(ValueError, "Different asset"):
            review.approve(folder, asset, "outdated", "Example")
        path = review.approve(folder, asset, key, "Example")
        self.assertEqual(path, review.approved(folder, asset))
        self.assertEqual(read_json(path)["decision"]["scope"], "COMPONENT_ONLY")
        with self.assertRaisesRegex(ValueError, "Changed record"):
            review.approve(folder, asset, key, "Other")
        atomic(folder / "back.png", files["top"].read_bytes())
        with self.assertRaisesRegex(ValueError, "Changed approved view"):
            review.approved(folder, asset)

    def test_catalog_rejects_bad_mount_and_repeated_crop(self):
        spec = deepcopy(self.rose)
        path = self.work / "sample.json"
        with patch.object(studio, "CATALOG", path):
            for name, value in (("count", 2), ("slot", "left_temple"), ("scale", [.9, .3])):
                atomic(path, encoded([dict(spec, mount={**spec["mount"], name: value})]))
                with self.assertRaisesRegex(ValueError, "Invalid attachment"):
                    studio.catalog()
            spec["fit"]["views"][0] = spec["fit"]["views"][1]
            atomic(path, encoded([spec]))
            with self.assertRaisesRegex(ValueError, "distinct fitting"):
                studio.catalog()

    def test_serial_queue_never_adds_a_second_waiter(self):
        worker = SerialWorker(1)
        info = {"host": "beast"}
        queue = {"queue_running": [1], "queue_pending": [2]}
        stats = {"devices": [{"vram_free": 1024**3}]}
        with patch("asset_library.serial.status", return_value=(info, True)), \
                patch.object(worker, "request", side_effect=lambda url: queue if url == "/queue" else stats):
            self.assertIsNone(worker.slot())
            queue["queue_pending"] = []
            self.assertEqual(worker.slot(), info)
            stats["devices"][0]["vram_free"] = 0
            self.assertIsNone(worker.slot())


if __name__ == "__main__":
    unittest.main(verbosity=2)
