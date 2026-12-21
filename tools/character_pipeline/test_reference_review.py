"""Run the conditioning gate without walks, a GPU, or a previous render cache."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import bible
from artwork import sources
from build import compile_all, digest, encoded
from definition import ROOT, read_json
from guides import CACHE, atomic, png, sha
import reference_review as gate
from turnaround import make_plan, VIEWS

TRIAL = ROOT / "trials/references-01"


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.parent.mkdir(exist_ok=True)
        scratch = tempfile.TemporaryDirectory(dir=CACHE.parent)
        cls.addClassCleanup(scratch.cleanup)
        cls.work = Path(scratch.name)
        cls.bundles = {b["profile"]["id"]: b for b in compile_all()}
        cls.reviews, cls.paths = {}, {}
        archive = TRIAL / "references.zip"
        hashes = read_json(TRIAL / "expected.json")
        if sha(archive) != hashes["archive"]:
            raise ValueError("Changed reference fixture")
        with zipfile.ZipFile(archive) as src, patch("visibility.worker.Workstation", side_effect=AssertionError):
            for name in ("nell", "ivo", "mara"):
                bundle = cls.bundles[name]
                plan = make_plan(bundle)
                folder = cls.work / name
                folder.mkdir()
                report, geometry, masks = sources.layers(plan, sources.WARDROBE / (name + ".zip"), folder)
                _, saved = sources.unpack(sources.TRIAL / (name + "-combined.zip"), geometry, folder)
                views = {k: saved[k] for k in (*VIEWS, *gate.ISO)}
                raw = {}
                for key in views:
                    path = folder / "raw" / (key + ".png")
                    atomic(path, src.read(f"{name}/{key}.png"))
                    raw[key] = path
                for take in ([0] if name == "mara" else [0, 1]):
                    tag = name + ("-retake" if take else "")
                    if take:
                        raw = {**raw, "a_back": folder / "new.png"}
                        views = {**views, "a_back": folder / "cutout.png"}
                        for kind, dest in (("raw", raw), ("cutout", views)):
                            atomic(dest["a_back"], src.read(f"{name}/new-{kind}.png"))
                    frames, hands = gate.evidence(bundle, plan, report, geometry, views, masks, folder)
                    inputs = {"character": name, "images": gate.inventory(raw, views)}
                    cls.paths[tag] = (raw, views)
                    for policy in ("combined", "turnaround"):
                        cls.reviews[tag, policy] = gate.packet(plan, policy, inputs, frames, hands)
        cls.expected = hashes["reviews"]

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=self.work)
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        cache = patch.object(gate, "CACHE", self.temp)
        cache.start()
        self.addCleanup(cache.stop)

    def test_ten_policy_and_book_combinations_match_saved_evidence(self):
        self.assertEqual(len(self.reviews), 10)
        for (tag, policy), review in self.reviews.items():
            expected = self.expected[tag + "/" + policy]
            self.assertEqual(digest(review), expected)
            self.assertEqual(len(review["routes"]), 8)
        self.assertEqual(self.reviews["nell", "turnaround"]["blocked"], ["a_back"])
        self.assertEqual(self.reviews["ivo", "combined"]["blocked"], ["a_back", "iso_front"])
        self.assertEqual(self.reviews["ivo-retake", "combined"]["blocked"], ["iso_front"])
        self.assertEqual(self.reviews["nell-retake", "combined"]["blocked"], ["a_right", "iso_front", "iso_rear"])
        for name in ("nell", "ivo"):
            base = self.reviews[name, "turnaround"]["inputs"]["images"]
            retake = self.reviews[name + "-retake", "turnaround"]
            self.assertEqual(retake["state"], "NEEDS_ART_REVIEW")
            after = retake["inputs"]["images"]
            self.assertEqual({k for k in base if base[k] != after[k]}, {"a_back"})
            for kind in ("raw", "cutout"):
                self.assertNotEqual(base["a_back"][kind], after["a_back"][kind])

    def test_no_approval_for_a_blocker_or_an_unseen_revision(self):
        review = self.reviews["ivo", "combined"]
        bible.record(gate.folder_for(review), "review.json", review, False)
        with self.assertRaisesRegex(ValueError, "Blocked"):
            gate.approve(review, digest(review), "Fixture", "")
        clear = self.reviews["mara", "combined"]
        with self.assertRaisesRegex(ValueError, "Review ID changed"):
            gate.approve(clear, digest(review), "Fixture", "")
        with self.assertRaisesRegex(ValueError, "No current review"):
            gate.verify(clear)
        bible.record(gate.folder_for(clear), "review.json", clear, False)
        with self.assertRaisesRegex(ValueError, "Awaiting human"):
            gate.verify(clear)

    def test_private_snapshot_and_changed_inputs(self):
        # Exercise only a disposable decision store. This must never issue
        # a decision in the artist's cache.
        review = self.reviews["nell-retake", "turnaround"]
        folder = gate.folder_for(review)
        self.assertTrue(folder.is_relative_to(self.temp))
        bible.record(folder, "review.json", review, False)
        path = gate.approve(review, digest(review), "Fixture", "Offline test")
        raw, views = self.paths["nell-retake"]
        with patch.object(gate, "prepare", return_value=(review, raw, views)):
            frozen = gate.authorize(None, None, "turnaround", None, self.temp)
        self.assertEqual(set(frozen), {"a_front", "a_back"})
        for k in frozen:
            self.assertNotEqual(frozen[k], raw[k])
            self.assertEqual(png(frozen[k]), png(raw[k]))
        swapped = {**raw, "a_back": raw["a_front"]}
        with patch.object(gate, "prepare", return_value=(review, swapped, views)):
            with self.assertRaisesRegex(ValueError, "Changed conditioning"):
                gate.authorize(None, None, "turnaround", None, self.temp)
        for kind in ("raw", "cutout"):
            changed = deepcopy(review)
            changed["inputs"]["images"]["a_front"][kind] = "changed"
            with self.assertRaisesRegex(ValueError, "No current review"):
                gate.verify(changed)
        tampered = read_json(path)
        tampered["decision"]["views"] = ["a_front"]
        path.write_bytes(encoded(tampered))
        with self.assertRaisesRegex(ValueError, "Changed record"):
            gate.verify(review)

    def test_policy_change_and_withdrawal_stop_an_existing_decision(self):
        review = self.reviews["mara", "turnaround"]
        folder = gate.folder_for(review)
        bible.record(folder, "review.json", review, False)
        gate.approve(review, digest(review), "Fixture", "")
        self.assertEqual(gate.verify(review)["state"], "APPROVED_FOR_CONDITIONING")
        with self.assertRaisesRegex(ValueError, "No current review"):
            gate.verify(self.reviews["mara", "combined"])
        atomic(folder / "withdrawn.json", b"{}")
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            gate.verify(review)

    def test_late_rear_conflict_stops_before_first_live_job(self):
        # Drive bible.run through its real routing and stop before any
        # workstation render. Stub just the previously verified book data.
        bundle = self.bundles["mara"]
        raw, views = self.paths["mara"]
        base = self.temp / "design.json"
        base.write_bytes(encoded({"character": "mara", "identity": {}, "provenance": {"validator": "x"},
                                  "attempts": {k: [{"render": k}] for k in (*gate.ISO, "side")}}))
        for key in (*gate.ISO, "side"):
            atomic(self.temp / "renders" / key / "raw.png", raw.get(key, raw["a_left"]).read_bytes())
        for key in ("guides", "heights", "landmarks"):
            atomic(self.temp / (key + ".json"), encoded(dict.fromkeys(VIEWS, {})))
        ws = Mock(offline=False)
        seen = []

        def capture(bundle, plan, job, worker, guide, height, points, identity, validator,
                    sources, sprites, verify, policy):
            self.assertTrue(worker.offline and verify)
            key = job["id"]
            seen.append(key)
            sources[key], sprites[key] = raw[key], views[key]
            return {}

        with (patch.object(bible, "CACHE", self.temp), patch.object(bible, "baseline", return_value=base),
              patch.object(bible, "render_guides", return_value={k: self.temp / k for k in VIEWS}),
              patch.object(bible, "view_identity", return_value={}), patch.object(bible, "select", capture),
              patch.object(bible, "save_frames", return_value={}), patch.object(bible, "record"),
              patch.object(gate, "authorize", side_effect=ValueError("rear conflict"))):
            with self.assertRaisesRegex(ValueError, "rear conflict"):
                bible.run(bundle, ws, walks=True)
        self.assertEqual(seen, list(VIEWS))
        ws.render.assert_not_called()

    def test_targeted_retake_preserves_authored_job_and_side(self):
        plan = make_plan(self.bundles["ivo"])
        jobs = {j["id"]: j for j in plan["jobs"]}
        original = deepcopy(jobs)
        for key, side in (("a_front", "left"), ("a_back", "right")):
            job = bible.retake_job(jobs[key], plan, 1)
            self.assertIn(f"viewer's {side} only", job["prompt"])
            self.assertNotEqual(job["seed"], jobs[key]["seed"])
            self.assertEqual(job, bible.retake_job(jobs[key], plan, 1))
        self.assertEqual(original, jobs)
        for options in (["walk_front=1"], ["a_back=0"], ["a_back=1", "a_back=2"]):
            with self.assertRaises(ValueError):
                bible.retake_map(options)


if __name__ == "__main__":
    unittest.main(verbosity=2)
