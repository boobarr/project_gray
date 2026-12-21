"""Regression checks using local PNGs. No workstation or Godot required."""

import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

from bake import CACHE, assemble, candidates, identity, validate
from build import compile_all, encoded
from definition import PHASES, ROOT
from guides import atomic, guide_request
from pack_replay import write_zip
from score_trial import audit, blind_seed, counts, walk_checks
from workstation import Workstation, workflow


class BakeTests(unittest.TestCase):
    def setUp(self):
        CACHE.parent.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=CACHE.parent)
        self.addCleanup(temp.cleanup)
        self.cache = Path(temp.name)
        self.bram = next(b for b in compile_all() if b["profile"]["id"] == "bram")
        self.plan = self.bram["art_plan"]
        self.pose = ROOT / "reference/guides/heavy_bible_iso35_front.png"
        self.raw = ROOT / "reference/bibles/heavy_mohawk/iso35_front.png"

    def test_only_geometry_changes_guides(self):
        before = guide_request(self.plan)
        self.plan["jobs"][0]["prompt"] += " with freckles"
        self.assertEqual(before, guide_request(self.plan))
        self.plan["jobs"][0]["yaw"] += 10
        self.assertNotEqual(before, guide_request(self.plan))

    def test_replay_zip_is_stable_and_includes_only_offline_receipt_fields(self):
        ticket = {"graph": "abc", "prompt_id": "completed", "sha256": "123"}
        receipt = self.cache / "queue.json"
        atomic(receipt, encoded(dict(ticket, client_id="local", server="local")))
        first, second = self.cache / "one.zip", self.cache / "two.zip"
        write_zip(first, [receipt, self.raw], ["bram"])
        write_zip(second, [self.raw, receipt], ["bram"])
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(first) as archive:
            queue, = (p for p in archive.namelist() if p.endswith("/queue.json"))
            self.assertEqual(archive.read(queue), encoded(ticket))
            self.assertEqual(len(archive.namelist()), 3)

    def test_trial_accounts_for_retries_and_blocked_work(self):
        accepted, rejected = {"pass": True}, {"pass": False}
        attempts = {"one": [accepted], "two": [rejected, accepted],
                    "three": [rejected, rejected], "four": []}
        self.assertEqual(counts(attempts), {
            "requested": 4, "reached": 3, "first_pass": 1, "recovered": 1,
            "exhausted": 1, "blocked": 1, "candidates": 5})

    def test_blind_trial_rejects_an_override_even_if_the_seed_matches(self):
        for job in self.plan["jobs"]:
            job["seed"] = blind_seed("example", "bram")
            job["override"] = False
        self.plan["jobs"][-1]["override"] = True
        with self.assertRaisesRegex(ValueError, "frame override"):
            audit(self.bram, "example")

    def test_trial_does_not_count_a_skipped_loop(self):
        sprites = {j["id"]: self.raw for j in self.plan["jobs"]}
        failed = {"pass": False, "failures": ["duplicate"], "sequence": {}}
        with patch("score_trial.validate", return_value=failed) as validator:
            self.assertEqual(walk_checks(sprites, None, self.cache), {"front": failed})
        validator.assert_called_once()

    def test_author_overrides_and_workflow(self):
        job = self.plan["jobs"][5]
        recipes = [(j["seed"], j["denoise"]) for j in candidates(job)]
        self.assertEqual(recipes[0], (79, 0.64))
        self.assertEqual(len(set(recipes)), len(recipes))
        graph = workflow(self.plan["render"], job, "pose.png", "front.png")
        self.assertEqual(graph["70"]["inputs"]["image"], "pose.png")
        self.assertEqual(graph["20"]["inputs"]["image"], "front.png")
        self.assertEqual(graph["10"]["inputs"]["noise_seed"], 79)
        self.assertEqual(graph["81"]["inputs"]["denoise"], 0.64)
        self.assertEqual(graph["11"]["inputs"]["positive"], ["22", 0])
        self.assertEqual(graph["12"]["inputs"]["latent_image"], ["71", 0])

    def test_resume_after_submission_and_damage_detection(self):
        ws = Workstation(1)
        args = (self.cache, self.plan["render"], self.plan["jobs"][0], self.pose, None)
        ws.upload = Mock()
        ws.connect = Mock()
        conn = ws.connect.return_value
        conn.getresponse.return_value.status = 200
        conn.getresponse.return_value.read.return_value = b'{"prompt_id":"ticket"}'
        ws.fetch = Mock(side_effect=TimeoutError())
        with self.assertRaises(TimeoutError):
            ws.render(*args)
        ws.fetch = Mock(return_value=self.raw.read_bytes())
        rendered = ws.render(*args)
        ws.fetch.assert_called_once_with("ticket")
        conn.request.assert_called_once()
        offline = Workstation(0, offline=True)
        self.assertEqual(rendered, offline.render(*args))
        rendered.write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "PNG"):
            offline.render(*args)

    def test_failed_connection_does_not_reserve_a_submission(self):
        ws = Workstation(1)
        ws.upload = Mock()
        ws.connect = Mock(side_effect=TimeoutError())
        args = (self.cache, self.plan["render"], self.plan["jobs"][0], self.pose, None)
        for _ in range(2):
            with self.assertRaises(TimeoutError):
                ws.render(*args)
        self.assertEqual(ws.remaining, 1)
        self.assertFalse(list(self.cache.rglob("queue.json")))

    def test_uncertain_post_is_not_repeated(self):
        ws = Workstation(2)
        ws.upload = Mock()
        ws.connect = Mock()
        conn = ws.connect.return_value
        conn.request.side_effect = TimeoutError()
        args = (self.cache, self.plan["render"], self.plan["jobs"][0], self.pose, None)
        with self.assertRaises(TimeoutError):
            ws.render(*args)
        with self.assertRaisesRegex(ValueError, "Unknown submission"):
            ws.render(*args)
        conn.request.assert_called_once()

    def test_budget_stops_before_upload(self):
        ws = Workstation(0)
        ws.upload = Mock()
        with self.assertRaisesRegex(ValueError, "budget"):
            ws.render(self.cache, self.plan["render"], self.plan["jobs"][0], self.pose, None)
        ws.upload.assert_not_called()

    def test_offline_cannot_fetch_an_unfinished_ticket(self):
        ws = Workstation(0, offline=True)
        ws.upload = Mock()
        ws.fetch = Mock()
        with self.assertRaisesRegex(ValueError, "Incomplete cache"):
            ws.render(self.cache, self.plan["render"], self.plan["jobs"][0], self.pose, None)
        ws.upload.assert_not_called()
        ws.fetch.assert_not_called()
        self.assertEqual(list(self.cache.iterdir()), [])

    def test_exhaustion_never_publishes(self):
        guides = {j["id"]: self.pose for j in self.plan["jobs"]}
        folder = self.cache / "guides"
        folder.mkdir()
        atomic(folder / "heights.json", encoded({"iso_front": 285}))
        atomic(folder / "guides.json", encoded({}))
        guides["iso_front"] = folder / "iso_front.png"
        ws = Mock()
        ws.render.return_value = self.raw
        failed = (self.cache / "bad.png", {"pass": False, "failures": ["test reject"]}, "checksum")
        with patch("bake.assess", return_value=failed), patch("builtins.print"), self.assertRaisesRegex(ValueError, "exhausted"):
            assemble(self.bram, guides, self.cache, ws)
        self.assertFalse((self.cache / "sets").exists())
        self.assertEqual(ws.render.call_count, len(list(candidates(self.plan["jobs"][0]))))

    def test_actual_matte_and_loop_failures(self):
        # Use three different historical frames and repeat the first as the fourth.
        # Only the loop closure should report the exact duplicate.
        raws = ROOT / "reference/walks/heavy_mohawk_front/raw"
        frames = []
        for phase in PHASES[:3]:
            source = raws / (phase + ".png")
            folder = self.cache / phase
            result = validate([source], folder, height=370)
            self.assertTrue(result["pass"], result["failures"])
            frames.append(folder / source.name)
        report = validate(frames + frames[:1], self.cache / "loop", loop=True)
        self.assertFalse(report["pass"])
        self.assertEqual(report["sequence"]["motion_deltas"][-1], 0)
        self.assertTrue(all(d > 0.05 for d in report["sequence"]["motion_deltas"][:-1]))
        opposite = validate(frames + frames[1:2], self.cache / "opposite", loop=True)
        self.assertFalse(opposite["pass"])
        self.assertEqual(opposite["sequence"]["opposite_deltas"][1], 0)
        self.assertIn("opposite walk phases", str(opposite["failures"]))
        wrong_size = validate([self.raw], self.cache / "wrong", height=100)
        self.assertFalse(wrong_size["pass"])
        self.assertIn("pose guide", str(wrong_size["failures"]))

    def test_identity_rejects_a_mismatched_palette(self):
        source = ROOT / "reference/walks/heavy_mohawk_front/raw/f1_contact_L.png"
        front = {"bbox": [0, 0, 200, 370], "palette_hist_64": [0] * 63 + [1]}
        rear = {"bbox": [0, 0, 200, 360], "palette_hist_64": [1] + [0] * 63}
        combined = identity(front, rear)
        self.assertEqual(combined["pixel_ground_truth"]["canonical_bbox_height_px"], 365)
        self.assertEqual(combined["palette"]["histogram_64"], [0.5] + [0] * 62 + [0.5])
        bible = self.cache / "identity.json"
        atomic(bible, encoded(identity(front)))
        result = validate([source], self.cache / "wrong_palette", height=370, bible=bible)
        self.assertFalse(result["pass"])
        self.assertIn("palette drift", str(result["failures"]))

    def test_third_leg_rejected_by_validator(self):
        # A synthetic silhouette keeps this check independent of generated art.
        subprocess.run(["powershell", "-NoProfile", "-Command", """
            $ErrorActionPreference = 'Stop'
            Add-Type -AssemblyName System.Drawing
            $b = [Drawing.Bitmap]::new(512,512)
            $g = [Drawing.Graphics]::FromImage($b)
            $g.FillRectangle([Drawing.Brushes]::Brown, 150,100,210,220)
            foreach ($x in 150,230,310) { $g.FillRectangle([Drawing.Brushes]::Brown, $x,300,50,130) }
            $b.Save((Join-Path (Get-Location) 'test.png'), [Drawing.Imaging.ImageFormat]::Png)
            $g.Dispose()
            $b.Dispose()
        """], cwd=self.cache, check=True, timeout=20)
        report = validate([self.cache / "test.png"] * 4, self.cache / "bad", loop=True)
        self.assertFalse(report["pass"])
        self.assertIn("possible third foot", str(report["failures"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
