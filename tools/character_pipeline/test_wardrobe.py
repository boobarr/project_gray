"""Offline wardrobe replays and invariants across the old and new layer sets."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from build import compile_all
from definition import ROOT, read_json
from guides import CACHE, sha
from turnaround import make_plan
from visibility import wardrobe
from visibility.worker import Busy, available_worker, verify_images
from visibility_pass import replay

TRIAL = ROOT / "trials/wardrobe-01"


class WardrobeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plans = {b["profile"]["id"]: make_plan(b) for b in compile_all()}
        cls.reports = {}
        cls.geometry = {}
        with patch("visibility.worker.Workstation", side_effect=AssertionError("Unexpected network call")):
            for name, checksum in read_json(TRIAL / "archives.json").items():
                p = cls.plans[name]
                archive = TRIAL / (name + ".zip")
                if sha(archive) != checksum:
                    raise ValueError("Changed layer fixture " + name)
                cls.reports[name] = replay(p, archive, wardrobe.layout(p))
                with zipfile.ZipFile(archive) as src:
                    cls.geometry[name] = json.loads(src.read("geometry.json"))

    def test_each_surface_has_a_unique_color_and_depth_channel(self):
        self.assertEqual(set(self.reports), {"ivo", "mara", "nell"})
        for name, report in self.reports.items():
            self.assertEqual(len(report["frames"]), 12)
            self.assertNotIn("shared_surfaces", report)
            parts = report["layers"]
            channels = {(p["plane"], p["channel"]) for p in parts.values()}
            self.assertEqual(len(channels), len(parts))
            self.assertEqual(len({p["color"] for p in parts.values()}), len(parts))
            self.assertNotIn((report["composite"]["plane"], report["composite"]["channel"]), channels)
            for pose, frame in report["frames"].items():
                self.assertEqual(set(frame), set(parts))
                for part, stats in frame.items():
                    self.assertGreater(stats["projected"], 0)
                    self.assertEqual(stats["visible"] + sum(stats["occluded_by"].values()), stats["projected"])
                    self.assertNotIn(part, stats["occluded_by"])
                self.assertEqual(report["renders"][pose]["worker"]["host"], "beast")
            self.assertEqual(len(channels), len(wardrobe.layout(self.plans[name])))

    def test_held_object_baseline_survives_repartition(self):
        with zipfile.ZipFile(ROOT / "trials/visibility-01/nell.zip") as src:
            before = json.loads(src.read("visibility.json"))
        now = self.reports["nell"]
        self.assertEqual(before["guides"], now["guides"])
        for key, frame in before["frames"].items():
            for slot in ("left_hand", "right_hand", "left_prop", "right_prop"):
                item = before["layers"][slot]
                for field in ("projected", "visible"):
                    self.assertEqual(frame[slot][field], now["frames"][key][item][field])

    def test_buckle_is_hidden_while_its_belt_is_still_visible(self):
        for key, frame in self.reports["ivo"]["frames"].items():
            if key == "a_back" or key.startswith("walk_rear"):
                self.assertGreater(frame["belt"]["visible"], 0)
                self.assertEqual(frame["polished_buckle"]["visible"], 0)
                self.assertEqual(frame["hourglass_pendant"]["visible"], 0)
            elif key == "a_front" or key.startswith("walk_front"):
                self.assertGreater(frame["polished_buckle"]["fraction"], .90)

    def test_headwear_cloth_and_hair_are_independent(self):
        nell = self.reports["nell"]["frames"]
        self.assertEqual(nell["a_back"]["heart_shaped_patch"]["visible"], 0)
        self.assertGreater(nell["a_front"]["heart_shaped_patch"]["visible"], 0)
        self.assertIn("sleep_mask_on_forehead", nell["a_front"]["hair"]["occluded_by"])
        self.assertIn("rose_in_hair", nell["a_front"]["hair"]["occluded_by"])
        self.assertEqual(nell["a_back"]["sleep_mask_on_forehead"]["visible"], 0)
        self.assertGreater(nell["a_back"]["rose_in_hair"]["visible"], 0)
        self.assertNotIn("hair", wardrobe.layout(self.plans["tilda"]))  # No proxy for her braids yet
        for key, pose in self.geometry["mara"].items():
            labels = [s["part"] for s in pose["shapes"]]
            self.assertEqual(labels.count("hair"), 13)
            self.assertEqual(labels.count("knotted_red_scarf"), 2)
            self.assertIn("skirt", labels)
            self.assertNotIn("pants", labels)
            self.assertGreater(self.reports["mara"]["frames"][key]["skirt"]["visible"], 0)

    def test_missing_curl_misplaced_pin_and_shared_proxy(self):
        geo = deepcopy(self.geometry["mara"])
        pieces = geo["a_back"]["shapes"]
        pieces.remove(next(p for p in pieces if p["part"] == "hair"))
        with self.assertRaisesRegex(ValueError, "Parts changed"):
            wardrobe.validate(geo, self.plans["mara"])
        geo = deepcopy(self.geometry["nell"])
        geo["a_front"]["marks"]["rose_in_hair"][0] += 10
        with self.assertRaisesRegex(ValueError, "Misregistered"):
            wardrobe.validate(geo, self.plans["nell"])
        shapes = geo["a_front"]["shapes"]
        shapes.append(dict(next(p for p in shapes if p["part"] == "rose_in_hair"), part="pin"))
        self.assertEqual(wardrobe.shared_surfaces(geo), [["pin", "rose_in_hair"]])

    def test_swapped_depth_planes_are_rejected(self):
        label = "nell"
        palette = wardrobe.layout(self.plans[label])
        shapes = self.geometry[label]["a_front"]["shapes"]
        with tempfile.TemporaryDirectory(dir=CACHE.parent) as folder, zipfile.ZipFile(TRIAL / "nell.zip") as src:
            for file in ["images.json", *(name + ".png" for name in wardrobe.images(palette))]:
                source = "depth_2.png" if file == "depth_1.png" else file
                (Path(folder) / file).write_bytes(src.read("a_front/" + source))
            with self.assertRaisesRegex(ValueError, "Changed layer output"):
                verify_images(Path(folder), wardrobe.graph(shapes, palette), wardrobe.images(palette))

    def test_only_a_busy_queue_is_retried(self):
        with patch("builtins.print"), patch("visibility.worker.select_worker", side_effect=[Busy(), "idle"]), \
                patch("visibility.worker.time.sleep") as sleep:
            self.assertEqual(available_worker(30), "idle")
            sleep.assert_called_once()
        with patch("visibility.worker.select_worker", side_effect=ValueError("Wrong host")) as worker:
            with self.assertRaisesRegex(ValueError, "Wrong host"):
                available_worker(30)
            worker.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
