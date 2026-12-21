"""Offline contracts for the fitted rig, conditioning graph, and review gate."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from bake import FrameContext, assemble
from bible import context, projection_failures, record, save_frames, select
from build import compile_all, digest, encoded
from definition import ROOT, STANDING, read_json
from guides import CACHE, guide_request, guide_receipt
from turnaround import fittings, make_plan, reference_keys
from workstation import workflow


class BibleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.characters = {b["profile"]["id"]: b for b in compile_all()}
        cls.nell = cls.characters["nell"]

    def setUp(self):
        CACHE.parent.mkdir(exist_ok=True)
        scratch = tempfile.TemporaryDirectory(dir=CACHE.parent)
        self.addCleanup(scratch.cleanup)
        self.temp = Path(scratch.name)
        self.plan = make_plan(self.nell)
        self.files = {k: ROOT / f"quality/raw/{v}.png" for k, v in {
            "iso_front": "nell_iso_front_4", "iso_rear": "nell_iso_rear", "side": "bram_side"}.items()}

    def test_turntable_and_walks_leave_the_authored_plan_intact(self):
        for bundle in self.characters.values():
            original = deepcopy(bundle)
            plan = make_plan(bundle)
            self.assertEqual(original, bundle)
            self.assertEqual(len(plan["jobs"]), 12)
            self.assertEqual([j["yaw"] for j in plan["jobs"][:4]], [0, 90, 180, -90])
            self.assertEqual(plan["poses"]["a_pose"]["spread"], 43)
            for job in plan["jobs"][:4]:
                self.assertEqual(job["pose"], "a_pose")
                self.assertIn(job["anchor"], self.files)
            for before, after in zip(bundle["art_plan"]["jobs"][-8:], plan["jobs"][4:], strict=True):
                self.assertEqual(before, dict(after, prompt=before["prompt"]))

    def test_standing_design_never_requests_a_walk_or_publishes_a_full_set(self):
        guides = {k: self.temp / (k + ".png") for k in STANDING}
        (self.temp / "heights.json").write_bytes(encoded(dict.fromkeys(STANDING, 340)))
        (self.temp / "guides.json").write_bytes(encoded({}))
        ws = Mock()
        ws.render.return_value = self.files["side"]
        frame = {"bbox": [140, 100, 190, 340], "palette_hist_64": [1] + [0] * 63}
        report = {"pass": True, "frames": frame}
        with patch("bake.assess", return_value=(self.files["side"], report, "receipt")):
            manifest = assemble(self.nell, guides, self.temp, ws, standing=True)
        self.assertEqual([call.args[2]["id"] for call in ws.render.call_args_list], list(STANDING))
        self.assertEqual(read_json(manifest)["state"], "AWAITING_DESIGN_REVIEW")
        self.assertFalse((self.temp / "sets").exists())

    def test_missing_projection_stops_the_guide_receipt(self):
        request = guide_request(self.plan)
        (self.temp / "landmarks.json").write_bytes(encoded({"a_front": {"head": [250, 140]}}))
        (self.temp / "heights.json").write_bytes(encoded({"a_front": 340}))
        with self.assertRaisesRegex(ValueError, "Invalid landmarks"):
            guide_receipt(request, {"a_front": self.files["side"]}, self.temp)

    def test_attachment_coverage_and_collision(self):
        spec = fittings(self.nell["profile"])
        self.assertEqual(spec["items"]["woven_gift_basket"], "left_hand")
        self.assertEqual(spec["items"]["oversized_wooden_spoon"], "right_hand")
        self.assertEqual(spec["items"]["heart_shaped_patch"], "left_chest")
        self.assertEqual(spec["hair"], "bun")
        catalog = read_json(ROOT / "fittings.json")
        catalog["slots"]["woven_gift_basket"] = "right_hand"
        with self.assertRaisesRegex(ValueError, "Two objects"):
            fittings(self.nell["profile"], catalog)
        del catalog["slots"]["polished_buckle"]
        with self.assertRaisesRegex(ValueError, "missing"):
            fittings(self.nell["profile"], catalog)

    def test_fittings_invalidate_guides_while_private_traits_stay_local(self):
        initial = guide_request(self.plan)
        self.plan["fittings"]["items"]["rose_in_hair"] = "left_chest"
        original = guide_request(make_plan(self.nell))
        self.assertNotEqual(digest(original), digest(guide_request(self.plan)))
        self.assertIn("fittings.gd", initial["studio"])
        self.assertNotIn("fears", str(initial))
        self.assertNotIn("belonging", str(self.plan))

    def test_front_only_details_are_absent_from_back_prompts(self):
        plan = make_plan(self.characters["ivo"])
        for job in plan["jobs"]:
            rear = job["id"] == "a_back" or job["id"].startswith("walk_rear")
            self.assertEqual("hourglass pendant" in job["prompt"], not rear)
            self.assertEqual("polished buckle" in job["prompt"], not rear)
            self.assertIn("overstuffed coin purse", job["prompt"])

    def test_selects_nearest_views_without_crossing_direction(self):
        front, rear = self.plan["jobs"][4], self.plan["jobs"][8]
        self.assertEqual(reference_keys(front), ("iso_front", "a_front", "a_right"))
        self.assertEqual(reference_keys(rear), ("iso_rear", "a_back", "a_right"))
        self.assertEqual(reference_keys(dict(front, yaw=-32))[-1], "a_left")
        self.assertEqual(reference_keys(front, "turnaround"), ("a_front",))
        self.assertEqual(reference_keys(rear, "turnaround"), ("a_back",))
        for job in self.plan["jobs"][:4]:
            self.assertEqual(reference_keys(job), (job["anchor"],))
        self.assertEqual(context(self.nell, self.plan["jobs"][3], self.files),
                         FrameContext(True, "ProfileLeft", self.files["iso_front"]))

    def test_ordered_multireference_chain_and_cache_identity(self):
        settings, job = self.plan["render"], self.plan["jobs"][4]
        refs = ["iso.png", "front.png", "side.png"]
        graph = workflow(settings, job, "guide.png", refs)
        self.assertEqual(graph["12"]["inputs"]["latent_image"], ["71", 0])
        self.assertEqual(graph["11"]["inputs"]["positive"], ["30", 0])
        self.assertEqual(graph["11"]["inputs"]["negative"], ["31", 0])
        self.assertEqual(graph["30"]["inputs"]["conditioning"], ["26", 0])
        self.assertEqual(graph["27"]["inputs"]["conditioning"], ["23", 0])
        self.assertNotEqual(digest(graph), digest(workflow(settings, job, "guide.png", refs[::-1])))
        with self.assertRaisesRegex(ValueError, "distinct"):
            workflow(settings, job, "guide.png", refs * 2)
        with self.assertRaisesRegex(ValueError, "distinct"):
            workflow(settings, job, "guide.png", ["same", "same"])

    def test_pose_gate_scales_with_body_geometry(self):
        points = {"left_hand": [380, 270], "right_hand": [132, 270]}
        narrow = {"bbox": [180, 85, 151, 390]}
        self.assertTrue(projection_failures("a_front", points, narrow, self.plan))
        good = {"bbox": [80, 98, 351, 386]}
        self.assertFalse(projection_failures("a_front", points, good, self.plan))
        profile = {"bbox": [190, 166, 132, 318], "boot_span_px": 77, "head_delta": 0.2}
        self.assertFalse(projection_failures("a_left", {}, profile, make_plan(self.characters["mara"])))
        self.assertTrue(projection_failures("a_left", {}, profile, make_plan(self.characters["ivo"])))
        self.assertTrue(projection_failures("a_right", {}, dict(profile, boot_span_px=100), self.plan))
        outline = dict(profile, bbox=[163, 102, 185, 382])
        self.assertFalse(projection_failures("a_right", {}, outline, self.plan))
        self.assertTrue(projection_failures("a_right", {}, dict(outline, head_delta=0.59), self.plan))
        self.plan["fittings"]["items"] = {}
        self.assertTrue(projection_failures("a_right", {}, outline, self.plan))

    def test_narrow_pose_never_becomes_a_reference(self):
        ws = Mock()
        ws.render.return_value = self.files["side"]
        report = {"pass": True, "failures": [], "frames": {"bbox": [160, 85, 192, 390]}}
        points = {"left_hand": [380, 270], "right_hand": [132, 270]}
        sources, sprites = dict(self.files), dict(self.files)
        with patch("bible.assess", return_value=(self.files["side"], report, "receipt")):
            row = select(self.nell, self.plan, self.plan["jobs"][0], ws, None, 381, points,
                         None, "validator", sources, sprites, False)
        self.assertTrue(all(not a["pass"] for a in row["attempts"]))
        self.assertNotIn("a_front", sources)
        self.assertNotIn("a_front", sprites)

    def test_saved_references_cannot_be_substituted(self):
        hashes = save_frames(self.temp, self.files, self.files, False)
        path = record(self.temp, "bible.json", hashes, False)
        self.assertEqual(record(self.temp, "bible.json", hashes, True), path)
        (self.temp / "side.png").write_bytes(self.files["iso_front"].read_bytes())
        with self.assertRaisesRegex(ValueError, "Changed output"):
            save_frames(self.temp, self.files, self.files, True)
        with self.assertRaisesRegex(ValueError, "Changed record"):
            record(self.temp, "bible.json", {}, True)
        with self.assertRaisesRegex(ValueError, "Missing record"):
            record(self.temp, "missing.json", {}, True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
