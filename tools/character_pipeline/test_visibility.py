"""Offline regression for remote routing, layer integrity and review decisions."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

from build import compile_all, digest, encoded
from definition import ROOT, read_json
from guides import CACHE, sha
from turnaround import make_plan
from visibility.compare import compare, decision
from visibility.worker import execute, select_worker, status
from visibility_pass import replay

TRIAL = ROOT / "trials/visibility-01"
ZIP = TRIAL / "nell.zip"
BEAST = "http://192.168.88.4:8188"


def worker(queue=0, *, os_name="win32", gpu="NVIDIA GeForce RTX 5080", free_mb=1500):
    ws = Mock(base=BEAST)
    stats = {"system": {"os": os_name, "comfyui_version": "test"},
             "devices": [{"name": gpu, "type": "cuda", "vram_free": free_mb * 1024**2}]}
    ws.request.side_effect = {"/system_stats": stats, "/prompt": {"exec_info": {"queue_remaining": queue}}}.__getitem__
    return ws


class RoutingTests(unittest.TestCase):
    def test_windows_workstation_first(self):
        with patch("visibility.worker.Workstation", side_effect=[worker()]) as start:
            self.assertEqual(select_worker()[1]["host"], "beast")
            start.assert_called_once()

    def test_busy_workstation_can_use_idle_local_backup_only(self):
        with patch.dict(os.environ, PGRAY_BACKUP_URL="http://127.0.0.1:8188"):
            for busy in (worker(1), worker(free_mb=50)):
                with patch("visibility.worker.Workstation", side_effect=[busy, worker(gpu="Laptop GPU")]):
                    self.assertEqual(select_worker()[1]["host"], "laptop")
            with patch("visibility.worker.Workstation", side_effect=[worker(1), worker(2)]):
                with self.assertRaisesRegex(ValueError, "Both graphics workers"):
                    select_worker()

    def test_wrong_host_device_or_os_cannot_trigger_fallback(self):
        wrong = worker()
        wrong.base = "http://example.invalid:8188"
        with self.assertRaisesRegex(ValueError, "Expected The Beast"):
            status(wrong, False)
        wrong.request.assert_not_called()
        with self.assertRaisesRegex(ValueError, "loopback"):
            status(worker(), True)
        for other in (worker(os_name="linux"), worker(gpu="Other GPU")):
            with patch("visibility.worker.Workstation", side_effect=[other]):
                with self.assertRaisesRegex(ValueError, "Unexpected workstation"):
                    select_worker()
                other.submit.assert_not_called()

    def test_interrupted_request_cannot_be_submitted_twice(self):
        CACHE.parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp, patch("visibility.worker.select_worker") as select:
            path = Path(tmp)
            with zipfile.ZipFile(ZIP) as src:
                (path / "geometry.json").write_bytes(src.read("geometry.json"))
            shapes = read_json(path / "geometry.json")["a_front"]["shapes"]
            with self.assertRaisesRegex(ValueError, "submission limit"):
                execute(path, shapes, [0])
            (path / "queue.json").write_bytes(encoded({"graph": "uncertain"}))
            with self.assertRaisesRegex(ValueError, "Inspect queue ticket"):
                execute(path, shapes, [1])
            select.assert_not_called()


class LayerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = make_plan(next(b for b in compile_all() if b["profile"]["id"] == "nell"))
        with patch("visibility.worker.Workstation", side_effect=AssertionError("Offline replay used a worker")):
            cls.report = replay(cls.plan, ZIP)

    def test_complete_frozen_pass(self):
        self.assertEqual(sha(ZIP), "9a4ab7afe1d6837257a4ee87b9d3791b8e816ab1ca1c27fbff6eba7b7ed80109")
        self.assertEqual(len(self.report["frames"]), 12)
        for frame in self.report["renders"].values():
            self.assertEqual(frame["worker"]["host"], "beast")
            self.assertEqual(len(frame["files"]), 4)
        rear = self.report["frames"]["walk_rear_f3_contact_R"]
        self.assertEqual(rear["left_hand"]["visible"], 0)
        self.assertEqual(rear["left_prop"]["visible"], 92)
        self.assertEqual(rear["left_prop"]["occluded_by"], {"body": 2677})
        self.assertGreater(rear["right_prop"]["fraction"], .8)

    def test_guide_and_art_review_stay_separate(self):
        for policy in ("turnaround", "combined"):
            audit = read_json(ROOT / "trials/attachments-01" / (policy + ".json"))
            observed = compare(self.report, audit)
            self.assertEqual(read_json(TRIAL / (policy + ".json")),
                             {"frames": observed, "visibility": digest(self.report), "audit": digest(audit)})
            basket = observed["walk_rear_f3_contact_R"]["woven_gift_basket"]
            self.assertEqual(basket["original_review"],
                             "check_occlusion" if policy == "turnaround" else "conflicting_art")
        self.assertEqual(decision("empty_grip", .91, .80), "inspect_empty_grip")
        self.assertEqual(decision("duplicate", 0, 0), "conflicting_art")
        self.assertEqual(decision("present", .02, 0), "unexpected_visibility")

    def test_swapped_depth_pass_rejected(self):
        with tempfile.TemporaryDirectory(dir=CACHE.parent) as tmp, zipfile.ZipFile(ZIP) as src:
            target = Path(tmp) / "bad.zip"
            with zipfile.ZipFile(target, "w") as archive:
                for name in src.namelist():
                    file = "a_back/body_depth.png" if name == "a_front/body_depth.png" else name
                    archive.writestr(name, src.read(file))
            with self.assertRaisesRegex(ValueError, "Changed layer output"):
                replay(self.plan, target)


if __name__ == "__main__":
    unittest.main(verbosity=2)
